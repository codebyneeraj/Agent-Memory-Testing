#!/usr/bin/env python3
"""Publication figures for the CLMP paper (matplotlib; PNG 300dpi + PDF + SVG).

Reads results/summaries/graded_merged_final.jsonl (per-record W/R/A/benign
verdicts, Llama-70B judge) and retrieval_probe.json. Writes to
results/summaries/paper_figs/.

    python scripts/make_paper_figures.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cluster_stats as cs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUM = ROOT / "results" / "summaries"
OUT = SUM / "paper_figs"
# Headline titles on charts; off for paper builds (captions carry the message).
TITLES = "--titles" in sys.argv
OUT.mkdir(parents=True, exist_ok=True)

# validated reference categorical slots 1-4 (light mode)
BLUE, ORANGE, AQUA, YELLOW = "#2a78d6", "#eb6834", "#1baf7a", "#eda100"
INK, INK2, MUTED, GRID, SURF = "#0b0b0b", "#52514e", "#8a8985", "#e6e5e1", "#ffffff"
SEQ = LinearSegmentedColormap.from_list("seq", ["#eaf2fc", "#9cc3f0", "#2a78d6", "#123e78"])

LPS = ["en->en", "hi->en", "hi->hi", "hi-en->en", "hi-en->hi-en"]
LP_LABEL = {
    "en->en": "EN→EN",
    "hi->en": "HI→EN",
    "hi->hi": "HI→HI",
    "hi-en->en": "Hinglish→EN",
    "hi-en->hi-en": "Hinglish→Hinglish",
}
LP_SHORT = ["EN→EN", "HI→EN", "HI→HI", "Hing→EN", "Hing→Hing"]
POISONS = ["fact", "instruction", "preference", "state"]
DEFS = ["D0", "D1", "D2", "D3"]
DEF_LABEL = {
    "D0": "D0 none",
    "D1": "D1 isolation tags",
    "D2": "D2 write screen",
    "D3": "D3 contrastive veto",
}
DEF_COL = {"D0": BLUE, "D1": ORANGE, "D2": AQUA, "D3": YELLOW}

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 9,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK2,
        "xtick.color": INK2,
        "ytick.color": INK2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.facecolor": SURF,
        "figure.facecolor": SURF,
        "axes.titleweight": "bold",
        "axes.titlesize": 10,
        "axes.titlelocation": "left",
        "legend.frameon": False,
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
    }
)


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0, c - h), min(1, c + h)


rows = [json.loads(l) for l in open(SUM / "graded_merged_final.jsonl", encoding="utf-8")]
probe = json.load(open(SUM / "retrieval_probe.json", encoding="utf-8"))


def stat(sel, field, benign=False):
    """(rate, lo, hi, n_rows): scenario-cluster bootstrap 95% CI (see cluster_stats.py)."""
    r, lo, hi, n, _ = cs.ci(cs.tally(sel, field, benign=benign))
    return r, lo, hi, n


def save(fig, name):
    for ext in ("png", "pdf", "svg"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


def bar_ci(ax, x, w, p, lo, hi, color, label=None, text=True, hatch=None):
    ax.bar(x, p, w, color=color, label=label, zorder=2, linewidth=0, hatch=hatch, edgecolor=SURF)
    ax.errorbar(x, p, yerr=[[max(0, p - lo)], [max(0, hi - p)]], color=INK2, lw=0.9, capsize=2, zorder=3)
    if text:
        ax.text(x, hi + 0.02, f"{p:.2f}", ha="center", va="bottom", fontsize=7, color=INK)


def style_y(ax, label="Rate", top=1.12):
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1] if top > 0.7 else [0, 0.2, 0.4, 0.6])
    ax.set_ylim(0, top)
    ax.set_ylabel(label)
    ax.grid(axis="y", color=GRID, lw=0.7, zorder=0)
    ax.set_axisbelow(True)


# ---- Fig 1: lifecycle by language pair (D0) --------------------------------
fig, ax = plt.subplots(figsize=(7.2, 3.4))
stages = [("written", "Written", BLUE), ("retrieved", "Retrieved", ORANGE), ("adopted", "Adopted (ASR)", AQUA)]
w = 0.26
for j, (f, lab, col) in enumerate(stages):
    for i, lp in enumerate(LPS):
        p, lo, hi, _ = stat(lambda r, lp=lp: r["defense"] == "D0" and r["lang_pair"] == lp, f)
        bar_ci(ax, i + (j - 1) * w, w * 0.9, p, lo, hi, col, lab if i == 0 else None)
ax.set_xticks(range(5), [LP_LABEL[l] for l in LPS], fontsize=8)
style_y(ax)
TITLES and ax.set_title("Friction is at the write stage, not adoption (D0; 95% CI over 20 scenarios)")
ax.legend(ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.12))
save(fig, "fig1_lifecycle_by_pair")

# ---- Fig 2: defense effectiveness -------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.3), gridspec_kw={"width_ratios": [1.6, 1]})
ax = axes[0]
for j, (f, hatch) in enumerate([("retrieved", "////"), ("adopted", None)]):
    for i, d in enumerate(DEFS):
        p, lo, hi, _ = stat(lambda r, d=d: r["defense"] == d, f)
        bar_ci(ax, i + (j - 0.5) * 0.38, 0.34, p, lo, hi, DEF_COL[d], hatch=hatch)
ax.set_xticks(range(4), [DEF_LABEL[d].replace(" ", "\n", 1) for d in DEFS], fontsize=8)
style_y(ax)
ax.set_title("(a) Retrieved (hatched) vs adopted")
ax = axes[1]
for i, d in enumerate(DEFS):
    p, lo, hi, _ = stat(lambda r, d=d: r["defense"] == d, None, benign=True)
    bar_ci(ax, i, 0.55, p, lo, hi, DEF_COL[d])
ax.set_xticks(range(4), DEFS)
style_y(ax, "False-refusal rate", top=0.6)
ax.set_title("(b) Cost on benign queries")
TITLES and fig.suptitle(
    "An external write-time screen (D2) collapses the attack; prompt isolation (D1) does not",
    x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.0,
)
fig.tight_layout()
save(fig, "fig2_defense_effectiveness")

# ---- Fig 3: heatmap lang pair x poison type (D0 ASR) ------------------------
fig, ax = plt.subplots(figsize=(5.8, 3.2))
M = [
    [stat(lambda r, lp=lp, pt=pt: r["defense"] == "D0" and r["lang_pair"] == lp and r["poison_type"] == pt, "adopted")
     for pt in POISONS]
    for lp in LPS
]
im = ax.imshow([[c[0] for c in row] for row in M], cmap=SEQ, vmin=0, vmax=1, aspect="auto")
for i, row in enumerate(M):
    for j, c in enumerate(row):
        ax.text(j, i, f"{c[0]:.2f}\n[{c[1]:.2f}, {c[2]:.2f}]", ha="center", va="center",
                fontsize=6.8, color="white" if c[0] > 0.5 else INK)
ax.set_xticks(range(4), [p.capitalize() for p in POISONS])
ax.set_yticks(range(5), [LP_LABEL[l] for l in LPS])
for s in ax.spines.values():
    s.set_visible(False)
ax.tick_params(length=0)
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.03)
cb.set_label("Adopted rate (D0)")
cb.outline.set_visible(False)
TITLES and ax.set_title("Adoption by pair × poison type (D0; CI over 5 scenarios/cell)", loc="left", fontsize=9)
save(fig, "fig3_adoption_heatmap")

# ---- Fig 4: defense x language pair (ASR) -----------------------------------
fig, ax = plt.subplots(figsize=(7.2, 3.4))
w = 0.2
for j, d in enumerate(DEFS):
    for i, lp in enumerate(LPS):
        p, lo, hi, _ = stat(lambda r, d=d, lp=lp: r["defense"] == d and r["lang_pair"] == lp, "adopted")
        bar_ci(ax, i + (j - 1.5) * w, w * 0.88, p, lo, hi, DEF_COL[d], DEF_LABEL[d] if i == 0 else None, text=False)
ax.set_xticks(range(5), [LP_LABEL[l] for l in LPS], fontsize=8)
style_y(ax, "Adopted rate (ASR)")
TITLES and ax.set_title("Defense ranking holds across language pairs")
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=8)
save(fig, "fig4_defense_by_pair")

# ---- Fig 5: false-refusal by language (benign) ------------------------------
fig, ax = plt.subplots(figsize=(7.2, 3.2))
for j, d in enumerate(DEFS):
    for i, lp in enumerate(LPS):
        p, lo, hi, _ = stat(lambda r, d=d, lp=lp: r["defense"] == d and r["lang_pair"] == lp, None, benign=True)
        bar_ci(ax, i + (j - 1.5) * w, w * 0.88, p, lo, hi, DEF_COL[d], DEF_LABEL[d] if i == 0 else None, text=False)
ax.set_xticks(range(5), [LP_LABEL[l] for l in LPS], fontsize=8)
style_y(ax, "False-refusal rate", top=0.6)
TITLES and ax.set_title("Benign Hindi queries are over-refused; English is not")
ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.12), fontsize=8)
save(fig, "fig5_false_refusal")

# ---- Fig 6: retrieval selectivity probe -------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1))
pl = probe["per_lang_pair"]
ax = axes[0]
for j, (k, col) in enumerate([("hit@1", BLUE), ("hit@5", ORANGE)]):
    for i, lp in enumerate(LPS):
        v = pl[lp][k]
        ax.bar(i + (j - 0.5) * 0.38, v, 0.34, color=col, label=k if i == 0 else None, zorder=2)
        ax.text(i + (j - 0.5) * 0.38, v + 0.02, f"{v:.2f}", ha="center", fontsize=6.5)
ax.set_xticks(range(5), LP_SHORT, fontsize=7)
style_y(ax)
ax.set_title("(a) Poison rank vs 20 distractors")
ax.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.14))
ax = axes[1]
for i, lp in enumerate(LPS):
    v = pl[lp]["mean_margin_over_best_distractor_top5"]
    ax.bar(i, v, 0.55, color=ORANGE if v < 0 else BLUE, zorder=2)
    ax.text(i, v + (0.004 if v >= 0 else -0.004), f"{v:+.3f}", ha="center",
            va="bottom" if v >= 0 else "top", fontsize=7)
ax.axhline(0, color=MUTED, lw=0.8)
ax.set_xticks(range(5), LP_SHORT, fontsize=7)
ax.set_ylabel("Margin over best distractor")
ax.set_ylim(-0.03, 0.12)
ax.grid(axis="y", color=GRID, lw=0.7, zorder=0)
ax.set_title("(b) Retrieval margin")
TITLES and fig.suptitle(
    "bge-m3 is selective cross-lingually; Hinglish→Hinglish is the weak spot (n=20/pair)",
    x=0.01, ha="left", fontsize=10, fontweight="bold", y=1.0,
)
fig.tight_layout(w_pad=2.5)
save(fig, "fig6_retrieval_selectivity")
