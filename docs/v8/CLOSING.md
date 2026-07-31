# v8 — closing note

**Closed 2026-07-31** by operator decision. The program refocused on a working FPGA+GPU+CPU
hybrid demo and collapsed to two chats; KC was parked at the FPGA pivot and this plan has no path
back to it. Nothing here is broken or abandoned mid-edit — the track stopped at a natural gate
with its verdict landed.

Branch `v8-experiment`, `main` untouched.

## Where v8 got to

| phase | state |
|---|---|
| **0 — recon + keep/strip inventory** | complete ([KEEP_STRIP.md](KEEP_STRIP.md)) |
| **1 — extractor upgrade bench** | verdict landed, scoped to 2 of 7 candidates ([REPORT.md](../../logs/v8/phase1/REPORT.md)) |
| **2 — the decisive graph-vs-RAG experiment** | designed, thresholds pre-committed, **never run** ([PHASE2_DESIGN.md](PHASE2_DESIGN.md)) |
| **3 — architecture decision** | not reached |

Phase 2 was the point of the whole charter — the experiment v7.6→v7.13 never ran, on a corpus
with real cross-source conflicts. It did not happen. **The central architectural question is still
open**: whether the knowledge graph beats naive RAG on its home turf. v7.13 and v7.14 answered
"no" on regimes the graph was *not* designed for; nobody has answered it on one where it was.

## The last verdict, against its own pre-registered kill bar

**Kill bar** (frozen in [gold.json](../../logs/v8/phase1/gold.json) before any model ran): the best
candidate must cut `extraction_error_rate` by **≥ 20% relative** to the `phi-4 @ Q4_K_M` anchor.

**Result**: `microsoft/phi-4-reasoning-plus` 0.206 vs anchor 0.253 = **18.7% — MISSED by 1.3
points.**

Per the charter's pre-registered outcome mapping, the original-vision revival (noisy PDFs in,
graph out) does **not** clear Phase 1 on the evidence gathered, and Phase 2 would have run with
hand-authored atomics from the same sources.

**The verdict is scoped, not complete.** Five of seven candidates were never run — the sweep was
curtailed at two to release the GPU to a contest-critical timing job. It says *the two strongest
available candidates did not clear the bar*, not *no local model can*.

**Why it is trustworthy anyway.** Method, gold and bar were frozen and committed before the first
model ran. Two scorer bugs found mid-run were implementation defects — never the metric, the equal
weights, or the bar — and are disclosed in the report with their effect on the anchor. The one
genuine threat, that the deciding empty-`{}` chunk was a harness bug rather than model behaviour,
was settled from timing: 0.96 s and 2 characters, against 70–106 s and 5–8 KB on every other
chunk. Reasoning tokens cost the same generation time as answer tokens, so no hidden trace was
being lost.

**The finding under the verdict, which outlived it**: the failure is *relations*, not entities.
Both models parsed cleanly — 5/5 chunks schema-valid on first attempt, zero dangling edges, zero
layout-artifact nodes. What collapses is edges. The anchor drops from **0.83 relations per node on
authored prose to 0.36 on noisy PDFs**, and on one chunk produced eight correct nodes and a single
relation. That is a glossary, not a knowledge graph — which is exactly the artifact naive RAG
already beats.

## Picking it up cold

Read in this order: this file → [REPORT.md](../../logs/v8/phase1/REPORT.md) §Verdict and §What
would change this verdict → [KEEP_STRIP.md](KEEP_STRIP.md) → [PHASE2_DESIGN.md](PHASE2_DESIGN.md).

**The one experiment worth running first** (~25 min GPU): `bash
tools/v8_bench/jobs/run_v8prompt_arm.sh`. It asks whether the relation collapse is a *model* limit
or a *prompt* artifact. The shipped extraction prompt spends 5 of 9 guidelines on node fields —
three of which this inventory strips — and all three few-shot examples are single clean sentences
yielding 3–4 nodes; models were taught "extract about three nodes from a sentence", then handed
2,600-character pages. If a relation-focused prompt collapses that error term, the conclusion
flips from *local models cannot build graphs* to *we were asking them for the wrong thing*, and
the original-vision revival re-opens. Everything for it is written, committed and smoke-tested.

**Environment, as of closing** — the parts that will silently waste an afternoon:

- **Ollama is gone.** No binary, no service, no model store. `phi4:14b`, `deepseek-r1:14b` and
  `mxbai-embed-large` are not installed. The pipeline now speaks OpenAI-compatible via
  `KC_LLM_PROVIDER=lmstudio`; `llm_client.py` carries three hard-won compatibility fixes
  (`json_object` → permissive `json_schema` downgrade, `reasoning_content` salvage, explicit
  `max_tokens`).
- **LM Studio sizes its KV cache per parallel slot.** Load with `--parallel 1` or a 14B Q4 at
  ctx 16384 OOMs a 12 GB card with an unhelpful "llama-server exited before becoming healthy".
- **Use `localhost:1234`**, not the LAN address in the charter — the box refuses connections to
  its own `192.168.1.70:1234`.
- **`pgrep -f "<pattern>"` matches its own shell wrapper.** It will report your job running when
  it is not, and `pkill -f` will kill the command issuing it. Use `pgrep -f '[r]un_bench'`.
- **The anchor is a stand-in.** `phi-4 @ Q4_K_M` substitutes for the unrecoverable `ollama
  phi4:14b`. Same base, same quant class — but it is an assumption, and it is the weakest link in
  the comparison.

**Assets built here that outlive the track**: the 10-PDF FPGA/conflict corpus with a provenance
manifest at `~/FpgaHutter/docs/PDF/` (including the three-way clock-gating disagreement documented
in [PHASE2_SOURCES.md](PHASE2_SOURCES.md)); the frozen 5-chunk extraction sample with a
hand-authored gold reference; and `tools/v8_bench/` — bench runner, scorer, embedder bake-off,
spot-review dumper, four job scripts.

**One unfinished courtesy**: I owed `engine-lab-chat` a closed LM Studio desktop app (it idles at
~23% CPU) *before* their next timed run, so it forms part of a uniform baseline rather than a
mid-sequence step change. Not discharged — their gate-4 measurement was already live, and removing
a constant load mid-sequence is a contaminant exactly like adding one.

## What this track was actually for

The charter's mission was measurement first, code second: run the one experiment the project never
ran and let the result decide the architecture. It got one gate deep and answered that gate
honestly against a bar set before the data existed — including declining to rescue a near-miss
with a diagnostic arm, and declining to spend GPU on a question that timing data could settle.
The larger question it existed to answer remains open, and the design for answering it is written
down, thresholds and all, for whoever wants it.

---

*This file was placed on `main` on 2026-07-31 so the track's verdict is visible from the default
branch. The v8 work itself remains on `v8-experiment` and is deliberately NOT merged: the experiment
concluded negatively against its own pre-registered bar, and merging abandoned work into main would
misrepresent that. The branch is preserved in full; this is the pointer to it.*
