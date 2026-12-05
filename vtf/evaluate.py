"""Evaluation harness: prompt a model with each image + question, parse, score.

Model spec strings:
  oracle                      reads the ground truth (sanity check: must score 100%)
  random                      random option / random number (floor baseline)
  anthropic:<model-id>        Anthropic Messages API   (env ANTHROPIC_API_KEY)
  file:<answers.json>         offline: {task_id: response} from a human or any model run elsewhere
  openai:<model-id>           any OpenAI-compatible chat API with vision
                              (env OPENAI_API_KEY, optional OPENAI_BASE_URL) - works for
                              OpenAI, Gemini's compat endpoint, vLLM, Ollama, HF routers
"""
from __future__ import annotations

import base64
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .tasks import load_tasks

SYSTEM = "You are a careful chart reader. Reply with only the final answer, no explanation."


def build_prompt(t: dict) -> str:
    if t["answer_type"] == "label":
        return f"{t['question']}\nOptions: {', '.join(t['options'])}\nAnswer with exactly one option."
    return f"{t['question']}\nAnswer with a single number only."


# --------------------------------------------------------------------------- scoring
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9' ]+", " ", s.lower()).strip()


def parse_label(resp: str, options: list):
    r = _norm(resp)
    norm_opts = {_norm(o): o for o in options}
    if r in norm_opts:
        return norm_opts[r]
    found = [o for n, o in norm_opts.items() if re.search(rf"(?<![a-z0-9']){re.escape(n)}(?![a-z0-9'])", r)]
    return found[0] if len(found) == 1 else None


def parse_number(resp: str):
    m = re.search(r"[-−]?\s?\d[\d,]*\.?\d*", resp.replace("−", "-"))
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", "").replace(" ", ""))
    except ValueError:
        return None


def score(t: dict, resp: str):
    """Return (correct, parsed). Exact match for labels, absolute tolerance for numbers."""
    if t["answer_type"] == "label":
        p = parse_label(resp or "", t["options"])
        return (p == t["answer"]), p
    p = parse_number(resp or "")
    return (p is not None and abs(p - t["answer"]) <= t["tol"]), p


def classify_error(t: dict, parsed):
    """Categorize a wrong prediction into a specific failure mode."""
    if parsed is None:
        return "unparseable"
    if t["answer_type"] == "label":
        qt = t["qtype"]
        data = t.get("data", {})
        labels = data.get("labels", [])
        vals = data.get("values", [])
        if labels and vals and qt in ("argmax", "argmin", "max_increase", "argmax_total", "argmin_total"):
            if qt == "max_increase":
                pairs = [(vals[i + 1] - vals[i], labels[i + 1]) for i in range(len(vals) - 1)]
            elif qt in ("argmax_total", "argmin_total"):
                pairs = [(sum(r), l) for r, l in zip(vals, labels)]
            else:
                pairs = list(zip(vals, labels))
            pairs.sort(key=lambda x: x[0], reverse=(qt != "argmin" and qt != "argmin_total"))
            if len(pairs) >= 2 and parsed == pairs[1][1]:
                return "runner_up"
        return "wrong_label"
    rel = abs(parsed - t["answer"]) / max(1.0, abs(t["answer"]))
    return "off_by_gt_10pct" if rel > 0.10 else "off_by_le_10pct"


# --------------------------------------------------------------------------- model adapters
def _post(url, headers, payload, retries=4):
    data = json.dumps(payload).encode()
    for attempt in range(retries):
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 529) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:300]}")
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise


def _b64(path):
    return base64.b64encode(Path(path).read_bytes()).decode()


class Oracle:
    name = "oracle"

    def __call__(self, t, image_path):
        return str(t["answer"])


class RandomModel:
    name = "random"

    def __init__(self, seed=0):
        self.rng = random.Random(seed)

    def __call__(self, t, image_path):
        if t["answer_type"] == "label":
            return self.rng.choice(t["options"])
        return str(self.rng.randint(0, 100))


class Anthropic:
    def __init__(self, model, max_tokens: int = 64):
        self.model, self.name = model, f"anthropic:{model}"
        self.max_tokens = max_tokens
        self.key = os.environ["ANTHROPIC_API_KEY"]

    def __call__(self, t, image_path):
        payload = {"model": self.model, "max_tokens": self.max_tokens, "system": SYSTEM, "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": _b64(image_path)}},
            {"type": "text", "text": build_prompt(t)}]}]}
        out = _post(os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com") + "/v1/messages",
                    {"x-api-key": self.key, "anthropic-version": "2023-06-01"}, payload)
        return "".join(b.get("text", "") for b in out["content"])


class OpenAICompat:
    def __init__(self, model, max_tokens: int = 64):
        self.model, self.name = model, f"openai:{model}"
        self.max_tokens = max_tokens
        self.key = os.environ.get("OPENAI_API_KEY", "none")
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")

    def __call__(self, t, image_path):
        payload = {"model": self.model, "max_tokens": self.max_tokens, "temperature": 0, "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + _b64(image_path)}},
                {"type": "text", "text": build_prompt(t)}]}]}
        out = _post(self.base + "/chat/completions", {"Authorization": f"Bearer {self.key}"}, payload)
        return out["choices"][0]["message"]["content"] or ""


class FileAnswers:
    """Replays pre-collected responses (human annotators, a notebook run, a UI session)."""

    def __init__(self, path):
        self.answers = json.load(open(path))
        self.name = "file:" + Path(path).stem

    def __call__(self, t, image_path):
        return str(self.answers[t["id"]])


def get_model(spec: str, max_tokens: int = 64):
    if spec == "oracle":
        return Oracle()
    if spec == "random":
        return RandomModel()
    kind, _, name = spec.partition(":")
    if kind == "file":
        return FileAnswers(name)
    if kind == "anthropic":
        return Anthropic(name, max_tokens=max_tokens)
    if kind == "openai":
        return OpenAICompat(name, max_tokens=max_tokens)
    raise ValueError(f"unknown model spec: {spec}")


# --------------------------------------------------------------------------- runner
def stratified_sample(tasks: list[dict], n: int, seed: int = 0) -> list[dict]:
    """Pick n tasks evenly across (family, difficulty, qtype) cells with a fixed seed."""
    if n >= len(tasks):
        return list(tasks)
    rng = random.Random(seed)
    cells: dict[tuple, list[dict]] = {}
    for t in tasks:
        cells.setdefault((t["family"], t["difficulty"], t["qtype"]), []).append(t)
    keys = sorted(cells)
    for k in keys:
        rng.shuffle(cells[k])
    rng.shuffle(keys)
    picked = []
    idx = 0
    while len(picked) < n:
        added = False
        for k in keys:
            if idx < len(cells[k]):
                picked.append(cells[k][idx])
                added = True
                if len(picked) == n:
                    break
        if not added:
            break
        idx += 1
    return picked


def evaluate(dataset_dir, spec, out_path=None, limit=None, sample=None, workers=4, tasks_file="verified.jsonl", max_tokens: int = 64):
    dataset_dir = Path(dataset_dir)
    tasks = load_tasks(dataset_dir / tasks_file)
    if sample:
        tasks = stratified_sample(tasks, sample)
    if limit:
        tasks = tasks[:limit]
    model = get_model(spec, max_tokens=max_tokens)
    if isinstance(model, FileAnswers):
        tasks = [t for t in tasks if t["id"] in model.answers]
    out_path = Path(out_path or dataset_dir / "results" / f"{model.name.replace(':', '_').replace('/', '_')}.jsonl")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if out_path.exists():   # resume
        done = {r["id"]: r for r in map(json.loads, open(out_path)) if r.get("error") is None}

    def run(t):
        if t["id"] in done:
            return done[t["id"]]
        try:
            resp, err = model(t, dataset_dir / t["image"]), None
        except Exception as e:  # keep going; failures are recorded, not scored as wrong silently
            resp, err = "", str(e)[:300]
        ok, parsed = score(t, resp)
        abs_err = abs(parsed - t["answer"]) if t["answer_type"] == "number" and parsed is not None else None
        err_type = None if ok else classify_error(t, parsed)
        meta = t.get("meta", {})
        return dict(model=model.name, id=t["id"], family=t["family"], difficulty=t["difficulty"], qtype=t["qtype"],
                    answer=t["answer"], response=resp, parsed=parsed, correct=bool(ok), abs_err=abs_err,
                    error_type=err_type, trunc=bool(meta.get("ymin", 0) > 0), log=bool(meta.get("log", False)),
                    error=err)

    w = 1 if spec in ("oracle", "random") or spec.startswith("file:") else workers
    rows = []
    with ThreadPoolExecutor(w) as ex, open(out_path, "a") as f_app:
        for r in ex.map(run, tasks):
            rows.append(r)
            if r["id"] not in done and r.get("error") is None:
                f_app.write(json.dumps(r) + "\n")
                f_app.flush()
    with open(out_path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    errs = sum(1 for r in rows if r["error"])
    acc = sum(r["correct"] for r in rows) / max(1, len(rows))
    print(f"{model.name}: accuracy {acc:.3f} on {len(rows)} tasks ({errs} API errors) -> {out_path}")
    return rows
