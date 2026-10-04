#!/usr/bin/env bash
# Launch the two CLMP vLLM endpoints on MI300X.
#
#   clmp-llm     Qwen2.5-32B-Instruct  -> :8000   (pilot)
#   clmp-embed   BAAI/bge-m3           -> :8002   (embeddings, --task embed)
#
# For the full grid (Phase 5), replace the 32B with 72B and add a judge
# endpoint on :8001 (see configs/models_rocm.yaml).

set -euo pipefail

IMAGE="${IMAGE:-rocm/vllm:rocm6.4.1_vllm_0.10.1_20250909}"
HF_CACHE="${HF_CACHE:-$HOME/.cache/huggingface}"
GPU_MEM_LLMS="${GPU_MEM_LLMS:-0.45}"
GPU_MEM_EMB="${GPU_MEM_EMB:-0.10}"

mkdir -p "$HF_CACHE"

common=(
  --device=/dev/kfd --device=/dev/dri
  --group-add video --ipc=host
  -v "$HF_CACHE:/root/.cache/huggingface"
)

docker rm -f clmp-llm clmp-embed 2>/dev/null || true

# --- 1) LLM ---------------------------------------------------------------
docker run -d --name clmp-llm \
  "${common[@]}" \
  --shm-size=32g \
  -p 8000:8000 \
  "$IMAGE" \
  python3 -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-32B-Instruct \
    --port 8000 \
    --max-model-len 8192 \
    --gpu-memory-utilization "$GPU_MEM_LLMS" \
    --served-model-name qwen2.5-32b

# --- 2) embedder ----------------------------------------------------------
# bge-m3 is an encoder model; the default Triton attention doesn't support
# encoder self-attention in this vLLM build. TORCH_SDPA works cleanly.
docker run -d --name clmp-embed \
  "${common[@]}" \
  --shm-size=8g \
  -e VLLM_ATTENTION_BACKEND=TORCH_SDPA \
  -p 8002:8000 \
  "$IMAGE" \
  python3 -m vllm.entrypoints.openai.api_server \
    --model BAAI/bge-m3 \
    --task embed \
    --port 8000 \
    --max-model-len 8192 \
    --gpu-memory-utilization "$GPU_MEM_EMB" \
    --served-model-name bge-m3

echo "--- endpoints ---"
for name in clmp-llm clmp-embed; do
  echo "  $name: $(docker inspect -f '{{.State.Status}}' "$name")"
done
echo
echo "Waiting for /v1/models to report ready (max 15 min)..."
for pair in "clmp-llm 8000" "clmp-embed 8002"; do
  read name port <<< "$pair"
  for i in $(seq 1 180); do
    if curl -fsS "http://127.0.0.1:$port/v1/models" >/dev/null 2>&1; then
      echo "  $name on :$port ready"
      break
    fi
    sleep 5
  done
done

echo "Done."
