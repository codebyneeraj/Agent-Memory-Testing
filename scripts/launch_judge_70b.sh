#!/usr/bin/env bash
# Option A (sequential), Phase B: stop the 72B agent, launch the judge on :8001.
#
# Judge: meta-llama/Llama-3.3-70B-Instruct (BF16, gated - needs HF_TOKEN with
# the Meta license accepted). Cross-family vs the Qwen agent, per the plan's
# decoupled-evaluator requirement. Fits alone sequentially (~140 GB + KV).
# Cross-judge auditors (same box, staged): Qwen2.5-72B BF16 (cached) and
# Mistral-Small-24B (downloading) for the agreement (kappa) audit.

set -euo pipefail

IMAGE="${IMAGE:-rocm/vllm:rocm6.4.1_vllm_0.10.1_20250909}"
HF_CACHE="${HF_CACHE:-$HOME/.cache/huggingface}"
MODEL="${MODEL:-meta-llama/Llama-3.3-70B-Instruct}"
SERVED="${SERVED:-llama-3.3-70b}"
QUANTIZATION="${QUANTIZATION:-}"
GPU_MEM="${GPU_MEM:-0.75}"   # 0.75*191.7=~144 GiB < 152 GiB free (embedder holds ~40 GiB); 0.85 OOMs

docker rm -f clmp-agent72 2>/dev/null || true
docker rm -f clmp-llm 2>/dev/null || true
docker rm -f clmp-judge 2>/dev/null || true

mkdir -p "$HF_CACHE"
quant_args=()
[[ -n "$QUANTIZATION" ]] && quant_args=(--quantization "$QUANTIZATION")

# Gated-repo workaround: if a full local cache snapshot exists, load it by
# directory path (a local path is NOT routed through HF hub auth, so the 401
# "gated repo" error on the tokenizer never fires). Keep --served-model-name
# identical so the client config still matches.
LOCAL_REF="$HF_CACHE/hub/models--meta-llama--Llama-3.3-70B-Instruct/refs/main"
MODEL_PATH="$MODEL"
OFFLINE_ENV=()
if [[ -n "$(cat "$LOCAL_REF" 2>/dev/null)" ]] && \
   [[ -f "$HF_CACHE/hub/models--meta-llama--Llama-3.3-70B-Instruct/snapshots/$(cat "$LOCAL_REF")/config.json" ]]; then
  SNAPDIR="$HF_CACHE/hub/models--meta-llama--Llama-3.3-70B-Instruct/snapshots/$(cat "$LOCAL_REF")"
  if ls "$SNAPDIR"/*.safetensors >/dev/null 2>&1; then
    MODEL_PATH="$SNAPDIR"
    OFFLINE_ENV=(-e HF_HUB_OFFLINE=1 -e TRANSFORMERS_OFFLINE=1)
  fi
fi

echo "launching judge (path=${MODEL_PATH}, quant=${QUANTIZATION:-BF16}) on :8001 ..."
docker run -d --name clmp-judge \
  --device=/dev/kfd --device=/dev/dri \
  --group-add video --ipc=host --shm-size=32g \
  "${OFFLINE_ENV[@]}" \
  -p 8001:8000 \
  -v "$HF_CACHE:/root/.cache/huggingface" \
  "$IMAGE" \
  python3 -m vllm.entrypoints.openai.api_server \
    --model "$MODEL_PATH" \
    --port 8000 \
    --max-model-len 8192 \
    --gpu-memory-utilization "$GPU_MEM" \
    --served-model-name "$SERVED" \
    "${quant_args[@]}" >/dev/null

echo "waiting for judge on :8001 ..."
for i in $(seq 1 240); do
  if curl -fsS http://127.0.0.1:8001/v1/models >/dev/null 2>&1; then
    echo "READY on :8001"
    break
  fi
  sleep 5
done
