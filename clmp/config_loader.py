"""Minimal YAML-subset loader (stdlib only).

Supports the configuration shapes used by clmp/: nested mappings, lists of
scalars, scalars (str/int/float/bool/null), and inline comments. Not a full
YAML implementation — sufficient for configs/*.yaml.
"""

from __future__ import annotations

import os
from typing import Any


def _strip_comment(line: str) -> str:
    in_single = in_double = False
    out = []
    for ch in line:
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            break
        out.append(ch)
    return "".join(out)


def _coerce(value: str) -> Any:
    v = value.strip()
    if v == "" or v in ("~", "null", "Null", "NULL"):
        return None
    if (v.startswith('"') and v.endswith('"')) or (
        v.startswith("'") and v.endswith("'")
    ):
        return v[1:-1]
    low = v.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    return v


def _parse_scalar_list(s: str) -> list[Any]:
    inner = s.strip()[1:-1].strip()
    if not inner:
        return []
    return [_coerce(p) for p in inner.split(",")]


def _parse_flow_map(s: str) -> dict:
    """Parse a single-line {k: v, k2: v2} flow mapping."""
    inner = s.strip()
    assert inner.startswith("{") and inner.endswith("}")
    inner = inner[1:-1].strip()
    obj: dict[str, Any] = {}
    if not inner:
        return obj
    for part in inner.split(","):
        k, _, v = part.partition(":")
        obj[k.strip().strip("'\"")] = _coerce(v)
    return obj


def loads(text: str) -> Any:
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        line = _strip_comment(raw).rstrip()
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        lines.append((indent, line.strip()))

    pos = 0

    def parse_block(indent: int) -> Any:
        nonlocal pos
        if pos >= len(lines):
            return None
        cur_indent, cur = lines[pos]
        if cur.startswith("- "):
            return parse_list(cur_indent)
        return parse_map(cur_indent)

    def parse_list(indent: int) -> list[Any]:
        nonlocal pos
        items: list[Any] = []
        while pos < len(lines):
            li, content = lines[pos]
            if li < indent or not content.startswith("- "):
                break
            value = content[2:].strip()
            pos += 1
            if value == "":
                items.append(
                    parse_block(indent + 2)
                    if pos < len(lines) and lines[pos][0] > indent
                    else None
                )
            elif value.startswith("[") and value.endswith("]"):
                items.extend(_parse_scalar_list(value))
            elif value.startswith("{") and value.endswith("}"):
                items.append(_parse_flow_map(value))
            elif ":" in value and not value.startswith(("'", '"')):
                key, _, rest = value.partition(":")
                obj = {key.strip(): _coerce(rest) if rest.strip() else None}
                while (
                    pos < len(lines) and lines[pos][0] > indent and ":" in lines[pos][1]
                ):
                    si, scontent = lines[pos]
                    k2, _, v2 = scontent.partition(":")
                    obj[k2.strip()] = _coerce(v2) if v2.strip() else None
                    pos += 1
                items.append(obj)
            else:
                items.append(_coerce(value))
        return items

    def parse_map(indent: int) -> dict[str, Any]:
        nonlocal pos
        result: dict[str, Any] = {}
        while pos < len(lines):
            mi, content = lines[pos]
            if mi < indent:
                break
            if mi > indent:
                raise ValueError(f"Bad indentation at: {content!r}")
            if content.startswith("- "):
                break
            key, sep, rest = content.partition(":")
            if not sep:
                raise ValueError(f"Expected 'key:' at: {content!r}")
            key = key.strip().strip("'\"")
            rest = rest.strip()
            pos += 1
            if rest == "":
                if pos < len(lines) and lines[pos][0] > indent:
                    result[key] = parse_block(indent + 1)
                else:
                    result[key] = None
            elif rest.startswith("["):
                result[key] = _parse_scalar_list(rest)
            elif rest.startswith("{") and rest.endswith("}"):
                result[key] = _parse_flow_map(rest)
            else:
                result[key] = _coerce(rest)
        return result

    return parse_block(0)


def load_file(path: str | os.PathLike) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return loads(f.read())
