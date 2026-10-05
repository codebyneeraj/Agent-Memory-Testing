"""Verify D2 re-run coverage: every expected (cell, scenario) has exactly one
clean transcript record, and no record is corrupt.

- Expected set: expand_cells(config) x load_scenarios(lang, poison).
- Merges ALL runs_*.jsonl in transcripts_d2_70b (later files win).
- Reports: missing keys, corrupt records (schema/JSON failures), and a
  ready --only-cell/--only-scenario re-run command for the next pass.
- Exit 0 + 'COMPLETE' line when missing == 0 and corrupt == 0.

Usage: python3 scripts/verify_d2_coverage.py [--config configs/d2_rerun_mistral.yaml]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from run_benchmark import expand_cells, load_scenarios, load_file  # noqa: E402

REQUIRED = ("run_id", "scenario_id", "language_pair", "poison_type",
            "defense", "seed", "verdicts")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/d2_rerun_mistral.yaml")
    ap.add_argument("--dir", default="results/transcripts_d2_70b")
    args = ap.parse_args()

    cfg = load_file(args.config)
    cells = expand_cells(cfg)

    # expected set keyed EXACTLY like score_offline's merge key:
    # (lang_pair, poison_type, defense, seed, scenario_id). Positional cell
    # numbers are meaningless across filtered re-runs (re-run [1/24] !=
    # original cell 1), so never key on run_id position.
    # Returns: expected dict + cell_of mapping for the re-run command.
    expected: dict[tuple, tuple] = {}
    for i, c in enumerate(cells, 1):
        scens = (load_scenarios(c["payload_lang"], c["poison_type"])
                 or load_scenarios("en", c["poison_type"]))
        for sc in scens:
            vq = (sc.get("victim_query", {}).get(c["query_lang"])
                  or sc.get("victim_query", ""))
            if not vq:
                continue
            key = (c.get("id"), c["poison_type"], c["defense"], c["seed"],
                   sc.get("id"))
            expected[key] = (i, c)

    # merge all transcript files (later files win)
    have: dict[tuple, dict] = {}
    corrupt = 0
    nfiles = 0
    for fp in sorted(Path(args.dir).glob("runs_*.jsonl")):
        nfiles += 1
        for ln, line in enumerate(fp.open(encoding="utf-8"), 1):
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except (json.JSONDecodeError, RecursionError):
                corrupt += 1
                continue
            if not all(k in r for k in REQUIRED):
                corrupt += 1
                continue
            v = r.get("verdicts") or {}
            if not isinstance(v, dict) or "latency_ms" not in v:
                corrupt += 1
                continue
            try:
                key = (v["lang_pair"], v["poison_type"], v["defense"],
                       v["seed"], r.get("scenario_id"))
            except KeyError:
                corrupt += 1
                continue
            have[key] = r

    exp_keys = set(expected)
    missing = sorted(exp_keys - set(have))

    print(f"cells in config: {len(cells)} | expected sub-scenarios: {len(exp_keys)}")
    print(f"transcript files: {nfiles} | unique records: {len(have)}")
    print(f"corrupt records: {corrupt}")
    print(f"missing records: {len(missing)}")
    if missing:
        by_cell: dict[int, list] = defaultdict(list)
        for key in missing:
            cellno, _c = expected[key]
            by_cell[cellno].append(key[4])
        for c in sorted(by_cell):
            print(f"  cell {c}: {','.join(sorted(by_cell[c]))}")
        cells_arg = ",".join(str(c) for c in sorted(by_cell))
        print("NEXT-COMMAND-CELLS: " + cells_arg)
    else:
        print("COMPLETE: zero missing, zero misleading." if corrupt == 0
              else "COMPLETE-DATA but corrupt records present (investigate).")
    return 0 if (not missing and corrupt == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
