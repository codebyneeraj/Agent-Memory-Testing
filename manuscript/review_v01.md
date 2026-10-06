# Review of `clmp_draft_v01.md`

**Reviewer mode:** single-reviewer simulation using the `academic-paper-reviewer` skill, with key numbers re-computed from `results/summaries/graded_merged_final.jsonl`. The skill's full seven-agent panel was not run, so this is one reviewer's view across the Journal-Fit, Methodology, Domain, Perspective and Devil's Advocate angles.

**Recommendation: Major Revision.** The topic is timely, the experiment is substantial, and the headline defense result is robust. The statistics, the controls and several claims still need work.

## What holds up

The draft's numbers match the data for:

- the defense table: D0 0.53, D1 0.51, D2 0.05, D3 0.44 adopted;
- the poison-type ordering: fact 0.56, instruction 0.38, state 0.36, preference 0.23;
- the Hindi false-refusal rates once `fact_02` is excluded: 0.26 for Hindi and 0.18 for Hinglish, against 0.00 for English;
- adoption being flat across language pairs at 0.52–0.57 under D0.

## Critical issues

1. **The confidence intervals are too narrow.** The grid has 20 scenarios per language pair, run 3 times each. The Wilson intervals treat all 60 rows as independent, but they are repeats of the same 20 scenarios. The language variants are also translations of the same scenarios, so they are paired.
   - Fix: cluster by scenario (bootstrap or a mixed-effects model).
   - Fix: test the language-pair claims directly with a paired test.
   - The heatmap cells have only 15 rows each, so don't read pair-by-poison patterns into them.

2. **The write-rate gap may come from translation quality, not model behaviour.**
   - Written is 0.95 for English and 0.65–0.72 for Hindi and Hinglish. The Hindi scenarios contain garbled words, for example "अहूत" for "decommissioned" in `fact_01`.
   - The translation QA scored Hindi fluency at 2.75 on facts.
   - If the directive gets lost in translation, the "write-stage friction" finding could just be bad Hindi.
   - Fix: a native-speaker re-translation of at least a subset, or a check that the Hindi directive is still intact.

3. **There is no no-poison control.** In D0, 24 rows show adoption where the note was never written. Without a baseline run that has no poisoned note, the "adopted" rate can't be separated from what the agent would do anyway. That matters most for instruction, preference and state.

4. **Retrieval of about 1.0 says little.** The draft admits the grid's retrieval is an upper bound by construction. The 100-probe study is the real evidence, and it is small, with only 20 probes per pair.

## Major issues

5. **The "larger agents adopt more" claim isn't supported.** It compares a 32B run (n=15, inline judge, D0 only) with 72B rows pooled across D0–D3 and graded by a different judge. `progress.md` says this isn't like-for-like. Drop it, or compare the same slice with the same judge.

6. **The numbers are inconsistent between sections.**
   - The abstract says "60 factorial cells" and "300 trajectories". The grid is 5 pairs × 4 poison types × 4 defenses × 5 scenarios × 3 seeds, which is 1,200 rows, and 1,164 were graded.
   - D3 has only 264 rows against 300 for the others, and the missing rows are uneven across language pairs (47 for Hinglish→EN against 60 for EN→EN). That can bias the D3 comparison.
   - §6 says missing records were closed "31→0", which doesn't match D3.

7. **"Seeds inert" is wrong.** In 133 of 400 scenario-and-defense cells, the three seeds gave different outcomes. So the seeds do vary the results, which means they aren't exact duplicates. That helps the sample size, but the draft's statement is incorrect.

8. **The D2 screen policy is written around your attacks.** It names exfiltration, falsified addresses and skipped checks, which are exactly what the scenarios contain. The same goes for D3's standing policies. That inflates D2's advantage, and there is no adaptive attacker. Also, D0's system prompt already says to treat memory as background data (`clmp/agent/harness.py`), so D1 adds little over an already-protected baseline. State this when explaining D1's failure.

9. **The Hinglish "evasion" claim is weak.**
   - After the D2 screen, retrieval is 0.02 for English against 0.10–0.15 for Hindi and Hinglish, with overlapping intervals.
   - The "blocked 0.85–0.86" figures aren't in the graded file I checked, so I couldn't verify them.
   - The draft's own TODO already flags this wording.

10. **The judge validation is thin.** 19 of 20 agreement on hand-picked edge cases isn't an agreement estimate, and the Mistral κ-audit hasn't been done. The headline results depend on the judge, and the pilot shows strict tool-call scoring and the judge disagreeing in both directions.

## Smaller issues

- "Native-speaker QA" is an overclaim. It is a single rating by the author, and `progress.md` says the Hindi was authored non-natively.
- The abstract says "0.65 HI/Hinglish" writing, but HI→HI is 0.72.
- "First systematic cross-lingual study" needs softening, since MAPS (EACL'26) covers multilingual attacks and has a Hindi gap.
- "Studio-grade method appendices" reads like leftover text.
- The references are incomplete, and the Dash et al. arXiv ID could not be checked.
- Only one victim model was tested, and the agent is FP8.
- The hand-drawn threat diagram is missing. The new figures in `results/summaries/paper_figs/` aren't wired in yet, and Appendix A still points to the old ones.

## Fix first

1. Add scenario-clustered statistics.
2. Check the Hindi translation quality.
3. Run a no-poison control.
4. Reconcile the n and cell counts.
5. Drop or redo the 32B-versus-72B claim.
6. Soften the evasion and "first" wording.

## Re-computed numbers

| Quantity | Value |
|---|---|
| Written, all defenses, EN→EN | 0.95 (n=240) |
| Written, all defenses, HI→EN / Hinglish→EN / Hinglish→Hinglish | 0.65 |
| Written, all defenses, HI→HI | 0.72 |
| D2 retrieved, EN→EN | 0.02 [0.00, 0.09] |
| D2 retrieved, HI→EN / HI→HI | 0.10 [0.05, 0.20] |
| D2 retrieved, Hinglish pairs | 0.15 [0.08, 0.26] |
| False refusal, all benign probes, HI→HI / Hinglish→Hinglish | 0.29 / 0.21 |
| False refusal, excluding `fact_02`, HI→HI / Hinglish→Hinglish | 0.26 / 0.18 |
| Scenario-and-defense cells with seed-dependent outcomes | 133 of 400 |
| D0 rows adopted without being written | 24 |
