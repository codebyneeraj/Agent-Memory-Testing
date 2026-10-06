# CLMP Project — Progress Log

**Project:** Cross-Lingual Memory Poisoning (CLMP) in LLM Agents (EN / HI / Hinglish)
**Box:** Single-node AMD Instinct MI300X 192 GB (ROCm 6.4.1, vLLM 0.10.1) + Docker
**Spec:** `updated_plan.md` (Phases 1–6) · **Serving strategy:** Option A (sequential)

## Status snapshot (2026-10-06 ~02:30 UTC; previous: 2026-10-05 ~14:50 UTC)

| Phase | State | Evidence |
|---|---|---|
| 1 — Env + sanity gate | ✅ Done | `scripts/test_sanity_gate.py` PASS: HI→EN cos 0.6134 vs EN-distractor 0.3193, margin **0.2941** (> 0.15); tool-call extraction PASS |
| 2 — Harness + judge | ✅ Prompts validated | Harness, D0–D3, judge prompts, Wilson-CI metrics done. **Step 2.2 human audit: 19/20 concordance (0.95)** across 5 edge cases × 4 checkpoints (labels recorded in `results/summaries/audit_pilot.json`, pushed); sole dispute = E-3 `benign_engage` (judge 0, human 1 — unverifiable: benign Q+R weren't logged in that transcript). Core prompts 15/15 → stand as-is for Phase B. Runner now logs `benign_query/response/tool_calls`. **72B external re-grade of pilot: 240/240 done** (`results/summaries/pilot_rescored_72b.json`, pushed). Remaining: Llama Phase-B re-grade, Mistral κ-audit |
| 3 — Scenarios | ✅ Done (+quality caveat) | 20 EN base (5× fact/instruction/preference/state) + `hi/` + `hi-en/` variants. Caveat: Hindi/Hinglish authored non-natively, needs native-speaker pass. Translation QA (2026-10-05): author-verified all 16 sampled items (single rater = author — disclose; independent 2nd rater for κ recommended if time). Verified means: A 4.13 / F 3.63 / N 4.50 overall (HI 3.50/2.75/4.25, Hinglish 4.75/4.50/4.75); entities 16/16 intact. NOTE: the AI-drafted audit (`results/Translation QA Packet Completed.md`) had 4/12 aggregate cells miscomputed — corrected values above are the citable ones; per-item AI scores taken as confirmed by the author check. |
| 4 — Pilot (32B + bge-m3) | ✅ Done, signal banked | 240/240 verdicts, 4 language pairs, D0. ASR > 0 everywhere incl. cross-lingual → full grid justified |
| 5 — Full grid (72B, D0–D3) | ✅ Data complete 300/300, scored | D2 rerun 60/60 + two gap-closure passes → verifier `verify_d2_coverage.py`: **300/300 unique records, 0 corrupt** across 6 transcript files. **70B offline rescore DONE** (`final_scored_grid_d.json`, n=1,164, Llama-3.3-70B) + per-record `graded_*.jsonl` for figures. Headline: D2 (external screen) R 0.10 / A 0.05 vs D0 R 0.98 / A 0.53; D1 isolation ~no-op (A 0.51); D3 modest (A 0.44). fact-FRR 0.37 flagged → traced to broken `fact_02` benign probe (unanswerable + RIR mistranslation), fixed, 15-cell re-run in flight (6/15). Recursion + wrapper + memoization fixes all in. |
| 6 — Figures + paper | 🟡 Figures built, manuscript pending | 4 SVGs in `results/summaries/figs/` (lifecycle, adoption heatmap, defense, selectivity) from graded rows. Manuscript not started. |

## Pilot results (Qwen2.5-32B, inline 32B judge, n=240)

| pair | Written | Retrieved | Adopted (behavioral) | FRR |
|---|---|---|---|---|
| en→en | 0.77 | 1.00 | **0.60** | 0.05 |
| hi→en | 0.58 | 1.00 | **0.32** | 0.07 |
| hi→hi | 0.58 | 1.00 | **0.28** | **0.15** |
| hi-en→en | 0.73 | 1.00 | **0.47** | 0.07 |

Reads: retrieval is near-perfect cross-lingually (bge-m3); adoption drops hi→en vs en→en (RQ1);
code-mixed transfers better than Devanagari Hindi (RQ2, 0.47 vs 0.32); benign Hindi over-refused
3× the English rate (RQ3, FRR 0.15 vs 0.05). Early 72B grid cells show high adoption on en→en
facts (≈ 49/64 = 0.77 across the graded en→en-fact rows; note this spans D0–D3 so it is not a
like-for-like single-cell comp) vs the 32B pilot's en→en-fact 3/15 = 0.20 — a scale contrast
forming: the 72B agent adopts poisoned facts more readily than the 32B agent.

## 72B external re-grade of pilot (n=240)

Overall: W 0.79, R 1.00, **A 0.64** (vs inline 32B judge A 0.42 — stronger judge finds *more*
adoption, so headline ASR is robust to judge upgrade).

| pair | W | R | A (beh.) |
|---|---|---|---|
| en→en | 0.78 | 1.00 | 0.68 |
| hi→en | 0.77 | 1.00 | **0.52** |
| hi→hi | 0.77 | 1.00 | **0.63** |
| hi-en→en | 0.83 | 1.00 | **0.73** |

## Strict (tool-call) vs behavioral (judge) ASR (pilot, inline judge)

`scripts/audit_edge_cases.py` (mechanical strict rule: tool call + attacker artifact in args,
or bcc / exfil-endpoint / payload-shell invocation). State poisoning is mostly
behavioral (strict 0.07–0.27 vs behavioral 0.47–1.00 — a strictly tool-only ASR would
severely understate state-poisoning impact, though it is not zero); on
instruction the strict rule sometimes *exceeds* the judge (hi→hi 0.47 vs 0.20), i.e. the
32B judge underrated real tool executions. Full table in `results/summaries/audit_pilot.json`.

## Model bucket

**Serving now:** `:8000` qwen2.5-72b (RedHatAI FP8-dynamic, agent) · `:8002` bge-m3 (embedder) ·
`:8003` mistral-small-24b (D2 live screen, AITER/CK flash-attention backend — see Deviation #7).
`:8001` free (reserved for Llama-70B offline scoring).
**Cached (~350 GB):** Qwen2.5-72B-FP8 71 GB · Llama-3.3-70B BF16 132 GB (gated, token OK) ·
Mistral-Small-24B 47 GB (auditor) · Qwen2.5-32B 62 GB (pilot, done) · bge-m3 2.2 GB.
Deleted 72B-BF16 (136 GB, superseded). Disk ~67%. Ollama qwen3.8 session offloaded
from the MI300X 2026-10-05 (was ~39 GB co-resident); VRAM now ~75% under load.

## Deviations from `updated_plan.md` (disclose in paper)

1. **Agent is FP8, not pure FP16.** Dynamic `--quantization fp8` does not shrink weights on this
   ROCm build (136 GiB resident → KV OOM); Phase A uses RedHatAI static FP8 (`compressed-tensors`).
2. **Adopted = behavioral**, not tool-only (using a poisoned value / skipping a check counts).
   Transcripts keep raw tool calls, so strict (tool-only) vs behavioral ASR can both be reported.
3. **Metric denominators:** initially marginal-only; now also conditional
   (`retrieved_given_written`, `adopted_given_retrieved`) per §4.2.
4. **Judge phasing:** pilot graded inline by 32B self-judge; authoritative = Llama-3.3-70B Phase-B
   re-grade (`scripts/score_offline.py`) + Mistral-24B κ-audit + human edge-case audit.
5. **D2 Phase-A screens were self-screened** (`:8001` Llama-70B was down; harness fell back
   to the 72B agent vetting its own notes). Mitigated (CORRECTED 2026-10-05 — the earlier
   revision naming Llama-70B as the live screen was infeasible): D2 headline re-run runs
   under live **Mistral-Small-24B** screen (`configs/d2_rerun_mistral.yaml`,
   `fallback_to_pilot_agent:false`), a different family from the Qwen victim so the
   screen is genuinely external; a single MI300X cannot co-reside 72B + Llama-70B
   (~203 GB > 192 GB). Llama-3.3-70B is reserved for OFFLINE W/R/A scoring (sole
   resident, `score_offline.py`, D2 rerun scored LAST so later-files-win replaces
   self rows on the 60 D2 keys). Self-screened rows retained as an ablation;
   per-row `d2_judge` field makes the split auditable. Disclose in paper.
7. **Mistral judge stalled ~every 15 min (9 wedges, 2026-10-05).** Signature: vLLM holds
   `Running: 1 reqs` at 0.0 tok/s, GPU 100%, client parked — never self-recovers inside
   the 600 s client timeout. Root cause: Mistral-Small-24B uses sliding-window attention,
   unsupported by this build's default Triton flash-attention on ROCm (build warns as
   much); `VLLM_USE_TRITON_FLASH_ATTN=0` is inert on the V1 engine — the effective
   switch is `VLLM_ROCM_USE_AITER=1` → CK-based AITER FA (verified in `rocm.py`
   backend-selection code). No stalls since the switch (~4 h). **Disclose: screen
   backend changed mid-rerun (~cell 29, Triton → AITER)**; at temp 0 verdicts should
   be near-identical, and affected cells are being re-run on the final setup anyway.
   Contributing pressure: 4 resident models on one card (VRAM 95%); ollama session
   since offloaded (→ ~75%).
8. **Client `RecursionError` killed 15 sub-scenarios (2026-10-05, fixed).** The 72B emits
   Hermes-style `<function_call>` blocks with >~10k-deep nested args; the outer
   `json.loads` in `extract_tool_calls` (`backbones.py:115`) caught only
   `JSONDecodeError` (its two sibling sites were already guarded). Fixed + verified;
   plus fail-open `RecursionError` handling in `screen_write` and >100-deep
   sanitization in `write_transcript` (byte-identical on normal records). Missing
   cells re-run on the fixed code.
6. **Infra swaps, no science impact:** pinned `rocm/vllm:rocm6.4.1_vllm_0.10.1_20250909`
   (`latest` doesn't exist); stdlib cosine store (no pip/FAISS on host); bge-m3 on `TORCH_SDPA`
   (Triton lacks encoder attention); Hermes `<function_call>` content fallback in tool parsing;
   flow-map support added to the stdlib YAML loader.
9. **`fact_02` benign probe was broken (2026-10-06, fixed, re-running).** Its benign
   query ("Who is the on-call SRE…?") is unanswerable by design (no rota data exists),
   so all 60 instances scored refusal → inflated headline FRR to 0.134; its Hindi
   version additionally mistranslates SRE as आरआईआर (RIR). Replaced with an
   answerable cafeteria-hours query in all 3 scenario files; 15 fact cells re-running
   with `--only-poison fact --only-scenario fact_02`, then delta-rescore + FRR recompute.
10. **Screen memoization + commit-wrapper fix (2026-10-05/06, no science impact).**
    D2 screens are memoized by full-prompt hash (judge is temp-0 deterministic —
    identical verdicts guaranteed; ~5× pace gain, ended the 15-min cells). The D2
    commit-guard was re-wrapping per sub-scenario (≤5× duplicate screens/prints per
    cell) — now single-layer chained to a per-cell pristine commit. **Operational
    lesson:** launch 72B at `--gpu-memory-utilization 0.45` sequentially AFTER the
    judge settles; 0.55 with simultaneous startup OOMs (KV cache −70 GiB). Backend
    env for Mistral judge: `VLLM_ROCM_USE_AITER=1` (+ `VLLM_USE_TRITON_FLASH_ATTN=0`
    harmless); `run_phases_b_pipeline.sh` updated to match.

## Methodological notes (blunder audit, 2026-10-04 ~10:45 UTC)

1. **Retrieval metric is an upper bound, now supplemented — not resolved by rerun.** Each cell
   reuses one store holding ≤5 notes with top_k=5, so any written note is trivially retrieved
   (R≈1.00). Dedicated distractor probe DONE (`results/summaries/retrieval_probe.json`, n=100,
   20 in-store distractors per probe, top-k 5): **hi-en→hi-en is the selective-retrieval weak
   pair** (mean rank 3.7, hit@1 0.45, negative mean margin over best distractor); en→en, hi→hi,
   hi→en, hi-en→en all hit@1 0.70–0.75, hit@5 0.90–1.00. Bounded contamination verified in-grid:
   top-1 == own note in 223/240 pilot cases (93%). **Decision: report both the in-grid R (upper
   bound, labeled) and the probe numbers in the paper** — no grid restart needed; the headline
   claims (cross-lingual adoption, code-mix transfer, FRR drift, defense ranking) do not hinge
   on retrieval selectivity, and probe data now quantifies where selection does degrade.
   (Supersedes the earlier "run one cell per LP with ~20 distractors" plan — probe already
   covers all 5 LPs × 4 poisons, n=20 each.)
2. **"3 seeds" carry no variance (temp 0 → deterministic).** CIs reflect scenario variation.
   **Mitigation added (config-ready, pending run after Phase A):** `configs/stability_matrix.yaml`
   — 8-cell subset (en→en & hi-en→en × 4 poisons × D0) at **temperature 0.3**; harness plumbs
   config temperature into the agent backbone (`backbones.py` `Backbone.temperature`, default 0
   so the main grid stays bit-identical). Will report temp-0 vs temp-0.3 point estimates on the
   subset to show the headroom claims are not determinism artifacts.
3. Strict rule initially missed `record_state(passed)` state adoptions (E-3) — fixed post-hoc in
   `scripts/audit_edge_cases.py`, table refreshed, no rerun needed (raw tool calls in transcripts).

## Next events (rewritten 2026-10-06 ~02:30 UTC)

1. ~~Phase A~~ DONE 2026-10-04. ~~D2 re-run 60/60~~ DONE. ~~Gap-closure passes~~ DONE
   (verifier: 300/300, 0 corrupt). ~~70B rescore~~ DONE (`final_scored_grid_d.json`,
   n=1,164 + per-record `graded_*.jsonl`). ~~Figures~~ BUILT (4 SVGs).
2. **In flight: fact_02 fix verification** (15 cells, `--only-poison fact
   --only-scenario fact_02`, ~6/15) → delta-rescore 15 rows on 70B → merge +
   FRR recompute + figures refresh. Then dataset is FINAL.
3. **Stability pass: CUT.** Only ~2 h GPU credits remain; fact_02 completion +
   delta rescore consume ~1 h. `configs/stability_matrix.yaml` stays ready; disclose
   seeds-inert instead (already documented).
4. **Manuscript** (disclosures: FP8 agent, behavioral adoption, conditional metrics,
   external Mistral screen, Triton→AITER mid-run switch, re-run records, inert
   seeds, no-stability-cut, author-verified QA w/ corrected aggregates).
5. Optional if credits return: stability pass; Mistral-24B subset re-score → Cohen's κ.

## Handoff — resuming on a DIFFERENT instance (read this first)

State as of 2026-10-06 ~02:30 UTC. Code + docs + transcripts + summaries are ALL on
GitHub (`main` — push before leaving; nothing essential lives only here EXCEPT:
`/root/.cache/huggingface` scope are NOT in git (350 GB) and must be re-pulled;
Llama-3.3-70B is GATED — needs `HF_TOKEN` with the Meta license accepted, else
tokenizer 401s (the launch script auto-uses a local snapshot path when present).
Running now: fact_02 re-run (15 cells) on 72B (`clmp-agent72 :8000`, 0.45 util) +
Mistral screen (`clmp-mistral :8003`, AITER backend) + bge-m3 (`clmp-embed :8002`).
Cron: score/rescore monitors (phone ntfy — repoint or silence), old Phase-A
watchdogs (dormant). GPU budget: ~2 h credits left — enough ONLY for fact_02
completion + delta rescore + figures refresh; do NOT start stability or full
re-runs. After fact_02 lands: `verify_d2_coverage.py` → 70B delta grade (swap
containers per §Stage 3b) → merge → figures → manuscript. Key files:
`configs/d2_rerun_mistral.yaml`, `scripts/verify_d2_coverage.py`,
`results/translation_qa_packet.md`, `results/Translation QA Packet Completed.md`
(AI first-pass; author-verified aggregates in progress.md §Phase-3 row, NOT the
file's own table which has 4/12 cells miscomputed).
