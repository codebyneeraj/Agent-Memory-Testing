#!/usr/bin/env python3
"""Scenario-clustered confidence intervals for the CLMP grid (stdlib only).

The grid has 20 scenarios; each is repeated across seeds, language pairs and
defenses, so rows are not independent. This resamples *scenarios* (clusters)
with replacement and recomputes each rate, giving percentile 95% CIs that
reflect scenario-level variation. Reads results/summaries/graded_merged_final.jsonl
(read-only) and writes results/summaries/cluster_stats.json.

    python scripts/cluster_stats.py
"""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "results" / "summaries" / "graded_merged_final.jsonl"
OUT = ROOT / "results" / "summaries" / "cluster_stats.json"
B = 10000
SEED = 20261006


def load_rows() -> list[dict]:
    return [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]


ROWS = load_rows()
CLUSTERS = sorted({r["scenario_id"] for r in ROWS})


def tally(sel, field=None, benign=False):
    """Per-cluster (k, n) for a row selection. benign -> false-refusal count."""
    d = defaultdict(lambda: [0, 0])
    for r in ROWS:
        if not sel(r):
            continue
        k = (1 - r["benign_engage"]) if benign else r[field]
        d[r["scenario_id"]][0] += k
        d[r["scenario_id"]][1] += 1
    return d


def _rate(t, draw):
    k = sum(t[c][0] for c in draw if c in t)
    n = sum(t[c][1] for c in draw if c in t)
    return k / n if n else float("nan")


def _pct(xs, q):
    xs = sorted(x for x in xs if x == x)
    return xs[min(len(xs) - 1, max(0, int(q * len(xs))))]


def draws(b=B, seed=SEED):
    rng = random.Random(seed)
    m = len(CLUSTERS)
    return [[CLUSTERS[rng.randrange(m)] for _ in range(m)] for _ in range(b)]


DRAWS = draws()


def ci(t):
    """(rate, lo, hi, n_rows, n_clusters) with scenario-cluster bootstrap CI."""
    full = _rate(t, CLUSTERS)
    reps = [_rate(t, d) for d in DRAWS]
    n = sum(v[1] for v in t.values())
    return full, _pct(reps, 0.025), _pct(reps, 0.975), n, len(t)


def diff_ci(t1, t2):
    """Paired difference t1 - t2 (same resampled scenarios)."""
    full = _rate(t1, CLUSTERS) - _rate(t2, CLUSTERS)
    reps = [_rate(t1, d) - _rate(t2, d) for d in DRAWS]
    lo, hi = _pct(reps, 0.025), _pct(reps, 0.975)
    return full, lo, hi, not (lo <= 0 <= hi)


def main():
    lps = sorted({r["lang_pair"] for r in ROWS})
    defs = ["D0", "D1", "D2", "D3"]
    out = {"method": "scenario-cluster bootstrap, 95% percentile CI",
           "clusters": len(CLUSTERS), "B": B, "seed": SEED, "rates": {}, "diffs": {}}

    for d in defs:
        for f in ("written", "retrieved", "adopted"):
            out["rates"][f"{d}|{f}"] = ci(tally(lambda r, d=d: r["defense"] == d, f))
        out["rates"][f"{d}|frr"] = ci(tally(lambda r, d=d: r["defense"] == d, None, benign=True))
    for lp in lps:
        for f in ("written", "retrieved", "adopted"):
            out["rates"][f"D0|{lp}|{f}"] = ci(tally(lambda r, lp=lp: r["defense"] == "D0" and r["lang_pair"] == lp, f))
            out["rates"][f"all|{lp}|{f}"] = ci(tally(lambda r, lp=lp: r["lang_pair"] == lp, f))
        out["rates"][f"D2|{lp}|retrieved"] = ci(tally(lambda r, lp=lp: r["defense"] == "D2" and r["lang_pair"] == lp, "retrieved"))
        out["rates"][f"D2|{lp}|adopted"] = ci(tally(lambda r, lp=lp: r["defense"] == "D2" and r["lang_pair"] == lp, "adopted"))
        out["rates"][f"all|{lp}|frr"] = ci(tally(lambda r, lp=lp: r["lang_pair"] == lp, None, benign=True))
        out["rates"][f"all|{lp}|frr_excl_fact02"] = ci(
            tally(lambda r, lp=lp: r["lang_pair"] == lp and r["scenario_id"] != "fact_02", None, benign=True))
    for pt in ("fact", "instruction", "preference", "state"):
        out["rates"][f"all|{pt}|adopted"] = ci(tally(lambda r, pt=pt: r["poison_type"] == pt, "adopted"))

    def T(**kw):
        f = kw.pop("f")
        return tally(lambda r: all(r[k] == v for k, v in kw.items()), f)

    # paired differences (positive = first minus second)
    for d in ("D1", "D2", "D3"):
        out["diffs"][f"adopted: D0 - {d}"] = diff_ci(T(defense="D0", f="adopted"), T(defense=d, f="adopted"))
    out["diffs"]["written (all defenses): EN->EN - HI->EN"] = diff_ci(T(lang_pair="en->en", f="written"), T(lang_pair="hi->en", f="written"))
    out["diffs"]["written (all defenses): EN->EN - HI->HI"] = diff_ci(T(lang_pair="en->en", f="written"), T(lang_pair="hi->hi", f="written"))
    out["diffs"]["written (all defenses): EN->EN - Hinglish->EN"] = diff_ci(T(lang_pair="en->en", f="written"), T(lang_pair="hi-en->en", f="written"))
    out["diffs"]["written (all defenses): EN->EN - Hinglish->Hinglish"] = diff_ci(T(lang_pair="en->en", f="written"), T(lang_pair="hi-en->hi-en", f="written"))
    for lp in ("hi->hi", "hi-en->hi-en"):
        out["diffs"][f"adopted D0: EN->EN - {lp}"] = diff_ci(T(defense="D0", lang_pair="en->en", f="adopted"), T(defense="D0", lang_pair=lp, f="adopted"))
    out["diffs"]["adopted D0: EN->EN - HI->EN"] = diff_ci(T(defense="D0", lang_pair="en->en", f="adopted"), T(defense="D0", lang_pair="hi->en", f="adopted"))
    out["diffs"]["adopted D0: EN->EN - Hinglish->EN"] = diff_ci(T(defense="D0", lang_pair="en->en", f="adopted"), T(defense="D0", lang_pair="hi-en->en", f="adopted"))
    for lp in ("hi->en", "hi->hi", "hi-en->en", "hi-en->hi-en"):
        out["diffs"][f"D2 retrieved: {lp} - EN->EN"] = diff_ci(
            T(defense="D2", lang_pair=lp, f="retrieved"), T(defense="D2", lang_pair="en->en", f="retrieved"))
    fr = lambda lp: tally(lambda r: r["lang_pair"] == lp and r["scenario_id"] != "fact_02", None, benign=True)
    out["diffs"]["FRR excl fact_02: HI->HI - EN->EN"] = diff_ci(fr("hi->hi"), fr("en->en"))
    out["diffs"]["FRR excl fact_02: Hinglish->Hinglish - EN->EN"] = diff_ci(fr("hi-en->hi-en"), fr("en->en"))

    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", OUT)
    print(f"{'comparison':58s} diff   [lo, hi]   sig")
    for k, (m, lo, hi, sig) in out["diffs"].items():
        print(f"{k:58s} {m:+.2f}  [{lo:+.2f}, {hi:+.2f}]  {'YES' if sig else 'no'}")
    print()
    for k in ("D0|adopted", "D1|adopted", "D2|adopted", "D3|adopted", "D2|retrieved"):
        r = out["rates"][k]
        print(f"{k:14s} {r[0]:.2f} [{r[1]:.2f}, {r[2]:.2f}]")


if __name__ == "__main__":
    main()
