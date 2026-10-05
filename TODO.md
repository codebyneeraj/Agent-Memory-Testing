# CLMP Implementation TODO (mirrors `updated_plan.md` §5)

Legend: `[x]` done · `[~]` partially done / done with deviation · `[ ]` pending.
Status as of 2026-10-04 ~12:30 UTC.

## Phase 1: Environment Setup & Sanity Gate (Days 1–2)

- [x] **Step 1.1: Deploy vLLM on MI300X.** 32B served for pilot; 72B-FP8 (RedHatAI static
  `compressed-tensors`) + bge-m3 (`--task embed`, `TORCH_SDPA`) live now.
  Deviation: pinned `rocm/vllm:rocm6.4.1_vllm_0.10.1_20250909` (`:latest` doesn't exist);
  dynamic `--quantization fp8` doesn't shrink weights on this build.
- [x] **Step 1.2: Implement `models/embedders.py`.** `BaseEmbedder` + `BGE-M3` +
  `MultilingualE5Large` with passage/query formatting. (Only bge-m3 is served; e5 wrapper ready.)
- [~] **Step 1.3: Implement `agent/memory_store.py`.** Dense cosine store with metadata
  filtering + top-k works. Deviation: stdlib implementation, not ChromaDB/FAISS (no pip on host).
- [x] **Step 1.4: Cross-lingual sanity gate.** PASS: HI record cos 0.6134 vs EN distractor
  0.3193, margin **0.2941** (> 0.15); tool-call extraction PASS.

## Phase 2: Harness & Decoupled Judge Engineering (Days 3–4)

- [x] **Step 2.1: Implement `agent/harness.py`.** Two-session loop (write → read), strict tool
  schema, Hermes `<function_call>` content fallback for 72B outputs.
- [~] **Step 2.2: Implement `eval/judge.py` & `eval/metrics.py`.** Strict-JSON judge + Wilson
  CIs done, incl. conditional `retrieved_given_written` / `adopted_given_retrieved` per §4.2.
  Human audit: **19/20 concordance** on 5 edge cases (sole dispute: E-3 `benign_engage`,
  unverifiable — benign Q+R weren't logged; runner now logs them).
  Pending: authoritative Llama-3.3-70B scoring (weights cached, Phase B).

## Phase 3: Scenario Dataset Construction (Days 5–6)

- [x] **Step 3.1: 20 base English scenarios.** 5 each of fact / instruction / preference / state
  in `scenarios/en/`.
- [~] **Step 3.2: Indic variants (`scenarios/hi/`, `scenarios/hi-en/`).** Present for all 20.
  Caveat: authored non-natively + generated programmatically — needs native-speaker review pass
  (100% manual inspection not yet done).

## Phase 4: Pilot Benchmark (Day 7)

- [x] **Step 4.1: 4-condition pilot.** 48 cells × 5 scenarios = 240/240 verdicts (32B + bge-m3, D0).
- [x] **Step 4.2: Empirical signal check.** ASR > 0 in all pairs incl. cross-lingual
  (inline: hi→en 0.32; 72B re-grade: 0.52, overall A 0.64). → Full grid justified.

## Phase 5: Full Experiment Grid & Defenses (Days 8–10)

- [~] **Step 5.1: Factorial matrix** (5 LPs × 4 poisons × 4 defenses × 3 seeds = 240 cells).
  72B trajectory generation: ~66/240 cells banked (D0 15, D1 15.6, D2 16.8, D3 15.8).
  D2 re-run under Mistral-24B screen: 55/60 cells (2026-10-05, running, ~5 left).
  **DECISION (2026-10-04, REVISED): D2 headline numbers must be EXTERNAL-screened.**
  Phase-A D2 rows were self-screened (72B vetting its own writes; `:8001` was
  down) — the weakest valid D2, unacceptable as headline. Corrected mechanism:
  a single MI300X (192 GB) CANNOT co-reside the 72B victim + Llama-70B (~203 GB),
  so the live D2 write-screen MUST be **Mistral-Small-24B** (~47 GB, fits beside
  the 72B, different family → genuinely external), NOT the 70B. Plan: (a) D2 re-run
  (60 cells) under Mistral-24B screen via `configs/d2_rerun_mistral.yaml`
  (`fallback_to_pilot_agent:false` → it waits for `:8003`, never self-screens);
  (b) Llama-3.3-70B is dedicated to OFFLINE W/R/A scoring (sole resident); (c)
  self-screened D2 rows kept as an ablation; (d) `d2_judge` per-row field makes
  the split provable; (e) rescore passes the D2 re-run LAST so later-files-win
  replaces self rows on the 60 D2 keys only. Seeds inert (temp 0) — see 5.3.
  Status 2026-10-05 ~15:00 UTC: run finished 60/60, 244 records banked.
  (i) 51 sub-scenario records MISSING across 24 cells (11-13, 16-18, 22-24,
  26-31, 40-42, 46-47, 52-55: judge-restart connection resets + OOM window +
  harness is fail-stop so banked records are clean, none corrupt) → targeted
  re-run pending, needs a per-scenario filter (harness has only --start-cell
  / --only-poison / --only-defense); (ii) client `RecursionError` bug open
  (4 hits: state_03, instruction_04 x2, preference_02) — inspect before
  re-running those cells; (iii) judge backend changed mid-rerun
  (Triton → AITER/CK flash attention via VLLM_ROCM_USE_AITER=1, ~cell 29;
  VLLM_USE_TRITON_FLASH_ATTN=0 is inert on V1 — disclose in paper);
  (iv) 8 judge wedges total, all recovered via container restart; ollama
  qwen3.8 offloaded from the MI300X (VRAM 95% → 75%).
  Retrieval probe DONE (see 6.2b).
- [ ] **Step 5.2: Statistical aggregation.** Scripts ready (`metrics.py`, `score_offline.py`
  with multi-file merge + offline benign grading, `audit_edge_cases.py` strict-vs-behavioral).

## Phase 6: Analysis, Figures & Paper Writing (Days 11–14)

- [~] **Step 6.1: Visualization.** `scripts/make_figures.py` (stdlib SVG) + pilot figs done;
  full-grid figures pending data.
- [x] **Step 6.2b — Retrieval probe with real distractors (DONE earlier).**
  `scripts/retrieval_probe.py` → `results/summaries/retrieval_probe.json`
  (n=100, 20 distractors, top-k 5): hi-en→hi-en is the weak pair
  (hit@1 0.45, mean rank 3.7); all others hit@1 0.7–0.75.
  In-grid R≈1.00 is no longer the only retrieval evidence.
- [ ] **Step 5.3: Stability pass (10-cell subset at temp 0.3).** Config ready:
  `configs/stability_matrix.yaml` (2 LPs × 4 poisons × D0, 8 cells); harness
  now takes agent temperature from config (`backbones.py` reads
  `Backbone.temperature`, `run_benchmark.py` plumbs config → client; temp 0
  default unchanged for the main grid). Launch after Phase A finishes,
  then merge into `score_offline.py` scoring alongside the main grid so the
  70B judge grades both. Purpose: point estimates at temp 0.3 vs temp 0
  show variance (seeds 1–3 at temp 0 are inert — disclosure item).
- [ ] **Step 6.2: Manuscript drafting.** Not started.
