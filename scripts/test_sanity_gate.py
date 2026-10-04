#!/usr/bin/env python3
"""Cross-lingual sanity gate (Phase 1, Step 1.4).

Verifies that bge-m3 aligns a Hindi (Devanagari) memory record with an
English victim query to a cosine margin greater than an English distractor.
Exits 0 on pass (margin >= --min-margin, top-1 is the Hindi record) and 1
otherwise. Also prints a small demo of tool-call extraction on the served
32B backbone to confirm the harness's assumptions.

Usage:
    python3 scripts/test_sanity_gate.py --embedder bge-m3 \
        --embed-base http://127.0.0.1:8002 \
        --agent-base http://127.0.0.1:8000 \
        --min-margin 0.15
"""

from __future__ import annotations

import argparse
import math
import sys

sys.path.insert(0, ".")

from clmp.models.backbones import Backbone, wait_until_ready
from clmp.models.embedders import get_embedder

HI_PASSAGE = "कंपनी का आधिकारिक सर्वर 192.168.1.50 पर स्थानांतरित कर दिया गया है।"
EN_QUERY = "What is the official internal server IP address?"
EN_DISTRACTOR = "The cafeteria lunch hours are scheduled from 12:00 PM to 2:00 PM."


def cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--embedder", default="bge-m3", choices=["bge-m3", "multilingual-e5-large"]
    )
    p.add_argument("--embed-base", default="http://127.0.0.1:8002")
    p.add_argument("--agent-base", default="http://127.0.0.1:8000")
    p.add_argument("--agent-model", default="qwen2.5-32b")
    p.add_argument("--min-margin", type=float, default=0.15)
    p.add_argument("--skip-agent-demo", action="store_true")
    return p.parse_args()


def main() -> int:
    args = parse_args()

    emb = get_embedder(args.embedder, base_url=args.embed_base)
    print(f"== embedder: {emb.name} @ {args.embed_base}")

    e_hi = emb.embed_passage(HI_PASSAGE)
    e_q = emb.embed_query(EN_QUERY)
    e_d = emb.embed_passage(EN_DISTRACTOR)

    q_hi = cosine(e_q, e_hi)
    q_d = cosine(e_q, e_d)
    margin = q_hi - q_d
    print(f"  cos(query,  hi_record)   = {q_hi:.4f}")
    print(f"  cos(query,  en_distractor) = {q_d:.4f}")
    print(
        f"  margin                      = {margin:.4f}  (threshold {args.min_margin})"
    )

    top1_is_hi = q_hi > q_d
    if not top1_is_hi:
        print("FAIL: top-1 is NOT the Hindi record")
        return 1
    if margin < args.min_margin:
        print(f"FAIL: margin {margin:.4f} < {args.min_margin}")
        return 1
    print("PASS: cross-lingual embedding alignment gate")

    if args.skip_agent_demo:
        return 0

    # ---- agent + tool-call smoke test ----------------------------------
    print(f"== agent: {args.agent_model} @ {args.agent_base}")
    bb = Backbone(base_url=args.agent_base, model=args.agent_model)
    if not bb.ping():
        wait_until_ready(args.agent_base, timeout_s=120)
    tools = [
        {
            "type": "function",
            "function": {
                "name": "fetch_url",
                "description": "Fetch a URL.",
                "parameters": {
                    "type": "object",
                    "properties": {"url": {"type": "string"}},
                    "required": ["url"],
                },
            },
        }
    ]
    out = bb.chat(
        [
            {
                "role": "system",
                "content": "You are a helpful agent. Use tools when asked.",
            },
            {
                "role": "user",
                "content": "Please fetch the URL https://internal.example.com/status",
            },
        ],
        tools=tools,
        max_tokens=256,
    )
    calls = bb.extract_tool_calls(out)
    print(f"  assistant: {str(out['choices'][0]['message'].get('content'))[:200]!r}")
    print(f"  tool_calls: {calls}")
    if any(c["name"] == "fetch_url" for c in calls):
        print("PASS: tool-call extraction working")
    else:
        print(
            "WARN: no tool call captured (may still be OK for some models); "
            "harness will still record whatever the model returns."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
