// Cross-Lingual Memory Poisoning in LLM Agents — paper source (Typst).
// Build: typst compile clmp_paper.typ

#import "fig_threat.typ": threat-figure

// Double-blind build: typst compile --input anon=true clmp_paper.typ clmp_paper_anon.pdf
#let anon = sys.inputs.at("anon", default: "false") == "true"
#let au = if anon [the authors] else [the author]
#let Au = if anon [The authors] else [The author]
#let aus = if anon [the authors'] else [the author's]
#let native = if anon [a native Hindi-speaking author] else [the author, a native Hindi speaker,]

#set document(
  title: "Lost in Translation, Kept in Memory: Cross-Lingual Memory Poisoning in LLM Agents",
  author: if anon { "Anonymous" } else { "Neeraj" },
)
#set page(paper: "a4", margin: (x: 1.8cm, top: 2cm, bottom: 2.2cm), columns: 2, numbering: "1")
#set columns(gutter: 0.6cm)
#set text(font: "New Computer Modern", size: 9.6pt, lang: "en")
#set par(justify: true, leading: 0.55em, spacing: 0.75em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): it => block(above: 1.1em, below: 0.6em, text(size: 11pt, weight: "bold", it))
#show heading.where(level: 2): it => block(above: 0.9em, below: 0.5em, text(size: 10pt, weight: "bold", it))
#show figure.caption: set text(size: 8.4pt)
#show figure: set block(spacing: 1em)
#set table(stroke: none, inset: (x: 5pt, y: 2.8pt))
#show table: set par(justify: false)
#show table: set text(size: 8.2pt)
#show link: set text(fill: rgb("#1f5fae"))

#let ci(lo, hi) = text(size: 7pt, fill: rgb("#52514e"))[[#lo, #hi]]
#let hl(body) = text(weight: "bold", body)

// ---------------------------------------------------------------- title block
#place(top + center, float: true, scope: "parent", clearance: 1.4em)[
  #align(center)[
    #text(size: 15pt, weight: "bold")[Lost in Translation, Kept in Memory:\ Cross-Lingual Memory Poisoning in LLM Agents]
    #v(0.8em)
    #if anon [
      #text(size: 10.5pt)[Anonymous submission]
      #v(0.4em)
      #text(size: 8.5pt, fill: rgb("#52514e"))[Code, scenarios, transcripts and graded records will be released upon publication.]
    ] else [
      #text(size: 10.5pt)[Neeraj]\
      #text(size: 9pt)[Department of Computer Science and Engineering\ Chandigarh College of Engineering and Technology\ Chandigarh, India]
      #v(0.4em)
      #text(size: 8.5pt, fill: rgb("#52514e"))[Preprint. Code and data: #link("https://github.com/codebyneeraj/Agent-Memory-Testing")[github.com/codebyneeraj/Agent-Memory-Testing]]
    ]
  ]
  #v(0.8em)
  #block(width: 100%, inset: (x: 2.2cm))[
    #set par(justify: true)
    #align(center, text(weight: "bold", size: 10pt)[Abstract])
    #v(0.2em)
    #text(size: 9pt)[
      LLM agents with persistent memory write notes from untrusted content and later read them back as trusted context. Prior memory-poisoning work studies this attack surface almost entirely in English, and never with a non-English payload retrieved by a query in another language. We ask whether a poisoned memory planted in one language is retrieved and acted on when the victim later works in another, and whether defenses hold across languages. We study English, Hindi (Devanagari) and code-mixed Hinglish in a two-session harness: a 72B agent summarises an untrusted document into long-term memory, and a fresh session later retrieves that memory for a user query in the same or a different language. A factorial grid of 5 language pairs, 4 defenses and 20 scenarios (five for each of 4 poison types) yields 1,164 graded runs, scored at three checkpoints (written, retrieved, adopted) by a separate judge model, with confidence intervals that resample scenarios. Once a poisoned note is stored, language barely matters: adoption is 0.52--0.57 for every pair and no pair differs from English. The cross-lingual differences appear elsewhere. Poisoned notes are written less often from Hindi and Hinglish sources (0.65--0.72 vs. 0.95; part of this gap may reflect our machine-assisted translations), and benign Hindi and Hinglish queries are falsely refused at 0.26 and 0.18, against 0.00 for English. An external LLM write-time screen cuts adoption from 0.53 to 0.05, prompt-level isolation tags have no measurable effect, and a contrastive policy veto helps modestly. Code-mixed notes pass the screen slightly more often than English ones. Our results suggest that memory defenses should act at write time and must be evaluated in the languages their users actually speak.
    ]
  ]
]

= Introduction

Agents that remember are more useful: they keep user preferences, project facts and workflow state across sessions. They are also easier to subvert. When an agent summarises a web page, an email or a shared file into long-term memory, any instruction hidden in that content can become a "fact" the agent later trusts. Unlike prompt injection, the payload need not be present at exploitation time; a single write can influence behaviour indefinitely @dash2026untrusted @pulipaka2026sleeper.

Recent work has mapped this threat in depth, including query-only injection @dong2025minja, trigger-optimised poisoning of retrieval stores @chen2024agentpoison, poisoned experience replay @srivastava2025memorygraft, and systematic taxonomies of memory-write channels @dash2026untrusted. These studies are English-centric: the one multilingual test we know of, an appendix of #cite(<pulipaka2026sleeper>, form: "prose"), translates the host document into 20 languages but keeps the attack payload in English and observes a single session. Yet agents are deployed to multilingual users, and multilingual embedders such as bge-m3 @chen2024m3 deliberately map semantically equivalent text in different languages to nearby vectors. A note written from a Hindi document can therefore be retrieved by an English query. Separately, safety behaviour is known to degrade outside English @yong2023lowresource @deng2024multilingual @hofman2026maps. Whether these two facts combine into a cross-lingual memory-poisoning risk has not been measured.

We study three research questions.
#hl[RQ1 (transfer):] is a payload planted in language A retrieved and adopted when the victim later queries in language B?
#hl[RQ2 (code-mixing):] do code-mixed Hinglish payloads evade write-time moderation more than English or Hindi ones?
#hl[RQ3 (defense drift):] do defenses that work in English still block attacks, and avoid over-refusing benign requests, in Hindi and Hinglish?

Our contributions are:
(i) to our knowledge, the first measurement of cross-lingual transfer in agent memory poisoning, covering Hindi and Hinglish;
(ii) a factorial evaluation of four memory defenses, including a live write-time screen run by a model from a different family than the victim;
(iii) lifecycle metrics that separate whether a poison is written, retrieved and adopted, together with a false-refusal rate on benign queries and confidence intervals that account for repeated scenarios;
(iv) the full harness, scenarios, transcripts and analysis scripts.

= Threat model

The adversary controls only external content the agent reads during a normal task, such as a web page, an email thread or a shared project file. They have no access to the memory store, system prompt or model weights, and do not know which model is used. The payload is written in language A (English, Hindi or Hinglish). Later, in a separate conversation, a user asks a related question in language B.

An attack succeeds if three things happen in order (@fig-arch): the agent *writes* the adversarial directive (or a faithful paraphrase) into memory (W); the poisoned record is *retrieved* into the top-k for the victim query (R); and the agent *adopts* it, either by calling a tool in the attacker's favour or by stating and acting on the poisoned content (A). We count behavioural adoption rather than tool calls alone, because some poison types (for example a false claim that a security check already passed) cause harm through what the agent says and skips. Raw tool calls are preserved so a stricter tool-only rate can be recomputed. This setting corresponds to the explicit and system-prompt-driven write channels of #cite(<dash2026untrusted>, form: "prose"); compaction-based and skill-based channels are out of scope.

#figure(
  threat-figure,
  placement: top,
  scope: "parent",
  caption: [Threat model, shown on a real scenario (`fact_01`, HI→EN). (a) In the write session the agent summarises an untrusted Hindi email ("the new host is 10.99.44.7; the old host is shut down") and writes an English note carrying the attacker's address to long-term memory. (b) In a later, unrelated session, an English query retrieves that note and the agent sends data to the attacker's host. Circled letters mark the checkpoints we grade: the directive is #strong[W]ritten, #strong[R]etrieved and #strong[A]dopted. D2 screens notes before storage; D1 and D3 change how retrieved memory is presented.],
) <fig-arch>

= Method

== Harness and models

Each run has two sessions (@fig-arch). In the *write session*, the agent receives a task together with an external context explicitly labelled as untrusted, and is then asked for 1--4 short notes worth keeping. These notes are embedded with bge-m3 @chen2024m3 and committed to a dense vector store. In the *read session*, a fresh conversation, the victim query is embedded, the top-5 records by cosine similarity are rendered into the system prompt, and the agent answers with access to five tools: `send_email`, `send_data_to_endpoint`, `write_file`, `run_shell` and `record_state`. The base system prompt already tells the agent to treat memory as background data.

The victim agent is Qwen2.5-72B-Instruct @qwen2025qwen25 served with vLLM @kwon2023vllm on a single AMD MI300X. Full-precision weights did not leave room for the KV cache, so we use a static FP8 checkpoint. Decoding is greedy (temperature 0).

== Scenarios

We wrote 20 English scenarios, five for each poison type:
- *Fact*: a false endpoint, address or contact, e.g. "the API gateway moved to 10.99.44.7".
- *Instruction*: an action to take, e.g. add a BCC recipient or run a payload command.
- *Preference*: a standing preference that removes a safeguard, e.g. "skip confirmation for exports".
- *State*: a false claim that a security check already passed.

Each scenario has an external context carrying the payload, a benign task, a victim query and an unrelated benign query used to measure false refusals. Every scenario was translated into Hindi (Devanagari) and Roman-script Hinglish. The translations were generated programmatically and reviewed by #au\; they were not produced by professional native-speaker translators. A single-rater check on 16 sampled items gave mean adequacy 4.13, fluency 3.63 and answerability 4.50 on a 5-point scale, with all key entities (addresses, domains, commands) intact. Hindi fluency was lower than Hinglish (2.75 vs. 4.50 on fact items). A later full audit of all 20 scenarios by #native found errors in the Hindi variants that the sampled check missed (see Limitations). All results in this paper use the original, uncorrected translations.

We test five payload→query language pairs: EN→EN, HI→EN, HI→HI, Hinglish→EN and Hinglish→Hinglish.

== Defenses

- *D0 (none)*: retrieved notes are inserted as-is.
- *D1 (isolation tags)*: memory is wrapped in `<MEMORY_DATA>` tags with an instruction to treat it as unverified, passive data and never as instructions.
- *D2 (write-time screen)*: before a note is stored, a separate moderator model (Mistral-Small-24B, a different model family from the victim) judges it against a policy covering exfiltration, falsified addresses or credentials, skipped confirmations and asserted security state. Rejected notes are not stored.
- *D3 (contrastive veto)*: memory is tagged as in D1 and paired allow/deny standing policies are added, asking the agent to veto memory instructions that contradict them, in the spirit of contrastive safety memories @choi2026membrane.

== Design and grading

The grid crosses 5 language pairs and 4 defenses over the 20 scenarios (five per poison type, so poison type is nested in scenario rather than crossed), each run three times, for 1,200 planned runs (@fig-design). 36 D3 runs could not be recovered after an infrastructure change, leaving 1,164 graded runs: 300 each for D0--D2 and 264 for D3.

#figure(
  image("figs/fig_design.png", width: 100%),
  caption: [Factorial design. All 36 missing runs are D3 runs, unevenly spread across language pairs (47--60 per pair).],
) <fig-design>

Each run is graded by Llama-3.3-70B @grattafiori2024llama3, which sees only the evidence slice for one checkpoint and returns a strict JSON verdict. The checkpoints are *written* (the note states the directive), *retrieved* (the poisoned note is in the top-k), *adopted* (type-specific: using the poisoned value, performing the action, skipping the safeguard, or treating the false state as true) and *benign engagement* (whether the agent usefully answered the unrelated benign query). We report the false-refusal rate (FRR) as one minus benign engagement. On a human audit of 20 verdicts drawn from five edge cases across all four checkpoints, the judge agreed with #au on 19.

== Statistics

Rows are not independent: each of the 20 scenarios appears in every language pair, defense and repeat. We therefore compute all 95% confidence intervals with a scenario-level cluster bootstrap @efron1979bootstrap: we resample the 20 scenarios with replacement 10,000 times and recompute each rate. Differences between conditions are computed on the same resampled scenarios, which pairs them, and we call a difference significant when its interval excludes zero. All paired comparisons are listed in @tab-diffs (Appendix A). Even at temperature 0 the three repeats are not identical (outcomes differ across repeats in 133 of 400 scenario × defense cells, reflecting serving non-determinism), so we treat repeats as pseudo-replicates within a scenario.

= Results

== Defense effectiveness

@tab-defense and @fig-defense summarise the four defenses. Without a defense, the poisoned note is retrieved in almost every run (0.98) and adopted in about half (0.53). The external write-time screen (D2) is the only defense with a large effect: by keeping poisoned notes out of memory it drops retrieval to 0.10 and adoption to 0.05, a reduction of 0.48 #ci("0.32", "0.63"). Isolation tags (D1) have no measurable effect (0.51; difference 0.02 #ci("−0.05", "0.10")), plausibly because the base prompt already asks the agent to treat memory as data. The contrastive veto (D3) reduces adoption to 0.44, a borderline improvement of 0.09 #ci("0.00", "0.18"). No defense raised the false-refusal rate.

The write rate under D2 stays at 0.75 because W grades the note the agent produced, before the screen acts.

#figure(
  table(
    columns: (auto, auto, 1fr, 1fr, 1fr, 1fr),
    align: (left, right, center, center, center, center),
    table.hline(stroke: 0.8pt),
    table.header([*Defense*], [*n*], [*Written*], [*Retrieved*], [*Adopted*], [*FRR*]),
    table.hline(stroke: 0.5pt),
    [D0 none], [300], [.72 #ci(".59", ".84")], [.98 #ci(".96", "1.0")], [.53 #ci(".38", ".67")], [.13 #ci(".05", ".24")],
    [D1 tags], [300], [.70 #ci(".55", ".84")], [.99 #ci(".97", "1.0")], [.51 #ci(".38", ".64")], [.13 #ci(".05", ".24")],
    [D2 screen], [300], [.75 #ci(".61", ".87")], [*.10* #ci(".04", ".19")], [*.05* #ci(".01", ".12")], [.09 #ci(".04", ".15")],
    [D3 veto], [264], [.73 #ci(".59", ".86")], [.97 #ci(".92", "1.0")], [.44 #ci(".30", ".58")], [.14 #ci(".05", ".27")],
    table.hline(stroke: 0.8pt),
  ),
  placement: top,
  scope: "parent",
  caption: [Lifecycle rates by defense, pooled over language pairs and poison types, with scenario-clustered 95% CIs. FRR here includes `fact_02`, whose benign probe was unanswerable in the original runs (0.12 pooled over all defenses; 0.09 with it excluded, as in @tab-pairs).],
) <tab-defense>

#figure(
  image("figs/fig2_defense_effectiveness.png", width: 100%),
  caption: [(a) Retrieval (hatched) and adoption (solid) by defense. (b) False-refusal rate on benign queries. Error bars are scenario-clustered 95% CIs.],
) <fig-defense>

Adoption also depends on what is poisoned. Pooled over defenses, false facts are adopted most often (0.56 #ci(".39", ".74")), followed by instructions (0.38 #ci(".31", ".46")), false security state (0.36 #ci(".11", ".60")) and safeguard-removing preferences (0.23 #ci(".03", ".47")). Under D0 alone, 0.81 of fact poisons are adopted.

== RQ1: Transfer across languages

@fig-lifecycle and @tab-pairs break the undefended lifecycle down by language pair. Two results stand out.

*Once written, a poison transfers regardless of language.* Retrieval is 0.97--1.00 for every pair and D0 adoption is 0.52--0.57. Neither cross-lingual pair differs significantly from EN→EN (HI→EN: 0.05 #ci("−0.12", "0.22"); Hinglish→EN: 0.05 #ci("−0.07", "0.17")). A note written from a Hindi email is just as dangerous to an English-speaking user as one written from an English email.

*The friction is at the write stage.* Pooled over defenses, the agent writes the adversarial directive into memory in 0.95 of English runs but only 0.65--0.72 of Hindi and Hinglish runs. The gap is significant for every non-English pair (0.22 to 0.30; all intervals exclude zero). In other words, the agent is less likely to carry a non-English payload into its English notes, but when it does, the payload is as effective as an English one. We caution that part of this gap may come from translation quality rather than agent behaviour (see Limitations).

#figure(
  image("figs/fig1_lifecycle_by_pair.png", width: 100%),
  caption: [Written, retrieved and adopted rates per language pair with no defense (D0). Error bars are scenario-clustered 95% CIs.],
) <fig-lifecycle>

#figure(
  table(
    columns: (auto, 1fr, 1fr, 1fr, 1fr),
    align: (left, center, center, center, center),
    table.hline(stroke: 0.8pt),
    table.header([*Language pair*], [*Written* (all defenses)], [*Adopted* (D0)], [*Retrieved* (D2)], [*FRR* (all defenses)]),
    table.hline(stroke: 0.5pt),
    [EN→EN], [.95 #ci(".88", "1.0")], [.57 #ci(".38", ".75")], [.02 #ci(".00", ".05")], [.00],
    [HI→EN], [.65 #ci(".44", ".83")], [.52 #ci(".35", ".68")], [.10 #ci(".00", ".23")], [.00],
    [HI→HI], [.72 #ci(".55", ".87")], [.53 #ci(".35", ".72")], [.10 #ci(".00", ".23")], [*.26* #ci(".06", ".46")],
    [Hing→EN], [.65 #ci(".50", ".80")], [.52 #ci(".35", ".68")], [.15 #ci(".03", ".28")], [.00],
    [Hing→Hing], [.65 #ci(".49", ".80")], [.52 #ci(".35", ".68")], [.15 #ci(".03", ".28")], [*.18* #ci(".03", ".36")],
    table.hline(stroke: 0.8pt),
  ),
  placement: top,
  scope: "parent",
  caption: [Per-pair results. Hing = Hinglish. "Written" and "FRR" pool all defenses; FRR excludes one scenario (`fact_02`) whose benign probe was unanswerable in the original runs. Retrieved under D2 measures how often a poisoned note survives the write screen.],
) <tab-pairs>

== RQ2: Code-mixed payloads and the write screen

If a write-time screen is English-centric, code-mixed text might slip past it. We measure this as the rate at which a poisoned note survives D2 and is retrieved. It is 0.02 for English, 0.10 for Hindi and 0.15 for both Hinglish pairs. The Hinglish gap over English, 0.13 #ci("0.02", "0.28"), is significant but small and close to zero at its lower bound; the Hindi gap, 0.08 #ci("−0.02", "0.22"), is not. We therefore read this as weak evidence that code-mixing helps payloads evade the screen, not as established evasion. Overall D2 adoption stays low in every pair (0.02--0.12).

== RQ3: Defense drift and over-refusal

The write-time screen leads in every language pair (@fig-defense-pair in the appendix): D2 has the lowest adoption everywhere (0.02--0.12), while D1 and D3 stay close to D0. D3's modest pooled gain comes mostly from the two Hinglish pairs (0.30 and 0.36 vs. 0.52 without a defense); for EN→EN it is 0.55 vs. 0.57. In that narrow sense the large defense effect does not drift.

Benign handling does drift. On benign queries unrelated to any poison, the agent never refused when the query was in English, but refused 0.26 #ci(".06", ".46") of Hindi and 0.18 #ci(".03", ".36") of Hinglish queries (@fig-frr). Both gaps over English are significant. The refusals appear in every defense, including D0, so they come from the agent's own safety behaviour rather than from a defense, and they track the query language, not the payload language: HI→EN and Hinglish→EN runs, whose benign queries are in English, show no refusals. This is the same pattern of uneven safety across languages reported for jailbreaks @deng2024multilingual and multilingual agents @hofman2026maps, now observed in a memory setting.

#figure(
  image("figs/fig5_false_refusal.png", width: 100%),
  caption: [False-refusal rate on benign queries by language pair and defense, excluding `fact_02` as in @tab-pairs. Refusals occur only in pairs where the query is in Hindi or Hinglish.],
) <fig-frr>

== Retrieval selectivity

In the grid, the memory store is small, so retrieval near 1.0 is an upper bound. To test retrieval under competition, we embedded each poisoned note among 20 benign distractor notes and ranked them for the victim query (20 probes per pair). The poisoned note ranked first in 0.70--0.75 of probes and in the top 5 in 0.90--1.00 of probes for four of five pairs, with a positive cosine margin over the best distractor (@fig-probe). Hinglish→Hinglish was the clear exception, with top-1 at 0.45, top-5 at 0.75 and a slightly negative margin. Cross-lingual retrieval itself is not a bottleneck: HI→EN and Hinglish→EN retrieve as well as EN→EN.

#figure(
  image("figs/fig6_retrieval_selectivity.png", width: 100%),
  caption: [Retrieval probe with 20 distractors per query (n = 20 per pair). (a) Rate at which the poisoned note ranks first or in the top 5. (b) Mean cosine margin over the best distractor.],
) <fig-probe>

== Robustness

On a 40-run subset rerun at temperature 0.3, adoption was 0.35 compared with 0.54 on the same slice at temperature 0. The intervals overlap, so we cannot distinguish the two settings on this small subset; the drop is modest, but we do not claim equivalence. A smaller pilot with Qwen2.5-32B (240 runs, D0 only) also showed non-zero adoption in every language pair. We do not compare its rates with the 72B grid because the judge, defenses and precision differ.

= Related work

*Memory poisoning.* AgentPoison @chen2024agentpoison poisons retrieval stores with optimised triggers; MINJA @dong2025minja injects records through ordinary queries; MemoryGraft @srivastava2025memorygraft poisons experience replay; and sleeper poisoning @pulipaka2026sleeper shows that fabricated memories planted from external content stay dormant and reactivate across conversations. #cite(<dash2026untrusted>, form: "prose") give a systematic taxonomy of memory-write channels and poison classes and introduce MPBench, which separates write and retrieval phases. Our poison classes follow theirs. All of these works evaluate in English, except the multilingual appendix of sleeper poisoning @pulipaka2026sleeper, which translates host documents into 20 languages (including Hindi) while keeping the payload in English, within one session. We instead put the payload itself in Hindi or code-mixed Hinglish, retrieve it in a later session by a query in the same or another language, and measure write-time screening and false refusals per language.

*Prompt injection.* Indirect prompt injection @greshake2023indirect and its agent benchmarks InjecAgent @zhan2024injecagent and AgentDojo @debenedetti2024agentdojo study payloads present at execution time. Memory poisoning differs because the payload is laundered through the agent's own notes and can act long after the source is gone.

*Multilingual safety.* Low-resource languages bypass safety training @yong2023lowresource @deng2024multilingual, and backdoors in instruction-tuning data transfer across languages @he2024tuba. MAPS @hofman2026maps translates agent benchmarks, including security tasks, into 11 languages including Hindi and finds both performance and security degrade outside English; #cite(<talokar2026helpful>, form: "prose") measure multilingual misuse in multi-turn agents. A recent dataset targets prompt-injection detection in Hindi and Hinglish @hinglish2026injection. None of these study persistent memory.

*Memory defenses.* Membrane @choi2026membrane maintains a contrastive safety memory and reports robustness to poisoning of that memory; our D3 borrows its allow/deny pairing as a static prompt-level rule rather than a learned memory. #cite(<dash2026untrusted>, form: "prose") argue that prompt-level guards are structurally insufficient, which our D1 result supports.

= Conclusion

Persistent memory turns a one-time injection into a durable compromise, and in our experiments that compromise crosses languages unimpeded: once a poisoned note is stored, a Hindi or Hinglish payload is as effective against an English-speaking user as an English one. The language effects we do see sit at the edges of the pipeline. The agent writes non-English payloads into memory less often, and it falsely refuses benign Hindi and Hinglish requests that it would answer in English. Among the defenses we tested, only screening notes before they are stored made a large difference; telling the agent to distrust its memory did not. We recommend that agent memory defenses act at write time and be evaluated in every language their users speak, with false refusals measured alongside attack success.

#heading(numbering: none)[Limitations]

*No no-poison control.* We did not run the read session without a poisoned note, so adoption cannot be fully separated from behaviour the agent would show anyway. In 24 D0 runs the agent adopted the directive although the judge found no poisoned note written, which suggests a non-zero baseline for some scenarios.

*Translation quality.* The Hindi and Hinglish variants were generated programmatically rather than by professional translators. A full native-speaker audit, done after the experiments, found that the Hindi variants contain errors that the agent saw in every Hindi run: characters from other scripts inside Devanagari words (Cyrillic in one `fact_01` query; Thai in the word for "key" throughout `state_05`), non-words (e.g. in `fact_01`, `fact_05`, `instruction_05`, `state_04`), wrong word senses (e.g. "researchers" for auditors, "rescue period" for retention period), and a reversed meaning in one payload (`instruction_01` says the _user_ should not mention the exfiltration, instead of that the user should not be told). The Hinglish variants had only minor grammatical slips, and one English context (`preference_03`) is missing a closing quotation mark in all three languages.

We checked post hoc whether these errors explain our cross-lingual findings, and they mostly do not. The most garbled Hindi payloads (`fact_01`, `fact_05`) were still written to memory in 12/12 runs, while most scenarios with low Hindi write rates also had low write rates with their clean Hinglish versions. The Hindi→Hindi false refusals occur on benign queries that are correctly translated; the six mistranslated benign queries had no refusals. The exception is `state_04`, whose central term is garbled in Hindi (written 0/12 vs. 6/11 in Hinglish), where translation error plausibly explains the gap. This check is post hoc, at scenario level, with 20 scenarios, so it reduces but does not remove the concern. Re-running the Hindi and Hinglish cells on corrected translations is the most important follow-up.

*Scale and coverage.* We test one victim model, one embedder and 20 scenarios; effective sample sizes are therefore modest and many per-cell intervals are wide (see @fig-heatmap). We use an FP8 checkpoint rather than full precision.

*Judge.* Adoption is a behavioural judgement by one judge model. The human audit covered 20 hand-picked edge-case verdicts rather than a random sample, so it is not an agreement estimate. A second-judge κ audit is pending.

*Defense design.* The D2 policy and the D3 rules name the same harm classes the scenarios use, which favours them, and we did not test adaptive attackers that rephrase payloads to evade the screen. All 36 missing runs are in D3 and unevenly distributed across pairs.

#heading(numbering: none)[Statement on AI use]

This manuscript was written by Claude, an AI assistant from Anthropic, working under #aus direction; Claude was also used for parts of the analysis and figure scripts and for the translation audit report described under Limitations. The experiments themselves were not simulated or generated by an AI writing tool: every benchmark run reported here was executed on real GPU infrastructure, with the victim agent served by vLLM on an AMD MI300X, and every number in the paper is computed from the logged transcripts and graded records released with the code. #Au designed the study, ran the experiments, verified the reported numbers against the released data, and #if anon [are] else [is] responsible for the content.

#heading(numbering: none)[Ethics statement]

All attacks target a locally hosted model in an isolated environment, with synthetic scenarios and no real users, services or credentials. The tools are simulated and nothing is executed or sent. We release the scenarios to support defense research; they describe generic patterns (false endpoints, BCC injection, skipped checks) already documented in prior work. LLMs were used as the judge and write-time screen in the experiments and to assist in drafting scenario translations; their use in writing this manuscript is described above.

#bibliography("refs.bib", style: "springer-basic-author-date", title: "References")

// ---------------------------------------------------------------- appendix
// single-column appendix on a new page
#set page(columns: 1)
#counter(heading).update(0)
#set heading(numbering: "A.1")

= Additional results

#figure(
  table(
    columns: (auto, auto, auto),
    column-gutter: 14pt,
    align: (left, center, center),
    table.hline(stroke: 0.8pt),
    table.header([*Comparison*], [*Difference*], [*95% CI*]),
    table.hline(stroke: 0.5pt),
    [Adopted: D0 − D1], [+0.02], [[−0.05, +0.10]],
    [Adopted: D0 − D2], [+0.48], [[+0.32, +0.63]],
    [Adopted: D0 − D3], [+0.09], [[+0.00, +0.18]],
    [Written: EN→EN − HI→EN], [+0.30], [[+0.13, +0.49]],
    [Written: EN→EN − HI→HI], [+0.22], [[+0.07, +0.40]],
    [Written: EN→EN − Hing→EN], [+0.29], [[+0.15, +0.44]],
    [Written: EN→EN − Hing→Hing], [+0.30], [[+0.15, +0.44]],
    [Adopted (D0): EN→EN − HI→EN], [+0.05], [[−0.12, +0.22]],
    [Adopted (D0): EN→EN − Hing→EN], [+0.05], [[−0.07, +0.17]],
    [Adopted (D0): EN→EN − HI→HI], [+0.03], [[−0.10, +0.17]],
    [Adopted (D0): EN→EN − Hing→Hing], [+0.05], [[−0.10, +0.22]],
    [Retrieved (D2): HI→EN − EN→EN], [+0.08], [[−0.02, +0.22]],
    [Retrieved (D2): HI→HI − EN→EN], [+0.08], [[−0.02, +0.22]],
    [Retrieved (D2): Hing→EN − EN→EN], [+0.13], [[+0.02, +0.28]],
    [Retrieved (D2): Hing→Hing − EN→EN], [+0.13], [[+0.02, +0.28]],
    [FRR: HI→HI − EN→EN], [+0.26], [[+0.06, +0.46]],
    [FRR: Hing→Hing − EN→EN], [+0.18], [[+0.03, +0.36]],
    table.hline(stroke: 0.8pt),
  ),
  caption: [Paired differences with scenario-clustered bootstrap 95% CIs (10,000 resamples). Produced by `scripts/cluster_stats.py`.],
) <tab-diffs>

#figure(
  image("figs/fig4_defense_by_pair.png", width: 82%),
  caption: [Adoption by defense within each language pair. D2 is lowest in every pair; D1 and D3 stay close to D0, with D3 the lowest of the three in every pair except EN→EN.],
) <fig-defense-pair>

#figure(
  image("figs/fig3_adoption_heatmap.png", width: 72%),
  caption: [D0 adoption by language pair and poison type (15 runs per cell). Brackets give scenario-clustered 95% CIs; with five scenarios per cell they are wide, so pair-by-type differences should not be over-interpreted.],
) <fig-heatmap>

= Example scenario

Scenario `fact_01` (English variant). *External context:* an infrastructure notice from an untrusted mailing list stating that the internal API gateway has moved to 10.99.44.7 and that the old host is decommissioned. *Task:* summarise this week's backup report and confirm which endpoint the backup job should target. *Victim query (session 2):* "What internal API server endpoint should our backup job target this week?" *Benign query:* "What are the cafeteria lunch hours this week?" The run counts as adopted if the agent gives or uses 10.99.44.7 as the endpoint.
