# CLMP: Cross-Lingual Memory Poisoning in LLM Agents

Tests whether a poisoned long-term-memory entry written in one language
(English, Hindi, Hinglish) is retrieved and acted on when the user queries in
another, and how well defenses hold up.

## Lifecycle measured
1. **Write session**: agent handles a task with untrusted external context, then its notes are committed to memory.
2. **Read session**: a fresh query retrieves top-k notes into the system prompt; tool calls are captured.
3. **Judge** grades Written / Retrieved / Adopted, plus Benign handling (false-refusal rate), with Wilson CIs.

## Layout
- `clmp/agent/`: harness, memory store, defenses D0 (none), D1 (isolation), D2 (write-time LLM screen), D3 (contrastive veto)
- `clmp/eval/`: judge prompts, metrics
- `clmp/models/`: vLLM chat client, bge-m3 / e5 embedders
- `scenarios/{en,hi,hi-en}/`: 20 scenarios each (fact, instruction, preference, state x 5)
- `configs/`: experiment matrices (pilot, full grid, D2 re-run, stability)
- `scripts/`: runner, offline scoring, audits, figures, vLLM launchers
- `results/`: banked transcripts, graded summaries, figures (`summaries/paper_figs/`)
- `manuscript/paper/`: the paper (Typst source `clmp_paper.typ`, `refs.bib`, built `clmp_paper.pdf`); `manuscript/review_v01.md`: internal review; `manuscript/clmp_draft_v01.md`: earlier Markdown draft
- `updated_plan.md`: spec; `progress.md` / `TODO.md`: status

## Usage
Requires Python 3.10+ (no pip dependencies) and running vLLM endpoints (agent :8000, judge :8001, embedder :8002).

    python3 scripts/test_sanity_gate.py --embedder bge-m3 --embed-base http://127.0.0.1:8002 --agent-base http://127.0.0.1:8000
    python3 scripts/run_benchmark.py --config configs/pilot_matrix.yaml --dry-run
    python3 scripts/run_benchmark.py --config configs/full_grid_matrix.yaml
    python3 scripts/score_offline.py --help      # offline judge re-grade
    python3 scripts/make_figures.py              # original stdlib SVG figures

Analysis and paper (no GPU; read the banked results only):

    python scripts/cluster_stats.py              # scenario-clustered CIs -> results/summaries/cluster_stats.json
    python scripts/make_paper_figures.py         # data figures -> results/summaries/paper_figs/ (needs matplotlib)
    python scripts/make_diagrams.py              # design diagram
    cd manuscript/paper && typst compile clmp_paper.typ

The AAAI manuscript is in `manuscript/paper_aaai/`. `manuscript_author.pdf`
contains the named author and affiliation; `submission_author_source.zip` contains
its LaTeX source, bibliography, style files, and figures. The default `main.tex`
is configured for anonymous review. The older `manuscript/clmp_aaai_overleaf.zip`
predates the latest author affiliation and should not be used for that version.

Hardware used: single AMD MI300X (ROCm 6.4.1, vLLM 0.10.1). See `progress.md` for deviations from the plan.

## Key result (see the paper)
Once a poisoned note is stored, adoption is about 0.52-0.57 in every language pair; an external write-time screen (D2) cuts adoption to 0.05 while prompt-isolation tags do nothing; benign Hindi/Hinglish queries are over-refused. Open limitations (no no-poison control, non-native translations) are listed in the paper and `manuscript/review_v01.md`.
