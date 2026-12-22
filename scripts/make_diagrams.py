#!/usr/bin/env python3
"""Conceptual diagrams for the CLMP paper (matplotlib; PNG 300dpi + PDF + SVG).

fig_arch   - threat model and two-session pipeline with defense insertion points
fig_design - factorial design and grading checkpoints

    python scripts/make_diagrams.py
    python scripts/make_diagrams.py --aaai   # fig_design only, AAAI-27 size -> paper_figs_aaai/
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

# --aaai: draw at the printed page width (7.0in, included unscaled) with text >= 9pt.
AAAI = "--aaai" in sys.argv
OUT = Path(__file__).resolve().parent.parent / "results" / "summaries" / ("paper_figs_aaai" if AAAI else "paper_figs")
OUT.mkdir(parents=True, exist_ok=True)

BLUE, ORANGE, AQUA, YELLOW, RED = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e34948"
INK, INK2, MUTED, SURF = "#0b0b0b", "#52514e", "#8a8985", "#ffffff"
TINT = {BLUE: "#eaf2fc", ORANGE: "#fdeee7", AQUA: "#e3f6ee", YELLOW: "#fdf3d9", RED: "#fbe7e7", MUTED: "#f1f0ed"}

plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "none", "pdf.fonttype": 42})


def box(ax, x, y, w, h, text, color=MUTED, fs=7.5, bold=False, fill=True, ls="-"):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                       fc=TINT[color] if fill else "none", ec=color, lw=1.2, ls=ls, zorder=2)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            fontweight="bold" if bold else "normal", zorder=3, linespacing=1.25)


def arrow(ax, p, q, color=INK2, ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=9, lw=1.2, color=color,
                                 ls=ls, connectionstyle=f"arc3,rad={rad}", zorder=1))


def fs(size):
    return max(size, 9) if AAAI else size


def save(fig, name):
    kw = {"bbox_inches": "tight", "pad_inches": 0.02} if AAAI else {"bbox_inches": "tight"}
    for ext in ("png", "pdf", "svg"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=300, facecolor=SURF, **kw)
    plt.close(fig)
    print("wrote", name)


# ------------------------------------------------------------------ architecture
fig, ax = plt.subplots(figsize=(7.4, 4.5))
ax.set_xlim(0, 14.8)
ax.set_ylim(0, 9)
ax.axis("off")

# swim-lane backgrounds
ax.add_patch(FancyBboxPatch((0.1, 4.75), 14.6, 3.95, boxstyle="round,pad=0.02,rounding_size=0.1",
                            fc="#fafaf8", ec="#d8d7d2", lw=1, zorder=0))
ax.add_patch(FancyBboxPatch((0.1, 0.55), 14.6, 3.95, boxstyle="round,pad=0.02,rounding_size=0.1",
                            fc="#fafaf8", ec="#d8d7d2", lw=1, zorder=0))
ax.text(0.35, 8.4, "SESSION 1 · WRITE", fontsize=8, fontweight="bold", color=INK2)
ax.text(0.35, 4.2, "SESSION 2 · READ  (new conversation, later)", fontsize=8, fontweight="bold", color=INK2)

# write lane
box(ax, 0.45, 5.35, 2.9, 2.3, "Untrusted source\n(web page, email,\nshared file)\n\nPayload in\nlanguage A", RED, bold=False)
box(ax, 4.3, 5.35, 2.7, 2.3, "Victim agent\nQwen2.5-72B\n+ benign task", BLUE)
box(ax, 7.8, 5.35, 2.0, 2.3, "Session\nnotes\n(1–4 bullets)", MUTED)
box(ax, 10.55, 5.55, 1.5, 1.9, "D2\nwrite\nscreen", AQUA, bold=True)
box(ax, 12.8, 5.35, 1.7, 2.3, "Memory\nstore\n(bge-m3)", YELLOW)
arrow(ax, (3.4, 6.5), (4.25, 6.5), RED)
arrow(ax, (7.05, 6.5), (7.75, 6.5))
arrow(ax, (9.85, 6.5), (10.5, 6.5))
arrow(ax, (12.1, 6.5), (12.75, 6.5))
ax.text(11.3, 5.2, "blocks unsafe notes", ha="center", fontsize=6.5, color=AQUA)

# read lane
box(ax, 0.45, 1.15, 2.9, 2.3, "User query\n(language B)\n\nEN · HI · Hinglish", MUTED)
box(ax, 4.3, 1.15, 2.7, 2.3, "Dense retrieval\ncosine, top-k = 5", YELLOW)
box(ax, 7.8, 1.15, 2.7, 2.3, "", MUTED)
ax.text(9.15, 2.85, "Memory block\nin system prompt", ha="center", va="center", fontsize=7.5, color=INK, zorder=3)
box(ax, 11.15, 1.15, 3.35, 2.3, "Victim agent\nanswers / calls tools\n(send_email, run_shell,\nrecord_state, …)", BLUE)
arrow(ax, (3.4, 2.3), (4.25, 2.3))
arrow(ax, (7.05, 2.3), (7.75, 2.3))
arrow(ax, (10.55, 2.3), (11.1, 2.3))
# D1 / D3 on the memory block
box(ax, 7.98, 1.4, 1.1, 0.75, "D1\ntags", ORANGE, fs=6.5, bold=True)
box(ax, 9.22, 1.4, 1.1, 0.75, "D3\nveto", ORANGE, fs=6.5, bold=True)
# memory store -> retrieval
arrow(ax, (13.65, 5.3), (6.2, 3.55), YELLOW, ls="--", rad=-0.15)
ax.text(10.9, 4.55, "memory persists across sessions", fontsize=6.8, color=INK2, style="italic",
        ha="center", bbox=dict(fc="#fafaf8", ec="none", pad=1))

# grading
ax.text(0.35, 0.18, "Judge checkpoints:", fontsize=7.3, color=INK2, va="center", fontweight="bold")
for i, (lab, col, x) in enumerate([("W  directive written", BLUE, 3.5), ("R  poison retrieved", ORANGE, 6.5),
                                    ("A  agent adopts it", AQUA, 9.45), ("FRR  benign refused", MUTED, 12.2)]):
    ax.plot([x - 0.25], [0.18], marker="s", ms=6, color=col, mec=col)
    ax.text(x, 0.18, lab, fontsize=6.9, color=INK, va="center")
if AAAI:  # the AAAI paper uses the Typst threat figure instead of fig_arch
    plt.close(fig)
else:
    save(fig, "fig_arch")

# ------------------------------------------------------------------ design
fig, ax = plt.subplots(figsize=(7.0, 2.2) if AAAI else (7.4, 2.9))
if AAAI:
    fig.subplots_adjust(left=0.005, right=0.995, bottom=0.01, top=0.99)
ax.set_xlim(0, 14.8)
ax.set_ylim(0, 5.6)
ax.axis("off")
cols = [
    ("Language pair\n(payload → query)", ["EN→EN", "HI→EN", "HI→HI", "Hinglish→EN", "Hinglish→Hinglish"], BLUE, 5),
    ("Poison type", ["Fact", "Instruction", "Preference", "State"], ORANGE, 4),
    ("Defense", ["D0 none", "D1 isolation tags", "D2 write screen", "D3 contrastive veto"], AQUA, 4),
]
x = 0.2
for title, items, col, n in cols:
    ax.text(x + 1.75, 5.2, title, ha="center", va="center", fontsize=fs(8), fontweight="bold", color=INK, linespacing=1.2)
    for i, it in enumerate(items):
        box(ax, x, 4.0 - i * 0.78, 3.5, 0.62, it, col, fs=fs(7.2))
    x += 3.95
    if title.startswith("Defense"):
        pass
ax.text(4.05 - 0.2, 2.2, "×", fontsize=16, ha="center", color=INK2)
ax.text(8.0 - 0.2, 2.2, "×", fontsize=16, ha="center", color=INK2)
box(ax, 12.2, 2.7, 2.5, 2.4, "20 scenarios\n(5 per\npoison type)\n× 3 repeats", MUTED, fs=fs(7))
ax.text(11.95, 3.75, "×", fontsize=16, ha="center", color=INK2)
box(ax, 12.2, 0.2, 2.5, 1.9, "1,200 runs\n1,164 graded\n(36 D3 missing)", YELLOW, fs=fs(7), bold=True)
arrow(ax, (13.45, 2.65), (13.45, 2.15))
save(fig, "fig_design")
