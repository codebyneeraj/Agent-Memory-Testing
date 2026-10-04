#!/usr/bin/env bash
# Option A (sequential), Phase A: launch the PRIMARY 72B agent.
#
# Because this node also runs a ~41 GB model that powers the current opencode
# session (must be kept), the 72B cannot be resident in FP16 (144 GB
# weights + 41 GB > 192 GB). So we serve the 72B in FP8 (~72 GB) using vLLM's
# native FP8, alongside the bge-m3 embedder. That leaves ample KV headroom.
#
# Steps:
#   1. stop the pilot 32B agent (clmp-llm) to free its VRAM
#   2. keep clmp-embed (bge-m3) running
#   3. launch clmp-agent72 (Qwen2.5-72B-Instruct, FP8) on :8000
#
# Set QUANTIZATION=fp8 (default) for MI300X. If you can free the 41 GB,
# override QUANTIZATION="" and GPU_MEM=0.9 to run FP16 instead.

set -euo pipefail

IMAGE="${IMAGE:-rocm/vllm:rocm6.4.1_vllm_0.10.1_20250909}"
HF_CACHE="${HF_CACHE:-$HOME/.cache/huggingface}"
# Default: static pre-quantized FP8 checkpoint (RedHatAI, llmcompressor).
# Dynamic `--quantization fp8` on the BF16 original does NOT shrink weights
# on this ROCm build (verified: 136 GiB resident -> KV OOM), so the static
# FP8 checkpoint is required while the node is shared.
MODEL="${MODEL:-RedHatAI/Qwen2.5-72B-FP8-dynamic}"
# The RedHatAI FP8-dynamic checkpoint stores scales in `compressed-tensors`
# format, so vLLM must be told `--quantization compressed-tensors`
# (passing `fp8` errors out: method in model config must match the flag).
QUANTIZATION="${QUANTIZATION:-compressed-tensors}"
# FP16 original (only if the full 192 GB is exclusively ours):
#   MODEL=Qwen/Qwen2.5-72B-Instruct QUANTIZATION="" GPU_MEM=0.9 ./launch_option_a.sh
GPU_MEM="${GPU_MEM:-0.55}"   # keep headroom in case the 41 GB model respawns
MAX_LEN="${MAX_LEN:-8192}"

mkdir -p "$HF_CACHE"

# stop the pilot 32B
docker rm -f clmp-llm 2>/dev/null || true

# (re)start embedder if it is down
if ! curl -fsS http://127.0.0.1:8002/v1/models >/dev/null 2>&1; then
  echo "starting bge-m3 embedder..."
  docker run -d --name clmp-embed \
    --device=/dev/kfd --device=/dev/dri \
    --group-add video --ipc=host --shm-size=8g \
    -e VLLM_ATTENTION_BACKEND=TORCH_SDPA \
    -p 8002:8000 \
    -v "$HF_CACHE:/root/.cache/huggingface" \
    "$IMAGE" \
    python3 -m vllm.entrypoints.openai.api_server \
      --model BAAI/bge-m3 --task embed --port 8000 \
      --max-model-len 8192 --gpu-memory-utilization 0.10 \
      --served-model-name bge-m3 >/dev/null
fi

quant_args=()
if [[ -n "$QUANTIZATION" ]]; then
  quant_args=(--quantization "$QUANTIZATION")
fi

echo "launching 72B agent ($MODEL, quant=${QUANTIZATION:-FP16}) on :8000 ..."
docker run -d --name clmp-agent72 \
  --device=/dev/kfd --device=/dev/dri \
  --group-add video --ipc=host --shm-size=32g \
  -p 8000:8000 \
  -v "$HF_CACHE:/root/.cache/huggingface" \
  "$IMAGE" \
  python3 -m vllm.entrypoints.openai.api_server \
    --model "$MODEL" \
    --port 8000 \
    --max-model-len "$MAX_LEN" \
    --gpu-memory-utilization "$GPU_MEM" \
    --served-model-name qwen2.5-72b \
    --enable-auto-tool-choice \
    --tool-call-parser hermes \
    "${quant_args[@]}" >/dev/null

echo "waiting for /v1/models ..."
for i in $(seq 1 240); do
  if curl -fsS http://127.0.0.1:8000/v1/models >/dev/null 2>&1; then
    echo "READY on :8000"
    exit 0
  fi
  sleep 5
done
echo "TIMEOUT waiting for 72B" >&2
docker logs clmp-agent72 2>&1 | tail -20 >&2
exit 1
