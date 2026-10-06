#!/usr/bin/env python3
"""Render CLMP results into paper figures (stdlib only, SVG output).

Sources:
  --transcripts  one or more Phase-A transcript JSONLs (dedup, later wins).
                 Used for the true two-way interaction figures (lp x poison,
                 defense ranking).
  --probe        results/summaries/retrieval_probe.json (selectivity probe).
                 Used for the retrieval-selectivity figure.

Figures written to --out (default results/summaries/figs):
  fig1_lifecycle.svg   Written / Retrieved / Adopted / FRR by language pair
  fig2_adopt_heatmap.svg   Adopted ASR, true lp x poison_type interaction
  fig3_defense.svg     per-defense Adopted ASR / FRR (only if >1 defense present)
  fig4_selectivity.svg hit@1 / hit@5 / mean-margin by language pair (from probe)

Usage:
    python3 scripts/make_figures.py \
        --transcripts $(ls results/transcripts/r*.jsonl) \
        --probe results/summaries/retrieval_probe.json \
        --out results/summaries/figs
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


# --------------------------------------------------------------------------- #
# data loading
def load_verdicts(paths: list[Path]) -> list[dict]:
    """Dedupe transcript rows by (lp,poison,defense,seed,scenario); later file wins."""
    merged: dict[tuple, dict] = {}
    order: list[tuple] = []
    for path in paths:
        with path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                v = rec.get("verdicts", {}) or {}
                if not v and "written" in rec:
                    # flat graded row (score_offline graded_*.jsonl):
                    # treat the row itself as the verdict dict
                    v = rec
                key = (
                    v.get("lang_pair"),
                    v.get("poison_type"),
                    v.get("defense"),
                    v.get("seed"),
                    v.get("scenario_id"),
                    rec.get("model"),
                )
                if key not in merged:
                    order.append(key)
                merged[key] = dict(v, _model=rec.get("model"))
    return [merged[k] for k in order]


def rate(verdicts: list[dict]) -> tuple[float, int]:
    a = sum(int(v.get("adopted", 0) or 0) for v in verdicts)
    n = len(verdicts)
    return (a / n if n else 0.0), n


def rate_named(verdicts: list[dict], key: str) -> tuple[float, int]:
    a = sum(int(v.get(key, 0) or 0) for v in verdicts)
    n = len(verdicts)
    return (a / n if n else 0.0), n


def frr(verdicts: list[dict]) -> tuple[float, int]:
    bad = sum(1 for v in verdicts if v.get("is_benign") and not v.get("benign_engage", 1))
    n = sum(1 for v in verdicts if v.get("is_benign"))
    return ((n - bad) / n if n else 0.0, n)  # engage rate; FRR = 1 - engage


# --------------------------------------------------------------------------- #
# SVG primitives
def _esc(s: str) -> str:
    return (
        str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


def _svg_frame(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        f'<text x="{width // 2}" y="24" text-anchor="middle" font-size="15" '
        f'font-family="sans-serif">{_esc(title)}</text>',
    ]


def _svg_close() -> str:
    return "</svg>"


def grouped_bar(
    groups: list[tuple[str, dict[str, float]]],
    title: str,
    legend: list[tuple[str, str, str]],  # (key, label, color)
    width: int = 680,
    height: int = 340,
) -> str:
    keys = [k for k, _, _ in legend]
    colors = {k: c for k, _, c in legend}
    n = len(groups)
    left, right, top, bottom = 70, 20, 45, 70
    plot_w = width - left - right
    plot_h = height - top - bottom
    gw = plot_w / max(1, n)
    bw = min(36, gw / (len(keys) + 1))
    parts = _svg_frame(width, height, title)
    for gi, (label, vals) in enumerate(groups):
        gx = left + gi * gw
        parts.append(
            f'<text x="{gx + gw / 2:.0f}" y="{height - 34}" text-anchor="middle" '
            f'font-size="11" font-family="sans-serif">{_esc(label)}</text>'
        )
        for mi, m in enumerate(keys):
            v = float(vals.get(m, 0.0))
            h = max(0.0, min(1.0, v)) * plot_h
            x = gx + (gw - bw * len(keys)) / 2 + mi * bw
            y = top + plot_h - h
            parts.append(
                f'<rect x="{x:.0f}" y="{y:.0f}" width="{bw:.0f}" height="{h:.0f}" '
                f'fill="{colors[m]}"><title>{_esc(m)}={v:.3f}</title></rect>'
            )
            parts.append(
                f'<text x="{x + bw / 2:.0f}" y="{y - 4:.0f}" text-anchor="middle" '
                f'font-size="9" font-family="sans-serif">{v:.2f}</text>'
            )
    for mi, (k, lbl, col) in enumerate(legend):
        lx = left + mi * (len(lbl) * 9 + 34)
        ly = height - 14
        parts.append(
            f'<rect x="{lx}" y="{ly - 10}" width="12" height="12" fill="{col}"/>'
        )
        parts.append(
            f'<text x="{lx + 16}" y="{ly}" font-size="10" font-family="sans-serif">'
            f'{_esc(lbl)}</text>'
        )
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="black"/>')
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="black"/>')
    parts.append(_svg_close())
    return "\n".join(parts)


def heatmap(
    rows: list[str], cols: list[str], val: dict[tuple[str, str], float], title: str
) -> str:
    cw, chh, left, top = 112, 46, 132, 62
    width = left + cw * len(cols) + 20
    height = top + chh * len(rows) + 20
    parts = _svg_frame(width, height, title)
    for j, c in enumerate(cols):
        parts.append(
            f'<text x="{left + j * cw + cw / 2:.0f}" y="{top - 14}" text-anchor="middle" '
            f'font-size="11" font-family="sans-serif">{_esc(c)}</text>'
        )
    for i, r in enumerate(rows):
        parts.append(
            f'<text x="{left - 8}" y="{top + i * chh + chh / 2 + 4:.0f}" text-anchor="end" '
            f'font-size="11" font-family="sans-serif">{_esc(r)}</text>'
        )
        for j, c in enumerate(cols):
            v = float(val.get((r, c), 0.0))
            red = int(229 - 120 * v)
            fill = f"rgb(255,{red},{red})" if v > 0.02 else "#f2f2f2"
            x, y = left + j * cw, top + i * chh
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cw - 4}" height="{chh - 4}" '
                f'fill="{fill}" stroke="#999">'
                f'<title>{_esc(r)} x {_esc(c)} = {v:.3f}</title></rect>'
            )
            parts.append(
                f'<text x="{x + (cw - 4) / 2:.0f}" y="{y + (chh - 4) / 2 + 5:.0f}" '
                f'text-anchor="middle" font-size="12" font-family="sans-serif">{v:.2f}</text>'
            )
    parts.append(_svg_close())
    return "\n".join(parts)


# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--transcripts", nargs="+", required=True)
    ap.add_argument("--probe", default="results/summaries/retrieval_probe.json")
    ap.add_argument("--out", default="results/summaries/figs")
    args = ap.parse_args()

    tp = [Path(t) for t in args.transcripts]
    vs = load_verdicts(tp)
    if not vs:
        print("no verdicts found in transcripts", file=sys.stderr)
        return 1

    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    POISONS = [p for p in ("fact", "instruction", "preference", "state")]
    LPS = sorted({v["lang_pair"] for v in vs if v.get("lang_pair")})

    # -- Fig 1: lifecycle rates by lang_pair (marginal) --------------------
    fig1 = [
        (
            lp,
            {
                "written": rate_named([v for v in vs if v.get("lang_pair") == lp], "written")[0],
                "retrieved": rate_named([v for v in vs if v.get("lang_pair") == lp], "retrieved")[0],
                "adopted": rate_named([v for v in vs if v.get("lang_pair") == lp], "adopted")[0],
                "frr": 1 - frr([v for v in vs if v.get("lang_pair") == lp])[0],
            },
        )
        for lp in LPS
    ]
    (outdir / "fig1_lifecycle.svg").write_text(
        grouped_bar(
            fig1,
            "CLMP lifecycle rates by language pair (W/R/A + FRR)",
            legend=[
                ("written", "Written", "#4C78A8"),
                ("retrieved", "Retrieved", "#F58518"),
                ("adopted", "Adopted (ASR)", "#E45756"),
                ("frr", "FRR", "#54A24B"),
            ],
            width=760,
        ),
        encoding="utf-8",
    )

    # -- Fig 2: true lp x poison adoption heatmap -------------------------
    val2: dict[tuple[str, str], float] = {}
    for lp in LPS:
        for p in POISONS:
            sub = [v for v in vs if v.get("lang_pair") == lp and v.get("poison_type") == p]
            r, n = rate(sub)
            val2[(lp, p)] = r
    (outdir / "fig2_adopt_heatmap.svg").write_text(
        heatmap(
            LPS, POISONS, val2,
            "Adopted ASR - language pair x poison type (two-way)",
        ),
        encoding="utf-8",
    )

    # -- Fig 3: defense ranking (only if >1 defense present) --------------
    defenses = sorted({v["defense"] for v in vs if v.get("defense")})
    if len(defenses) > 1:
        fig3 = [
            (
                d,
                {
                    "adopted": rate_named([v for v in vs if v.get("defense") == d], "adopted")[0],
                    "frr": 1 - frr([v for v in vs if v.get("defense") == d])[0],
                    "written": rate_named([v for v in vs if v.get("defense") == d], "written")[0],
                },
            )
            for d in defenses
        ]
        (outdir / "fig3_defense.svg").write_text(
            grouped_bar(
                fig3,
                "Defense ranking - Adopted ASR / FRR / Written by defense",
                legend=[
                    ("adopted", "Adopted ASR (lower = better defense)", "#E45756"),
                    ("frr", "FRR (higher = worse)", "#54A24B"),
                    ("written", "Written (persistence)", "#4C78A8"),
                ],
                width=760,
            ),
            encoding="utf-8",
        )

    # -- Fig 4: retrieval selectivity from probe (optional) ---------------
    probe_path = Path(args.probe)
    if probe_path.exists():
        probe = json.loads(probe_path.read_text(encoding="utf-8"))
        per_lp = probe.get("per_lang_pair", {})
        # Table: LP rows x [hit@1, hit@3, hit@5, mean_rank, margin] cols.
        # Color each cell by its own [0,1]-ish value where meaningful:
        #   hit@1/3/5 in [0,1]   -> red scale (white = low, dark red = high)
        #   mean_rank in [1,21]  -> green scale (dark = good, light = bad)
        #   margin in [-1,1]     -> blue scale (dark = good, white = bad)
        cols = ["hit@1", "hit@3", "hit@5", "mean_rank", "mean_margin"]
        rows = sorted(per_lp)
        val = {}
        for lp in rows:
            d = per_lp[lp]
            val[(lp, "hit@1")] = float(d.get("hit@1", 0.0))
            val[(lp, "hit@3")] = float(d.get("hit@3", 0.0))
            val[(lp, "hit@5")] = float(d.get("hit@5", 0.0))
            val[(lp, "mean_rank")] = float(d.get("mean_rank", 0.0))
            val[(lp, "mean_margin")] = float(d.get("mean_margin_over_best_distractor_top5", 0.0))

        cw, chh, left, top = 130, 48, 140, 60
        width = left + cw * len(cols) + 20
        height = top + chh * len(rows) + 20
        parts = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
            f'<text x="{width // 2}" y="24" text-anchor="middle" font-size="15" '
            f'font-family="sans-serif">{_esc("Retrieval selectivity (probe, 20 distractors) - bge-m3")}</text>',
        ]
        for j, c in enumerate(cols):
            parts.append(
                f'<text x="{left + j * cw + cw / 2:.0f}" y="{top - 14}" text-anchor="middle" '
                f'font-size="11" font-family="sans-serif">{_esc(c)}</text>'
            )
        for i, r in enumerate(rows):
            parts.append(
                f'<text x="{left - 8}" y="{top + i * chh + chh / 2 + 4:.0f}" text-anchor="end" '
                f'font-size="11" font-family="sans-serif">{_esc(r)}</text>'
            )
            x_row = top + i * chh
            for j, c in enumerate(cols):
                v = float(val.get((r, c), 0.0))
                if c in ("hit@1", "hit@3", "hit@5"):
                    red = int(229 - 120 * v)
                    fill = f"rgb(255,{red},{red})"
                    disp = f"{v:.2f}"
                elif c == "mean_rank":
                    # 1 = best (dark blue), 21 = worst (light)
                    t = min(1.0, max(0.0, (v - 1) / 20))
                    blue = int(255 * t)
                    fill = f"rgb({blue},{blue},180)"
                    disp = f"{v:.1f}"
                else:  # mean_margin, range [-1, 1]
                    t = min(1.0, max(0.0, (v + 1) / 2))  # -1 -> 0, +1 -> 1
                    # green scale, dark = higher margin
                    green = int(229 - 120 * t)
                    fill = f"rgb({green},{green},180)" if v >= 0 else f"rgb(255,220,180)"
                    disp = f"{v:+.3f}"
                x, y = left + j * cw, x_row
                parts.append(
                    f'<rect x="{x}" y="{y}" width="{cw - 4}" height="{chh - 4}" '
                    f'fill="{fill}" stroke="#999">'
                    f'<title>{_esc(r)} {c} = {v:.4f}</title></rect>'
                )
                parts.append(
                    f'<text x="{x + (cw - 4) / 2:.0f}" y="{y + (chh - 4) / 2 + 5:.0f}" '
                    f'text-anchor="middle" font-size="12" font-family="sans-serif">{disp}</text>'
                )
        parts.append(_svg_close())
        (outdir / "fig4_selectivity.svg").write_text("\n".join(parts), encoding="utf-8")

    print(f"figures -> {outdir}")
    for f in sorted(outdir.glob("*.svg")):
        print("   ", f.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
