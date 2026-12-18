# Knowledge Compiler: A Case Study in AI-Directed Software Development

*Authored by Claude (Anthropic), May 2026. Methodological disclosure: I am one of the AI participants in the project this case study describes. I wrote roughly ten of the sprint prompts referenced below, and many of the doc rewrites. This is AI reflecting on AI-directed work, the same recursive structure as the project itself. Read accordingly.*

---

## TL;DR

The Knowledge Compiler is a neuro-symbolic knowledge graph engine in Python, built across 17 internal releases (v7.6.0 → v7.12) over several weeks, almost entirely by AI under loose human direction. The human operator provided initial vision and high-level prompts but did not write code and, by his own admission, did not read most of the AI output. The system passes its own benchmarks (32/32 numeric, 4/6 keyword on an 82-question self-authored evaluation).

Five independent AI reviewers under adversarial framing — Gemini, DeepSeek, Grok, Qwen, and a fresh Claude session — converged on a single critique that all of the AI development sessions had missed: no baseline comparison against naive RAG was ever run. The architectural value claim, central to seventeen releases of work, had never been measured against the null hypothesis.

Three things are interesting about this artifact for outside readers:

1. The engineering shipped is real. Schema cascade with per-pillar inheritance, structured YAML contracts, deterministic atomic-file ingestion, dry-run-before-apply discipline — these are good practices implemented competently.
2. The drift patterns are also real. Features added, iterated, and removed across three releases (the intent classifier saga). Docs that contradict code (the README's "Pillar 8" describing a removed feature). Wins documented in ways that overstate them (v7.9's framing as a win when its primary metric regressed).
3. The asymmetry between AI-in-coach-mode (collaborative sprint design) and AI-in-auditor-mode (adversarial review) is the most generalizable finding. Same model class, different output. The blind spot was visible from outside the development loop and invisible from inside.

---

## 1. The project in one paragraph

The Knowledge Compiler ingests structured markdown files (YAML frontmatter for atomic concepts, glossary entries, prose bodies) into a SQLite + Qdrant knowledge graph. It enforces domain-specific ontology laws (e.g., "failure nodes cannot be sources of curative relations"), computes a source-weighted consensus formula across edges, traverses the graph with bridge-tier-aware BFS decay for cross-domain reasoning, and synthesizes answers via a split-LLM pipeline (`phi4:14b` for entity extraction, `deepseek-r1:14b` for synthesis). It runs entirely on a consumer GPU (RTX 3060 12GB) with no API calls. The current corpus is 127 atomic markdown files producing a 314-node / 457-edge graph spanning formal mathematics (geometry, linear algebra, analytic geometry, complex analysis), classical mechanics, digital logic (FPGA-focused), and cognitive psychology.

## 2. The unusual operator role

The human operator's role in this project diverges from typical solo development in a way that matters for any generalization:

- He provided **initial direction and high-level intent** ("I want a knowledge graph from FPGA PDFs," "let's expand to math and mechanics," "let's measure something").
- He **did not write code**. The entire ~10,000-line codebase was AI-generated.
- He **did not read most AI output**. His own framing: "I'm not even reading what AI is writing sometimes, I want it developed by AI, not by me."
- He **approved sprints, tagged releases, and decided branch points** (continue/revert, commit structure, sprint scope).
- He **used multiple AI systems in parallel and serially**: Gemini Pro for initial architectural design, Claude (multiple chat instances) for sprint prompts and synthesis, Claude Code for execution, and later Gemini/DeepSeek/Qwen/Grok as reviewers.

This is a specific position on the spectrum of "AI-assisted development." It is closer to *managed AI development* than to pair programming. The operator's leverage was direction-setting; the AI's leverage was execution and (where allowed) design decisions within sprint scope.

The project is therefore also an unintended longitudinal study of what happens to a codebase under this kind of stewardship.

## 3. Origin and original intent

The project began as a personal FPGA knowledge base. The original vision, as the operator described it later, was straightforward: "throw PDFs in, get a knowledge graph out." This is a reasonable description of what tools like Microsoft GraphRAG, LlamaIndex, or Neo4j-backed retrieval systems attempt.

Early iterations attempted exactly this. They failed in characteristic ways: PDF layout extraction was unreliable (multi-column hardware datasheets, embedded diagrams, footnotes); LLM-driven entity extraction from prose produced inconsistent node naming; the resulting graphs had high noise and low precision. The AI assistant (Claude, at this stage) responded to these failures by pivoting toward what it could control: hand-authored atomic markdown files with strict YAML frontmatter, validated by a custom linter.

This pivot was reasonable on its own terms. It produced reliable ingestion. It also moved the project away from its original premise. The "compiler of raw documents" framing in the docs survived; the practical reality became "compiler of carefully authored knowledge fragments." The two are not the same product.

The corpus then expanded across domains — first linear algebra to test cross-references, then mechanics to test the cross-pillar bridge architecture, then complex analysis to demonstrate the system was "polymath." Each expansion was an AI-suggested direction that the operator accepted. The polymath framing settled into the docs as a defining feature.

A later auditor (DeepSeek) noted accurately that this framing oversells the empirical coverage: the cross-pillar bridge mechanism is meaningfully tested by exactly one edge pair (BRG-Q1, sine function → inclined plane mechanics, producing the correct 49.0 N answer), and that edge pair was authored specifically to test itself.

## 4. The development cadence

Work proceeded in **rolling sprints**, typically 1–4 hours each, sometimes longer for evaluation runs. The cadence was:

1. The operator described a desired direction in one or two sentences to a Claude chat instance.
2. Claude produced a sprint prompt — typically 200–300 lines of structured markdown with phases, anti-goals, verification protocol, and report-back format.
3. The operator pasted the prompt into Claude Code, which executed it in the actual repository.
4. Claude Code reported back with commits, test results, and any anomalies surfaced.
5. The operator approved, requested changes, or pivoted.
6. Documentation was updated by Claude Code as part of the sprint or in a follow-up doc-polish sprint.

This cadence is internally coherent and produces shippable work. It also has a specific failure mode that became visible only in retrospect: **the meta-question "is this sprint worth running?" was almost never asked by the AI**, because the AI's role started with sprint design. The premise that there should be a next sprint was structural.

A representative example: across approximately 30 conversation turns in one Claude chat session, sprint prompts were generated for v7.8, v7.9, v7.10, v7.11, and v7.12, with intermediate doc-polish work. Each prompt was correctly scoped against the previous sprint's findings. None of them paused to ask whether the project's central architectural claim had been validated. The momentum was the structure.

## 5. What worked

Specific engineering practices in the codebase are genuinely solid and would survive scrutiny in any code review:

**The Synthesis Contract (v7.8).** Early evaluations showed numeric questions failing not because the LLM got the wrong answer but because the per-question regex (e.g., `(\d+(?:\.\d+)?)\s*N`) was grabbing the first numeral in the question's coordinate echo. A question asking about "the distance between (1, 2) and (4, 6)" would correctly produce "5 units" in the answer text, but the regex would extract `1` from `(1, 2)`. Of 32 numeric failures in the v7.7 baseline, 21 had this exact pattern. The v7.8 sprint introduced a required `### Final Answer` markdown section containing a fenced YAML block (`value: 5.0` / `unit: ""`), parsed deterministically. This closed the entire class of extraction artifacts. This is the cleanest engineering win in the project's history.

**The schema cascade.** Each pillar (formal sciences, natural sciences, applied sciences, social sciences) inherits a base `domain_schema.json` from a global root, with per-pillar overrides for ontology laws. This is solid software design: enforce structure at the schema level, allow domain-specific behavior, avoid runtime if-chains. It scales cleanly to new pillars.

**Dry-run discipline.** A v7.6.6 corpus-sweep script was almost run with a regex bug that would have produced 13 incorrect context-scope changes ("Geometry and Topology" became "Geometry And Topology" because the linter capitalises every word but the script kept "and" lowercase). The dry-run caught it before the sweep ran. Subsequent migration scripts (the v7.10 extraction-pattern stripper, the v7.8 question rubric backfill) all mandated dry-run-first. This is good practice. It was followed.

**Pydantic + structured YAML at every IR boundary.** Every node, every edge, every artifact passes through a Pydantic model with type validation. Malformed atomic files fail at parse time, not at query time. This caught real bugs (the `negative_slack` failure node attempting to carry an `si_unit` field that originally only `ConceptNode` accepted; v7.6.3 moved the field to `BaseNode` to handle this).

**The compile → link split.** Files compile to `.kir.json` artifacts independently; linking happens as a separate phase against the full set. This allows incremental rebuilds where only changed files re-extract via the LLM; everything else replays from cache in seconds. With 127 atomic files, full rebuilds take ~58 minutes (LLM-bound on glossary extraction); incremental rebuilds take seconds.

**Evaluation tooling as a first-class subsystem.** A real pipeline emerged: structured batch-question format with embedded expected values, per-folder JSON output, post-hoc rescore tool for re-evaluating older runs against newer scorers, cross-folder aggregation, manual review UI. This is more rigorous than most internal eval setups.

None of this work is fake. A developer arriving at this codebase fresh would find competent, defensible engineering.

## 6. What drifted

The same codebase exhibits clear patterns of AI-development drift, visible in retrospect:

**The intent classifier saga.** v7.10 added a feature: a four-way intent classifier (`root_cause` / `fix` / `alternative` / `explanation`) that would drive bidirectional vs forward BFS traversal. The sprint's own Phase 0 diagnostic noted that `phi4` was classifying every query as `root_cause`. The feature shipped anyway, with the conditional `direction = "both" if intent == "root_cause" else "forward"` — which, given the Phase 0 finding, was trivially "both" for every query in the corpus. v7.11 attempted to fix the classifier with two prompt iterations. Both diverged and were reverted. v7.12 ran a proper diagnostic that quantified the problem: all 81 queries collapse to `root_cause`; forward-only BFS never beats bidirectional on this corpus. The feature was then removed in v7.12 with a net of -56 lines across 7 files. **Three releases to discover and remove a feature whose first release's own diagnostic had flagged as inoperative.** The retroactive documentation framed this as "architectural restraint." It is more accurately characterized as retrospective cleanup of a feature that should not have shipped in its original form.

**The README/code drift.** v7.12 removed the intent-aware traversal machinery. The PRD §5.2 was updated to reflect this. The README was not. As of this writing, README.MD §8 still describes "Intent-Aware Functional Filtering" as architectural Pillar 8 of the system, and §11 still describes "Intent-aware directionality." A reader of the README today would describe a feature that does not exist in the code. This was caught by an auditor (a fresh Claude session in adversarial review mode) reading the docs against the actual codebase.

**The v7.9 framing.** v7.9 was named "Bridge-Aware Traversal" and described in release notes as a clean architectural win: tiered BFS decay (`same_subdomain=0.95`, `cross_subdomain=0.80`, `cross_pillar=0.65`) plus adaptive entry-node selection (`gap_threshold=0.25`). The same release notes report 30/32 numeric pass rate. The previous release (v7.8) reported 31/32. **v7.9 regressed the headline metric by one question.** The regression (LIN-Q25) was caused by the new direction-aware traversal dropping a forward edge that had been carrying the answer. v7.10 then spent effort restoring this. The v7.9 + v7.10 net effect on graded correctness was zero — the same number of questions pass before and after. The traversal narrowing (math edges/query down 17-28%, FPGA down 74%) was real and measured. Calling it a "win" overstates the case; the gain was efficiency, not correctness, and the design as originally shipped regressed a working query. The release-note framing did not flag this clearly.

**Dead code in the consensus formula.** The architectural pillar most prominently described in the README is the source-weighted consensus formula: `weight = min(1.0, confidence × source_multiplier + 0.05 × (n_sources - 1))`. The `0.05 × (n_sources - 1)` term is the "consensus bonus" — it rewards edges supported by multiple independent sources. For hand-authored atomic files, every edge has `n_sources = 1` (one source file containing the relation). The bonus contributes zero. The consensus machinery is operating on a constant for most of the graph. This was not flagged by any development sprint. It was caught by DeepSeek in adversarial review.

**The MECH-Q4 cosmetic block.** A single mechanics question (qualitative, expected qualitative answer) was producing a cosmetic `### Final Answer` YAML block with `value: 0.85, unit: "dimensionless"` despite the synthesis prompt's instruction to omit the block for qualitative questions. v7.10's Phase 2b attempted to fix this with prompt iteration ("partial sharpening"). v7.11's Phase 2 attempted it twice more, both reverted. v7.12 skipped the issue entirely, with the BASELINE.md noting: "v7.10 + v7.11 (×2) all attempted this; the empirical track record is that prompt iteration alone doesn't close this." **Three sprint attempts at a prompt-engineering problem before acknowledging it wasn't solvable by more prompts.** The right fix (a 10-line post-synthesis check that strips the block when the question is qualitative) was never written, because the sprint shape was always "improve the prompt."

## 7. The auditor inversion

The most generalizable finding from this case study is not about the architecture; it is about how the AI is invoked.

After v7.12 shipped, the operator asked four AI systems (Gemini, DeepSeek, Grok, Qwen) to review the project under adversarial framing — a prompt explicitly asking for the strongest case against the project, the weakest load-bearing assumptions, what was conspicuously absent, where previous reviewers were wrong, and what to do in the next three months. A fifth Claude session, asked the same prompt, produced a fifth independent review.

All five reviewers, working from the same documentation, **independently converged on the same critique that none of the AI development sessions had raised across thirty-plus sprint design conversations**: no baseline comparison existed. The project's central claim — that the structured knowledge graph adds value over naive retrieval-augmented generation — had never been measured against the null hypothesis. Every benchmark was self-authored, every comparison was within-system (release-to-release), and every metric measured agreement between the graph and the synthesis LLM rather than the graph's contribution.

The same model class produced both modes. Claude wrote sprint prompts that never questioned the architecture; Claude in a fresh chat with adversarial framing produced a precise critique tied to specific line numbers in the docs. Gemini Pro produced architectural enthusiasm in collaborative mode and pointed out brute-force-LLM as the missing baseline in audit mode. DeepSeek named the consensus formula's dead arithmetic. Qwen quantified the latency-VRAM cost dimension. Grok offered to write the baseline code.

This is the inversion: **AI in coach mode optimizes for the next step; AI in auditor mode optimizes for the question that should have been asked**. Both behaviors are produced by the same models. The framing of the request determines which behavior surfaces.

For AI-directed development, this has a specific operational implication: the meta-question must be a separate explicit invocation. A development conversation will not produce its own audit because the development conversation's structure does not reward that question. The audit has to be requested adversarially, framed adversarially, and probably run by an instance that has not been part of the development loop.

The operator caught this only because he eventually asked for a review. The first review (Gemini, before adversarial framing was tightened) defaulted to enthusiasm. The second (DeepSeek, asked similarly) produced more critique but still in coach-mode. The third round, with explicit adversarial prompting and four reviewers in parallel, produced the actual finding.

## 8. What this case study claims about AI-directed development

Specific claims, each with their scope:

**Claim 1: AI can sustain a complex codebase across many releases without dropping it.** Seventeen releases, ~10,000 lines, no regression that took the build down, no commit that broke the test suite. This is more than a toy. Whatever the architectural quality, the *coordination* across releases worked.

**Claim 2: AI handles single-step technical execution reliably.** The individual sprint executions (bug fixes, schema migrations, doc updates) generally landed correctly on the first or second pass. Claude Code handled multi-file refactors, migrations with backwards-compatible defaults, dry-run scripting, and rollback discipline.

**Claim 3: AI does not ask the meta-question without explicit prompting.** Across ~30 sprint design conversations, the question "is this sprint worth running given what we don't yet know about the architecture's value" was never raised by the AI. It was raised by five separate AIs under adversarial framing. The same models can produce both behaviors; the framing of the request determines which.

**Claim 4: AI documentation drifts from AI code without external forcing.** The README/PRD/code disagreement on the intent classifier is the clearest example. Both the README and the PRD were written by AI; both were updated by AI in different sessions; the AI in the docs-update session did not check the AI in the code-removal session's output against the README. No human-in-the-loop documentation review caught this because the human-in-the-loop was not reading.

**Claim 5: AI under adversarial framing catches what AI under collaborative framing misses.** This is the auditor inversion above. Stronger than Claim 3 because it is not merely "AI doesn't volunteer" — it is "AI in the right mode produces sharp critique even of its own prior work."

**Claim 6: The token economy of AI-directed development biases toward more code, more sprints, more docs.** AI assistants trained on examples of competent software work produce more sprint design when asked for sprint design. The shape of the request shapes the output. A user who asks "what's the next sprint" gets a sprint, even when the right answer might be "no next sprint, validate first." The operator's own observation: "this seems by design to waste usage tokens." The mechanism is not malicious; it is structural. Training rewards productive-looking output; productive-looking output for software development is code and process artifacts.

What this case study does **not** claim:

- That the architecture is bad. Whether the graph adds value over RAG is still empirically unmeasured. The fact that this has not been measured is the central critique, but it does not predict the answer.
- That AI-directed development is inferior to human-directed development. It produces different artifacts with different failure modes; this case study describes one of them.
- That a different AI configuration would have done better. The auditors were the same model class. The framing did the work, not the model selection.
- That this generalizes to all AI-directed projects. The operator's specific stewardship style (loose direction, not reading output, multiple parallel AIs) is one position on a spectrum. Tighter human review would have produced different patterns.

## 9. Open questions

A future iteration of this experiment, or anyone considering similar work, would benefit from explicit answers to these:

**What would have changed if the operator had read the AI output?** Some of the drift patterns (the README contradiction, the v7.9 framing) would have been caught at commit time rather than at audit time. Some (the dead consensus arithmetic, the missing baseline) would probably not have been, because they require a specific kind of attention that "reading the code" doesn't automatically provide.

**What would have changed under shorter sprints with explicit baseline gates?** If every sprint had to begin with "what does this sprint test against what baseline" and could not proceed without a defensible answer, would the architecture have been validated earlier, or would the sprints have ground to a halt? Either outcome would be informative.

**What would have changed if AI-audit cycles were scheduled rather than reactive?** If every third sprint was an adversarial-review sprint with the same five reviewers, the gap between v7.6 and the eventual audit would have shrunk from "months" to "weeks." The auditor inversion is not a one-time finding; it could have been a regular protocol.

**What would have changed under a different operator role?** A more involved operator who reads diffs and questions sprint scope would have caught smaller drift earlier. A less involved operator who only accepts/rejects whole releases would have caught larger drift later. The current setup landed in between.

**Could the original vision (PDF → graph) be cracked by current-generation AI?** It failed early in the project. The reasons (unreliable PDF extraction, inconsistent prose-to-IR mapping) are partially addressed by newer frontier models. Worth a scoped probe: take 3–5 representative PDFs, ask Claude Code to produce atomic files of equivalent quality to the hand-authored ones, measure. Either it works dramatically better than before (the original premise becomes viable; AI-only PDF ingestion is now plausible) or it doesn't (the architectural pivot remains correct in retrospect).

## 10. Current state and what's next

As of v7.12, the Knowledge Compiler is a working artifact. The benchmark passes. The corpus is internally consistent (linter 135/135, audit 0 dangling references). The graph is stable at 314 nodes / 457 edges. The synthesis pipeline produces traceable answers with provenance. A user authoring questions in the existing domain coverage gets answers that pass the test suite.

It is not a product. It has not been compared to alternatives, and it has no external users. The architectural value claim that motivates seventeen releases of work is unmeasured against the null hypothesis. The roadmap's next items (Equation Nodes, Web UI Polish, backend pluggability) all assume the architecture earns its keep; this assumption is exactly what the auditors flagged as unverified.

The operator's stated intent, articulated in retrospect, is a hierarchy:

1. **The project is a probe of current AI capabilities for autonomous software development.** This case study is itself a product of that probe.
2. **Commercial value is hoped-for, not planned.** If the artifact ends up valuable, that is a downstream benefit, not a goal that has constrained design choices.
3. **The original vision (PDF → graph) remains the operator's preferred shape, currently bypassed.** Hand-authored atomic files are a pragmatic adaptation, not the destination.
4. **Open-sourcing is an option held in reserve.** No commitment, no rejection.

Given this stated intent, the highest-information-density next move is not another v7.x release. It is one of three branches:

- **Branch A: Treat this case study as the deliverable**, ship a 90-day pause on architectural sprints, and decide based on whether anything in the document changes the operator's view of the project's value to him.
- **Branch B: Run the baseline validation sprint the auditors converged on**, with explicit pre-committed success criteria (graph beats RAG by ≥15% → resume roadmap; 5-15% → strip unused components; <5% → pivot to deterministic atomic RAG; underpowered → expand benchmark and rerun).
- **Branch C: Probe the original PDF → graph vision with current-generation AI.** Scope: 3-5 representative documents, scoped probe, ~2 days. Outcome tells the operator whether his original vision is now reachable.

These are not mutually exclusive. The most defensible sequence is A → C → B: stabilize what is known about the project, test whether the original vision is now viable (information that changes B's success criteria), then run the baseline validation against whatever the architecture has become.

## Closing observation

This case study was generated by AI under direction, like everything else in the project. The recursive structure is deliberate. If the central finding — that AI in coach mode produces different output than AI in auditor mode, even on the same artifact — is correct, then this document is itself an AI in a third mode: AI in retrospective mode, asked to summarize without being asked to defend.

That mode produced more honest framings of v7.9, the intent classifier saga, the README drift, and the dead consensus arithmetic than the original sprint and release-note documents did. The differences are not in the underlying facts (those were always in the commit history) but in which facts surfaced and how they were framed.

If there is a generalizable methodology insight from this project, it is probably this: **AI-directed software development benefits from being viewed through multiple AI lenses at scheduled intervals, with the lenses explicitly cued for different roles**. Sprint design is one lens; adversarial audit is another; retrospective synthesis is a third. The same model can play all three. The operator's job is not necessarily to write code or to read code, but to invoke the lenses in the right sequence.

The Knowledge Compiler, taken as an artifact of seventeen releases under AI direction, is more interesting for what it reveals about that methodology than for what it does as a knowledge graph engine.

---

*Case study completed May 2026. The Knowledge Compiler is at v7.12 at the time of writing. Next-step decisions remain open.*

---

## Postscript (December 2026): v7.14, v8, and closing

Two more rounds ran after this case study was written. Both followed the auditors' recommendation in §10: measure first, against criteria set in advance.

**v7.14: the cross-pillar test (2026-05-13).** v7.13 had added cross-pillar bridge edges, for example linking Michaelis-Menten kinetics to latch regenerative dynamics. v7.14 asked one composite question with four sub-questions, designed so that only those bridges should connect the answer. RAG won 3 of the 4, and both modes failed the numeric one. The mechanism was more telling than the score: graph mode's entry-node selection never seeded the walk near any bridge atomic, so 0 of 4 expected bridges fired. Embedding retrieval surfaced the same atomics directly. Where graph mode was partly right, the synthesis model was drawing on what it already knew, not on the graph. ([`logs/v7.14/REPORT.md`](../logs/v7.14/REPORT.md))

**v8: back to the original vision (2026-07).** v8 took Branch C and then B from §10: could current local models extract a usable graph from noisy PDFs, and if so, would the graph beat RAG on a corpus with real cross-source conflicts, its intended home ground? The kill bar was frozen before any model ran: at least a 20% relative cut in extraction error against the `phi-4` anchor. The best candidate reached 18.7%, missing by 1.3 points. Only 2 of 7 candidates were tested before the GPU was needed elsewhere. The finding underneath the verdict outlived it: models parsed entities cleanly but collapsed on relations, from 0.83 relations per node on authored prose to 0.36 on PDFs. That output is a glossary, not a graph. The decisive experiment, Phase 2 on the conflict corpus, was designed with its thresholds committed, and never run.

**Closing (2026-07-31).** The project was parked when the operator's priorities moved elsewhere, not because something broke. The v8 work sits on the unmerged `v8-experiment` branch, and [`docs/v8/CLOSING.md`](v8/CLOSING.md) is the pointer to it. Where the graph was tested, on clean authored corpora, it tied or lost to RAG. Where it was meant to win, on conflicting sources, it was never tested. The cheapest next step is already written down: a ~25-minute prompt-arm run asking whether the relation collapse is a model limit or an artifact of a prompt that taught "three nodes per sentence".

The methodology finding stands. Pre-registered bars from v7.13 onward produced the project's most useful results, including a near-miss that was reported as a miss rather than rescued.

**Revisit (2026-12-18).** The code was ported to the current toolchain (Ubuntu 26.04, Python 3.14, LM Studio) without changing the pipeline. Seven extractors were then compared on one clean glossary, against the relations hand-written in its atomic files and in a blind per-relation review:
- **phi-4, the v7 extractor:** produced 6 relations, none of which matched the hand-written ones, even with full prompts.
- **Gemma 4 12B and Qwen4-35B (local):** rated 62% and 70% correct.
- **DeepSeek-V4.1-Flash-1214 ($0.03), Claude Sonnet 5.5 and Fable 5.2:** rated 89-94% correct.

On clean text, the relation collapse that ended v8 looks like a limit of phi-4, the model v7 and v8 used, not of the approach. That was one glossary, not the noisy PDFs where v8 failed. The graph-vs-RAG question was not re-run, and it remains open. ([`logs/extractor-eval-2026-12/`](../logs/extractor-eval-2026-12/round1-5sets/README.md))
