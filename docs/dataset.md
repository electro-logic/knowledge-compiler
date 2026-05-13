# Knowledge Compiler — Dataset Authoring Guide

**File:** `docs/dataset.md`  
**Purpose:** Complete reference for authoring atomic knowledge files and operating the compiler.  
Copy the AI prompt at the end, replace the topic list only, and hand it to any AI assistant.

---

## What Is This System

The Knowledge Compiler transforms atomic Markdown files into a probabilistic knowledge graph. Each file represents exactly one concept, pattern, or failure. The compiler extracts causal relations between files and uses them to answer multi-hop reasoning questions with auditable provenance.

The system supports two authoring modes:

- **Atomic path (preferred):** Hand-authored `.md` files with YAML frontmatter. Deterministic, no LLM extraction needed, compiles in milliseconds per file.
- **Prose path (legacy):** Free-form documents chunked and extracted by a local LLM. Used for existing documentation where atomic authoring is impractical.

---

## Folder Taxonomy

The dataset follows OECD academic classification mapped to university department structure. When adding a new topic, place it in the deepest existing folder that matches, or create a new subfolder following the numbering pattern. Folder names match Wikipedia's main category structure for that discipline.

```
dataset_v7/
│
├── 01_formal_sciences/
│   ├── 01_mathematics/
│   │   ├── 01_geometry_and_topology/     Euclidean geometry, trigonometry, topology
│   │   ├── 02_linear_algebra/            Vectors, matrices, determinants, systems
│   │   ├── 03_analytic_geometry/         Coordinate geometry, conic sections
│   │   ├── 04_calculus_and_analysis/     Limits, derivatives, integrals, series
│   │   ├── 05_probability_and_statistics/ Probability, distributions, inference
│   │   ├── 06_discrete_mathematics/      Combinatorics, graph theory, logic
│   │   └── 07_number_theory/             Primes, modular arithmetic, divisibility
│   ├── 02_logic_and_foundations/         Propositional logic, set theory, proofs
│   └── 03_computer_science_theory/
│       ├── 01_algorithms_and_complexity/ Big-O, sorting, dynamic programming
│       ├── 02_formal_languages/          Automata, grammars, regular expressions
│       └── 03_computability_theory/      Turing machines, decidability, halting
│
├── 02_natural_sciences/
│   ├── 01_classical_mechanics/           Newton's laws, kinematics, statics
│   ├── 02_electromagnetism/              Maxwell's equations, circuits, fields
│   ├── 03_thermodynamics/                Laws of thermodynamics, entropy
│   ├── 04_quantum_physics/               Wave function, tunneling, uncertainty, confinement, QHO  (v7.13)
│   ├── 05_optics_and_waves/              Wave behavior, interference, lenses
│   ├── 06_materials_science/             Crystallography, band theory, defects
│   └── 07_biochemistry/                  Enzyme catalysis, Michaelis-Menten kinetics, cooperative binding  (v7.13)
│
├── 03_applied_sciences/
│   ├── 01_computer_engineering/
│   │   ├── 01_digital_logic/            Boolean algebra, flip-flops, CDC, FPGA
│   │   ├── 02_fpga_and_asic_design/      Synthesis, timing closure, power
│   │   ├── 03_computer_architecture/     ISA, pipelines, cache, memory hierarchy
│   │   ├── 04_embedded_systems/          RTOS, peripherals, firmware
│   │   ├── 05_operating_systems/         Scheduling, memory management, IPC
│   │   └── 06_computer_networks/         TCP/IP, routing, protocols
│   ├── 02_electrical_engineering/
│   │   ├── 01_circuit_theory/            Ohm's law, Kirchhoff, op-amps
│   │   ├── 02_signal_processing/         Fourier, filters, sampling
│   │   ├── 03_rf_and_communications/     Modulation, antennas, link budget
│   │   ├── 04_control_systems/           PID, stability, Laplace domain
│   │   └── 05_nanoelectronics/           MOSFET physics, oxide tunneling, FinFET, near-threshold  (v7.13)
│   ├── 03_software_engineering/
│   │   ├── 01_algorithms_and_data_structures/
│   │   ├── 02_programming_paradigms/
│   │   └── 03_software_architecture/
│   ├── 04_systems_engineering/           Requirements, integration, verification
│   └── 05_aerospace_engineering/         Orbital mechanics, radiation hardening
│
├── 04_social_sciences/
│   ├── 01_cognitive_psychology/          Bias, memory, decision-making
│   ├── 02_organizational_behavior/       Team dynamics, Conway's Law
│   ├── 03_economics/
│   │   ├── 01_microeconomics/
│   │   ├── 02_macroeconomics/
│   │   └── 03_behavioral_economics/
│   └── 04_decision_science/              Game theory, utility, risk
│
└── 99_cross_cutting/                     Concepts genuinely spanning multiple pillars
```

Each subdirectory contains:
- Atomic `.md` files (numbered, one concept each)
- `glossary.md` — sibling of the atomic files, ingested as part of the corpus (not metadata)
- `_meta/` directory: `questions.md`, `test_matrix.json`
- `_schema/domain_schema.json` inheriting from the parent schema

**The `_meta/` and `_schema/` directories are never ingested.** They use underscore prefixes which the ingestion pipeline skips automatically. `glossary.md` lives at the directory root, alongside the atomic files it describes.

### Glossary Placement

Every directory containing atomic `.md` files must have a sibling `glossary.md`. Glossaries are not metadata — they ride alongside the atomic files they describe and are ingested as part of the corpus. They live at the directory root, not under `_meta/`. The `_meta/` directory is reserved for compiler-ignored authoring artifacts (`questions.md`, `test_matrix.json`).

Directories that contain only subdirectories (e.g. `01_mathematics/` which holds only `01_geometry_and_topology/`, `02_linear_algebra/`, etc.) do not currently carry an umbrella glossary. The compiler walks the tree and only finds glossaries at leaf subdomains. Whether umbrella glossaries earn their keep is a v7.7+ question.

Glossary file format: `# {Subdomain Name} Lexicon` heading, then `**{Term}**: {definition}.` lines, alphabetical, one entry per line. The math glossaries (`01_formal_sciences/01_mathematics/02_linear_algebra/glossary.md` etc.) are the reference.

### SI Units (v7.6.2+)

Concept nodes representing physical quantities carry an optional `si_unit` string in their YAML frontmatter:

```yaml
name: Force
node_type: concept
si_unit: "N"
```

Format conventions:

- **SymPy-parseable strings.** Multiplication is `*`, division is `/`, power is `**`. Example: `"kg*m/s**2"`.
- **Common derived units are acceptable** when they're standard in the field: `N` (force), `J` (energy), `Hz` (frequency), `Pa` (pressure), `W` (power), `C` (charge), `V` (voltage), `A` (current); `"ohm"` for electrical resistance (ASCII-safe).
- **Base SI units when no standard derived name applies**: `"kg"`, `"m"`, `"s"`, `"K"`, `"mol"`, `"cd"`, `"m/s**2"`, `"m**2"`, etc.
- **Leave the field absent** (do not write `si_unit: null` explicitly) for concepts that are not physical quantities: mathematical objects, algorithms, geometric setups, failure modes, meta-concepts, organisational principles.

Place the field next to `functional_role`, immediately above `aliases:` — that's the optional-metadata block.

The field is currently informational only. v7.10 will add a numeric guardrail that uses `si_unit` for unit-mismatch detection in answers; v7.11 will use it for dimensional bookkeeping in equation nodes. Neither does validation today, so author with reasonable judgement and the v7.10 linter will catch format issues when they matter.

### Root vs Subdomain Glossaries (v7.6.2+)

The multi-glossary loader assigns each `glossary.md` a directory-derived dotted scope prefix. The most-specific glossary wins for any node within its scope:

- `dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/glossary.md` protects nodes whose `node_id` starts with `01.01.02.`
- `dataset_v7/02_natural_sciences/01_classical_mechanics/glossary.md` protects nodes starting with `02.01.`
- `dataset_v7/glossary.md` is the **fallback for cross-cutting concepts only** — universal terms like `Dimensional Analysis`, `Newton (N)`, `SI Units` that span multiple pillars and don't belong to any single subdomain.

**Edit-workflow note.** An expert curating one subdomain glossary cannot conflict with another subdomain — the scoping rule isolates them. To add a new term, edit the **most-specific** glossary that covers your node's scope. The root glossary is rarely the right answer; use it only for terms that genuinely span pillars (units, conventions, dimensional analysis).

**Acronym handling.** Per-subdomain glossaries that own a term should mention the parenthesised acronym in the entry title where the acronym is in genuinely common technical use (`**Force (F)**:`, `**Block RAM (BRAM)**:`, `**Phase-Locked Loop (PLL)**:`). Always also list the acronym in the corresponding atomic file's `aliases:` frontmatter so query-side alias matching keeps working.

---

## Atomic File Format

Every file must follow this exact structure. No extra fields. No missing required fields.

```yaml
---
node_id: "01.01.02.0413"       # See ID Assignment section below
name: "Matrix Definition"
node_type: concept              # concept | pattern | failure
pillar: 01_formal_sciences      # Top-level directory, must match
layer: axiomatic                # See Layer Enum below
domain: linear_algebra          # Matches _schema/domain_schema.json
functional_role: null           # null | timing | power | cdc | reset |
                                # radiation_hardening | organizational
aliases: ["matrix", "rectangular array"]
sources:
  - type: secondary             # primary | secondary | tertiary
    citation: "Strang, G. (2016). Introduction to Linear Algebra, 5th ed."
schema_version: "7.0"
relations:
  - target_node_id: "01.01.02.0414"
    relation: enables
    confidence: 0.95
    causality_type: hard
    context_scope: Mathematics
    reasoning: "One precise sentence. No padding."
---

# Matrix Definition

Prose body here. 180–300 words (hard ceiling 380).
```

**Every relation must declare a `context_scope`.** This is a required field on each relation per `schemas/atomic_node.schema.json`; omitting it fails the linter. Use the scope tag that matches the relation's domain (`Mathematics`, `Classical Mechanics`, `FPGA Fabric`, `Digital Logic`, etc.). For cross-pillar bridge edges, use the *target's* domain — the relation lives in the target's reasoning context.

---

## ID Assignment

Node IDs use the format: `{pillar}.{subdomain_path}.{sequence:04d}`

The prefix comes from the directory numbers joined by dots:

```
01_formal_sciences/01_mathematics/02_linear_algebra/  →  prefix 01.01.02
02_natural_sciences/01_classical_mechanics/            →  prefix 02.01
03_applied_sciences/01_computer_engineering/01_digital_logic/  →  prefix 03.01.01
```

**To find the next available ID in a folder:**
1. List all `.md` files in the target directory (not `_meta/`)
2. Extract the 4-digit sequence from each filename (the number after the last dot in the prefix)
3. Take the maximum sequence number found
4. Use max + 1 as the next ID

Example: if the folder contains `01.01.02.0412_determinant_2x2.md`, the next file gets ID `01.01.02.0413`.

If the folder is empty, start at `0001` for that subdomain.

**File naming:** `{node_id}_{slug}.md` where slug is the concept name lowercased with underscores. Example: `01.01.02.0413_matrix_definition.md`

**Rules:**
- Never renumber existing files — append only
- IDs encode creation order, not conceptual order. Use file names and directories for navigation.
- The linter validates that the ID prefix matches the file's directory path.

---

## Layer Enum

Seven values representing the abstraction level of the concept:

| Layer | Rank | Use for |
|-------|------|---------|
| `axiomatic` | 0 | Mathematical definitions, theorems, formal proofs |
| `empirical` | 1 | Observed physical phenomena, measured quantities |
| `mechanistic` | 2 | Causal models and laws explaining empirical observations |
| `computational` | 3 | Algorithms, procedures, step-by-step methods |
| `systemic` | 4 | Composed systems of interacting components |
| `behavioral` | 5 | Agent decisions, psychology, social patterns |
| `applied` | 6 | Domain-specific engineering applications |

**Assignment guide:**
- Math **concepts** (definitions, theorems): `axiomatic`
- Physics **concepts** (phenomena, measured properties): `empirical`
- Applied physics **laws** (F=ma, Ohm's law): `mechanistic`
- **Patterns** (algorithms, procedures): `computational`
- **Failures** (domain-specific failure modes): `applied`
- **Social/behavioral** concepts: `behavioral`

---

## Valid Relation Types

Use **only** these 15 values. The linter rejects anything else.

```
causes      prevents    fixes       enables     depends_on
implements  part_of     contradicts similar_to  trades_off
increases   decreases   used_in     implies     mitigates
```

**Direction discipline — the most common mistakes:**

| Use | When |
|-----|------|
| `enables` | A directly makes B possible. Theorem → pattern that uses it. |
| `used_in` | A is an ingredient of B. Hypotenuse is used_in the sine ratio. |
| `implements` | A is the procedural realization of B. Pattern → concept it applies. |
| `depends_on` | A requires B to be valid. Pythagorean theorem depends_on right triangle. |
| `contradicts` | A and B are incompatible in specific contexts. Must add `context_scope`. |
| `similar_to` | A and B are conceptually analogous. Omit `causality_type` (similarity has no causal semantics). |

**Causality type rules** (v7.6.4 — canonical, runtime-enforced):

> **Allowed values: `hard` or `correlative` only.** The field is optional.
> **`soft` is rejected** by the linter, the Pydantic model (`Optional[Literal["hard", "correlative"]]`), and the JSON schema enum. Do not author it. If you encounter it in legacy material, replace with `correlative`.

- `hard` — mathematical or physical necessity. Proven theorems, physical laws.
- `correlative` — observed association, including "best practice" / "often required" patterns and statistical correlations. Use this for any relation that isn't strictly mechanical.
- **Field is optional.** Omit entirely on `similar_to` and `trades_off` (no causality semantics) and on relations where the association isn't inherently causal.
- Behavioral-layer nodes should use `correlative` or omit the field; `causality_type: hard` from a behavioral node triggers a linter warning.
- The previously-permitted `soft` value was reserved for procedural/best-practice patterns; map it to `correlative` (which subsumes the original meaning). The v7.6.4 sprint migrated 24 corpus instances. The linter now rejects `causality_type: soft`.

---

## Prose Body Rules

1. **Length:** 180–300 words (hard ceiling 380). Below 180 = too thin for semantic embedding. The 512-token embedding hard limit is the actual constraint; 300 words leaves headroom, and 380 words is roughly 495 tokens — the empirically-tested upper bound at which mxbai-embed-large still produces non-truncated vectors. The earlier 250-word target was conservative against a misread of the limit. The corpus currently has 17 files in the 344–365 range (mostly digital_logic explainers); these are within bounds and not flagged.

2. **Structure:** definition → properties → significance → connection to adjacent domain

3. **Final sentence:** Always connect to an adjacent discipline (physics, engineering, or another math subdomain). This improves cross-pillar retrieval.

4. **Style:** State facts directly. Remove filler adverbs.

   | Avoid | Use instead |
   |-------|-------------|
   | "strictly defines" | "defines" |
   | "universally accepted" | "accepted" |
   | "definitively establishes" | "establishes" |
   | "absolutely requires" | "requires" |

5. **Exactly one H1 heading** matching the concept name. No subheadings. No bullet points. No numbered lists.

6. **Avoid LaTeX.** Write math in prose: `a squared plus b squared equals c squared`. The embedding model tokenizes dollar signs inconsistently.

---

## Source Types and Confidence

| Type | Weight | Use when |
|------|--------|----------|
| `primary` | 1.0 | Peer-reviewed papers, original texts, authoritative standards |
| `secondary` | 0.85 | Textbooks, university lecture notes, technical manuals |
| `tertiary` | 0.70 | Encyclopedias, blog posts, unverified sources |

**Confidence threshold (v7.6.4):** below 0.70 should be omitted from a final relation set. The linter warns on values below this threshold unless the file's slug ends in `_unverified` (the legitimate exception for files that intentionally encode speculative content — e.g., `03.01.01.0142_four_ff_synchronizer_unverified.md`). Disputed or low-evidence claims should either be authored as `_unverified` or strengthened with additional sources before reaching ≥0.70.

---

## Benchmark Question Format

Place questions in `_meta/questions.md`:

```markdown
# --- LABEL: Short Description ---
Full question text here?
> expected_value: 49.0        # Numeric answer (omit for text questions)
> expected_unit: N
> tolerance: 0.1
```

Each `_meta/` should contain:
- `questions.md` — questions within this subdomain
- `questions_integration.md` — questions spanning this subdomain and adjacent ones
- `test_matrix.json` — machine-readable rubric with `must_contain`, `must_not_contain`, `must_compute`

**Numeric question design principle:** The answer must require traversing at least two concept nodes. It should be unreachable by guessing or by general LLM knowledge alone.

```
Good: "A 10kg block on a 30° incline — what is the parallel gravity component?"
      Requires: sine_function → inclined_plane_analysis → calculation (49.0 N)

Bad:  "What is 5 × 9?"
      Tests a calculator, not the knowledge graph.
```

### Synthesis Contract (v7.8+)

For any question whose `expected_value` is numeric, the synthesis LLM is contractually required (rule 6 of `domain_prompts.json:reasoning.synthesis_instructions`) to end its response with a `### Final Answer` section containing a fenced YAML block:

````markdown
The parallel gravity component is approximately 49 newtons …

### Final Answer
```yaml
value: 49.0
unit: "N"
```
````

- `value` is a bare float (not a string, not "approximately 49", not "49 ± 0.1") — one number.
- `unit` is a SymPy-parseable string in double quotes (`"N"`, `"m/s**2"`, `"kg"`, `"rad"`, `"s"`, `""` for dimensionless) matching the corpus `si_unit` convention.
- Qualitative questions (those asking "why", "how", "what happens when") omit the block.

The parser (`tools/_score_helpers.extract_from_yaml_block`) reads this block and is the authoritative numeric-extraction path. Older `> extraction_pattern: ...` annotations were removed in v7.8 — the scorer no longer needs them.

---

## Operator Workflow

### After receiving files from an AI authoring session

```bash
# 1. Place files in the correct dataset_v7 subdirectory
#    (AI should have specified the correct path based on the taxonomy)

# 2. Validate all files
python tools/yaml_linter.py --dataset ./dataset_v7

# 3. Compile (incremental — only new or changed files are reprocessed)
python main.py --path ./dataset_v7 --rebuild --densify

# 4. Run diagnostics to check graph health
python main.py --path ./dataset_v7 --diagnose

# 5. Run the relevant subdomain benchmark
python benchmark/run_benchmark.py \
  --dataset ./dataset_v7 \
  --questions ./dataset_v7/01_formal_sciences/01_mathematics/02_linear_algebra/_meta/questions.md

# 6. (Optional) Check cache statistics
python tools/cache_admin.py --stats

# 7. (Optional) Check bridge edge health across pillars
python tools/bridge_health.py --dataset ./dataset_v7
```

### After a full rebuild from scratch

```bash
# Force recompile everything (ignores compilation cache)
python main.py --path ./dataset_v7 --rebuild --recompile --densify

# Run all benchmarks sequentially
for questions_file in $(find ./dataset_v7 -name "questions.md" -path "*/_meta/*"); do
  python benchmark/run_benchmark.py \
    --dataset ./dataset_v7 \
    --questions "$questions_file"
done
```

### When adding a new subdomain

```bash
# 1. Create the directory structure
mkdir -p dataset_v7/01_formal_sciences/01_mathematics/04_calculus_and_analysis/_meta
mkdir -p dataset_v7/01_formal_sciences/01_mathematics/04_calculus_and_analysis/_schema

# 2. Create the domain schema (copy nearest parent and customize)
cp dataset_v7/01_formal_sciences/_schema/domain_schema.json \
   dataset_v7/01_formal_sciences/01_mathematics/04_calculus_and_analysis/_schema/domain_schema.json

# 3. Add the new domain string to domain_schema.json
# 4. Run the linter to verify the new schema is valid
python tools/yaml_linter.py --dataset ./dataset_v7
```

### Checking for regressions

The primary regression contract is the FPGA and mechanics benchmarks:

```bash
# These must always pass — they are the locked baseline
python benchmark/run_benchmark.py \
  --dataset ./dataset_v7 \
  --questions ./dataset_v7/03_applied_sciences/01_computer_engineering/01_digital_logic/_meta/questions.md

python benchmark/run_benchmark.py \
  --dataset ./dataset_v7 \
  --questions ./dataset_v7/02_natural_sciences/01_classical_mechanics/_meta/questions.md
```

If either benchmark degrades after adding new content, investigate whether the new nodes are interfering with entry point retrieval or traversal scoring.

---

## AI Authoring Prompt

Copy everything below the line. Replace only `[TOPIC LIST]`. Hand to any AI assistant.

---

```
You are authoring atomic knowledge files for the Knowledge Compiler dataset.
Read all instructions before generating any file.

═══════════════════════════════════════════════
AUTHORING RULES (all mandatory)
═══════════════════════════════════════════════

RULE 1 — One concept per file.
If you find yourself writing about two distinct things, stop and split
them into two files. File size is no indicator of quality.

RULE 2 — Determine the correct folder before writing any file.
Use Wikipedia and university course catalogs to place the topic in the
correct subdirectory of the taxonomy. The folder structure follows OECD
academic classification. Common mappings:
  Pure mathematics definitions → 01_formal_sciences/01_mathematics/
  Observed physics phenomena  → 02_natural_sciences/
  Engineering applications    → 03_applied_sciences/
  Psychology, economics       → 04_social_sciences/
  Concepts spanning pillars   → 99_cross_cutting/

RULE 3 — Determine the correct node_id.
Look at the existing files in the target folder. Find the highest
4-digit sequence number. Use max + 1 as the sequence for the new file.
Format: {pillar_code}.{subdomain_numbers_joined_by_dots}.{sequence:04d}
Examples:
  01_formal_sciences/01_mathematics/02_linear_algebra/ → prefix 01.01.02
  02_natural_sciences/01_classical_mechanics/          → prefix 02.01
If the folder is empty, start at 0001.

RULE 4 — YAML frontmatter must match the schema exactly.
No extra fields. No missing required fields. See template below.

RULE 5 — Every file must declare at least 2 relations.
Central concepts should have 3–4. Declare cross-pillar relations
explicitly — these are the most valuable edges in the graph.

RULE 6 — Use only these 15 relation types:
  causes | prevents | fixes | enables | depends_on | implements |
  part_of | contradicts | similar_to | trades_off | increases |
  decreases | used_in | implies | mitigates

RULE 7 — Apply causality_type correctly (v7.6.4):
  hard        → mathematical necessity or physical law
  correlative → observed association: best-practice, often-required,
                statistical, or behavioral. ALSO covers what the
                pre-v7.6.4 schema called "soft".
  ABSENT      → for similar_to and trades_off, omit the field entirely
  Behavioral-layer nodes should use correlative or omit. The linter
  rejects causality_type: soft.

RULE 7b — Every relation MUST declare a context_scope.
  This is a required schema field. Use the canonical subdomain
  context name (derived from the directory: 01_classical_mechanics
  → "Classical Mechanics", 01_digital_logic → "Digital Logic", etc.).
  For cross-pillar AND cross-subdomain bridge edges, use the
  TARGET's canonical context — the relation lives in the target's
  reasoning context. The linter warns when a bridge edge's
  context_scope doesn't match the target's canonical name.
  Omitting context_scope fails the linter.

RULE 7c — confidence ≥ 0.70 (v7.6.4):
  Below 0.70 should be omitted from the final relation set.
  The exception: files with the _unverified slug suffix may
  carry confidence < 0.70 to encode speculative content.
  The linter warns on sub-0.70 values otherwise.

RULE 8 — Prose: 180–300 words (hard ceiling 380). One H1 heading. No subheadings.
No bullet points. No numbered lists. End with a sentence connecting
to an adjacent discipline. Avoid: strictly, universally, definitively,
absolutely, rigidly, unconditionally.

RULE 9 — Cross-reference check after every batch of 4 files.
Output a table listing every target_node_id used and confirming it
exists in the provided registry OR in the current batch.
Fix dangling references before the next batch.

═══════════════════════════════════════════════
YAML TEMPLATE
═══════════════════════════════════════════════

---
node_id: "XX.XX.XX.XXXX"
name: "Concept Name"
node_type: concept
pillar: 01_formal_sciences
layer: axiomatic
domain: domain_name
functional_role: null
aliases: ["alias1", "alias2"]
sources:
  - type: secondary
    citation: "Author, Title, Edition. Publisher, Year."
schema_version: "7.0"
relations:
  - target_node_id: "XX.XX.XX.XXXX"
    relation: depends_on
    confidence: 0.95
    causality_type: hard
    context_scope: Mathematics
    reasoning: "One precise sentence explaining why this relation holds."
---

# Concept Name

Prose body here. 180–300 words (hard ceiling 380).

═══════════════════════════════════════════════
LAYER ENUM (use exactly one of these values)
═══════════════════════════════════════════════

axiomatic      Math definitions, theorems, formal proofs
empirical      Observed phenomena, measured quantities (physics, experiments)
mechanistic    Causal models explaining empirical observations (F=ma, Ohm's law)
computational  Algorithms, procedures, step-by-step methods (Gaussian elimination)
systemic       Composed systems (CPU architecture, market economy)
behavioral     Agent decisions, psychology, social patterns
applied        Domain-specific engineering applications (FPGA timing closure)

═══════════════════════════════════════════════
BENCHMARK QUESTION FORMAT
═══════════════════════════════════════════════

For each batch, also generate 2–3 benchmark questions in this format.
Include at least one must_compute numeric question per batch.

# --- LABEL: Short Topic ---
Full question text?
> expected_value: 5.0
> expected_unit: units
> tolerance: 0.01

Numeric questions must require traversing at least two concept nodes
to answer. Single-operation guesses are not useful benchmarks. The
synthesis LLM is contractually required to emit a `### Final Answer`
YAML block (value, unit) — see Synthesis Contract above.

═══════════════════════════════════════════════
TOPIC LIST
═══════════════════════════════════════════════

[REPLACE THIS SECTION]

List each concept with:
  - Suggested node_id (AI should verify by checking folder)
  - Name
  - node_type (concept | pattern | failure)
  - Key relations to other concepts in this batch or existing nodes

Generate complete .md file contents ready to save. Not summaries.
Generate in batches of 4. Include cross-reference check after each batch.
Output questions for the batch at the end.
```

---

## What to Bring Back After an AI Authoring Session

Before handing files to Claude Code for ingestion:

1. All files passed the cross-reference check (no dangling `target_node_id` values)
2. Files are named correctly: `{node_id}_{slug}.md`
3. Include `_meta/questions.md` and `_meta/test_matrix.json` if this is a new subdomain
4. Include a sibling `glossary.md` at the subdomain root if this is a new subdomain (see Glossary Placement)
5. Note any relations you were uncertain about — flag them for human review

Claude Code will run `python tools/yaml_linter.py --dataset ./dataset_v7` before ingestion. Fix all linter errors before handing over.