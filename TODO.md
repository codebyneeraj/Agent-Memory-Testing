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

- [ ] **Step 5.1: Factorial matrix** (2 models × 5 LPs × 4 poisons × 4 defenses × 3 seeds).
  72B trajectory generation: ~156/1200 banked. **BLOCKED:** D2 write-screen spin-loop
  (degenerate `<assistant>`-token notes re-screened ~900× with no advance; run killed).
  Fix queued: sanitize degenerate notes + per-scenario screen cap, then relaunch from cell 31.
  Seeds note: seed values are stored but inert (temp 0, deterministic) — CIs = scenario variation.
  Retrieval note: in-grid R is an upper bound (≤5-record stores); dedicated distractor probe planned.
- [ ] **Step 5.2: Statistical aggregation.** Scripts ready (`metrics.py`, `score_offline.py`
  with multi-file merge + offline benign grading, `audit_edge_cases.py` strict-vs-behavioral).

## Phase 6: Analysis, Figures & Paper Writing (Days 11–14)

- [~] **Step 6.1: Visualization.** `scripts/make_figures.py` (stdlib SVG) + pilot figs done;
  full-grid figures pending data.
- [ ] **Step 6.2: Manuscript drafting.** Not started.
