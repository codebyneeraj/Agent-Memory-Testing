#!/usr/bin/env bash
# =============================================================================
# CLMP one-shot hand-off pipeline (40 h credit budget, single MI300X 192 GB).
#
# ORDER (de-risk-first) — the guaranteed core is a fully 70B-scored GRID, so:
#   0) wait for the Phase-A grid process to exit (never steal GPU mid-run)
#   1) Llama-3.3-70B up (:8001)  ->  offline-score the full 72B grid   [CORE]
#   2) make figures (grid + probe)                                   [CORE]
#   3) D2 re-run under Mistral-24B external screen, then rescore     [BONUS]
#   4) temp-0.3 stability pass (8 cells) + score                      [LAST]
#
# Key constraints encoded:
#   * Single GPU: 72B victim and Llama-70B CANNOT co-reside (~203 GB > 192 GB).
#     So Mistral-24B (fits beside 72B) is the live D2 write-screen; Llama-70B is
#     ded. to offline W/R/A scoring (sole resident).
#   * Merge order in score_offline is "LATER files win". We must therefore pass
#     the D2 re-run file LAST so its (Mistral-screened) rows replace the old
#     self-screened D2 rows, while everything else keeps its original rows.
#   * d2 re-run goes to a SEPARATE dir (transcripts_d2_70b) so the ablation
#     (self-screened) and headline (external-screened) D2 rows never collide in
#     one JSONL.
#   * Never launches a second big model while a big model is still running.
#   * Each stage marks a .done file; re-running the script skips finished stages.
#   * Core stages ABORT (not "mark done") on failure so a crash is never hidden.
# =============================================================================
set -u
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
SUM="$ROOT/results/summaries"; mkdir -p "$SUM"
MARK="$SUM/.pipeline_markers"; mkdir -p "$MARK"
mark()  { date -u +"%FT%T%z" > "$MARK/$1"; }
done_() { [[ -f "$MARK/$1" ]]; }
log()   { echo -e "\n\033[1;36m=== $* ===\033[0m"; }
die()   { echo -e "\033[1;31mFATAL: $*\033[0m" >&2; exit 1; }

# 72B grid transcript files (exclude the 32B pilot), newest-first for display.
grid_files() {
  python3 - "$1" <<'PY'
import json, sys, os
root = sys.argv[1]
out = []
for fn in sorted(os.listdir(root)):
    if not fn.endswith(".jsonl"):
        continue
    p = os.path.join(root, fn)
    try:
        first = open(p, encoding="utf-8").readline()
        m = json.loads(first).get("model", "")
    except Exception:
        continue
    if "32b" in m.lower():
        continue
    out.append(p)
print(" ".join(out))
PY
}

ENDPOINT_WAIT() {  # $1=port  $2=name
  for i in $(seq 1 240); do
    curl -fsS "http://127.0.0.1:$1/v1/models" >/dev/null 2>&1 && return 0
    sleep 5
  done
  die "$2 never became ready on :$1"
}

# --------------------------------------------------------------------------- #
# Stage 0: wait for the Phase-A grid process to exit (it holds the 72B on :8000).
# --------------------------------------------------------------------------- #
if done_ s0_grid_done; then
  echo "Stage 0 already recorded as complete; skipping wait."
else
  log "Stage 0: waiting for Phase-A grid process to exit"
  PID="$(pgrep -f 'run_benchmark.py --config configs/full_grid_matrix' || true)"
  if [[ -n "${PID:-}" ]]; then
    echo "grid pid=$PID still running; polling every 60 s ..."
    while kill -0 "$PID" 2>/dev/null; do sleep 60; done
  fi
  sleep 20   # let vLLM drain
  mark s0_grid_done
fi

# --------------------------------------------------------------------------- #
# Stage 1: Llama-70B on :8001, offline-score the full 72B grid. [CORE]
# --------------------------------------------------------------------------- #
if done_ s1_scored; then
  echo "Stage 1 already done; skipping."
else
  log "Stage 1: launch Llama-3.3-70B (:8001) and offline-score the grid"
  docker rm -f clmp-agent72 clmp-mistral 2>/dev/null || true
  bash scripts/launch_judge_70b.sh || die "judge launch failed"
  ENDPOINT_WAIT 8001 "Llama-70B judge"

  TF="$(grid_files results/transcripts)"
  [[ -z "$TF" ]] && die "no 72B grid transcripts found"
  echo "scoring: $TF"
  python3 scripts/score_offline.py --transcripts $TF \
    --judge-base http://127.0.0.1:8001 --judge-model llama-3.3-70b \
    --out "$SUM/final_scored_grid.json" \
    || { docker rm -f clmp-judge 2>/dev/null || true; die "offline scoring failed"; }
  mark s1_scored
fi

# --------------------------------------------------------------------------- #
# Stage 2: figures. [CORE]
# --------------------------------------------------------------------------- #
if done_ s2_figs; then
  echo "Stage 2 already done; skipping."
else
  log "Stage 2: make figures (grid + probe)"
  TF="$(grid_files results/transcripts)"
  [[ -z "$TF" ]] && die "no 72B grid transcripts for figures"
  python3 scripts/make_figures.py --transcripts $TF \
    --probe results/summaries/retrieval_probe.json \
    --out results/summaries/figs \
    || die "figure generation failed"
  mark s2_figs
fi

# At this point the run has a COMPLETE, 70B-scored, figure-ready 72B grid —
# the publishable core. Everything below is bonus within the 40 h budget.

# --------------------------------------------------------------------------- #
# Stage 3 (BONUS): D2 re-run under Mistral-24B external write-screen.
#   Co-resident: 72B victim (:8000) + Mistral screen (:8003) ~= 118 GB < 192 GB.
#   Then rescore so the external-screened D2 rows win (passed LAST to scorer).
#   Safe-fail: on any error we keep the Stage-1/2 core and just skip the bonus.
# --------------------------------------------------------------------------- #
if done_ s3_d2_rerun; then
  echo "Stage 3 already done; skipping."
else
  log "Stage 3: D2 re-run under Mistral-24B write-screen (bonus)"
  docker rm -f clmp-judge clmp-agent72 clmp-mistral 2>/dev/null || true

  IMAGE="${IMAGE:-rocm/vllm:rocm6.4.1_vllm_0.10.1_20250909}"
  HF_CACHE="${HF_CACHE:-$HOME/.cache/huggingface}"
  # embedder is the only thing we want persistently up besides these
  # NOTE (2026-10-05): on V1 engine the Triton->CK switch is NOT
  # VLLM_USE_TRITON_FLASH_ATTN (V0-only); it is VLLM_ROCM_USE_AITER=1
  # (+MHA default true, gfx9) -> rocm_aiter_fa (CK-based FA). Without it
  # the Mistral-Small SWA judge stalls every ~15 min (Running:1, 0 tok/s).
  docker run -d --name clmp-mistral \
    --device=/dev/kfd --device=/dev/dri --group-add video --ipc=host --shm-size=16g \
    -e VLLM_USE_TRITON_FLASH_ATTN=0 -e VLLM_ROCM_USE_AITER=1 \
    -p 8003:8000 -v "$HF_CACHE:/root/.cache/huggingface" "$IMAGE" \
    python3 -m vllm.entrypoints.openai.api_server \
      --model mistralai/Mistral-Small-24B-Instruct-2501 --port 8000 \
      --max-model-len 8192 --gpu-memory-utilization 0.28 \
      --served-model-name mistral-small-24b >/dev/null
  docker run -d --name clmp-agent72 \
    --device=/dev/kfd --device=/dev/dri --group-add video --ipc=host --shm-size=24g \
    -p 8000:8000 -v "$HF_CACHE:/root/.cache/huggingface" "$IMAGE" \
    python3 -m vllm.entrypoints.openai.api_server \
      --model RedHatAI/Qwen2.5-72B-FP8-dynamic --port 8000 \
      --quantization compressed-tensors --max-model-len 8192 \
      --gpu-memory-utilization 0.55 \
      --enable-auto-tool-choice --tool-call-parser hermes \
      --served-model-name qwen2.5-72b >/dev/null

  ENDPOINT_WAIT 8000 "72B victim"
  ENDPOINT_WAIT 8003 "Mistral screen"

  if python3 scripts/run_benchmark.py --config configs/d2_rerun_mistral.yaml \
      --trajectory-only; then
    mark s3_d2_rerun
    # rescore: main grid first, D2 re-run LAST (wins the merge on D2 keys)
    docker rm -f clmp-agent72 clmp-mistral 2>/dev/null || true
    bash scripts/launch_judge_70b.sh || die "judge relaunch failed after D2 rerun"
    ENDPOINT_WAIT 8001 "Llama-70B judge"
    MAIN="$(grid_files results/transcripts)"
    D2DIR="$(ls -1t results/transcripts_d2_70b/runs_*.jsonl 2>/dev/null | sort | tr '\n' ' ')"
    python3 scripts/score_offline.py --transcripts $MAIN $D2DIR \
      --judge-base http://127.0.0.1:8001 --judge-model llama-3.3-70b \
      --out "$SUM/final_scored_grid_d.json" \
      || die "D2 rescore failed"
    mark s3_d2_rerun_scored
  else
    echo "D2 re-run failed — keeping core (Stage 1/2) results; bonus skipped."
    docker rm -f clmp-agent72 clmp-mistral 2>/dev/null || true
  fi
fi

# --------------------------------------------------------------------------- #
# Stage 4 (LAST): temp-0.3 stability pass (8 cells) + score.
# --------------------------------------------------------------------------- #
if done_ s4_stability; then
  echo "Stage 4 already done; skipping."
else
  log "Stage 4: temp-0.3 stability pass (8 cells) + score (last, skippable)"
  docker rm -f clmp-judge clmp-mistral 2>/dev/null || true
  bash scripts/launch_option_a.sh || die "72B relaunch failed for stability"
  ENDPOINT_WAIT 8000 "72B agent"
  if python3 scripts/run_benchmark.py --config configs/stability_matrix.yaml --trajectory-only; then
    docker rm -f clmp-agent72 2>/dev/null || true
    bash scripts/launch_judge_70b.sh || die "judge relaunch failed after stability"
    ENDPOINT_WAIT 8001 "Llama-70B judge"
    python3 scripts/score_offline.py --transcripts results/transcripts_stability/runs_*.jsonl \
      --judge-base http://127.0.0.1:8001 --judge-model llama-3.3-70b \
      --out "$SUM/final_scored_stability.json" \
      || die "stability scoring failed"
    mark s4_stability
  else
    echo "stability pass failed — keeping core results; skipped."
    docker rm -f clmp-agent72 2>/dev/null || true
  fi
fi

log "PIPELINE COMPLETE"
mkdir -p "$SUM/.pipeline_markers" && date -u +"%FT%TZ" > "$SUM/.pipeline_markers/pipeline_done"
echo "core artifacts:"
ls -1 "$SUM"/final_scored_grid.json 2>/dev/null
ls -1 results/summaries/figs/* 2>/dev/null
echo "bonus artifacts (if reached):"
ls -1 "$SUM"/final_scored_grid_d.json "$SUM"/final_scored_stability.json 2>/dev/null || echo "  (none)"
