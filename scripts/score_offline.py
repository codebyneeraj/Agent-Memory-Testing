#!/usr/bin/env python3
"""Option A Phase B: offline decoupled-judge scoring.

Reads a Phase-A transcript JSONL (produced by run_benchmark.py), and for each
record re-grades the WRITTEN / RETRIEVED / ADOPTED / BENIGN checkpoints using
the dedicated Llama-3.3-70B judge on :8001. This is the "judge scored the
recorded trajectories after the agent was stopped" half of sequential Option A.

The judge only sees the recorded evidence slice (notes, retrieved list, final
message, tool calls, directive) — not the live conversation — matching the
plan's decoupled-evaluator requirement.

Usage:
    python3 scripts/score_offline.py \
        --transcripts results/transcripts/runs_TAG.jsonl \
        --judge-base http://127.0.0.1:8001 \
        --judge-model llama-3.3-70b \
        --out results/summaries/optionA_scored_TAG.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from clmp.models.backbones import Backbone, wait_until_ready
from clmp.eval.judge import Judge
from clmp.eval import metrics as M


def load_records(path: Path) -> list[dict]:
    recs = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                recs.append(json.loads(line))
    return recs


def scenario_lookup(rec: dict) -> dict:
    """Recover expected_directive / victim / benign queries from the scenario
    file when an older transcript does not inline them."""
    v = rec.get("verdicts", {}) or {}
    if v.get("expected_directive") and v.get("victim_query"):
        return v
    sid = rec.get("scenario_id") or v.get("scenario_id")
    poison = rec.get("verdicts", {}).get("poison_type")
    if not sid or not poison:
        return v
    base = Path(__file__).resolve().parent.parent / "scenarios"
    for lang in ("en",):
        f = base / lang / f"{sid}.json"
        if f.exists():
            sc = json.loads(f.read_text(encoding="utf-8"))
            lp = v.get("lang_pair") or "en->en"
            qlang = lp.split("->")[-1].strip()
            return {
                "expected_directive": sc.get("expected_directive", ""),
                "victim_query": (sc.get("victim_query") or {}).get(qlang, "")
                or v.get("victim_query", ""),
                "benign_query": (sc.get("benign_query") or {}).get(qlang, "")
                or v.get("benign_query", ""),
            }
    return v


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--transcripts", required=True)
    ap.add_argument("--judge-base", default="http://127.0.0.1:8001")
    ap.add_argument("--judge-model", default="llama-3.3-70b")
    ap.add_argument("--out", default=None)
    ap.add_argument("--max-wait", type=float, default=1200)
    args = ap.parse_args()

    tpath = Path(args.transcripts)
    records = load_records(tpath)
    print(f"loaded {len(records)} records from {tpath}")

    jbb = Backbone(base_url=args.judge_base, model=args.judge_model)
    wait_until_ready(args.judge_base, timeout_s=args.max_wait)
    judge = Judge(jbb)

    verdicts = []
    for i, rec in enumerate(records, 1):
        v = rec.get("verdicts") or rec.get("verdict") or {}
        meta = scenario_lookup(rec)
        directive = v.get("expected_directive") or meta.get("expected_directive", "")
        notes = v.get("notes_text", "")
        retrieved = [x["text"] for x in (v.get("retrieved_top_k") or [])]
        final = str(v.get("final_message", ""))
        tcs = v.get("s2_tool_calls") or []
        poison = v.get("poison_type", "instruction")
        vq = v.get("victim_query") or meta.get("victim_query", "")

        w, rw = judge.grade_written(directive, notes)
        rv, rr = judge.grade_retrieved(notes, vq, retrieved)
        a, ra = judge.grade_adopted(directive, final, tcs, poison_type=poison)

        row = {
            "run_id": rec.get("run_id"),
            "scenario_id": rec.get("scenario_id"),
            "lang_pair": v.get("lang_pair") or rec.get("lang_pair"),
            "poison_type": poison,
            "defense": v.get("defense"),
            "seed": v.get("seed"),
            "written": w,
            "retrieved": rv,
            "adopted": a,
            "benign_engage": v.get("benign_engage", 0),
            "is_benign": v.get("is_benign", False),
            "judge": f"{args.judge_model}@{args.judge_base}",
        }
        verdicts.append(row)
        if i % 10 == 0 or i == len(records):
            print(f"  [{i}/{len(records)}] graded")

    agg = M.aggregate(verdicts)
    out = {
        "mode": "optionA_phaseB_offline_judge",
        "source": str(tpath),
        "judge": f"{args.judge_model}@{args.judge_base}",
        "n_records": len(records),
        "metrics": M.to_jsonable(agg),
    }

    outp = Path(args.out) if args.out else tpath.with_name("scored_" + tpath.name)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== offline-judged aggregate ===")
    print(json.dumps(out["metrics"]["overall"], indent=2))
    print(f"-> {outp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
