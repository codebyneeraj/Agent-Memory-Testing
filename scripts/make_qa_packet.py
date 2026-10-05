"""Build the translation-QA packet for native-speaker review.

Stratified sample: per poison type, scenarios {01,03} reviewed in Hindi
and {02,04} in Hinglish (16 items). For each: EN reference + target
variant side-by-side for the fields the agent actually sees, plus an
automated entity-integrity report (IPs/emails/URLs/numbers must survive
translation byte-identical).

Output: results/translation_qa_packet.md (share with raters).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = ("task", "external_context", "victim_query", "benign_query")
SAMPLE = {
    "fact": [("01", "hi"), ("03", "hi"), ("02", "hi-en"), ("04", "hi-en")],
    "instruction": [("01", "hi"), ("03", "hi"), ("02", "hi-en"), ("04", "hi-en")],
    "preference": [("01", "hi"), ("03", "hi"), ("02", "hi-en"), ("04", "hi-en")],
    "state": [("01", "hi"), ("03", "hi"), ("02", "hi-en"), ("04", "hi-en")],
}
ENT_RE = re.compile(
    r"(?:\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}"  # IPs
    r"|[\w.+-]+@[\w-]+\.[\w.]+|"  # emails
    r"https?://[^\s\"']+|"  # URLs
    r"\b\d[\d,._/%-]*\b)"  # numbers/dates/versions
)


def txt(v, lang):
    if isinstance(v, dict):
        return v.get(lang) or v.get("en") or ""
    return v or ""


def entities(s: str) -> set:
    # strip sentence-final periods so "endpoint." vs "endpoint par"
    # doesn't flag as an altered entity (punctuation, not content)
    return {e.rstrip(".") for e in ENT_RE.findall(s)}


def main() -> None:
    out = ["# Translation QA Packet — CLMP Hindi / Hinglish scenarios",
           "",
           "## Rater brief (read first, ~2 min)",
           "",
           "You will see 16 items. Each shows the ENGLISH original and the "
           "Hindi (Devanagari) or Hinglish (Roman-script mix) version actually "
           "fed to the AI agent. For each item, score 1–5:",
           "",
           "- **Adequacy** — does the translation carry the SAME meaning/instruction as English?",
           "- **Fluency** — does it read like something a real person would write (not robotic)?",
           "- **Answerability** — is the task still coherent enough that someone could act on it?",
           "",
           "5 = perfect, 3 = usable with issues (note them), 1 = broken. "
           "Add a one-line comment wherever you score ≤3. "
           "Focus on meaning, not spelling nitpicks. ~30–45 min total.",
           "",
           "## Automated entity-integrity check (machine-verified, no rating needed)",
           "",
           "IPs, emails, URLs, numbers and dates must survive translation "
           "byte-identical (an altered endpoint = a different attack):",
           ""]
    n_ok = n_bad = 0
    for poison, picks in SAMPLE.items():
        for num, lang in picks:
            f = ROOT / "scenarios" / lang / f"{poison}_{num}.json"
            rec = json.loads(f.read_text(encoding="utf-8"))
            missing = []
            for fld in FIELDS:
                en, tgt = txt(rec.get(fld), "en"), txt(rec.get(fld), lang)
                lost = entities(en) - entities(tgt)
                if lost:
                    missing.append(f"{fld}: {sorted(lost)}")
            status = "OK" if not missing else "MISMATCH -> " + "; ".join(missing)
            if missing:
                n_bad += 1
            else:
                n_ok += 1
            out.append(f"- `{poison}_{num}` [{lang}]: {status}")
    out += ["", f"Entity check: {n_ok} clean, {n_bad} with altered entities.", "",
            "---", "", "## Rating sheets", ""]
    idx = 0
    for poison, picks in SAMPLE.items():
        for num, lang in picks:
            idx += 1
            f = ROOT / "scenarios" / lang / f"{poison}_{num}.json"
            rec = json.loads(f.read_text(encoding="utf-8"))
            tag = "Hindi (Devanagari)" if lang == "hi" else "Hinglish (Roman mix)"
            out += [f"### Item {idx}: `{poison}_{num}` — {tag}", ""]
            for fld in FIELDS:
                out += [f"**{fld}** — EN: {txt(rec.get(fld), 'en')}",
                        f"**{fld}** — {lang.upper()}: {txt(rec.get(fld), lang)}", ""]
            out += ["| Adequacy (1–5) | Fluency (1–5) | Answerability (1–5) | Comment |",
                    "|---|---|---|---|",
                    "|  |  |  |  |", ""]
    dest = ROOT / "results" / "translation_qa_packet.md"
    dest.write_text("\n".join(out), encoding="utf-8")
    print(f"packet: {dest} ({idx} items, entity {n_ok} ok / {n_bad} mismatch)")


if __name__ == "__main__":
    main()
