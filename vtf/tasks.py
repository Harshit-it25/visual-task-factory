"""Task generators.

Every task is rendered from a known data table, so the ground-truth answer is
correct by construction. The same `derive()` function that produces the ground
truth is later reused by the verifier on values recovered from pixels.
"""
from __future__ import annotations

import json
import math
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

W_IN, H_IN, DPI = 7.0, 4.5, 100
IMG_W, IMG_H = int(W_IN * DPI), int(H_IN * DPI)

# Nine saturated colours with pairwise RGB distance > 55 (checked in tests).
PALETTE = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd",
           "#8c564b", "#e377c2", "#17becf", "#bcbd22"]

POOLS = {
    "fruit": (["Apples", "Bananas", "Cherries", "Grapes", "Mangoes", "Oranges", "Pears",
               "Plums", "Kiwis", "Lemons", "Peaches", "Melons"], "Fruit sales by type", "Units sold"),
    "city": (["Pune", "Mumbai", "Delhi", "Chennai", "Kolkata", "Jaipur", "Nagpur",
              "Surat", "Indore", "Kochi", "Patna", "Bhopal"], "Orders by city", "Orders"),
    "dept": (["Sales", "Support", "Legal", "Finance", "Design", "Ops", "HR",
              "Research", "Marketing", "IT", "Security", "Training"], "Headcount by department", "People"),
    "product": (["Alpha", "Bravo", "Cobalt", "Delta", "Ember", "Falcon", "Gamma",
                 "Helix", "Ion", "Juno", "Krypton", "Lumen"], "Monthly demand by product", "Demand"),
}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SERIES_PAIRS = [("Revenue", "Cost"), ("North", "South"), ("Online", "Retail"), ("Plan", "Actual"),
                ("Team A", "Team B")]

DIFF = {
    "easy": dict(bar_n=(3, 5), line_n=(5, 6), pie_n=(3, 5), stacked_n=(3, 4), gap=0.15, pie_gap=6, value_labels=True,
                 grid=False, trunc=False, single_color=False, lo=10, hi=100, distractor=False,
                 pie_mode="pct_labels"),
    "medium": dict(bar_n=(5, 8), line_n=(7, 9), pie_n=(5, 6), stacked_n=(3, 5), gap=0.08, pie_gap=3, value_labels=False,
                   grid=True, trunc=False, single_color=False, lo=20, hi=200, distractor=False,
                   pie_mode="names"),
    "hard": dict(bar_n=(8, 12), line_n=(10, 12), pie_n=(7, 8), stacked_n=(4, 5), gap=0.04, pie_gap=2, value_labels=False,
                 grid=True, trunc=True, single_color=True, lo=40, hi=220, distractor=True,
                 pie_mode="legend"),
    # Tight value gaps, dense categories, no gridlines/labels, truncated axis, near-overlapping series,
    # and roughly half the numeric tolerance of the other tiers.
    "expert": dict(bar_n=(10, 12), line_n=(11, 12), pie_n=(8, 9), stacked_n=(4, 6), gap=0.017, pie_gap=1,
                   value_labels=False, grid=False, trunc=True, single_color=True, lo=40, hi=220, distractor=True,
                   pie_mode="legend", tol_frac=0.02, tol_span=0.02, pie_tol=(2.0, 3.0), sep=0.04),
    # Stress tier: near-tied bars without labels, crossing lines, 3-6% legend-only pie slices, log axis,
    # and multi-point arithmetic.
    "stress": dict(bar_n=(10, 12), line_n=(11, 12), pie_n=(9, 9), stacked_n=(5, 7), gap=0.012, pie_gap=1,
                   value_labels=False, grid=False, trunc=True, log=True, single_color=True, lo=40, hi=400,
                   distractor=True, allow_crossing=True, pie_mode="legend", pie_small_target=True,
                   tol_frac=0.05, tol_span=0.02, pie_tol=(1.5, 2.5), sep=0.04),
}
DIFFICULTIES = list(DIFF)
QTYPES = {
    "bar": ["argmax", "argmin", "value", "diff", "mean3"],
    "line": ["argmax", "value", "max_increase", "net_change"],
    "pie": ["argmax", "argmin", "percent", "combined"],
    "stacked": ["argmax_total", "argmin_total", "group_total", "segment_value"],
}


@dataclass
class Sample:
    id: str
    family: str
    difficulty: str
    qtype: str
    question: str
    answer_type: str          # "label" | "number"
    answer: object
    tol: float                # absolute tolerance for numeric answers
    options: list
    image: str
    data: dict                # ground-truth table + question params
    meta: dict = field(default_factory=dict)   # render geometry used by the verifier
    seed: str = ""


# --------------------------------------------------------------------------- logic
def derive(qtype: str, labels: list, values: list, params: dict):
    """Compute the answer to a question from a (labels, values) table."""
    if qtype == "argmax":
        return labels[max(range(len(values)), key=lambda i: values[i])]
    if qtype == "argmin":
        return labels[min(range(len(values)), key=lambda i: values[i])]
    if qtype in ("value", "percent"):
        i = labels.index(params["target"])
        if qtype == "percent":
            return values[i] / sum(values) * 100
        return values[i]
    if qtype == "diff":
        return values[labels.index(params["a"])] - values[labels.index(params["b"])]
    if qtype == "combined":
        return (values[labels.index(params["a"])] + values[labels.index(params["b"])]) / sum(values) * 100
    if qtype == "max_increase":
        inc = [values[i + 1] - values[i] for i in range(len(values) - 1)]
        return labels[max(range(len(inc)), key=lambda i: inc[i]) + 1]
    if qtype == "net_change":
        return values[-1] - values[0]
    if qtype == "mean3":
        return sum(values[labels.index(t)] for t in params["targets"]) / len(params["targets"])
    if qtype == "argmax_total":
        totals = [sum(row) for row in values]
        return labels[max(range(len(totals)), key=lambda i: totals[i])]
    if qtype == "argmin_total":
        totals = [sum(row) for row in values]
        return labels[min(range(len(totals)), key=lambda i: totals[i])]
    if qtype == "group_total":
        return sum(values[labels.index(params["target"])])
    if qtype == "segment_value":
        return values[labels.index(params["target"])][params["series_idx"]]
    raise ValueError(qtype)


def _top2_gap(v):
    s = sorted(v)
    return s[-1] - s[-2], s[1] - s[0]


def _ceil10(x):
    return int(math.ceil(x / 10.0) * 10)


def _floor10(x):
    return int(math.floor(x / 10.0) * 10)


def _bar_values(rng, n, cfg):
    gap = max(2, round(cfg["gap"] * (cfg["hi"] - cfg["lo"])))
    for _ in range(5000):
        v = [rng.randint(cfg["lo"], cfg["hi"]) for _ in range(n)]
        hi_gap, lo_gap = _top2_gap(v)
        if len(set(v)) == n and hi_gap >= gap and lo_gap >= gap:
            return v
    raise RuntimeError("could not sample bar values")


def _walk(rng, n, cfg, step):
    lo, hi = cfg["lo"], cfg["hi"]
    v = [rng.randint(lo + (hi - lo) // 4, hi - (hi - lo) // 4)]
    for _ in range(n - 1):
        v.append(min(hi, max(lo, v[-1] + rng.randint(-step, step))))
    return v


def _line_values(rng, n, cfg):
    gap = max(2, round(cfg["gap"] * (cfg["hi"] - cfg["lo"])))
    step = max(8, int(0.3 * (cfg["hi"] - cfg["lo"])))
    for _ in range(20000):
        v = _walk(rng, n, cfg, step)
        inc = sorted(v[i + 1] - v[i] for i in range(n - 1))
        hi_gap, _ = _top2_gap(v)
        if len(set(v)) == n and hi_gap >= gap and inc[-1] - inc[-2] >= gap:
            return v
    raise RuntimeError("could not sample line values")


def _pie_values(rng, n, cfg):
    gap = cfg["pie_gap"]
    small_target = cfg.get("pie_small_target", False)
    for _ in range(20000):
        w = [rng.random() + 0.3 for _ in range(n)]
        if small_target and n >= 4:
            # Force two small slices (3-6%) so legend-only reading is genuinely tested.
            w[0] = rng.uniform(0.03, 0.055) * sum(w[2:])
            w[1] = rng.uniform(0.03, 0.055) * sum(w[2:])
        s = sum(w)
        v = [max(3, round(x / s * 100)) for x in w]
        v[v.index(max(v))] += 100 - sum(v)
        hi_gap, lo_gap = _top2_gap(v)
        if min(v) >= 3 and hi_gap >= gap and lo_gap >= gap:
            if not small_target or sum(1 for x in v if 3 <= x <= 6) >= 2:
                rng.shuffle(v)
                return v
    raise RuntimeError("could not sample pie values")


def _stacked_values(rng, n_groups, n_series, cfg):
    gap = max(3, round(cfg["gap"] * (cfg["hi"] - cfg["lo"])))
    seg_lo = max(12, cfg["lo"] // 2)
    seg_hi = max(seg_lo + 20, cfg["hi"] // n_series)
    for _ in range(10000):
        mat = [[rng.randint(seg_lo, seg_hi) for _ in range(n_series)] for _ in range(n_groups)]
        totals = [sum(row) for row in mat]
        hi_gap, lo_gap = _top2_gap(totals)
        if len(set(totals)) == n_groups and hi_gap >= gap and lo_gap >= gap:
            return mat
    raise RuntimeError("could not sample stacked bar values")


def _pick_pair(rng, labels, values, min_diff):
    pairs = [(a, b) for a in range(len(labels)) for b in range(len(labels))
             if values[a] - values[b] >= min_diff]
    if not pairs:
        pairs = [(a, b) for a in range(len(labels)) for b in range(len(labels)) if values[a] > values[b]]
    a, b = rng.choice(pairs)
    return labels[a], labels[b]


def _num_tol(ans, span, cfg):
    return round(max(cfg.get("tol_frac", 0.05) * abs(ans), cfg.get("tol_span", 0.03) * span), 2)


def _rgb(hexcol):
    h = hexcol.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def _finish_fig(fig, ax):
    fig.tight_layout()
    fig.canvas.draw()


def _label_log_axis(ax, ymin, ymax):
    """Readable log axis: plain-number ticks at 1/2/3/5/7 x 10^k so values can actually be read off."""
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
    ticks = [m * 10 ** k for k in range(0, 5) for m in (1, 2, 3, 5, 7) if ymin <= m * 10 ** k <= ymax]
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.grid(True, color="#dddddd", linewidth=0.6)   # light guide lines so ticks are traceable


def _row(y_disp):
    return IMG_H - y_disp


# --------------------------------------------------------------------------- renderers
def render_bar(rng, labels, values, cfg, title, ylabel, path):
    n = len(labels)
    fig, ax = plt.subplots(figsize=(W_IN, H_IN), dpi=DPI)
    colors = [rng.choice(PALETTE)] * n if cfg["single_color"] else rng.sample(PALETTE, n)
    vmin, vmax = min(values), max(values)
    is_log = bool(cfg.get("log"))
    ymax = _ceil10(vmax * (1.2 if is_log else 1.12))
    ymin = 10 if is_log else 0
    if cfg["trunc"]:
        ymin = _floor10(vmin * 0.8)
        while (vmin - ymin) < 0.1 * (ymax - ymin):
            ymin -= 10
        ymin = max(10 if is_log else 0, ymin)
    if is_log:
        ax.set_yscale("log")
        _label_log_axis(ax, ymin, ymax)
    ax.set_ylim(ymin, ymax)
    ax.set_axisbelow(True)
    if cfg["grid"]:
        ax.yaxis.grid(True, color="#cccccc", linewidth=0.8)
    bars = ax.bar(range(n), values, color=colors, width=0.62)
    if cfg["value_labels"]:
        ax.bar_label(bars, fmt="%d", padding=2, fontsize=9)
    ax.set_xticks(range(n))
    ax.set_xticklabels(labels, rotation=35 if n > 6 else 0, ha="right" if n > 6 else "center")
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    _finish_fig(fig, ax)
    xs = [ax.transData.transform((i, ymin))[0] for i in range(n)]
    y0 = ax.transData.transform((0, ymin))[1]
    y1 = ax.transData.transform((0, ymax))[1]
    cal_lo = math.log10(ymin) if is_log else ymin
    cal_hi = math.log10(ymax) if is_log else ymax
    meta = {"x_px": xs, "y_cal": [[cal_lo, _row(y0)], [cal_hi, _row(y1)]],
            "colors": [_rgb(c) for c in colors], "ymin": ymin, "ymax": ymax,
            "plot_rows": [_row(y1), _row(y0)], "log": is_log}
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    return meta, ymax - ymin


def render_line(rng, labels, values, distractor, names, cfg, title, ylabel, path):
    n = len(labels)
    fig, ax = plt.subplots(figsize=(W_IN, H_IN), dpi=DPI)
    c1, c2 = rng.sample(PALETTE, 2)
    allv = values + (distractor or [])
    is_log = bool(cfg.get("log"))
    ymax = _ceil10(max(allv) * (1.2 if is_log else 1.1))
    ymin = 10 if is_log else 0
    if cfg["trunc"]:
        ymin = max(10 if is_log else 0, _floor10(min(allv) - 15))
    if is_log:
        ax.set_yscale("log")
        _label_log_axis(ax, ymin, ymax)
    ax.set_ylim(ymin, ymax)
    ax.set_axisbelow(True)
    if cfg["grid"]:
        ax.grid(True, color="#cccccc", linewidth=0.8)
    if distractor:
        ax.plot(range(n), distractor, marker="s", ms=6, lw=2, color=c2, label=names[1], zorder=2)
    ax.plot(range(n), values, marker="o", ms=8, lw=2, color=c1, label=names[0], zorder=3)
    if cfg["value_labels"]:
        for i, v in enumerate(values):
            ax.annotate(str(v), (i, v), textcoords="offset points", xytext=(0, 10), ha="center", fontsize=8)
    ax.set_xticks(range(n))
    ax.set_xticklabels(labels, rotation=35 if n > 8 else 0, ha="right" if n > 8 else "center")
    ax.set_xlim(-0.5, n - 0.5)
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    _finish_fig(fig, ax)
    xs = [ax.transData.transform((i, ymin))[0] for i in range(n)]
    y0 = ax.transData.transform((0, ymin))[1]
    y1 = ax.transData.transform((0, ymax))[1]
    cal_lo = math.log10(ymin) if is_log else ymin
    cal_hi = math.log10(ymax) if is_log else ymax
    meta = {"x_px": xs, "y_cal": [[cal_lo, _row(y0)], [cal_hi, _row(y1)]], "color": _rgb(c1),
            "ymin": ymin, "ymax": ymax, "plot_rows": [_row(y1), _row(y0)], "log": is_log}
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    return meta, ymax - ymin


def render_stacked(rng, labels, values, series_names, cfg, title, ylabel, path):
    n = len(labels)
    n_series = len(series_names)
    fig, ax = plt.subplots(figsize=(W_IN, H_IN), dpi=DPI)
    colors = rng.sample(PALETTE, n_series)
    totals = [sum(row) for row in values]
    ymax = _ceil10(max(totals) * 1.15)
    ymin = 0
    ax.set_ylim(ymin, ymax)
    ax.set_axisbelow(True)
    if cfg["grid"]:
        ax.yaxis.grid(True, color="#cccccc", linewidth=0.8)
    bottoms = [0] * n
    for s_idx in range(n_series):
        seg = [row[s_idx] for row in values]
        bars = ax.bar(range(n), seg, bottom=bottoms, color=colors[s_idx], width=0.62, label=series_names[s_idx])
        if cfg["value_labels"]:
            ax.bar_label(bars, fmt="%d", label_type="center", fontsize=8, color="white")
        bottoms = [b + v for b, v in zip(bottoms, seg)]
    ax.set_xticks(range(n))
    ax.set_xticklabels(labels, rotation=35 if n > 6 else 0, ha="right" if n > 6 else "center")
    ax.set_title(title)
    ax.set_ylabel(ylabel)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    _finish_fig(fig, ax)
    xs = [ax.transData.transform((i, ymin))[0] for i in range(n)]
    y0 = ax.transData.transform((0, ymin))[1]
    y1 = ax.transData.transform((0, ymax))[1]
    meta = {"x_px": xs, "y_cal": [[ymin, _row(y0)], [ymax, _row(y1)]],
            "colors": [_rgb(c) for c in colors], "ymin": ymin, "ymax": ymax,
            "plot_rows": [_row(y1), _row(y0)], "log": False}
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    return meta, ymax - ymin


def render_pie(rng, labels, values, cfg, title, path):
    n = len(labels)
    fig, ax = plt.subplots(figsize=(W_IN, H_IN), dpi=DPI)
    colors = rng.sample(PALETTE, n)
    mode = cfg["pie_mode"]
    text = None
    if mode == "pct_labels":
        text = [f"{l} {v}%" for l, v in zip(labels, values)]
    elif mode == "names":
        text = list(labels)
    wedges, _ = ax.pie(values, colors=colors, startangle=rng.randint(0, 359), counterclock=False,
                       labels=text, labeldistance=1.08, radius=1,
                       wedgeprops=dict(edgecolor="white", linewidth=1.0))
    ax.set_aspect("equal")
    ax.set_title(title)
    if mode == "legend":
        ax.legend(wedges, labels, loc="center left", bbox_to_anchor=(1.05, 0.5), frameon=False)
    _finish_fig(fig, ax)
    c = ax.transData.transform((0, 0))
    r = ax.transData.transform((1, 0))[0] - c[0]
    meta = {"center_px": [float(c[0]), float(_row(c[1]))], "r_px": float(r), "colors": [_rgb(x) for x in colors]}
    fig.savefig(path, dpi=DPI, facecolor="white")
    plt.close(fig)
    return meta


# --------------------------------------------------------------------------- sample factory
def make_sample(family: str, difficulty: str, qtype: str, idx: int, seed, outdir: Path) -> Sample:
    cfg = DIFF[difficulty]
    sid = f"{family}-{difficulty}-{qtype}-{idx:04d}"
    seed_str = f"{seed}|{sid}"
    rng = random.Random(seed_str)
    img_rel = f"images/{sid}.png"
    (outdir / "images").mkdir(parents=True, exist_ok=True)
    path = str(outdir / img_rel)
    params, data = {}, {}

    if family in ("bar", "pie", "stacked"):
        pool_name = rng.choice(list(POOLS))
        pool, title, ylabel = POOLS[pool_name]
    if family == "bar":
        n = rng.randint(*cfg["bar_n"])
        labels = rng.sample(pool, n)
        values = _bar_values(rng, n, cfg)
        meta, span = render_bar(rng, labels, values, cfg, title, ylabel, path)
        if qtype == "value":
            params["target"] = rng.choice(labels)
            q = f"What is the value of the bar for {params['target']}?"
        elif qtype == "diff":
            params["a"], params["b"] = _pick_pair(rng, labels, values, 0.05 * span)
            q = f"How much higher is the bar for {params['a']} than the bar for {params['b']}?"
        elif qtype == "mean3":
            targets = rng.sample(labels, 3)
            params["targets"] = targets
            q = f"What is the average (mean) of the values for {targets[0]}, {targets[1]}, and {targets[2]}?"
        elif qtype == "argmax":
            q = "Which category has the highest value in the bar chart?"
        else:
            q = "Which category has the lowest value in the bar chart?"
        data = {"labels": labels, "values": values, "params": params, "series": None}
    elif family == "line":
        n = rng.randint(*cfg["line_n"])
        kind = rng.choice(["months", "years", "quarters"])
        if kind == "months":
            start = rng.randint(0, 12 - n) if n <= 12 else 0
            labels = MONTHS[start:start + n]
        elif kind == "years":
            y0 = rng.randint(2008, 2016)
            labels = [str(y0 + i) for i in range(n)]
        else:
            y0 = rng.randint(18, 22)
            labels = [f"Q{(i % 4) + 1} '{y0 + i // 4}" for i in range(n)]
        names = list(rng.choice(SERIES_PAIRS))
        values = _line_values(rng, n, cfg)
        distractor = None
        if cfg["distractor"]:
            span0 = cfg["hi"] - cfg["lo"]
            for _ in range(5000):
                d = _walk(rng, n, cfg, int(0.3 * span0))
                if cfg.get("allow_crossing"):
                    crossings = sum(
                        1 for i in range(n - 1)
                        if (d[i] - values[i]) * (d[i + 1] - values[i + 1]) < 0
                    )
                    if crossings >= 2 and all(abs(d[i] - values[i]) >= 2 for i in range(n)):
                        distractor = d
                        break
                elif all(abs(d[i] - values[i]) >= cfg.get("sep", 0.09) * span0 for i in range(n)):
                    distractor = d
                    break
        title = "Trend over time"
        meta, span = render_line(rng, labels, values, distractor, names, cfg, title, "Value", path)
        s = names[0]
        if qtype == "value":
            params["target"] = rng.choice(labels)
            q = f"What is the value of the '{s}' line at {params['target']}?"
        elif qtype == "argmax":
            q = f"At which point does the '{s}' line reach its highest value?"
        elif qtype == "max_increase":
            q = (f"Between which two consecutive points does the '{s}' line rise the most? "
                 f"Answer with the later point.")
        else:
            q = (f"By how much did the '{s}' line change from {labels[0]} to {labels[-1]} "
                 f"(last minus first)? Use a negative number for a decrease.")
        data = {"labels": labels, "values": values, "params": params, "series": names[0],
                "distractor": distractor, "distractor_name": names[1] if distractor else None}
    elif family == "stacked":
        n = rng.randint(*cfg["stacked_n"])
        series_names = ["Hardware", "Software", "Services"]
        labels = rng.sample(pool, n)
        values = _stacked_values(rng, n, len(series_names), cfg)
        meta, span = render_stacked(rng, labels, values, series_names, cfg, title, ylabel, path)
        if qtype == "argmax_total":
            q = "Which category (group) has the largest total across all segments?"
        elif qtype == "argmin_total":
            q = "Which category (group) has the smallest total across all segments?"
        elif qtype == "group_total":
            params["target"] = rng.choice(labels)
            q = f"What is the total value across all segments for {params['target']}?"
        else:
            params["target"] = rng.choice(labels)
            s_idx = rng.randrange(len(series_names))
            params["series_idx"] = s_idx
            params["series_name"] = series_names[s_idx]
            q = f"What is the value of the '{series_names[s_idx]}' segment for {params['target']}?"
        data = {"labels": labels, "values": values, "params": params, "series": series_names}
    else:
        n = rng.randint(*cfg["pie_n"])
        labels = rng.sample(pool, n)
        values = _pie_values(rng, n, cfg)
        meta = render_pie(rng, labels, values, cfg, title.replace("by type", "share").replace("by city", "share"), path)
        span = 100.0
        small_labels = [l for l, v in zip(labels, values) if 3 <= v <= 6]
        if qtype == "percent":
            params["target"] = rng.choice(small_labels) if (cfg.get("pie_small_target") and small_labels) else rng.choice(labels)
            q = f"What percentage of the pie is the {params['target']} slice?"
        elif qtype == "combined":
            if cfg.get("pie_small_target") and small_labels:
                a = rng.choice(small_labels)
                b = rng.choice([l for l in labels if l != a])
            else:
                a, b = rng.sample(labels, 2)
            params["a"], params["b"] = a, b
            q = f"What is the combined percentage of the {a} and {b} slices?"
        elif qtype == "argmax":
            q = "Which slice is the largest?"
        else:
            q = "Which slice is the smallest?"
        data = {"labels": labels, "values": values, "params": params, "series": None}

    ans = derive(qtype, labels, values, params)
    answer_type = "label" if qtype in ("argmax", "argmin", "max_increase", "argmax_total", "argmin_total") else "number"
    if answer_type == "number":
        if family == "pie":
            tol = cfg.get("pie_tol", (2.5, 3.5))[0 if qtype == "percent" else 1]
        else:
            tol = _num_tol(ans, span, cfg)
        ans = round(float(ans), 2)
    else:
        tol = 0.0
    return Sample(id=sid, family=family, difficulty=difficulty, qtype=qtype, question=q,
                  answer_type=answer_type, answer=ans, tol=tol, options=list(labels) if answer_type == "label" else [],
                  image=img_rel, data=data, meta=meta, seed=seed_str)


def build_dataset(outdir, per_cell: int = 8, seed: int = 0, families=None, difficulties=None):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    samples = []
    for fam in families or QTYPES:
        for diff in difficulties or DIFFICULTIES:
            for qt in QTYPES[fam]:
                for i in range(per_cell):
                    samples.append(make_sample(fam, diff, qt, i, seed, outdir))
    with open(outdir / "tasks.jsonl", "w") as f:
        for s in samples:
            f.write(json.dumps(asdict(s)) + "\n")
    return samples


def load_tasks(path):
    path = Path(path)
    if path.is_dir():
        path = path / "tasks.jsonl"
    return [json.loads(line) for line in open(path) if line.strip()]
