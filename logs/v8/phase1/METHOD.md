# Phase 1 — method (frozen before results)

This file records how the extractor bench was run. It is written before the sweep finished and
is not edited afterwards; results and their interpretation live in `REPORT.md`.

## The question

The charter's Phase-1 gate: *has local extraction improved enough since the 2026 pivot that the
original vision — noisy PDFs in, knowledge graph out — is worth reviving?* The case study records
that the pivot to hand-authored atomic markdown happened because 14B-class local extraction was
unreliable on real documents. If that is still true, Phase 2 runs on atomic corpora only.

## What is held constant

| Variable | Setting |
|---|---|
| Sample | 5 fixed chunks, ~2.6k chars each, committed at `5ba803a` |
| PDF→text | pypdf, run once, text committed. Not docling: pypdf keeps running headers, figure captions and column-merge artifacts, which is the noise the bench is about |
| Prompt | the real `IRPrompts.extract_ir_chunk()` from `domain_prompts.json` — 14.2k chars, ~3.5k tokens |
| Call | `json_mode=True`, exactly as the shipped `KnowledgeExtractor` does |
| Validation | the real `ir.schema.IRBatch`, including its repair-retry second chance |
| Sampling | temperature 0.0, top_p 0.1 (the shipped deterministic contract) |
| Context | 8192 tokens for every candidate, `--parallel 1` |
| Cache | disabled (`CACHE_ENABLED=false`) |

The only ablated variable is the model.

## Sample composition

| Chunk | Genre | Why |
|---|---|---|
| S1 `fpga_prose` | authored prose (`dataset_local/fpga.md`) | the pre-pivot regime phi4:14b was tuned on — the control |
| S2 `snug_asic_clock_gating` | noisy PDF, ASIC authority | conflict-corpus source; dense procedural prose + stray signal names |
| S3 `wp389_fpga_power` | noisy PDF, FPGA authority | conflict-corpus counterpart; merged table columns |
| S4 `a10_clock_networks` | noisy PDF, vendor manual | negation-heavy: "fPLLs do **not** support…" twice |
| S5 `tmp411_functional` | noisy PDF, component datasheet | numeric fidelity: thresholds, tolerances, register bits |

## Scoring

Pre-registered in `gold.json`, authored by hand-reading all five chunks before any model ran.
Five equally weighted error components per chunk:

- **e1 entity gap** — required entities not found
- **e2 relation gap** — required relations not found (direction-sensitive)
- **e3 dangling** — relations whose endpoints are not defined nodes in the same batch
- **e4 noise nodes** — nodes matching a pre-registered layout-artifact trap
- **e5 negation errors** — relations asserting something the source explicitly negates

`extraction_error_rate = mean(e1..e5)`, averaged over chunks; a chunk with no schema-valid batch
scores 1.0. Equal weights are a deliberate no-tuning choice — no weight was fitted to any model's
output — and all five components are reported separately so a reader may reweight.

Recall (e1/e2) and structural soundness (e3) are deliberately separated: recall asks only whether
the knowledge was expressed, so an endpoint may resolve by node id *or* by naming the entity;
e3 is strict id-resolution, because an unlinkable edge never reaches the graph. An edge can be
credited for recall and still penalised as dangling. Both failures are real.

Numeric fidelity is recorded per chunk but deliberately excluded from the aggregate: presence of
a correct number is easy to detect, absence is not evidence of error (a model may legitimately
not mention it), so it informs the discussion rather than the score.

## Kill bar

Best candidate must cut `extraction_error_rate` by **≥ 20% relative** versus the anchor.

Anchor = `phi-4 @ Q4_K_M`. The historical `ollama phi4:14b` is unrecoverable (Ollama has been
uninstalled from this machine; no model store remains), so the anchor is the closest available
stand-in: same Microsoft phi-4 14B base, same quantisation class that Ollama's default tag used.
This substitution is an assumption, and it is the weakest link in the comparison — it is recorded
here rather than buried.

Outcome mapping, fixed in advance:

- **≥ 20% reduction** → the original PDF→graph vision is revived; Phase 2 ingests noisy sources
  through the upgraded extractor.
- **< 20% reduction** → the original-vision revival dies at Phase 1; Phase 2 runs with
  hand-authored atomics built from the same conflict sources, so the corpus content is
  unchanged and only the path to atoms differs.

## Known limitations

1. **Gold is a minimum set.** Extra extracted nodes are not penalised unless they match a
   pre-registered trap. Hallucination is therefore measured narrowly (traps + dangling edges),
   not exhaustively. The winner gets a manual spot-review to compensate.
2. **One sample, five chunks.** Small. A model could win by suiting these five genres.
3. **Single run per model, temperature 0.** No variance estimate. Deterministic sampling makes
   repeats near-identical but does not make the ranking robust to sample choice.
4. **Prompt is legacy.** The shipped extraction prompt still instructs the old 4-value `layer`
   enum and a `functional_role` the v8 inventory strips. Every candidate is handicapped
   identically, but a v8-native prompt would likely lift all of them.
