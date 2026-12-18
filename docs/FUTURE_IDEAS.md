# Future Ideas

*Written 2026-12-18, after the project closed. These are directions, not results: nothing here has been tested. The rebuild plan and its evidence are in [REBUILD_SPEC.md](REBUILD_SPEC.md). Statements about other products and projects are from memory (mid-2026) and should be checked before relying on them.*

---

## 1. The selling point: traceable, checked answers

Hallucinations are much rarer than a few years ago, and frontier models with search keep improving. So "fewer hallucinations" is a weak pitch. What a technical user still needs, and what grows in value as answers get more convincing:

- **Where did this come from?** A source, with version and page.
- **Under which conditions does it hold?** Temperature, frequency, regime, approximation.
- **Are the numbers right?** Calculated by code, not narrated by a model.

Every idea below serves those three needs.

## 2. Executable knowledge: an LLM proposes, code checks

**Feasible now**, wherever a cheap and reliable checker exists:

| check | tool | catches |
|---|---|---|
| dimensions and units | SymPy, Pint | wrong formulas, unit mix-ups |
| symbolic derivation | SymPy | relations that don't follow from the inputs |
| numeric spot checks | Python | equations that disagree with a source's worked example |
| constraints and feasibility | SymPy inequalities, Z3 (SMT solver) | power, thermal and timing budgets that don't close |
| circuit behaviour | SPICE (ngspice) | claims about circuits that the circuit doesn't do |

This is the pattern behind FunSearch/AlphaEvolve-style loops and LLM + theorem-prover work: generate freely, accept only what the checker confirms.

**Limits, so it isn't oversold:**
1. **Consistency, not truth.** A checker proves the math follows from the inputs. If an input formula, value or validity range is wrong, a perfectly checked answer is still wrong. "Fact-checked" means consistent with the stated sources.
2. **Text-to-equation conversion is the weak link.** Errors enter when an LLM turns prose into a scoped equation, and the checker can't see them. Validity conditions are what usually goes wrong.
3. **Much knowledge isn't formal.** Layout rules, failure modes and best practice stay qualitative. The executable layer covers the quantitative core.
4. **"Discovering new relations" mostly rediscovers known ones.** Open-ended symbolic search explodes and finds textbook identities. The value is in *guided* checks ("can this design meet this spec?"), not in blind discovery.

**Design sketch:**
- Atomic files gain an optional `equations:` block: symbols with units, the equation, and validity conditions. Relations can point to the equations that justify them.
- **At build time,** check every equation's dimensions, and check it against any worked example in its source.
- **At query time,** the model writes the derivation or constraint check as code over those equations. The code runs, and the answer reports the computed result and the equations and sources used. Numbers that didn't come from executed code are flagged.

**First pilot: the metastability chain from v7.14.** Latch gain-bandwidth → τ → resolution time → probability that metastability is unresolved. It is small, fully quantitative and has expected values, and both graph and RAG partly failed it. Success means all 5 sub-questions answered correctly, each computed and sourced.

## 3. Physics: a formula graph

Physics fits this better than any engineering field:
- **It is already formal.** Thousands of formulas, not millions, cover undergraduate and much graduate physics, and dimensional analysis checks every one.
- **Derivations are natural edges.** "B follows from A under assumption X", and limits such as relativistic → classical when v ≪ c.
- **Validity regimes are the hard part, and the valuable one.** Classical vs relativistic, small-angle, ideal gas, linear response. Context scopes and `contradicts` edges become "this formula holds only under these conditions".

**Node types:** concept, quantity (with QUDT-style units), formula (executable), assumption or regime, source.

**Edge types:** `defines`, `derived_from` (with assumptions), `limit_of` (with the condition), `valid_when`, `contradicts` (different regimes), `measured_by`.

**Neighbours to check before building:**
- **Wolfram|Alpha:** a curated, computable formula base. It proves the idea works, and that curation takes decades.
- **PhysLean** (formerly HepLean): physics formalized in the Lean theorem prover.
- **QUDT:** an ontology of quantities and units.

The niche between them is a curated, executable formula graph, plus an LLM that composes derivations, with every step sourced, computed and regime-checked.

## 4. Where the questions come from

Questions were always the weak point: the old benchmark sat at its ceiling and couldn't separate modes. Three sources together fix that:

1. **Generated from the graph.** Sample a chain of 2–4 linked formulas, choose input values, compute the exact answer, and have an LLM word it as a problem. This gives unlimited multi-step questions with known answers, and difficulty is set by chain length. Its weakness is that it only tests what's in the graph, which is circular, so it is never the only source.
2. **Held-out external problems,** written by someone, or a model, that never sees the graph. Public olympiad problems are an option. Textbook problems are copyrighted.
3. **Regime traps,** where the familiar formula is wrong: a projectile at 0.9c, a pendulum at 60°, a non-ideal gas at high pressure. A system that tracks validity should name the regime and switch formula. This is where it should beat a bare LLM most clearly.

Score three things: correctness, whether each step is sourced and computed, and regime awareness.

## 5. Electronics and other engineering fields

**Product shape:** curated, versioned knowledge packages such as "Power electronics base" or "FPGA design base". Each holds:
- **sourced facts with conditions:** "1 A at Vin−Vout ≥ 0.5 V, 25 °C, datasheet rev C, p. 4";
- **executable checks:** power budgets, thermal limits, timing margins, unit consistency;
- **a version, a source list and stated known gaps,** updated when parts or errata change.

**Use case:** feasibility checks of design ideas, answered with sources and computed margins.

**Risks:**
- **Licensing.** Datasheets, standards (IEC, IEEE, JEDEC) and textbooks are copyrighted, standards tightly so. Packages should be written from public principles with citations, not built from extracted text. Get a legal answer before selling anything.
- **Curation cost.** Drafting can be done by Fable or DeepSeek, but verification scales with the package, and that cost *is* the business.
- **Competition.** Frontier models with search, and component distributors and EDA vendors adding assistants that have the parts data. The edge would have to be traceability and checked calculations, not coverage.
- **Demand is unvalidated.** Ask a handful of hardware engineers whether they would pay for traceable feasibility checks, and how much, before building.

## 6. Compile in the cloud, query at the edge

A frontier model does the expensive extraction once. The compiled graph is small: the `dataset_v7` artifacts are 413 KB zipped. A small local model, or for some questions no LLM at all, answers on a laptop or device, offline. Judge it by accuracy per watt or per dollar. Long context windows can't take that advantage away, because a device can't run a 1M-token context.

## 7. The baselines a new system must beat

| baseline | why it matters |
|---|---|
| frontier model alone | it may already know the answer |
| naive RAG | the v7.13 result: it tied the graph |
| whole corpus in context | `dataset_v7` is ~300k tokens and fits in one 1M context, which is the strongest baseline for small corpora |
| frontier model with search or tools | how practitioners already work |

A claim survives only if it beats all of these on a frozen, pre-registered test.

## 8. Order of work

1. **Validate demand:** a few conversations, before any build.
2. **Pilot the executable layer** on the metastability chain (§2).
3. **Pilot the physics formula graph** in one area, such as classical mechanics.
   - Fable writes a few hundred formula atomic files; the external questions are frozen and kept from it.
   - Compare against the baselines in §7 on correctness, sourcing and regime traps.
   - If the graph doesn't win clearly on traceability and regime traps, scaling won't fix it.
4. **Scale only after the pilot wins,** to more areas or to an electronics package.
