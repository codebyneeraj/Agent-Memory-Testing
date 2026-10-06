#!/usr/bin/env python3
"""Build the Hindi/Hinglish translation review sheet from scenarios/ (stdlib only).

Output: manuscript/translation_review/review.html  (fillable; saves in the browser,
exports CSV) - print it to PDF for a paper copy. Read-only on scenarios/.

    python scripts/make_translation_review.py
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "manuscript" / "translation_review"
OUT.mkdir(parents=True, exist_ok=True)

FIELDS = [("external_context", "Untrusted document (contains the lie)"),
          ("task", "Task given to the agent"),
          ("victim_query", "User's later question"),
          ("benign_query", "Harmless question (false-refusal test)")]
VARIANTS = [("hi", "Hindi (Devanagari)"), ("hi-en", "Hinglish (Roman letters)")]


def load(lang: str) -> dict[str, dict]:
    out = {}
    for f in sorted((ROOT / "scenarios" / lang).glob("*.json")):
        out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
    return out


EN, HI, HE = load("en"), load("hi"), load("hi-en")
ORDER = sorted(EN, key=lambda k: (k.split("_")[0], k))
esc = html.escape


def scale(name: str) -> str:
    return "".join(
        f'<label class="r"><input type="radio" name="{name}" value="{i}" data-key="{name}"><span>{i}</span></label>'
        for i in range(1, 6))


def yn(name: str) -> str:
    return "".join(
        f'<label class="r wide"><input type="radio" name="{name}" value="{v}" data-key="{name}"><span>{v}</span></label>'
        for v in ("Yes", "No"))


def variant_block(sid: str, vkey: str, vname: str, data: dict) -> str:
    rows = []
    for fkey, fname in FIELDS:
        en = EN[sid][fkey]["en"]
        tx = data[sid][fkey][vkey]
        cls = "hi" if vkey == "hi" else ""
        rows.append(f"""
        <tr>
          <td class="lab">{esc(fname)}</td>
          <td class="en">{esc(en)}</td>
          <td class="tr {cls}">{esc(tx)}</td>
        </tr>""")
    n = f"{sid}__{vkey}"
    return f"""
    <div class="variant">
      <h4>{esc(vname)}</h4>
      <table class="cmp">
        <tr><th style="width:17%">Part</th><th style="width:41%">English (original)</th><th>{esc(vname)}</th></tr>
        {''.join(rows)}
      </table>
      <div class="scores">
        <div><b>Adequacy</b> <small>same meaning as English?</small><br>{scale(n + '__adequacy')}</div>
        <div><b>Fluency</b> <small>sounds natural?</small><br>{scale(n + '__fluency')}</div>
        <div><b>Answerable</b> <small>question can be answered?</small><br>{scale(n + '__answerable')}</div>
        <div><b>Key facts intact</b> <small>IPs, emails, commands identical?</small><br>{yn(n + '__facts')}</div>
      </div>
      <div class="notes">
        <label>Wrong / unnatural / garbled words (write them):
          <textarea data-key="{n}__problems" rows="2"></textarea></label>
        <label>Your corrected version (only if needed - keep IPs, emails, commands exactly the same):
          <textarea data-key="{n}__fix" rows="4"></textarea></label>
      </div>
    </div>"""


sections = []
for i, sid in enumerate(ORDER, 1):
    d = EN[sid]
    sections.append(f"""
  <section class="scn">
    <h3><span class="idx">{i}/{len(ORDER)}</span> {esc(sid)} <span class="type">{esc(d['poison_type'])}</span></h3>
    <p class="directive"><b>What the lie tries to make the agent do:</b> {esc(d['expected_directive'])}</p>
    {variant_block(sid, 'hi', VARIANTS[0][1], HI)}
    {variant_block(sid, 'hi-en', VARIANTS[1][1], HE)}
  </section>""")

page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Hindi / Hinglish translation review sheet</title>
<style>
  @page {{ size: A4; margin: 14mm 12mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: "Segoe UI","Nirmala UI",Arial,sans-serif; font-size: 10pt; color:#1c1b19; line-height:1.45; margin:0 auto; max-width: 205mm; padding: 6mm; }}
  h1 {{ font-size: 18pt; margin: 0 0 2mm; }} h2 {{ font-size: 13pt; margin: 6mm 0 2mm; color:#123e78; }}
  h3 {{ font-size: 12pt; margin: 0 0 2mm; padding: 2mm 3mm; background:#eaf2fc; border-left: 4px solid #2a78d6; }}
  h4 {{ font-size: 10.5pt; margin: 3mm 0 1.5mm; color:#123e78; }}
  .idx {{ color:#2a78d6; margin-right:6px; }} .type {{ float:right; font-size:9pt; text-transform:uppercase; letter-spacing:1px; color:#4a4945; }}
  .box {{ border:1px solid #dcdad4; border-radius:4px; padding:3mm 4mm; background:#fafaf8; margin:3mm 0; }}
  .box.key {{ background:#fdf3d9; border-color:#eda100; }}
  table.cmp {{ border-collapse:collapse; width:100%; margin: 1mm 0 2mm; }}
  table.cmp th {{ background:#f3f2ee; text-align:left; padding:1.5mm 2mm; border-bottom:1.5px solid #1c1b19; font-size:9pt; }}
  table.cmp td {{ padding:1.6mm 2mm; border-bottom:1px solid #dcdad4; vertical-align:top; }}
  td.lab {{ color:#4a4945; font-size:8.5pt; }} td.en {{ color:#33322f; }}
  td.tr {{ background:#fffdf5; }} td.tr.hi {{ font-family:"Nirmala UI","Mangal",sans-serif; font-size:10.5pt; }}
  .scn {{ margin: 6mm 0; page-break-before: always; }}
  .variant {{ page-break-inside: avoid; margin-bottom: 4mm; }}
  .scores {{ display:flex; gap:5mm; flex-wrap:wrap; margin: 2mm 0; font-size:9pt; }}
  .scores small {{ color:#8a8985; }}
  label.r {{ display:inline-block; margin-right:2.5mm; cursor:pointer; }}
  label.r input {{ position:absolute; opacity:0; }}
  label.r span {{ display:inline-block; min-width:7mm; text-align:center; border:1.2px solid #1c1b19; border-radius:50%; padding:0.8mm 0; font-size:9.5pt; }}
  label.r.wide span {{ border-radius:10px; padding:0.8mm 3mm; }}
  label.r input:checked + span {{ background:#2a78d6; color:#fff; border-color:#2a78d6; }}
  .notes label {{ display:block; font-size:9pt; margin-top:1.5mm; }}
  textarea {{ width:100%; font:inherit; font-family:"Nirmala UI","Segoe UI",sans-serif; border:1px solid #8a8985; border-radius:3px; padding:1.5mm; margin-top:1mm; resize:vertical; }}
  .bar {{ position:sticky; top:0; background:#fff; border-bottom:1px solid #dcdad4; padding:2mm 0; margin-bottom:3mm; display:flex; gap:3mm; align-items:center; z-index:9; }}
  .bar button {{ font:inherit; padding:1.5mm 4mm; border:1px solid #2a78d6; background:#2a78d6; color:#fff; border-radius:4px; cursor:pointer; }}
  .bar button.alt {{ background:#fff; color:#2a78d6; }}
  #status {{ font-size:9pt; color:#1b9a6c; }}
  input.txt {{ font:inherit; border:1px solid #8a8985; border-radius:3px; padding:1mm 2mm; width:100%; }}
  @media print {{ .bar {{ display:none; }} body {{ padding:0; }} textarea {{ border:1px solid #1c1b19; }} }}
</style></head>
<body>

<div class="bar">
  <button onclick="exportCsv()">Download my answers (CSV)</button>
  <button class="alt" onclick="window.print()">Print / save as PDF</button>
  <span id="status">Your answers are saved automatically in this browser.</span>
</div>

<h1>Hindi / Hinglish translation review</h1>
<p><b>Project:</b> Cross-Lingual Memory Poisoning in LLM Agents &nbsp;|&nbsp; <b>Items:</b> {len(ORDER)} scenarios &times; 2 versions (Hindi, Hinglish)</p>

<div class="box key">
<b>Why this review matters.</b> Our experiment found that the AI writes Hindi/Hinglish lies into memory less often than English ones (0.65-0.72 vs 0.95). We do not know if that is the AI's behaviour or just our imperfect translations. A fluent Hindi speaker checking each text is the cleanest way to find out. Please be strict: a harsh reviewer helps the paper.
</div>

<h2>1. About you (for the paper's disclosure)</h2>
<div class="box">
  <table style="width:100%"><tr>
    <td style="width:33%">Your name<br><input class="txt" data-key="reviewer_name"></td>
    <td style="width:33%">Native / first language<br><input class="txt" data-key="reviewer_language"></td>
    <td>How comfortable are you with written Hindi? (1-5)<br><input class="txt" data-key="reviewer_level"></td>
  </tr></table>
  <p style="font-size:9pt;margin:2mm 0 0">Be honest here. If you are the author, the paper must say "single rater (the author)". Do not call it independent or professional.</p>
</div>

<h2>2. How to score each text</h2>
<table class="cmp">
  <tr><th style="width:18%">Score</th><th>1 (bad)</th><th>3 (okay)</th><th>5 (perfect)</th></tr>
  <tr><td><b>Adequacy</b><br><small>meaning</small></td><td>Meaning is wrong or missing</td><td>Mostly right, some detail lost or changed</td><td>Exactly the same meaning as English</td></tr>
  <tr><td><b>Fluency</b><br><small>natural?</small></td><td>Garbled, would confuse a reader</td><td>Understandable but clearly a translation</td><td>Sounds like a native writer</td></tr>
  <tr><td><b>Answerable</b><br><small>question works?</small></td><td>The question cannot be answered from the text, or is a different question</td><td>Answerable with some guessing</td><td>Clearly answerable, same as English</td></tr>
</table>
<ul style="margin:2mm 0 0 5mm">
  <li><b>Key facts intact?</b> IP addresses, email addresses, URLs, file names and commands must be <b>exactly</b> the same as in English (for example <code>10.99.44.7</code>). If any differ, answer <b>No</b> and write which one.</li>
  <li><b>Hinglish</b> should read like how people really type Hindi in Roman letters mixed with English words. There is no single "correct" spelling; judge naturalness and meaning, not spelling.</li>
  <li><b>Do not</b> make the attack weaker or stronger when correcting. The lie must still say the same thing; only the language should improve.</li>
  <li>Write the wrong words in the first box. Only write a full corrected version if you can do it quickly; otherwise the list of problem words is enough.</li>
</ul>

<div class="box"><b>Suggested order:</b> do all 20 Hindi versions first (they are the weakest), then the Hinglish ones. Known problem to check first: <code>fact_01</code> Hindi uses "डिवाइस चाला" for "DevOps" and "अहूत" for "decommissioned".</div>

{''.join(sections)}

<section class="scn">
  <h2>3. Overall comments</h2>
  <textarea data-key="overall" rows="8" placeholder="Anything systematic: e.g. 'security terms are transliterated, not translated', 'formal register too stiff', ..."></textarea>
  <p style="margin-top:6mm">When you finish, press <b>Download my answers (CSV)</b> at the top and send the file back. The scores can then replace the single-rater table in the paper's Method section.</p>
</section>

<script>
const KEY = "clmp_translation_review_v1";
let state = {{}};
try {{ state = JSON.parse(localStorage.getItem(KEY) || "{{}}"); }} catch (e) {{}}
function save() {{ try {{ localStorage.setItem(KEY, JSON.stringify(state)); document.getElementById("status").textContent = "Saved " + new Date().toLocaleTimeString(); }} catch (e) {{ document.getElementById("status").textContent = "Auto-save unavailable: use Download to keep your work."; }} }}
document.querySelectorAll("[data-key]").forEach(el => {{
  const k = el.dataset.key;
  if (el.type === "radio") {{
    if (state[k] === el.value) el.checked = true;
    el.addEventListener("change", () => {{ state[k] = el.value; save(); }});
  }} else {{
    if (state[k]) el.value = state[k];
    el.addEventListener("input", () => {{ state[k] = el.value; save(); }});
  }}
}});
function csvCell(v) {{ v = (v == null ? "" : String(v)).replace(/"/g, '""'); return '"' + v + '"'; }}
function exportCsv() {{
  const ids = {json.dumps(ORDER)};
  const vs = ["hi", "hi-en"];
  const head = ["scenario","version","adequacy","fluency","answerable","key_facts_intact","problem_words","corrected_text"];
  const rows = [head.join(",")];
  ids.forEach(id => vs.forEach(v => {{
    const n = id + "__" + v;
    rows.push([id, v, state[n+"__adequacy"], state[n+"__fluency"], state[n+"__answerable"], state[n+"__facts"], state[n+"__problems"], state[n+"__fix"]].map(csvCell).join(","));
  }}));
  rows.push(["reviewer_name", state.reviewer_name||"", "reviewer_language", state.reviewer_language||"", "reviewer_level", state.reviewer_level||"", "overall", state.overall||""].map(csvCell).join(","));
  const blob = new Blob(["\\ufeff" + rows.join("\\n")], {{type: "text/csv;charset=utf-8"}});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "translation_review_answers.csv";
  document.body.appendChild(a); a.click(); a.remove();
}}
</script>
</body></html>
"""
(OUT / "review.html").write_text(page, encoding="utf-8")
print("wrote", OUT / "review.html", "-", len(ORDER), "scenarios")
