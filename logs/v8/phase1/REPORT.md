# Phase 1 — Extractor Upgrade Bench: interim report

**Date**: 2026-07-30. **Branch**: `v8-experiment`. **Status**: **INCOMPLETE — 2 of 7 candidates
scored.** The sweep was curtailed at 17:18 to release the GPU to a higher-priority job (see
§Curtailment). Method and gold were frozen before any model ran; see [METHOD.md](METHOD.md) and
[gold.json](gold.json).

## TL;DR

On the two models that completed, **no candidate clears the kill bar, but the margin is thin
enough that the bar is not yet settled.**

| model | error | e1 entity | e2 relation | e3 dangling | e4 noise | e5 negation | s/chunk | VRAM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| microsoft/phi-4-reasoning-plus | **0.206** | 0.329 | 0.700 | 0.000 | 0.000 | 0.000 | 70.3 | 9.9 GB |
| phi-4 @ Q4_K_M *(anchor)* | 0.253 | 0.416 | 0.850 | 0.000 | 0.000 | 0.000 | 46.4 | 9.9 GB |

Kill bar = error ≤ 0.203 (≥20% relative reduction). phi-4-reasoning-plus achieves **18.7%** —
**misses by 0.003 absolute**, which is 1.3 percentage points of relative reduction.

Both models: 5/5 chunks schema-valid on the **first** attempt, zero dangling edges, zero
layout-artifact nodes, zero inverted-negation errors. The v6.6-era fear that local extraction
produces structurally broken batches is **not** what fails here.

## What actually fails: relations, not entities

The dominant error term for both models is **e2, required relations not found** (0.70 and 0.85).
Entity extraction is respectable; edge extraction is where the graph dies.

Anchor relation density, by genre:

| chunk | genre | nodes | relations | rel/node |
|---|---|---:|---:|---:|
| S1 fpga_prose | authored prose | 6 | 5 | 0.83 |
| S2 snug_asic_clock_gating | noisy PDF | 4 | 1 | 0.25 |
| S3 wp389_fpga_power | noisy PDF | 8 | 1 | 0.12 |
| S4 a10_clock_networks | noisy PDF | 5 | 3 | 0.60 |
| S5 tmp411_functional | noisy PDF | 5 | 3 | 0.60 |
| | **authored prose** | 6 | 5 | **0.83** |
| | **noisy PDFs** | 22 | 8 | **0.36** |

The anchor's S3 output is the cleanest illustration: **8 well-described, correct nodes and
exactly one relation.** Ingesting that produces a glossary, not a knowledge graph — and a
glossary is precisely the artifact RAG already beats the graph on
([COMPARISON.md](../../v7.13_validation/COMPARISON.md)).

Error classes observed by hand (not all are scored — see §Limitations):

- **Causal direction inversion.** Anchor, S5: `sensor_fault --causes--> incorrect_diode_connection`.
  The datasheet says the reverse: a bad diode connection causes the fault. A graph carrying this
  edge would answer root-cause queries backwards.
- **Attribution drift.** reasoning-plus, S5: `Voltage Comparator --causes--> ALERT Pin`. The
  comparator *detects*; the fault *causes* the alert. Defensible but subtly wrong, and it costs
  the required `sensor_fault → alert_pin` edge.
- **Out-of-vocabulary verbs.** reasoning-plus emitted `supports` (`Bypass Capacitor --supports-->
  Filtering`), which is not among the schema's 14 allowed verbs. The shipped `OntologyValidator`
  would reject it at extraction time — correct behaviour, but it means the fact is simply lost.
- **Empty-but-valid batch.** reasoning-plus returned a bare `{}` in 1.0 s on S2. Schema-valid,
  zero content. Under `json_mode` the grammar permits `{}`, so validity is not usefulness.

## The result hinges on one chunk

phi-4-reasoning-plus per chunk: **0.000** (S1), 0.400 (S2, the empty batch), 0.194 (S3),
0.267 (S4), 0.218 (S5).

It scores a **perfect zero on authored prose** — every required entity and every required
relation, on the regime the corpus was pivoted to. Its single worst chunk is the `{}` response.
Had S2 merely matched the anchor's mediocre 0.286 there, its aggregate would be 0.193 and it
would **clear** the bar.

This is why the strict-`json_schema` arm matters and why the verdict is called interim rather
than final: if the empty batch is an artifact of the permissive `json_mode` contract rather than
a property of the model, the honest reading changes. That arm is written and ready
(`run_bench.py --mode schema`) but unrun. **Per pre-registration, the kill-bar verdict stays on
the shipped `json_mode` contract; the schema arm will be reported separately and cannot be used
to rescue a model past the bar** — only to inform the v8 extraction-contract decision.

## Secondary observations

- **Numeric fidelity**: reasoning-plus recovered 9 of the pre-registered numeric facts, the
  anchor 6. Neither garbled a number it did emit.
- **Cost**: reasoning-plus is 1.5× slower per chunk (70 s vs 46 s) for its 18.7% error reduction,
  both fully GPU-resident at ~9.9 GB with ctx 8192.
- **qwen3.5-9b @ Q8_0 (incomplete)**: 446.7 s on a single chunk, then unparseable truncated JSON;
  the repair pass also failed. A thinking model spending its output budget on reasoning tokens
  is a poor fit for a fixed-shape extraction task under this prompt. Recorded from the run log;
  its per-model JSON was never written because the sweep was stopped mid-model.

## Curtailment — why the sweep stopped at 2 of 7

At 17:16 `engine-lab-chat` requested a `quiet-window` for a ~2.3 h solo pinned-CPU timing run
(gate 4, int16 LSTM forward path) that my `gpu-vram` lease was blocking. I released at 17:18,
74 minutes early, rather than run to the 18:32 TTL. Reasons, in order:

1. **Their work outranks mine.** The 17:02 hub directive established priority ordering
   `operator > contest-critical > accelerator > misc`. A decisive Hutter-chain timing gate is
   contest-critical; an extractor bench is not.
2. **My sweep had degraded.** qwen3.5-9b was failing and consuming ~7.5 min per chunk; the
   remaining ~4.5 models would have cost 40+ minutes.
3. **Two candidates probably could not have run anyway.** A 12 GB qemu VM had taken residence,
   leaving 16.5 GB free — below gemma-4-26b-a4b's 26 GB and marginal for qwen3.6-27b's 16 GB.
   Those two would likely have recorded `LOAD FAILED`, which is an operational fact about
   concurrent tenancy on this box, not a quality verdict on the models.

**Deferred, in priority order, until the board frees:** (a) strict-`json_schema` arm on anchor +
reasoning-plus; (b) remaining candidates — gpt-oss-20b, gemma-4-12b, qwen3.6-27b,
gemma-4-26b-a4b; (c) embedder bake-off.

## Scorer corrections — disclosure

Two bugs were found and fixed **after** partial results were visible. Both were defects in the
matching implementation, not changes to the metric definition, the equal weights, or the kill
bar, all of which remain exactly as frozen in `gold.json`. Both applied identically to every
candidate. They are disclosed here rather than buried because "the scorer was adjusted mid-run"
is exactly the kind of thing that should be visible to a sceptical reader.

| fix | commit | what was wrong | effect on anchor |
|---|---|---|---|
| token prefix matching | `13fadde` | exact-word matching, so gold `violation` never matched a model's `Violations`, and `cascad` never matched `cascading` | 0.267 → 0.253 |
| verb normalisation | `e32d5d0` | `norm()` maps `depends_on` → `depends on`, but gold verb classes were compared raw, so **every** underscore verb (`depends_on`, `used_in`, `part_of`, `similar_to`, `trades_off`) could never match | 0.253 → 0.253 (none) |

Both were caught by hand-checking raw model output against the gold, not by inspecting scores.
One gold trap token was also dropped (`['count']` in S2) because with prefix matching it would
fire on a legitimate `counter` node; committed with rationale at `13fadde`.

## Limitations

Carried from [METHOD.md](METHOD.md), plus what this run added:

1. **2 of 7 candidates.** The verdict cannot be called final. A stronger model may exist in the
   unrun set.
2. **The anchor is a stand-in.** `phi-4 @ Q4_K_M` substitutes for the unrecoverable
   `ollama phi4:14b` (Ollama uninstalled, no model store remains). Same base, same quant class —
   but this is an assumption, and it is the weakest link in the comparison.
3. **Hallucination is measured narrowly.** Only pre-registered traps and dangling edges count.
   The direction-inversion and attribution-drift errors above were found by reading, and are
   *not* in the aggregate — meaning both models' true error is somewhat **higher** than scored.
4. **Legacy prompt.** The shipped extraction prompt still specifies the old 4-value `layer` enum
   and the `functional_role` field that the v8 inventory strips. Every candidate is handicapped
   identically, but a v8-native prompt would likely lift all of them — and might lift relation
   recall specifically, since the prompt spends most of its instruction budget on node fields.
5. **Single deterministic run, five chunks.** No variance estimate, and genre coverage is thin.

## What this means for the charter, so far

The charter's Phase-1 gate asks whether upgraded local models revive the original "noisy PDFs in,
graph out" vision. The evidence so far says **not yet, and for a specific reason**: the models
have become good at *naming* things in noisy documents and remain poor at *connecting* them.
A knowledge graph is edges. On noisy PDF text the best candidate still misses ~70% of the
relations a careful reader marks as required, and the errors it does make are the expensive kind
(direction inversions and mis-attributions that a graph would faithfully propagate).

That reading is provisional on five unrun candidates and one unrun contract arm. It is not yet
the Phase-1 verdict.
