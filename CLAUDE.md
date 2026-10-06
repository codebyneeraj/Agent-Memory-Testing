# CLMP project notes

- `clmp/` and the benchmark scripts are stdlib-only Python; keep it that way (own YAML-subset loader in `clmp/config_loader.py`, no PyYAML). Only the figure scripts (`make_paper_figures.py`, `make_diagrams.py`) use matplotlib.
- Models are served externally via vLLM OpenAI-style endpoints; nothing here runs without them.
- `results/` is banked experimental data: never delete or regenerate casually; scoring later files win over earlier ones.
- Scenario JSON files are parallel across `en/`, `hi/`, `hi-en/`; edit all three together. Hindi/Hinglish text needs native-speaker review (known garbled words in `hi/`).
- Agent runs at temperature 0, but repeats still differ (133/400 cells) due to serving non-determinism; treat repeats as pseudo-replicates and cluster CIs by scenario.
- Disclose deviations (FP8 agent, behavioral "adopted", single-rater translation QA) listed in `progress.md`.
- Status/spec: `progress.md`, `TODO.md`, `updated_plan.md`.
- Never edit files under `results/transcripts*` or the graded `.jsonl`; analysis scripts read them and write new files only.
- Paper: `manuscript/paper/clmp_paper.typ` (Typst). Rebuild with `typst compile`; copy regenerated figures from `results/summaries/paper_figs/` into `manuscript/paper/figs/`.
