# 🧠 Knowledge Compiler

A local-first system that compiles engineering documents into a structured, queryable knowledge graph: a Knowledge Intermediate Representation (KIR) with typed layers, weighted causal relations, machine-readable domain laws and explicit cross-source conflict arbitration. It was built to test whether that structure beats plain vector RAG.

## Project status: closed

**This project is closed and archived.** Development stopped on 2026-07-31. The code runs (see Quick Start) but is not maintained. What it found:

- **v7.13-validation: graph ties RAG.** On the 82-question benchmark, graph mode and a naive-RAG baseline (same corpus, embedder, synthesis model and scorer) matched within scoring noise. Numeric scoring hit the 32/32 ceiling for both. RAG won 2 keyword questions that the graph lost and was 44% faster per query. See [`logs/v7.13_validation/COMPARISON.md`](logs/v7.13_validation/COMPARISON.md).
- **v7.14: cross-pillar test, RAG won 3 of 4.** A composite question was designed so that only the v7.13 cross-pillar bridge edges should connect the answer. RAG won 3 of the 4 sub-questions and both modes failed the fourth. The mechanism: graph mode's entry-node selection never reached the bridge atomics, so 0 of 4 expected bridges fired, while embedding retrieval surfaced the same atomics directly. See [`logs/v7.14/REPORT.md`](logs/v7.14/REPORT.md).
- **December 2026: RAG + graph hybrid beat plain RAG slightly; graph alone lost badly.**
  - **Scored automatically:** hybrid 38/41, RAG 36/41, graph alone 15/41.
  - **The 46 qualitative answers** were reviewed blind by four judges from four model families: DeepSeek, Fable 5.2, Gemini 4 Argon and Grok 4.7. Every judge ranked hybrid first, RAG close behind, and graph alone far behind (about 1.1 out of 3).
  - **Per question,** the hybrid beat RAG on 12 and lost 2 (sign test p = 0.013).
  - **Graph mode alone collapsed** with a model that obeys "use only the evidence".

  The effect is small, on one model and a clean corpus. See [`logs/hybrid-eval-2026-12/`](logs/hybrid-eval-2026-12/README.md) and, for a rebuild, [`docs/REBUILD_SPEC.md`](docs/REBUILD_SPEC.md) and [`docs/FUTURE_IDEAS.md`](docs/FUTURE_IDEAS.md).
- **v8: extractor bench missed its pre-registered bar by 1.3 points; the decisive experiment never ran.** The best local extractor cut extraction error by 18.7% against a 20% kill bar that was fixed in advance. Only 2 of 7 candidates were run. The failure was relations, not entities: on noisy PDFs the anchor model produced 0.36 relations per node, against 0.83 on authored prose. The conflict-corpus experiment that would have tested the graph on its home ground was designed, with thresholds committed, but never run. **The central question, whether the graph beats RAG where conflicting sources actually matter, is still open.** See [`docs/v8/CLOSING.md`](docs/v8/CLOSING.md). The v8 work lives on the unmerged `v8-experiment` branch.

- **December 2026 revisit: newer extractors fix the relation problem on clean text.** The code was ported to Ubuntu 26.04 / Python 3.14 / LM Studio. Seven extractors were then compared on one glossary (geometry and topology, 28 terms), against the relations hand-written in the folder's atomic files and in a blind per-relation review by Claude Fable 5.2:

  | extractor | relations | rated correct | extraction cost |
  |---|---|---|---|
  | Claude Fable 5.2 | 48 | 94% | $0.45 (batch) |
  | DeepSeek-V4.1-Flash-1214 | 81 | 90% | $0.03 |
  | Claude Sonnet 5.5 | 102 | 89% | $0.19 (batch) |
  | Qwen4-35B-A3B (local) | 67 | 70% | – |
  | Gemma 4 12B (local) | 29 | 62% | – |
  | phi-4, the v7 extractor | 6 | not reviewed; 0 matches against the hand-written relations | – |

  One clean glossary, one reviewer, and the reviewer shares lineage with two of the sets, so treat this as a direction, not a verdict. The graph-vs-RAG question above was not re-run. See [`logs/extractor-eval-2026-12/`](logs/extractor-eval-2026-12/round1-5sets/README.md).

For the development history, see [`docs/case_study.md`](docs/case_study.md), a retrospective on building this under AI direction.

> **Read the rest of this README as a description of what was built, not as current claims.** The sections below describe the architecture as designed and shipped through v7.13. The validation results above show that, on the benchmarks run, it did not outperform naive RAG.

---

## 🔭 Original vision (April–May 2026)

This is how the project described itself while it was being built, quoted unchanged from the v7.13 README. It states what the project set out to do; the [status section](#project-status-closed) above records what held up when it was tested.

> A modular, autonomous, local-first system that transforms raw engineering documents into a structured, queryable knowledge graph. It moves beyond traditional Vector RAG by acting as a **Probabilistic Neuro-Symbolic Consensus Engine** — compiling text into a Knowledge Intermediate Representation (KIR) that enforces strict domain physics, tracks weighted causal relationships, and mathematically arbitrates industry consensus across conflicting sources.
>
> The corpus now spans four academic pillars (formal, natural, applied, and social sciences) with cross-pillar bridge edges that let the engine traverse mathematical theorems into physical laws into engineering applications inside a single query.

---

## 💡 The "Aha!" Moment: Standard RAG vs. Knowledge Compiler

Imagine you feed your AI an ASIC manual from 2004 and a modern Xilinx FPGA manual from 2024, then ask: *"Should I use Clock Gating to save power?"*

❌ **Standard RAG (Vector Search):**
> *"Clock gating is an effective way to reduce dynamic power consumption. However, it can also introduce clock skew. You should use it carefully."*
> *(Result: Conflicting, non-committal text snippets that mix architectural domains.)*

✅ **The Knowledge Compiler (v7.12, the design target):**
> *"DOMAIN CONFLICT: Clock Gating is standard practice in ASIC design [asic_design] but **CONTRADICTS** Clock Enable (CE) in FPGA fabric [fpga_fabric]. **DO NOT** use Clock Gating in an FPGA. The FPGA routing interconnect cannot guarantee balanced timing for gated clock signals, causing clock skew and metastability (confidence: 0.90, FPGA Fabric context). Use the dedicated Clock Enable (CE) pin instead, which suppresses register updates without altering the clock network."*
> *(Result: Context-aware arbitration with explicit conflict detection, backed by a weighted causal path and enforceable domain laws.)*

---

## 🧭 How it works, in seven questions

### 1. What does it do, end to end?

There are two halves:
- **Build:** documents are compiled into a knowledge graph. This is slow, and needs the LLM only for some kinds of input.
- **Query:** questions are answered by walking that graph. This is fast and repeatable.

```mermaid
flowchart LR
    subgraph BUILD["Build: once, then incrementally"]
        direction TB
        A["Atomic .md files<br/>(YAML frontmatter)"] -->|parsed, no LLM| K
        G["glossary.md<br/>(one term per line)"] -->|LLM, one call per term| K
        P["Prose .md / .pdf"] -->|chunked, LLM per chunk| K
        K[".kir.json artifacts<br/>one per source file"] -->|link| DB[("SQLite graph<br/>+ Qdrant vectors")]
    end
    subgraph QUERY["Query: every question"]
        direction TB
        Q["Question"] --> E["Entry nodes<br/>(vector search)"] --> W["Graph walk<br/>(BFS)"] --> M["Evidence matrix"] --> S["LLM writes the answer<br/>from the matrix"]
    end
    DB --> E
```

### 2. What is a `.kir.json` file?

**KIR** stands for *Knowledge Intermediate Representation*. A `.kir.json` file is what one source file becomes after compilation:
- the nodes it defines: concepts, patterns and failures;
- the typed relations between them, with a confidence and a written reason;
- a header recording where it came from.

There is one artifact per source file, in `data/compiled/<dataset>/`. The file name encodes the source's path: `01_formal_sciences__01_mathematics__01_geometry_and_topology__01.01.01.0311_law_of_cosines.md.kir.json`.

An artifact from the repository, shortened:

```json
{
  "kir_version": "7.2.5",
  "source_path": "01_formal_sciences/01_mathematics/01_geometry_and_topology/01.01.01.0311_law_of_cosines.md",
  "source_hash": "ffde140f0626966791719c00e5db6533",
  "is_deterministic": true,
  "ingestion_source": "dataset",
  "batch": {
    "concepts": [{
      "id": "concept_law_of_cosines", "name": "Law of Cosines",
      "layer": "axiomatic", "domain": "euclidean_geometry", "aliases": ["cosine rule"],
      "description": "The Law of Cosines is a trigonometric theorem that relates ..."
    }],
    "relations": [{
      "source": "concept_law_of_cosines", "relation": "depends_on", "target": "concept_cosine_function",
      "confidence": 1.0, "causality_type": "hard", "bridge_tier": "same_subdomain",
      "reasoning": "The theorem is stated in terms of the cosine of the included angle ..."
    }],
    "patterns": [], "failures": [], "metadata": {"source_type": "secondary"}
  }
}
```

| field | meaning |
|---|---|
| `source_hash` | hash of the source file when it was compiled; a different hash means the file changed |
| `is_deterministic` | `true` for atomic files, which never go through the LLM; `false` for glossary, prose and PDF |
| `batch` | the extracted graph fragment: `concepts`, `patterns`, `failures`, `relations` (schema in [`ir/schema.py`](ir/schema.py)) |
| `bridge_tier` | whether the relation stays in its subdomain, crosses to another subdomain, or crosses pillars; the graph walk decays faster across tiers |

### 3. Why are files "compiled"?

The design borrows from a C toolchain. Each source file compiles to an object file, and a linker combines all of them:

```mermaid
flowchart LR
    subgraph C["C toolchain"]
        direction LR
        c1["a.c"] --> o1["a.o"]
        c2["b.c"] --> o2["b.o"]
        o1 --> L1["linker"]
        o2 --> L1
        L1 --> X["program"]
    end
    subgraph KC["Knowledge Compiler"]
        direction LR
        s1["law_of_cosines.md"] --> k1["….kir.json"]
        s2["glossary.md"] --> k2["….kir.json"]
        k1 --> L2["link phase"]
        k2 --> L2
        L2 --> GR[("graph")]
    end
```

The reason is that **LLM extraction is the expensive, unrepeatable step**, and the artifact pins its result:
- **Speed.** A cold build of `dataset_v7` takes tens of minutes of LLM time; about 42 min with Gemma 4 on an RTX 3060. A rebuild with every artifact fresh only relinks and takes seconds.
- **Cost.** With a hosted extractor, every re-extraction is paid again.
- **Reproducibility.** The same prompt can return different JSON on different runs. Relinking from the same artifacts always produces the same graph, with the same consensus weights and citation counts.
- **Inspection.** Each artifact is plain JSON. You can open it, diff it, or compare two extractors on the same file, which is how [`logs/extractor-eval-2026-12/`](logs/extractor-eval-2026-12/round1-5sets/README.md) was done.

The **link phase** reads every artifact and builds the graph from scratch:
1. It merges nodes and relations that several files share.
2. It computes each edge's consensus weight: `weight = min(1.0, confidence × source multiplier + 0.05 × (sources − 1))`.
3. It writes the graph to SQLite and each node's embedding to Qdrant.

The domain laws are not applied here. They are enforced when a question is answered (step 4 in question 6).

### 4. When is a file recompiled?

A manifest (`data/compiled/<dataset>/_manifest.json`) records each file's hash and the *compilation version*. The compilation version is a SHA-256 of the inputs that shape extraction: [`domain_prompts.json`](domain_prompts.json) without its query-time `reasoning` section, plus [`ir/schema.py`](ir/schema.py).

```mermaid
flowchart TD
    F["Source file"] --> H{"Content hash<br/>changed?"}
    H -->|yes| R["Recompile"]
    H -->|no| D{"Atomic file?<br/>(deterministic)"}
    D -->|yes| U["Reuse artifact"]
    D -->|no| V{"Extraction prompts or<br/>KIR schema changed?"}
    V -->|yes| R
    V -->|no| U
```

- **Glossaries** are cached one term at a time. Editing one `**Term**: …` line re-extracts that term only, not the whole glossary.
- **Forcing it:**
  - `--recompile` re-extracts everything;
  - `--clean` deletes the artifacts first;
  - `--keep-graph` skips wiping the graph before linking.
- **LLM responses** are also cached, in `data/llm_cache.db`, keyed by model, prompt and prompt version. A rebuild with the same model and prompts makes no LLM calls at all.

### 5. What are the three kinds of input?

| input | how it is compiled | LLM? | typical use |
|---|---|---|---|
| **Atomic `.md`** (YAML frontmatter: `node_id`, `layer`, `relations`, …) | parsed directly into KIR | no: deterministic, prompt changes never invalidate it | curated, reviewed knowledge |
| **`glossary.md`** (`**Term**: definition` per line) | one extraction call per term, cached per term | yes | the vocabulary of a folder |
| **Prose `.md` / `.pdf`** | split into chunks by meaning (PDFs via Docling), one extraction call per chunk | yes | raw documents |

**An atomic file** ([`…/01.01.01.0311_law_of_cosines.md`](dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/01.01.01.0311_law_of_cosines.md), shortened). The frontmatter is the node and its outgoing edges, written by hand. Edges point at other atomic files by `node_id`. The prose body becomes the node's description:

```markdown
---
node_id: "01.01.01.0311"
name: "Law of Cosines"
node_type: concept
layer: axiomatic
domain: euclidean_geometry
aliases: ["cosine rule"]
relations:
  - target_node_id: "01.01.01.0306"      # the Cosine Function atomic file
    relation: depends_on
    confidence: 1.00
    causality_type: hard
    reasoning: "The theorem is stated in terms of the cosine of the included angle, ..."
  - target_node_id: "01.01.01.0302"      # the Pythagorean Theorem atomic file
    relation: similar_to
    confidence: 1.00
---

# Law of Cosines

The Law of Cosines is a trigonometric theorem that relates the three side lengths of a planar
triangle to the cosine of one of its interior angles. ...
```

This file compiles to the `.kir.json` shown in question 2, without an LLM call.

**A glossary** ([`…/glossary.md`](dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/glossary.md)). One term per line. The LLM decides which concepts and relations each line contains:

```markdown
# Geometry and Topology Lexicon
**Betti Number**: A sequence of integers representing the number of k-dimensional holes in a topological space.
**Compactness**: A property ensuring every open cover of a space has a finite subcover, generalizing ...
...
**Euler Characteristic**: A topological invariant, often calculated as the alternating sum of ...
```

Every extraction prompt carries the **lexicon**, the terms of every glossary in the build. This keeps node names consistent across files. It also makes full-corpus prompts long, about 11k tokens, which is why the LLM server needs a large context ([Quick Start](#-quick-start)).

### 6. How is a question answered?

```mermaid
sequenceDiagram
    participant U as You
    participant R as Reasoner
    participant LLM as LLM
    participant V as Qdrant
    participant G as SQLite graph
    U->>R: question
    R->>LLM: 1. which entities and functional role?
    LLM-->>R: entities, role
    R->>V: 2. nearest nodes to the entities
    V-->>R: entry nodes (boosted by consensus)
    R->>G: 3. walk out from the entry nodes, both directions
    G-->>R: edges, decaying faster across pillars
    R->>R: 4. enforce domain laws, build the evidence matrix
    R->>LLM: 5. evidence matrix + question
    LLM-->>R: answer, conflicts first
    R-->>U: answer + the nodes and edges used
```

If no entry node matches, the reasoner answers "Insufficient verified knowledge for this query." and makes no synthesis call.

**A real run.** The benchmark question GEO-Q4 in [`_meta/questions.md`](dataset_v7/01_formal_sciences/01_mathematics/01_geometry_and_topology/_meta/questions.md) is stored with its expected value, so the answer can be scored automatically:

```markdown
# --- GEO-Q4: Hypotenuse Calculation ---
A right triangle has legs of length 3 and 4. What is the length of the hypotenuse?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01
```

The synthesis prompt, from `data/llm_logs/` (May 2026, `deepseek-r1:14b`), shortened. It contains the conflict table first, then the evidence, the question and the rules:

```markdown
### ⚠️ DOMAIN CONFLICTS DETECTED — Arbitration Required
| Concept [Domain] | vs. | Alternative [Domain] | Context | Weight |
| Pythagorean Theorem [euclidean_geometry] | **CONTRADICTS** | Non-Euclidean Geometry [non_euclidean_geometry] | Geometry | 0.77 |

### CAUSAL EVIDENCE
| Source Node | Relation | Target Node | Consensus Weight | Citations | Context Scope |
| Hypotenuse | part of | Right Triangle | 0.85 | 24 | Mathematics |
| Right Triangle | enables | Pythagorean Theorem | 0.85 | 24 | Mathematics |
| Law of Cosines | similar to | Pythagorean Theorem | 0.85 | 24 | Mathematics |
| Force | causes | Acceleration | 1.00 | 48 | Universal |
| ...  (45 rows in all)

### USER QUERY
A right triangle has legs of length 3 and 4. What is the length of the hypotenuse?

### ARBITRATION & SYNTHESIS RULES
1. Use ONLY the facts present in the KNOWLEDGE GRAPH EVIDENCE table below. Do not add, imply,
   or cite any external knowledge. If a fact is not in the table, say explicitly: 'The knowledge
   graph does not contain this data.'
...
6. FINAL ANSWER BLOCK: for a numeric answer, end with '### Final Answer' and a YAML block.
```

The answer, shortened:

````markdown
... we apply the Pythagorean Theorem. This theorem states that the square of the hypotenuse (c)
is equal to the sum of the squares of the other two sides ...  Thus, the hypotenuse measures 5 units.

### Final Answer
```yaml
value: 5.0
unit: ""
```
````

The answer is right and passes the benchmark. Note what it rests on, though:
- The matrix says only that the Pythagorean theorem *exists* and relates to right triangles. The formula itself came from the model's own knowledge, despite rule 1.
- The matrix also carries unrelated edges (`Force causes Acceleration`).

The [FAQ](#-faq) explains what this means.

### 7. Where does everything live?

```text
dataset_v7/                      your sources: pillars → subdomains → files
├── 01_formal_sciences/01_mathematics/01_geometry_and_topology/
│   ├── glossary.md              vocabulary (LLM, per-term cache)
│   ├── 01.01.01.0311_law_of_cosines.md   an atomic file (no LLM)
│   ├── _schema/domain_schema.json        domain laws for this level
│   └── _meta/questions.md, test_matrix.json   benchmark questions
data/                            everything generated (--db changes the location)
├── compiled/dataset_v7/*.kir.json, _manifest.json   compile output
├── knowledge_compiler.db        the linked graph (SQLite)
├── qdrant_data/                 node embeddings
├── llm_cache.db                 LLM response cache (always in ./data)
└── llm_logs/                    every prompt and response, for debugging
```

---

## 🔌 A practical FPGA example

This is a real question from the December 2026 evaluation, answered by Gemma 4 12B in three modes and rated blind by four judges. Every excerpt below is copied from the run's logs in [`logs/hybrid-eval-2026-12/`](logs/hybrid-eval-2026-12/README.md), shortened only where marked.

**The question** (FPGA benchmark, TOPIC3-Q2):

> A designer needs to safely transfer a 32-bit counter value from a 100MHz write clock domain to a 75MHz read clock domain. What is the correct implementation approach, and what encoding technique makes it safe?

### 1. What the knowledge base holds

The relevant knowledge is a curated atomic file, [`03.01.01.0106_asynchronous_fifo.md`](dataset_v7/03_applied_sciences/01_computer_engineering/01_digital_logic/03.01.01.0106_asynchronous_fifo.md). Its frontmatter is shortened here:

```yaml
name: Asynchronous FIFO
node_type: pattern
domain: fpga_fabric
functional_role: cdc
sources:
  - type: primary
    citation: "Cummings, C.E. (2002) Simulation and Synthesis Techniques for Asynchronous FIFO Design. SNUG San Jose 2002."
relations:
  - target_node_id: "03.01.01.0130"        # Multi-Bit CDC Corruption
    relation: fixes
    confidence: 0.98
    reasoning: "The Asynchronous FIFO keeps write and read pointers in their respective clock domains,
                crossing only Gray-coded pointer values through synchronizers; ..."
    context_scope: Multi-Bit CDC
  - target_node_id: "03.01.01.0107"        # Gray Code
    relation: depends_on
    confidence: 0.97
    reasoning: "The Asynchronous FIFO requires Gray-code-encoded pointers for its full and empty flag generation. ..."
    context_scope: FIFO Pointer Crossing
```

### 2. What each mode gave the model

| mode | context |
|---|---|
| **RAG** | the 10 most similar atomic files: Asynchronous FIFO, Multi-Bit CDC Corruption, Gray Code, Clock Domain Crossing, Two-FF Synchronizer, and 5 more |
| **Hybrid** | the same 10 files, plus 30 typed edges around them, plus 3 linked files that retrieval missed: Metastability, Handshake Protocol and Block RAM |
| **Graph alone** | no files; only an evidence table of edges from a graph walk |

Part of the hybrid's graph block, exactly as the model received it (long lines cut at "…"):

```text
=== KNOWLEDGE GRAPH LINKS ===
- Clock Gating --contradicts--> Clock Enable (w=0.95) [FPGA Fabric] — Clock gating manipulates the physical clock tree …
- Asynchronous FIFO --fixes--> Multi-Bit CDC Corruption (w=0.98) [Multi-Bit CDC] — The Asynchronous FIFO keeps write and
  read pointers in their respective clock domains, crossing only Gray-coded pointer values through synchronizers; …
- Asynchronous FIFO --depends_on--> Gray Code (w=0.97) [FIFO Pointer Crossing] — The Asynchronous FIFO requires
  Gray-code-encoded pointers for its full and empty flag generation. …
- Gray Code --prevents--> Multi-Bit CDC Corruption (w=0.81) [Universal] — Gray Code ensures that only one bit changes at a time …
- Asynchronous FIFO --utilizes--> Dual-Port Memory (w=0.81) [FPGA Fabric] — Dual-port memory is used to store data …
  … (30 edges in all)
```

### 3. The answers

**RAG**, the key sentence:

> ... the correct implementation approach ... is to use an **Asynchronous FIFO** ... The encoding technique that makes this transfer safe is **Gray code encoding**. By converting the counter values to Gray code before they are passed through the synchronizers, the design ensures that only one bit changes per increment.

**Hybrid**, the key sentence:

> ... is an **Asynchronous FIFO** ... In an Asynchronous FIFO, the pointers are converted to Gray code before being passed through the synchronizers. Gray code is a binary encoding where consecutive values differ by exactly one bit.

**Graph alone** reached the right pattern, but with an irrelevant justification:

> ... you should implement an Asynchronous FIFO. This approach is necessary because the scenario involves a Clock Domain Crossing (CDC), and the AXI Bus architecture specifically depends on CDC ...

### 4. How the judges rated them (0–3, blind)

| judge | graph alone | RAG | hybrid |
|---|---|---|---|
| DeepSeek-V4.1-Flash-1214 | 2 | 3 | 3 |
| Claude Fable 5.2 | 2 | 2 | 3 |
| Gemini 4 Argon | 2 | 2 | 3 |
| Grok 4.7 | 2 | 1 | 3 |

Their notes name the difference. RAG "conflates direct Gray-code counter synchronization with async FIFO pointer synchronization" (Gemini). It "mislabels direct Gray sync as a FIFO" (Grok). The hybrid "clearly explains async FIFO usage and how Gray code protects the FIFO pointers" (Gemini). Graph alone got the right idea, but each judge flagged its "irrelevant AXI" claim.

### 5. What this example shows, and what it doesn't

- **Both RAG and hybrid named the right pattern.** The graph's contribution was precision, not discovery.
  - What crosses the clock domains in an async FIFO is the Gray-coded **pointers**, not the data.
  - A Gray-coded counter can be synchronized directly, but that is a different technique from a FIFO.
  - Both points are stated in the edge reasons the hybrid received. The model's answer can't prove it used them, but the wording matches.
- **The `contradicts` edge (clock gating vs clock enable) was not relevant here,** and the answer correctly ignored it.
- **It is one question.** Across all 46 qualitative questions, the hybrid beat RAG on 10 and lost 2 ([results](logs/hybrid-eval-2026-12/README.md)).

**To reproduce it**, see the run script in [`logs/hybrid-eval-2026-12/scripts/`](logs/hybrid-eval-2026-12/scripts/run_all.sh). It needs LM Studio and the graph built from the `dataset-v7-compiled` release:

```bash
python tools/hybrid_rag_graph.py --mode hybrid --graph-db data/knowledge_compiler.db \
    --questions dataset_v7/_meta/questions_fpga.md --output out/fpga.json
```

---

## ❓ FAQ

**How is the LLM kept from answering from its own knowledge instead of the files?**
Partly. There are four mechanisms:
1. **It never sees the files.** The synthesis model receives only the evidence matrix: node names, relations, weights and scopes from the graph. It does not see the source documents or node descriptions.
2. **No evidence, no answer.** If retrieval finds no entry nodes, the reasoner returns "Insufficient verified knowledge for this query." and calls no LLM.
3. **Rule 1 of the synthesis prompt:** "Use ONLY the facts present in the KNOWLEDGE GRAPH EVIDENCE table", and say so when a fact is missing.
4. **Domain laws** remove forbidden edges (for example, a failure node "fixing" something) before the matrix is built.

None of these is a guarantee:
- Rule 1 is an instruction, and nothing checks the answer against it afterwards.
- The planned per-claim provenance trace was never built.
- In practice, models fill gaps from what they know. The GEO-Q4 run [above](#6-how-is-a-question-answered) computed the hypotenuse from a formula that is not in the graph. The v7.14 audit found graph-mode answers drawing on prior knowledge where the graph was silent ([`logs/v7.14/REPORT.md`](logs/v7.14/REPORT.md)).

Treat the graph as what *steers* the answer, not as a proof of where each sentence came from. To see exactly what the model was given, open the prompt and response in `data/llm_logs/`, which records every LLM call.

**Is it better than plain RAG?**
Not on what was tested. On the bundled benchmarks, naive RAG tied or beat the graph ([Project status](#project-status-closed)). The case the graph was designed for, sources that contradict each other, was never tested.

**What should I edit to add knowledge?**
Edit the sources, never the artifacts:
- **Curated knowledge:** add an atomic `.md` file, copying the shape of an existing one.
- **Vocabulary:** add a `**Term**: definition` line to the folder's `glossary.md`.

Then run `python main.py --path ./dataset_v7`. Only the changed file, or the one new glossary term, is recompiled. Then validate the dataset with `python tools/yaml_linter.py --dataset dataset_v7`.

**Can I edit a `.kir.json` by hand?**
It works until the next recompile of that file: when the source changes, the prompts change, or you pass `--recompile`. Then your edit is overwritten. It is useful for a quick experiment, not as a way to store knowledge.

**Do I need a GPU?**
- A folder of atomic files compiles without an LLM, but still needs the embedding model.
- Glossaries, prose and every query need an LLM. It can be local (LM Studio or Ollama; a 12 GB GPU is enough for Gemma 4 12B) or hosted (`KC_LLM_PROVIDER`; see [getting_started.md](docs/getting_started.md)).

**Which extraction model should I use?**
Of those compared in December 2026 on one glossary, hosted models were far more accurate than the local ones. DeepSeek-V4.1-Flash-1214 (API id `deepseek-flash`) cost $0.03 for the whole glossary. phi-4, the v7 default, recovered none of the hand-written relations. Results: [`logs/extractor-eval-2026-12/`](logs/extractor-eval-2026-12/round1-5sets/README.md).

**Can I try it without building anything?**
Almost. Download the compiled artifacts from the [`dataset-v7-compiled`](https://github.com/electro-logic/knowledge-compiler/releases/tag/dataset-v7-compiled) release, as in [Quick Start step 4](#4-build-the-knowledge-graph). The build then only links, with no LLM extraction. Questions still need an LLM. The artifacts are also the easiest way to look at what the extractor produced without running anything.

**Why is my first build slow, and the next one fast?**
The first build makes one LLM call per glossary term and per prose chunk. Later builds reuse the `.kir.json` artifacts and the LLM response cache ([question 4](#4-when-is-a-file-recompiled)).

---

## 🚀 Core Architecture (as built, v7.12–v7.13)

### 1. Seven-Layer Scientific Hierarchy
The engine enforces "Laws of the Land" via per-pillar `_schema/domain_schema.json` files that inherit from a global root via the `extends` field.
- **Layer Ranks:** A rigid causality chain spanning all sciences: **axiomatic (0) ➔ empirical (1) ➔ mechanistic (2) ➔ computational (3) ➔ systemic (4) ➔ behavioral (5) ➔ applied (6)**.
- **Causal Enforcement:** Higher layers cannot "cause" lower-rank phenomena. An applied FPGA failure can never be the source of an axiomatic theorem; an empirical force cannot be caused by an organizational decision.
- **Schema Cascade:** Every pillar, subdomain, and specialty owns a `_schema/domain_schema.json`. Children override parents (`extends` resolution), so axiomatic-only enforcement in mathematics coexists with applied-engineering rules in FPGA design.

### 2. Structured Law Enforcement
Domain laws are machine-readable objects in `domain_schema.json`, not text strings.
- **`ontology_law_no_phoenix`:** Failure nodes cannot be the source of curative relations (`fixes`, `mitigates`, `prevents`).
- **`functional_law_power_reset_isolation`:** Power-role nodes cannot directly fix reset-role failures.
- **`arbitration_law_fpga_supremacy`:** In FPGA-context queries, ASIC curative edges are suppressed when a `contradicts` edge exists for that node.

### 3. Domain Conflict Detection & Arbitration
The extraction and reasoning pipeline is built around the `contradicts` relation.
- **Extraction:** Three few-shot examples teach the LLM to detect cross-domain contradictions (e.g., "Clock Gating is an ASIC pattern but an FPGA anti-pattern") and emit a `contradicts` edge.
- **Evidence Matrix:** Conflicting edges appear in a dedicated **DOMAIN CONFLICTS DETECTED** section, shown before causal evidence so the synthesis LLM reads the conflict first.
- **Synthesis Rules:** Seven explicit arbitration rules instruct the model to use authority language (`DO NOT`, `MUST NOT`) and follow a hierarchy: FPGA Fabric > ASIC Design > Digital Logic.

### 4. Source-Normalized Consensus (v7.2)
The graph survives hallucination through multi-source agreement with source-authority weighting.
- **Source-Type Weighted Formula:** `weight = min(1.0, confidence * multiplier + 0.05 * (n_sources - 1))`
  - `multiplier = {primary: 1.0, secondary: 0.85, tertiary: 0.70}` — glossary nodes carry full authority; prose extractions are scaled.
  - Each additional corroborating chunk adds +0.05, preserving the extractor's calibrated confidence distribution.
- **Deterministic Hashing:** Relations use full 32-char MD5 hashes of `source_relation_target` to merge overlapping extractions without key collisions.

### 5. Incremental Compilation (v7.2.5, term-level cache v7.13)
Each source file compiles to a `.kir.json` artifact whose filename encodes the full dataset-relative path (`pillar__subdomain__file.md.kir.json`). On every build, only stale files are re-extracted by the LLM; all artifacts link in seconds. The compilation cache is always active in v7.6.2+.
- **Cold rebuild** (no artifacts): ~10 min.
- **Warm rebuild** (all fresh): < 30 s.
- **Single-file change**: ≈ LLM extraction time for that file only.
- **Single-term glossary edit** (v7.13): ≈ ~3-5 sec via the per-term cache that hashes each `**Term**: ...` line independently. Adding one entry to a 30-term glossary no longer triggers re-extraction of all 30 terms. See [`docs/performances.md`](docs/performances.md#1-glossary-cache-is-whole-file-not-per-term---fixed-in-v713).

### 6. Atomic Markdown Ingestion (v7.2+)
YAML-frontmatter `.md` files bypass the LLM entirely for deterministic, curated knowledge injection — no GPU required, no prompt sensitivity, recompile-immune. As of v7.5 every node carries a hierarchical string `node_id` (`{pillar}.{sub}[.{specialty}].{seq}`, e.g. `01.01.02.0413`) that encodes its taxonomic position and is validated by the linter against the directory layout.

### 7. Cross-Pillar Bridge Edges (v7.6)
Bridge edges connect nodes across the formal/natural/applied/social pillars and let the reasoner walk a multi-discipline causal chain in one traversal. Example: `concept_sine_function` (axiomatic, math) → `pattern_inclined_plane_analysis` (mechanistic, physics) lets the engine answer numeric questions like "What is the parallel gravity component on a 30° incline?" by composing the trigonometric identity with Newton's second law.

### 8. Functional-Role Filtering (v7.12)
- A fast, lightweight model (`phi4:14b`) extracts entities and a functional-role tag from each query.
- The deep reasoning model (`deepseek-r1:14b`) is reserved only for final synthesis.
- Functional roles (`power`, `reset`, `cdc`, etc.) bias retrieval to prevent semantic cross-contamination.
- v7.12 note: an earlier intent-classification step (root_cause / fix / alternative / explanation) drove per-query traversal direction. Phase 0c diagnostics ([`logs/v7.12/phase0c_direction_value.md`](logs/v7.12/phase0c_direction_value.md)) showed `forward ⊂ both` for every query's trace and no correctness benefit from forward-only — the intent machinery was removed. Direction is now hardcoded `both`; the functional-role bias is retained.

### 9. White-Box Traceability (The Provenance Matrix)
Every answer is fully auditable.
- **Evidence Matrix:** A Markdown table with Source/Target nodes, Consensus Weights, Citation counts, and Context Scope is injected into the synthesis prompt.
- **Conflict Section:** `contradicts` edges appear in a separate arbitration table before causal evidence.
- **Provenance Trace (planned, never built):** the design asked the synthesis LLM to list the edges behind each claim. It remained a `TODO(v6.8)` in [`reasoning/evidence.py`](reasoning/evidence.py) and is not in the synthesis rules, so answers do not cite edges. What *is* returned is the list of nodes and edges the walk reached.

### 10. Structured Answer Contract (v7.8)
Numeric answers ride on a deterministic contract instead of regex-parsing prose. For any question with a numeric `expected_value`, the synthesis LLM is contractually required (rule 6 of `domain_prompts.json`) to end its response with a `### Final Answer` section containing a fenced YAML block: `value: <bare float>` and `unit: "<SymPy-parseable string>"`. The analyzer (`tools/_score_helpers.extract_from_yaml_block`) reads the block directly. Both the live `--report-json` scoring path and the post-hoc rescore tool import from a single shared module so the two paths can never drift. This eliminated ~21 of 32 pre-v7.8 numeric "FAILs" that were actually extraction artifacts — the legacy whole-answer regex was grabbing the first signed number in coordinate echoes (e.g. "1" from "(1, 2)") instead of the prose conclusion.

### 11. Bridge-Aware Traversal (v7.9)
Entry-node selection and BFS decay both honour the graph's tier structure.
- **Adaptive entry-node selection** (`reasoning/traversal.py:_select_entry_nodes`): keep every candidate whose score is within `gap_threshold=0.25` of the top score, bounded by `min_keep=3` / `max_keep=15`. Replaces the legacy fixed `[:10]` cap. Math hub queries with tight score clusters keep up to 15 anchors; FPGA queries with sharp drop-offs narrow to 3-7.
- **Per-tier BFS decay** (`TIER_DECAY = {same_subdomain: 0.95, cross_subdomain: 0.80, cross_pillar: 0.65}`): a deeper-into-same-domain hop is semantically close to the query and propagates well; a math→physics cross-pillar hop is a large semantic jump and attenuates fast. At depth 4 the cross-pillar weight drops from 0.66 (legacy uniform 0.9) to 0.18 — strong suppression of contamination without killing legitimate bridges (BRG-Q1's sine→inclined-plane composition survives at depth 1-2).
- **Bidirectional traversal** (v7.12): the BFS walk runs `direction="both"` for every query. The v7.10 per-intent direction selector (`"both" if intent == "root_cause" else "forward"`) was removed after Phase 0c showed `forward ⊂ both` for every query's trace edge set, with no correctness benefit from forward-only walks.
- **Measured effect:** math edges/query down 17-28%, FPGA edges/query down 74%, cross-pillar fire rate down 0.6-0.9 pp in 5 of 6 folders (mechanics rises +0.56 pp — legitimately needs trig→physics composition, exactly the design target).

---

## ⚙️ The Pipeline Flow

1. **Ingestion:** `PDFLoader` (via IBM Docling) and `MarkdownLoader` extract text and complex layouts. `AtomicMarkdownLoader` parses YAML-frontmatter `.md` files directly to KIR — no LLM call.
2. **Compile Phase:** Each file is compiled to a `.kir.json` artifact. Only stale files are re-extracted. Artifacts are stored in `data/compiled/{dataset_name}/`.
3. **Semantic Chunking:** `SemanticChunker` groups sentences by numpy-accelerated centroid drift, protecting hardware-specific regex (e.g., `1.2V`).
4. **Extraction:** LLM generates a structured `IRBatch` (JSON) with `layer`, `domain`, `functional_role`, and `context_scope` on every node and relation. Three few-shot examples cover basic physics, cross-domain contradictions, and failure-fix patterns.
5. **Link Phase:** All `.kir.json` artifacts are loaded and bulk-committed to SQLite + Qdrant from a cleared graph. Consensus weights and citation counts are always reproducible from artifacts.
6. **Ontology Gatekeeper:** designed to validate relations against the `domain_schema.json` laws before storage. Since v6.3 the build-time validator (`graph/ontology_validator.py`) is no longer called, so the laws are enforced at query time only, by `reasoning/law_enforcer.py`.
7. **Densification:** A pruner pass removes low-consensus, single-source noise from the graph.
8. **Reasoning:** A bidirectional graph walk under per-tier weight decay synthesizes a physics-compliant, arbitrated response using a split fast/deep model architecture.

---

## 🛠️ Tech Stack

| Component | Tool |
|---|---|
| LLM runtime | [LM Studio](https://lmstudio.ai/) OpenAI-compatible server (`KC_LLM_PROVIDER=lmstudio`). The original Ollama path is still in the code and is the default when the env var is unset. |
| Extraction / analysis / reasoning LLM | Any LM Studio chat model. Tested with `google/gemma-4-12b-qat` (one model for all roles, ~7 GB). The archived v7 results used Ollama `phi4:14b` + `deepseek-r1:14b`. |
| Embeddings | `text-embedding-mxbai-embed-large-v1` via `/v1/embeddings` (the same model as the archived results) |
| Vector Store | Qdrant (local persistent, `data/qdrant_data/`) |
| Graph Store | SQLite 3 with WAL journal mode (`data/knowledge_compiler.db`) |
| Artifact Cache | `.kir.json` files in `data/compiled/` with SHA-256 compilation versioning |
| Validation | Pydantic v2 with `BeforeValidator` defensive coercion |
| PDF ingestion | IBM Docling (pulls in PyTorch) |
| UI | Streamlit + PyVis |

Tested on Ubuntu 26.04, Python 3.14, RTX 3060 12 GB.

---

## 🚦 Quick Start

### 1. Install dependencies
```bash
uv venv --python 3.14 .venv && source .venv/bin/activate
uv pip install -r requirements.txt
```
Plain `python3 -m venv` + `pip install -r requirements.txt` works too.

### 2. Start LM Studio and load the models
Install [LM Studio](https://lmstudio.ai/), then:
```bash
lms get google/gemma-4-12b-qat
lms get mixedbread-ai/mxbai-embed-large-v1
lms server start --port 1234
lms load google/gemma-4-12b-qat --identifier gemma-4-12b-qat --context-length 24576 --parallel 2 -y
lms load text-embedding-mxbai-embed-large-v1 -y
```
`--context-length` is one pool **shared** by all `--parallel` slots. An extraction prompt carries the vocabulary of every glossary in the build: about 4k tokens for one folder, about 11.3k for the whole of `dataset_v7`. So allow about 12k per slot. (KC's own `--ctx` flag does not size anything on this path; it only labels the logs.) With 2 slots and `KC_TERM_WORKERS=2` (set in `lmstudio.env`), glossary extraction runs about 1.65× faster than serial. On an NVIDIA card, select a CUDA engine (`lms runtime ls`, then `lms runtime select <llama.cpp …cuda… engine>`); on an RTX 3060 it extracted about 15% faster than the default Vulkan engine. LM Studio updates can reset that choice and stop the server. With Vulkan on a 12 GB card, 4 slots ran out of VRAM next to Gemma 12B; with CUDA they loaded but weren't benchmarked. To use another chat model, load it with a different `--identifier` and set `KC_EXTRACTION_MODEL` / `KC_REASONER_MODEL` to match.

### 3. Point the pipeline at LM Studio
```bash
source lmstudio.env
```
This sets `KC_LLM_PROVIDER`, `KC_LLM_BASE_URL` and the `KC_*_MODEL` defaults that `main.py`, the web UI, the benchmark and the RAG baseline all read.
It also sets `KC_LLM_REASONING_EFFORT=none`. Gemma 4 thinks by default, and on extraction prompts it spends the whole token budget reasoning and returns nothing.

> **Check model ids carefully.** If `KC_EMBEDDING_MODEL` names a model that isn't loaded as an embedding model, LM Studio silently answers with whichever embedder *is* loaded. The embedding client checks the model name in each response and raises an error when they differ; `lms ps` shows what is loaded.

### 4. Build the knowledge graph

**Shortcut: skip LLM extraction.** The release [`dataset-v7-compiled`](https://github.com/electro-logic/knowledge-compiler/releases/tag/dataset-v7-compiled) has every `.kir.json` artifact for `dataset_v7`. They were extracted by `phi4:14b` in May 2026, the v7 graph the reports describe. Unzip it into `data/`:

```bash
unzip dataset_v7-compiled.zip -d data/
```

The build below then reuses all 163 artifacts and only links them. No extraction calls are made; only the embedding model runs, plus the LLM for the 13 bundled test questions. Tested on 2026-12-18 on an RTX 3060: 143 s in all, giving 345 nodes and 532 edges. This holds as long as `domain_prompts.json`, `ir/schema.py` and the source files are unchanged. Without the zip, the first build extracts everything with your LLM: about 42 minutes with Gemma 4 on an RTX 3060.
```bash
# First build (compiles all files + links)
python main.py --path ./dataset_v7 --densify

# Subsequent builds: incremental, keep existing graph
python main.py --path ./dataset_v7 --densify --keep-graph
```

A cold build of `dataset_v7` takes ~42 min with Gemma 4 12B on an RTX 3060, mostly glossary extraction at ~10 s per term. Warm rebuilds reuse the compiled artifacts.

### Hosted models (optional)

The same pipeline can extract with a hosted model:

- **DeepSeek, or any OpenAI-compatible API:** set `KC_LLM_BASE_URL=https://api.deepseek.com`, `KC_LLM_API_KEY_FILE=<file holding the key>` and `KC_EMBED_BASE_URL=http://localhost:1234`, which keeps embeddings local. Set `KC_EXTRACTION_MODEL` / `KC_REASONER_MODEL` to `deepseek-flash`, and `KC_TERM_WORKERS=4`. The geometry glossary cost $0.03. The December 2026 runs were with DeepSeek-V4.1-Flash-1214. The API serves it under the alias `deepseek-flash` and reports no version, so a later run may reach a newer release.
- **Claude** (`KC_LLM_PROVIDER=anthropic`, official SDK): [`tools/claude_batch.py`](tools/claude_batch.py) records the extraction prompts, sends them as one Message Batch at half price after a worst-case budget check, and loads the answers into KC's cache. The build then runs from the cache.

### 5. Query (CLI)
```bash
python main.py --path ./dataset_v7 --query "Should I use Clock Gating in an FPGA?"
```

### 6. Launch the dashboard (Web UI)
```bash
streamlit run web_ui.py
```

---

## ⚙️ CLI Reference

```
python main.py [OPTIONS]

Required:
  --path PATH          Directory containing .md, .pdf, or .json dataset files

Build options:
  (default)            Use the compilation cache, recompile stale files, wipe SQLite+Qdrant before linking
  --keep-graph         Skip the SQLite/Qdrant wipe (incremental linking on top of existing graph)
  --recompile          Force recompile all files before linking
  --clean              Delete compiled artifacts before rebuild, forcing full recompile
  --rebuild            [DEPRECATED] Now the default; emits a stderr notice. Removed in v7.8.0.
  --densify            Run the graph densification (pruning) pass after ingestion
  --cleanup            Merge duplicate nodes and remove self-loops
  --resolve-synonyms   Merge near-duplicate nodes via vector similarity
  --workers N          Parallel ingestion workers (default: 1)
  --ctx N              LLM context window for extraction/synthesis (default: 6144). Ollama only;
                       with LM Studio the window is set by `lms load --context-length`
  --analysis-ctx N     LLM context window for entity / functional-role analysis only (default: 512)

Model options:
  --model MODEL        Extraction + analysis model (default: $KC_EXTRACTION_MODEL, else phi4:14b)
  --reasoner MODEL     Deep synthesis model (default: $KC_REASONER_MODEL, else deepseek-r1:14b)
  --embedding MODEL    Embedding model (default: $KC_EMBEDDING_MODEL, else mxbai-embed-large)

Query options:
  --query "QUESTION"   Run a single query and exit
  --batch FILE         Path to a .md file with `# --- ID: Topic ---` headers and
                       optional `> expected_value:` annotation blocks. Multi-line
                       question text is joined; `> ...` lines attach to the
                       preceding question.
  --report-json PATH   With --batch: write a structured JSON report (entry nodes,
                       traversed edges with bridge_tier, numeric pass/fail).
                       See docs/development.md §9 for analyzer/rescore tooling.
  --diagnose           Run calibration and structural diagnostic after build
```

---

## 📂 Dataset Format

Place documents in your dataset directory. Supported formats:

| File | Purpose |
|---|---|
| `glossary.md` | Canonical vocabulary — nodes extracted here are "glossary-protected" and override dataset extractions |
| `*.md` (prose) | Primary source documents — chunked and sent to the LLM for extraction |
| `*.md` (atomic) | YAML-frontmatter structured files — parsed directly to KIR without LLM, deterministic |
| `*.pdf` | PDF documents (requires Docling / Tesseract) |
| `*.json` | Pre-extracted KIR batches (bypass LLM, inject directly) |
| `questions.md` | One question per line — auto-runs as batch queries after build |

---

## 🔗 Related work

A short survey in December 2026 placed KC among existing projects. The full list, with stars, licenses and the method, is in [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md).

- **The core mechanics are mainstream.** LLM graph extraction and graph + vector retrieval are well served by [Microsoft GraphRAG](https://github.com/microsoft/graphrag), [LightRAG](https://github.com/HKUDS/LightRAG) and the graph features of [LlamaIndex](https://github.com/run-llama/llama_index) and [LangChain](https://github.com/langchain-ai/langchain). KC's hybrid result agrees with them.
- **Conflict handling is where the big projects are only starting.**
  - [Graphiti](https://github.com/getzep/graphiti) settles conflicting facts by time: newer facts invalidate older ones.
  - [cognee](https://github.com/topoteretes/cognee) is adding contradiction detection at ingestion.
  - KC was designed to settle them by context and by consensus across sources.
- **Many small projects** explore hybrid GraphRAG, contradiction detection and "compiling" notes into a wiki. Most are recent experiments with few users; half of the 26 found have no stars.
- **Not found in the survey:** typed edges carrying both a context scope and a multi-source consensus weight, and a published result in which the graph alone loses to RAG while the graph on top of RAG wins. Four searches can't prove absence.

**If the work continues,** the practical route is a conflict and consensus layer on top of LightRAG or Graphiti, tested on the conflicting-sources corpus that never ran ([`docs/v8/CLOSING.md`](docs/v8/CLOSING.md)), not a new engine.

---

## 📚 Documentation

| Document | Contents |
|---|---|
| [`docs/getting_started.md`](docs/getting_started.md) | Installation, build workflow, CLI reference, dataset format |
| [`docs/development.md`](docs/development.md) | Architecture deep-dive, KIR schema, pipeline phases, developer invariants |
| [`docs/architecture_glossary.md`](docs/architecture_glossary.md) | Consensus math, query pipeline concepts, ingestion and cache concepts |
| [`docs/dataset.md`](docs/dataset.md) | Atomic file authoring guide, taxonomy, AI authoring prompt |
| [`docs/release notes.md`](docs/release%20notes.md) | Per-version changelog with rationale |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | Phases that were planned when development stopped (historical) |
| [`docs/v8/CLOSING.md`](docs/v8/CLOSING.md) | Why the project closed, and the one experiment worth running first |
| [`docs/REBUILD_SPEC.md`](docs/REBUILD_SPEC.md) | What the project established, and a specification for rebuilding it |
| [`docs/FUTURE_IDEAS.md`](docs/FUTURE_IDEAS.md) | Untested directions: an executable formula layer, a physics formula graph, products |
| [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md) | Survey of similar projects (December 2026) and where KC stands among them |
| [`docs/CHANGELOG.md`](docs/CHANGELOG.md) | Technical changelog (developer-facing) |

---

## License

The code, datasets and documentation are released under the [MIT License](LICENSE).
