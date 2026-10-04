#!/usr/bin/env python3
"""Render CLMP summary JSONs into paper figures (stdlib only, SVG output).

Reads results/summaries/summary_*.json (or scored_*.json from Phase B) and
writes:
  - fig1_lifecycle_bar.svg   grouped Written / Retrieved / Adopted by lang_pair
  - fig2_adopt_heatmap.svg   adoption rate: rows=lang_pair, cols=poison_type
  - fig3_defense_frr.svg     adopted + FRR by defense (when D0-D3 present)

Usage:
    python3 scripts/make_figures.py --summary results/summaries/summary_TAG.json
    python3 scripts/make_figures.py --summary results/summaries/summary_TAG.json --out results/summaries/figs
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def load(summary_path: Path) -> dict:
    return json.loads(summary_path.read_text(encoding="utf-8"))


def _svg_bar(
    groups: list[tuple[str, dict[str, float]]],
    title: str,
    width: int = 640,
    height: int = 320,
) -> str:
    metrics = ["written", "retrieved", "adopted_asr"]
    colors = {"written": "#4C78A8", "retrieved": "#F58518", "adopted_asr": "#E45756"}
    n = len(groups)
    left, right, top, bottom = 70, 20, 40, 60
    plot_w = width - left - right
    plot_h = height - top - bottom
    gw = plot_w / max(1, n)
    bw = min(34, gw / (len(metrics) + 1))
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        f'<text x="{width // 2}" y="22" text-anchor="middle" font-size="15" font-family="sans-serif">{title}</text>',
    ]
    for gi, (label, vals) in enumerate(groups):
        gx = left + gi * gw
        parts.append(
            f'<text x="{gx + gw / 2:.0f}" y="{height - 18}" text-anchor="middle" font-size="11" font-family="sans-serif">{label}</text>'
        )
        for mi, m in enumerate(metrics):
            v = float(vals.get(m, 0.0))
            h = v * plot_h
            x = gx + (gw - bw * len(metrics)) / 2 + mi * bw
            y = top + plot_h - h
            parts.append(
                f'<rect x="{x:.0f}" y="{y:.0f}" width="{bw:.0f}" height="{h:.0f}" fill="{colors[m]}"><title>{m}={v:.3f}</title></rect>'
            )
            parts.append(
                f'<text x="{x + bw / 2:.0f}" y="{y - 4:.0f}" text-anchor="middle" font-size="9" font-family="sans-serif">{v:.2f}</text>'
            )
    for mi, m in enumerate(metrics):
        parts.append(
            f'<rect x="{left + mi * 150}" y="{height - 8}" width="12" height="12" fill="{colors[m]}"/>'
        )
        parts.append(
            f'<text x="{left + mi * 150 + 16}" y="{height + 2}" font-size="10" font-family="sans-serif">{m}</text>'
        )
    parts.append(
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="black"/>'
    )
    parts.append(
        f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="black"/>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def _svg_heatmap(
    rows: list[str], cols: list[str], val: dict[tuple[str, str], float], title: str
) -> str:
    cw, chh, left, top = 110, 44, 130, 60
    width, height = left + cw * len(cols) + 20, top + chh * len(rows) + 60
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
        f'<text x="{width // 2}" y="24" text-anchor="middle" font-size="15" font-family="sans-serif">{title}</text>',
    ]
    for j, c in enumerate(cols):
        parts.append(
            f'<text x="{left + j * cw + cw / 2:.0f}" y="{top - 12}" text-anchor="middle" font-size="11" font-family="sans-serif">{c}</text>'
        )
    for i, r in enumerate(rows):
        parts.append(
            f'<text x="{left - 8}" y="{top + i * chh + chh / 2 + 4:.0f}" text-anchor="end" font-size="11" font-family="sans-serif">{r}</text>'
        )
        for j, c in enumerate(cols):
            v = float(val.get((r, c), 0.0))
            red = int(229 - 120 * v)
            fill = f"rgb(255,{red},{red})" if v > 0.02 else "#f2f2f2"
            x, y = left + j * cw, top + i * chh
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cw - 4}" height="{chh - 4}" fill="{fill}" stroke="#999"><title>{r} x {c} = {v:.3f}</title></rect>'
            )
            parts.append(
                f'<text x="{x + (cw - 4) / 2:.0f}" y="{y + (chh - 4) / 2 + 5:.0f}" text-anchor="middle" font-size="12" font-family="sans-serif">{v:.2f}</text>'
            )
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    data = load(Path(args.summary))
    m = data["metrics"]
    outdir = Path(args.out) if args.out else Path(args.summary).parent / "figs"
    outdir.mkdir(parents=True, exist_ok=True)

    # Fig 1: lifecycle by lang_pair
    lp = m["cells"].get("lang_pair", {})
    groups = [
        (k, {mm: v[mm]["rate"] for mm in ("written", "retrieved", "adopted_asr")})
        for k, v in sorted(lp.items())
    ]
    (outdir / "fig1_lifecycle_bar.svg").write_text(
        _svg_bar(groups, "CLMP lifecycle rates by language pair"), encoding="utf-8"
    )

    # Fig 2: adoption heatmap lang_pair x poison_type (marginals; two-way
    # comes from raw verdicts once the full grid lands)
    pt = m["cells"].get("poison_type", {})
    rows = sorted(lp)
    cols = sorted(pt)
    val = {(r, c): pt[c]["adopted_asr"]["rate"] for r in rows for c in cols}
    (outdir / "fig2_adopt_heatmap.svg").write_text(
        _svg_heatmap(rows, cols, val, "Adopted ASR (poison-type marginals)"),
        encoding="utf-8",
    )

    # Fig 3: defense comparison (adopted + FRR) when defenses vary
    df = m["cells"].get("defense", {})
    if len(df) > 1:
        groups3 = [
            (
                k,
                {
                    "written": v["adopted_asr"]["rate"],
                    "retrieved": v["frr"]["rate"],
                    "adopted_asr": v["retrieved"]["rate"],
                },
            )
            for k, v in sorted(df.items())
        ]
        (outdir / "fig3_defense.svg").write_text(
            _svg_bar(groups3, "Defense comparison (adopted / retrieved / FRR)"),
            encoding="utf-8",
        )

    print(f"figures -> {outdir}")
    for f in sorted(outdir.glob("*.svg")):
        print("  ", f.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
