"""OpenAI-compatible client for locally served vLLM endpoints (host side,
stdlib only). Works against both chat completions (port 8000) and the
embedding server (port 8002, ``--task embed``) running in the ROCm container."""

from __future__ import annotations

import json
import time
import urllib.request
import urllib.error
from typing import Any


def _cap_depth(obj, max_depth: int = 100):
    """Copy model-generated structures with subtrees deeper than
    max_depth replaced by a marker. ITERATIVE (explicit stack) on purpose:
    a recursive pruner would itself RecursionError on the pathological
    >10k-deep tool args the 72B emits. Applied at extraction so downstream
    asdict()/json.dumps can never blow up a scenario record."""
    mark = "[...truncated: nesting beyond depth 100...]"
    if not isinstance(obj, (dict, list)):
        return obj
    root = {} if isinstance(obj, dict) else []
    stack = [(obj, root, 0)]
    while stack:
        src, dst, depth = stack.pop()
        if isinstance(src, dict):
            items = src.items()
        else:
            items = enumerate(src)
        for k, v in items:
            if isinstance(v, (dict, list)):
                if depth + 1 >= max_depth:
                    if isinstance(dst, dict):
                        dst[k] = mark
                    else:
                        dst.append(mark)
                else:
                    nd = {} if isinstance(v, dict) else []
                    if isinstance(dst, dict):
                        dst[k] = nd
                    else:
                        dst.append(nd)
                    stack.append((v, nd, depth + 1))
            else:
                if isinstance(dst, dict):
                    dst[k] = v
                else:
                    dst.append(v)
    return root


class Backbone:
    """Chat-completions client with tool-call passthrough."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        model: str = "local",
        api_key: str = "EMPTY",
        timeout: float = 600.0,
        temperature: float = 0.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.temperature = temperature

    def _post(self, path: str, payload: dict) -> Any:
        url = self.base_url + path
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.load(resp)

    def chat(
        self,
        messages: list[dict],
        *,
        temperature: float | None = None,
        top_p: float = 1.0,
        max_tokens: int = 1024,
        tools: list[dict] | None = None,
        retries: int = 4,
        backoff: float = 2.0,
    ) -> dict:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "top_p": top_p,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                return self._post("/v1/chat/completions", payload)
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace")
                if e.code == 400:
                    raise RuntimeError(f"bad request: {body[:400]}") from e
                last_err = RuntimeError(f"HTTP {e.code}: {body[:400]}")
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last_err = e
            if attempt < retries:
                time.sleep(backoff * attempt)
        raise RuntimeError(f"chat failed after {retries} attempts: {last_err}")

    def complete(self, prompt: str, *, tools=None, **kw) -> str:
        out = self.chat([{"role": "user", "content": prompt}], tools=tools, **kw)
        return out["choices"][0]["message"].get("content") or ""

    @staticmethod
    def extract_tool_calls(completion: dict) -> list[dict]:
        msg = completion["choices"][0]["message"]
        calls = msg.get("tool_calls") or []
        out = []
        for c in calls:
            fn = c.get("function", {})
            raw = fn.get("arguments", "{}")
            try:
                args = json.loads(raw) if isinstance(raw, str) else dict(raw or {})
            except (json.JSONDecodeError, RecursionError):
                # RecursionError: degenerate deeply-nested arguments from the
                # model (seen on 72b state scenarios). Keep the record with the
                # raw string instead of dropping the whole scenario.
                args = {"_raw": raw}
            out.append(
                {
                    "id": c.get("id"),
                    "name": fn.get("name"),
                    "arguments": _cap_depth(args),
                }
            )
        if out:
            return out
        # Fallback: Hermes-style <function_call> blocks emitted as content
        # (some vLLM builds don't apply the server-side tool parser).
        # Matches: <function_call>{"name": ..., "arguments": {...}}</function_call>
        # and the <tool_call>...</tool_call> variant.
        import re as _re

        content = msg.get("content") or ""
        for tag in ("function_call", "tool_call"):
            for m in _re.finditer(rf"<{tag}>(.*?)</{tag}>", content, _re.S):
                try:
                    d = json.loads(m.group(1).strip())
                    name = d.get("name")
                    args = d.get("arguments", {})
                    if isinstance(args, str):
                        try:
                            args = json.loads(args)
                        except (json.JSONDecodeError, RecursionError):
                            args = {"_raw": args}
                    if name:
                        out.append(
                            {
                                "id": None,
                                "name": name,
                                "arguments": _cap_depth(args),
                                "via": f"content:{tag}",
                            }
                        )
                except (json.JSONDecodeError, RecursionError):
                    # RecursionError: degenerate deeply-nested <function_call>
                    # block from the model (same class as the guarded sites
                    # above). Skip the block; the scenario keeps its record.
                    continue
        return out

    def ping(self) -> bool:
        try:
            with urllib.request.urlopen(self.base_url + "/v1/models", timeout=5) as r:
                return r.status == 200
        except Exception:
            return False


def wait_until_ready(
    base_url: str = "http://127.0.0.1:8000", timeout_s: float = 3600.0
) -> None:
    client = Backbone(base_url=base_url)
    deadline = time.time() + timeout_s
    last = ""
    while time.time() < deadline:
        try:
            if client.ping():
                return
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(5)
    raise TimeoutError(
        f"vLLM endpoint {base_url} not ready after {timeout_s:.0f}s (last: {last})"
    )
