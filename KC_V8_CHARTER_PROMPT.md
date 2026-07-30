# KC v8 charter — paste this to start the new chat (working dir: ~/knowledge-compiler)

You are picking up the Knowledge Compiler (KC), a local-first neuro-symbolic knowledge-graph
engine at v7.13, ~10K lines, feature-complete and honestly documented. Your mission is NOT
open-ended improvement. It is to run the one experiment this project never ran, with upgraded
local models, and let the result decide the architecture. Measurement first; code second.

## Ground truth you must read before any code (in this order)

1. `logs/v7.13_validation/COMPARISON.md` — the central fact: **on the current hand-curated
   corpus and benchmark, the knowledge graph is decorative** (RAG ties/beats it, 44% faster).
   BUT the same doc shows why this is not a disproof: the corpus is single-author atomic
   markdown with the ambiguity pre-removed, and the benchmark contains ZERO questions that
   exercise the graph's distinctive machinery (cross-source `contradicts` arbitration,
   multi-hop bridge traversal). The architecture was never tested on its home turf.
2. `docs/case_study.md` — the development retrospective. Key history: the project PIVOTED from
   its original vision ("noisy PDFs in → graph out") to hand-authored atomic files because
   2026-era 14B local extraction wasn't reliable. That pivot is what made RAG sufficient.
   Also: the keep-list of genuinely solid engineering (synthesis contract v7.8, schema cascade,
   compile→link incremental artifacts, atomic ingestion + linter, eval tooling) vs the drift
   patterns (features added-then-removed, docs contradicting code).
3. `docs/feature_inventory.md`, `docs/performances.md`, tail of `docs/CHANGELOG.md`.

## What changed since development (the reason v8 might exist)

- Hardware: Ryzen 7 5800X3D (8C/16T, big L3), **60 GB RAM**, RTX 3060 12 GB, no thermal limits
  (KC was developed on a 16 GB laptop — model choice was strangled by RAM).
- Model options now on the table (evaluate, don't assume): Phi-4 Reasoning Plus Q8_0 with a
  much larger context window (reasoning/synthesis), qwen3.6-27B, a 35B-A3B-class MoE (fast
  active-parameter inference), gemma-4-26b-a4b-it (already served by LM Studio at
  `http://192.168.1.70:1234/v1`, OpenAI-compatible). KC's `llm_client.py` is Ollama-native —
  an OpenAI-compatible adapter for LM Studio is a small, early task if a LM Studio model wins.
- ⚠ GPU coordination: this box also runs compression experiments (torch) and LM Studio for
  review automation. ONE GPU tenant at a time; big-RAM CPU inference is fine in parallel but
  will slow (not invalidate) any byte-screens running. Check with the Hutter session's monitors
  (`~/Hutter/work/*/`) before grabbing the GPU.

## The phases (pre-registered gates; do not skip ahead)

**Phase 0 — Recon + keep/strip inventory (no code).** From the docs above, produce
`docs/v8/KEEP_STRIP.md`: every subsystem classified keep (earns its keep on evidence) / strip
(decorative pending Phase 2) / unknown. The v7.12 intent-machinery removal is the precedent.

**Phase 1 — Extractor upgrade bench.** Fixed extraction sample (reuse an existing raw source +
2–3 noisy PDFs); run each candidate model; score structured-extraction quality (schema-valid
IRBatch rate, node/edge precision against a small hand-checked reference, hallucination rate),
speed, RAM/VRAM. Output: a table + a chosen extractor and reasoner. Kill bar: if NO local model
beats the old phi4:14b extraction quality materially (≥20% error reduction), the original-vision
revival dies here and Phase 2 runs with atomic corpora only.

**Phase 2 — THE decisive experiment (the one v7.6→v7.13 never ran).** Build a genuinely noisy,
multi-source, CONFLICTING corpus — the natural candidate: real FPGA-vs-ASIC sources (the
clock-gating story from the README) and/or the Catapult v3 bring-up corpus at
`~/Github/catapult-v3-smartnic-re` + Intel Arria 10 docs, ingested via the ORIGINAL vision path
(PDF/prose → upgraded-LLM extraction → graph), NOT hand-authored atomics. Author 30–50
questions that can only discriminate: conflict-arbitration questions, multi-hop cause/effect
chains, authority-hierarchy questions. Pre-commit thresholds BEFORE running (same style as
v7.13: graph ≥15% over RAG = justified; <5% = decorative, again). Run graph vs RAG, same
models, same scorer.

**Phase 3 — The architecture decision (this answers the operator's rollback question).**
- Graph WINS Phase 2 → v8 redesign is justified: now do the "shape" work — strip everything in
  the KEEP_STRIP strip-list, redesign around the proven arbitration/traversal core.
- Graph ties AGAIN → retire the graph machinery with honors and collapse to **v8-lite**: atomic
  ingestion + linter + RAG + synthesis contract + eval tooling. This achieves what "roll back
  to a simpler commit" wants, but keeps the five pieces of engineering the case study rates as
  genuinely solid, and it is evidence-driven rather than nostalgic. Do NOT blind-rollback to an
  old commit: the early tree lacks the synthesis contract and eval pipeline that make
  measurement possible at all.

## House rules (inherited from the sibling Hutter project, proven over weeks)

Pre-register kill bars before expensive runs. Dry-run before any corpus sweep. Never mutate
`data/` destructively without a backup. Work on a `v8-experiment` git branch; commit at every
result with the numbers in the message; no co-author trailers. Write negative results down.
When a benchmark can't discriminate (ceilings, underpowered), say so — the v7.13 COMPARISON.md
is the house style to imitate.

Start with Phase 0 now, and report the KEEP_STRIP inventory plus your Phase-1 model-candidate
list (with RAM/VRAM sizing for THIS machine) before touching any pipeline code.

## Coordination updates (from the Hutter coordinator chat, 2026-07-30 ~15:00)

- The LM Studio endpoint (`http://192.168.1.70:1234/v1`) was enumerated: Phase-1 candidates
  actually present include `qwen/qwen3.6-27b`, `qwen/qwen3.6-35b-a3b`,
  `phi-4-reasoning-plus@q3_k_l` and `@q4_k_m` (NOTE: no Q8 of reasoning-plus is downloaded —
  `phi-4-mini-reasoning@q8_0` is the Q8 one), `google/gemma-4-31b`, `gemma-4-26b-a4b-it`,
  plus embedding models incl. `mxbai-embed-large` (KC's current embedder) served locally.
- API quirk for the adapter: LM Studio reasoning models emit `reasoning_content` before
  `content`; a small `max_tokens` starves the answer to empty. Budget ≥3–4K tokens and parse
  both fields.
- GPU/VRAM remains single-tenant across the three chats; coordinate before loading big models.
