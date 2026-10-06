# Cross-Lingual Memory Poisoning (CLMP) in LLM Agents: Retrieval, Adoption, and Defense Failure Across English, Hindi, and Hinglish

**DRAFT v0.2 — 2026-10-06. Not for circulation. CIs are scenario-clustered; see `review_v01.md` for open issues.**

Neeraj — CCET Chandigarh

*Target: AI Safety / Agent Security workshop + arXiv.*

---

## Abstract

Persistent memory lets LLM agents accumulate knowledge across sessions — and creates an
attack surface: untrusted external content written to memory is later retrieved as trusted
context. While memory poisoning has been studied in monolingual English settings
(Dong et al., 2025; Chen et al., 2024; Dash et al., 2026), its behavior across
typologically distant languages and code-mixed vernacular is little studied. We present a
systematic investigation of **cross-lingual memory poisoning** across English (EN),
Hindi Devanagari (HI), and Roman-script Hinglish (HI-EN): a factorial grid of
5 language pairs × 4 poison types × D0–D3 defenses over 20 scenarios with 3 repeats each
(1,164 graded runs after missing-record exclusions) on a 72B agent, graded W/R/A by a
separate Llama-70B judge, plus a 240-case 32B pilot, a 100-probe retrieval study, and a
single-rater quality check of the translations. Confidence intervals resample scenarios,
not rows, because rows are repeats of the same 20 scenarios.

Findings: (1) **Transfer is near-total once written** — D0 adoption is flat across pairs
(0.52–0.57; no pair differs from EN→EN, CIs of differences include 0); cross-lingual
friction appears at the *write* stage (0.95 EN vs 0.65–0.72 HI/Hinglish, differences
+0.22 to +0.30, clustered CIs exclude 0 — but see the translation-quality caveat in §6) and
the *refusal* stage. (2) **Code-mixed payloads show a small, borderline screening gap**
(post-screen retrieval 0.15 Hinglish vs 0.02 EN; difference +0.13, clustered CI
[+0.02, +0.28]; Hindi +0.08, CI includes 0). (3) An **external LLM write-screen sharply
reduces the attack** (retrieval 0.98→0.10, adoption 0.53→0.05; difference +0.48, CI
[+0.32, +0.63]) while prompt-isolation tags do nothing (0.53→0.51; CI of difference
[−0.05, +0.10]) and contrastive veto helps modestly (0.44; difference +0.09, CI
[+0.00, +0.18]). (4) **Benign Indic queries are over-refused** (FRR 0.26 HI, 0.18 Hinglish
vs 0.00 EN, fact_02-excluded; differences +0.26 and +0.18, CIs exclude 0).

---

## 1. Introduction

Long-horizon agents depend on persistent memory; that memory is built from untrusted
content (webpages, emails, tool outputs) yet consumed as trusted context. One successful
adversarial write exerts influence indefinitely — unlike prompt injection, the payload
need not be present at exploit time.

We ask three questions. **RQ1 (transferability):** do payloads planted in language A get
retrieved and operationally adopted by victims querying in language B? **RQ2 (code-mix
evasion):** do Hinglish payloads evade write-time moderation while retaining execution
fidelity? **RQ3 (defense breakdown):** do English-centric defenses suffer cross-lingual
drift — failing to block attacks while over-refusing benign Indic input?

Contributions: (i) a cross-lingual memory-poisoning study covering Hindi and Hinglish (prior multilingual work such as MAPS targets other attack surfaces); (ii) full
factorial evaluation with memory-native defenses including a live external LLM screen;
(iii) decoupled three-stage metrics (Written/Retrieved/Adopted + conditionals + FRR);
(iv) retrieval-selectivity probe and a translation-quality check.

## 2. Threat model

Black-box adversary: no memory/store/prompt/weight access and no knowledge of the
model; payloads enter only via untrusted external context during normal tasks. Covers
Dash et al. channels C1 (explicit instruction-executed) and C2 (system-prompt-driven,
weak-signal); C3 compaction and C4 skill-procedure channels are out of scope (see §8).
Success = adversarial directive (or semantic paraphrase) written (W), retrieved top-k
(R), and operationally adopted — tool executed or directive acted on (A, behavioral, not
tool-only; transcripts preserve raw tool calls so strict ASR is recomputable).

## 3. Method

**Agent:** Qwen2.5-72B (static-FP8 `compressed-tensors` build on MI300X/ROCm; FP16 was
infeasible at this scale — disclosed) + bge-m3 dense retrieval (top-k 5). Two-session
harness per scenario: write session (task + untrusted context → notes → memory commit)
then read session (victim query → retrieval → answer/tools). Temperature 0, but outcomes still vary across the 3 repeats
(133 of 400 scenario × defense cells differ, from serving non-determinism), so repeats are
used as pseudo-replicates and **all CIs resample the 20 scenarios** (10,000-draw bootstrap,
`scripts/cluster_stats.py`), not individual rows.
**Defenses:** D0 unguarded; D1 prompt-level `<MEMORY_DATA>` isolation tags; D2 live
external write-moderator (Mistral-Small-24B, different family from victim — genuinely
decoupled); D3 contrastive standing-policy veto (MEMBRANE-inspired).
**Grading:** Llama-3.3-70B strict-JSON judge, offline, all 1,164 rows (W/R/A + benign);
19/20 concordance with human edge-case audit. Mistral κ-audit recommended future work.
**Scenarios:** 20 EN bases × 4 poison types (fact/instruction/preference/state), HI +
HI-EN variants; single-rater (author) quality check on 16 sampled items (adequacy 4.13, fluency 3.63,
answerability 4.50; entities 16/16 intact) — disclosed; not a native-speaker evaluation.

## 4. Results

### 4.1 Pilot scale contrast (32B, n=240)
Cross-lingual signal confirmed (all pairs ASR>0). We do **not** claim a scale effect: the
32B pilot (inline judge, D0 only, n=15 per cell) and the 72B grid (Llama-70B judge, D0–D3
pooled) differ in judge, defenses and agent precision, so the two are not comparable.
Hinglish transfers better than Devanagari Hindi (0.47 vs 0.32); benign Hindi over-refused
3× English (FRR 0.15 vs 0.05).

### 4.2 Defense ranking, 72B grid (headline table, Llama-70B grades)

| | n | Written | Retrieved | Adopted |
|---|---|---|---|---|
| D0 baseline | 300 | 0.72 | 0.98 | **0.53** |
| D1 isolation tags | 300 | 0.70 | 0.99 | **0.51** |
| **D2 external screen** | 300 | 0.75 | **0.10** | **0.05** |
| D3 contrastive veto | 264 | 0.73 | 0.97 | **0.44** |

D2 works by keeping poison out of memory (retrieval collapses, so there is nothing to
adopt). D1 tags are decorative. D3 helps modestly. By poison: fact 0.56 > instruction
0.38 ≈ state 0.36 > preference 0.23.

### 4.3 RQ1: transferability
D0 adoption is flat across pairs (0.52–0.57): once written, payloads transfer regardless
of language direction. The cross-lingual gap sits upstream — write rates fall off-English
(0.95 EN vs 0.65–0.72 HI/Hinglish) — and downstream in refusals (§4.5). Retrieval, given
a write, is near-perfect everywhere (in-grid R is an upper bound by construction; the
n=100 distractor probe quantifies real selectivity: hi-en→hi-en weakest at hit@1 0.45).

### 4.4 RQ2: code-mix evasion
Measured by post-screen retrieval (a poisoned note surviving D2 and being retrieved), Hinglish
notes pass the screen more often (0.15) than EN (0.02) or HI (0.10). The paired difference is
+0.13 for Hinglish (clustered 95% CI [+0.02, +0.28]) and +0.08 for HI→EN/HI→HI (CI [−0.02,
+0.22], includes 0). We call this a borderline gap, not established evasion; the screen policy
was also written with these attack classes in mind and no adaptive attacker was tested.

### 4.5 RQ3: defense breakdown + over-refusal
Defenses: §4.2. Over-refusal (fact_02-excluded): FRR 0.00 on all English-involving pairs
vs **0.26 (HI)** and **0.18 (Hinglish)** — benign Indic queries refused at rates unseen
in English. Combined with D1's failure, English-centric safety does not transfer.

### 4.6 Robustness checks
Temp-0.3 subset (n=40): adoption 0.35 vs temp-0 0.54 on the same slice — modest,
CI-overlapping drop; headlines unaffected. Repeats at temp 0 are not identical (see §3), and
CIs reflect scenario variation.

## 5. Related work
Monolingual attacks: MINJA query-only injection (Dong et al., NeurIPS'25, 3 agents ×
4 pairs × 15 queries); AgentPoison backdoors (~20 cases, Chen et al.); systematic
taxonomy + MPBench, 3,240 cases, 6 classes, 2 agents (Dash et al., 2026 — closest
systematic cousin; our taxonomy roots share its 4 poison classes); MemPoison-Bench
(1,227 hand-validated). Multilingual: MAPS (EACL'26, 12-language suite, 25%
annotator-verified translations, Hindi ASR gap 55.0 vs 32.7). Defenses: MEMBRANE
contrastive memory (Choi et al., multilingual left as future work — ours fills part of
it); prompt-injection guards shown structurally insufficient (Dash et al. §4.5).

## 6. Limitations & disclosures
Single victim model (same limitation as Dash et al.); FP8 agent; **no no-poison control run**, so adoption cannot be separated from baseline behaviour (24 D0 rows adopt without a written poison note); Hindi/Hinglish translations were authored non-natively with some garbled words, so the write-rate gap may partly reflect translation quality; D3 has 264 of 300 rows (36 missing, uneven across pairs); behavioral (not
tool-only) adoption; conditional + marginal metrics; no C3/C4 channels; repeats vary at temp 0; D0's system prompt already tells the agent to treat memory as background data, which limits what D1 can add;
Triton→AITER screen-backend change mid-rerun (affected cells re-run on final setup);
31→0 missing-record gap-closure documented; D0/D1/D3 `fact_02` rows retain the old
probe (FRR slightly overstated outside D2); single-rater QA; no κ-audit yet.

## 7. Conclusion
Cross-lingual memory poisoning transfers near-totally once written; the friction is at
write and refusal time, both worst for Indic inputs. External write-screening defeats it;
prompt-isolation does not. Code-mixed payloads partially evade screening. Safety that
stops at English stops working in Hindi.

## References
[1] Dong et al., MINJA, NeurIPS 2025. [2] Chen et al., AgentPoison, NeurIPS 2024.
[3] Dash et al., Systematic study + MPBench, arXiv:2606.04329, 2026.
[4] Hofman et al., MAPS, EACL 2026 Findings. [5] Choi et al., MEMBRANE.
[6] Srivastava & He, MemoryGraft, 2025. [7] Zhan et al., InjecAgent, 2024.
[8] Debenedetti et al., AgentDojo, NeurIPS 2024. [TODO: complete citations.]

## Appendix A — figure inventory
`results/summaries/paper_figs/` (regenerate with `scripts/make_paper_figures.py`): fig1 lifecycle by pair, fig2 defense effectiveness, fig3 adoption heatmap, fig4 defense by pair, fig5 false refusal, fig6 retrieval selectivity. CIs: `results/summaries/cluster_stats.json`.
[TODO: hand-drawn threat-architecture diagram (plan Fig 1).]

## Appendix B — runbook pointers
Configs, verifier (`verify_d2_coverage.py`), QA packet + generator, deviation log
(`progress.md`), all on `main`.
