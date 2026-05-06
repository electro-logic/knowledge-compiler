# Knowledge Compiler — Dataset Authoring Guide

**File:** `docs/dataset.md`  
**Purpose:** Complete reference for authoring atomic knowledge files.
Copy the prompt template at the end and replace the topic list only.

---

## What Is This Dataset

The Knowledge Compiler transforms atomic Markdown files into a 
probabilistic knowledge graph. Each file represents exactly one 
concept, pattern, or failure. The system extracts causal relations 
between files and uses them to answer multi-hop reasoning questions.

The dataset is organized into five pillars following OECD academic 
classification:

````
dataset_v7/
├── 01_formal_sciences/          Mathematics, logic, CS theory
│   └── 01_mathematics/
│       ├── 01_geometry_and_topology/
│       ├── 02_linear_algebra/
│       ├── 03_calculus_and_analysis/
│       └── 04_analytic_geometry/
├── 02_natural_sciences/         Physics, chemistry, materials
│   └── 01_classical_mechanics/
├── 03_applied_sciences/         Engineering disciplines
│   └── 01_computer_engineering/
│       └── 01_digital_logic/
├── 04_social_sciences/          Psychology, economics, org behavior
│   └── 01_cognitive_psychology/
└── 99_cross_cutting/            Bridge concepts spanning pillars
````

Each subdirectory contains:
- Atomic `.md` files (one concept per file)
- `_meta/` directory with questions, test matrix, and local glossary
- `_schema/domain_schema.json` for domain-specific validation rules

---

## Atomic File Format

Every file must follow this exact structure:

````yaml
---
node_id: "01.01.01.0301"       # Hierarchical string ID (see ID Registry)
name: "Right Triangle"          # Human-readable concept name
node_type: concept              # concept | pattern | failure
pillar: 01_formal_sciences      # Must match directory
layer: axiomatic                # See layer enum below
domain: euclidean_geometry      # Must be registered in domain_schema.json
functional_role: null           # null or: timing|power|cdc|reset|
                                # radiation_hardening|organizational
aliases: ["alias1", "alias2"]   # Array, may be empty []
sources:
  - type: secondary             # primary | secondary | tertiary
    citation: "Author, Title, Edition. Publisher, Year."
schema_version: "7.0"
relations:
  - target_node_id: "01.01.01.0302"
    relation: enables           # See valid relation types
    confidence: 0.95            # 0.0–1.0, LLM certainty
    causality_type: hard        # hard | soft | correlative
    reasoning: "One sentence. Specific. No padding."
---

# Concept Name

Prose body here. 180-250 words exactly.
````

---

## Layer Enum

Seven values representing abstraction level:

| Layer | Rank | Use for |
|-------|------|---------|
| `axiomatic` | 0 | Definitions, theorems, formal proofs |
| `empirical` | 1 | Observed phenomena, measured quantities |
| `mechanistic` | 2 | Causal models, physical laws |
| `computational` | 3 | Algorithms, procedures, step-by-step methods |
| `systemic` | 4 | Composed systems (CPU, market, ecosystem) |
| `behavioral` | 5 | Decisions, psychology, social patterns |
| `applied` | 6 | Domain-specific engineering applications |

**Mapping by node_type:**
- Concepts are usually `axiomatic` (math definitions) or `empirical` (physics phenomena)
- Patterns are usually `computational` (algorithms/procedures) or `mechanistic` (laws applied)
- Failures are usually `applied` (domain-specific failure modes)

---

## Valid Relation Types

Use **only** these values in the `relation` field:

````
causes        prevents      fixes         enables       depends_on
implements    part_of       contradicts   similar_to    trades_off
increases     decreases     used_in       implies       mitigates
````

**Direction discipline:**
- `enables` — A directly makes B possible (theorem → pattern that uses it)
- `used_in` — A is an ingredient of B (hypotenuse used_in sine ratio)
- `implements` — A is the procedural realization of B (pattern → concept)
- `depends_on` — A requires B to be valid
- `contradicts` — A and B are incompatible in certain contexts (add `context_scope`)
- `similar_to` — A and B are conceptually analogous (always `causality_type: correlative`)

**Causality type rules:**
- `hard` — mathematical/physical necessity. Use for proven theorems, physical laws.
- `soft` — probabilistic influence. Use for behavioral, organizational, procedural.
- `correlative` — statistical association without direct mechanism. Always use with `similar_to`.
- Behavioral layer nodes MUST use `soft` or `correlative`, never `hard`.

---

## ID Registry

Node IDs follow hierarchical format: `{pillar}.{subdomain}.{sequence:04d}`

Current subdomain registry:

````
01.01.01  formal_sciences/mathematics/geometry_and_topology   next: 0315
01.01.02  formal_sciences/mathematics/linear_algebra           next: 0413
01.01.03  formal_sciences/mathematics/calculus_and_analysis   next: 0501
01.01.04  formal_sciences/mathematics/analytic_geometry        next: 0322
02.01     natural_sciences/classical_mechanics                 next: 0011
03.01.01  applied_sciences/computer_engineering/digital_logic  next: 0143
04.01     social_sciences/cognitive_psychology                 next: 0203
````

**Rules:**
- Never renumber existing IDs — append only
- Update `next_available` in `schemas/id_registry.json` after each batch
- The linter validates ID format matches the file's directory

---

## Prose Body Rules

1. **Length:** 180–250 words. Shorter = too thin for semantic embedding. 
   Longer = truncated at 512-token embedding limit.

2. **Structure:** definition → properties → significance → connections to adjacent domains

3. **End with:** one sentence connecting to an adjacent discipline 
   (physics, engineering, or another math subdomain). This anchors retrieval.

4. **Style:** State facts directly. Avoid: "strictly", "universally", 
   "definitively", "absolutely", "rigidly", "unconditionally".
   
   BAD:  "The hypotenuse is strictly the longest side."
   GOOD: "The hypotenuse is the longest side of a right triangle."

5. **Exactly one H1 heading** matching the concept name. No subheadings.
   No bullet points or numbered lists.

6. **No LaTeX unless essential** — the embedding model tokenizes $ signs oddly.
   Prefer prose: "a-squared plus b-squared equals c-squared" is fine.

---

## Source Types

| Type | Multiplier | Use when |
|------|-----------|----------|
| `primary` | 1.0 | Peer-reviewed papers, authoritative standards, original texts |
| `secondary` | 0.85 | Textbooks, university lecture notes |
| `tertiary` | 0.70 | Blogs, encyclopedias, unverified sources |

Set confidence ≤ 0.60 for disputed or unverified claims.

---

## Critical Relations Cheat Sheet

These cross-pillar bridge relations must be present for the benchmark 
to validate cross-domain reasoning. Do not omit them.

**Sine function → inclined plane analysis (physics):**
````yaml
- target_node_id: "02.01.0008"
  relation: implements
  confidence: 0.95
  causality_type: hard
  reasoning: "sin(θ) computes F_parallel = mg·sin(θ) in inclined plane analysis."
````

**Cosine function → dot product:**
````yaml
- target_node_id: "01.01.02.0405"
  relation: implements
  confidence: 0.90
  causality_type: hard
  reasoning: "A·B = |A||B|cos(θ) makes cosine the analytical basis of dot product."
````

**Dot product → normal force (physics):**
````yaml
- target_node_id: "02.01.0007"
  relation: enables
  confidence: 0.88
  causality_type: hard
  reasoning: "A·B = 0 is the mathematical definition of orthogonality, which is
              the geometric property that normal force satisfies with its surface."
````

**Euclidean ↔ Non-Euclidean geometry (contradicts pair):**
Both files must declare contradicts in both directions with different context_scope.

---

## Benchmark Question Format

Questions live in `_meta/questions.md`:

````markdown
# --- LABEL: Topic Description ---
Question text?
> expected_value: 5.0        # For numeric questions only
> expected_unit: units
> tolerance: 0.01
> extraction_pattern: (\d+(?:\.\d+)?)
````

Each `_meta/` should have:
- `questions.md` — within-subdomain questions
- `questions_integration.md` — cross-subdomain bridge questions
- `test_matrix.json` — machine-readable rubric with must_contain/must_not_contain

**Numeric question design principle:**  
The answer must be unreachable by guessing. It should require traversing a 
causal chain through at least two concept nodes. Single-operation questions 
test retrieval; multi-step questions test chain traversal.

Good templates:
- "A right triangle has angle 30° and hypotenuse 10. Find the opposite side." (5.0)
- "[2,3]·[4,1] = ?" (11.0 — dot product)
- "10kg block, 30° incline, g=9.8. Find parallel gravity component." (49.0 N — bridge)

---

## Copy-Paste Prompt for Gemini / Another AI

Replace `[TOPIC LIST]` and `[SUBDOMAIN INFO]` only. 
Everything else is the authoring contract.

````text
You are authoring atomic knowledge files for the Knowledge Compiler dataset.
Read all instructions carefully before generating any files.

SYSTEM RULES (non-negotiable):

1. One concept per file. If you find yourself writing about two things, 
   stop and split them into separate files.

2. YAML frontmatter must exactly match the schema below. No extra fields. 
   No missing required fields.

3. Every file must declare at least 2 relations. Important concepts should 
   have 3-4.

4. Prose: 180-250 words. No subheadings. No bullet points. One H1 only.
   Do not use: strictly, universally, definitively, absolutely, rigidly.

5. Use only these relation types:
   causes | prevents | fixes | enables | depends_on | implements |
   part_of | contradicts | similar_to | trades_off | increases |
   decreases | used_in | implies | mitigates

6. causality_type rules:
   - hard: mathematical necessity or physical law
   - soft: probabilistic, procedural, behavioral
   - correlative: always paired with similar_to relation

7. After each batch of 4 files, output a CROSS-REFERENCE CHECK table 
   listing every target_node_id used and confirming it exists in the 
   provided registry or in the current batch. Fix dangling references 
   before the next batch.

YAML TEMPLATE:
---
node_id: "XX.XX.XX.XXXX"
name: "Concept Name"
node_type: concept
pillar: 01_formal_sciences
layer: axiomatic
domain: domain_name
functional_role: null
aliases: ["alias1"]
sources:
  - type: secondary
    citation: "Author, Title, Edition. Publisher, Year."
schema_version: "7.0"
relations:
  - target_node_id: "XX.XX.XX.XXXX"
    relation: depends_on
    confidence: 0.95
    causality_type: hard
    reasoning: "One precise sentence. No padding."
---

EXISTING NODE IDs (cross-pillar bridges — reference these):
  02.01.0001  force (empirical)
  02.01.0002  mass (empirical)
  02.01.0003  acceleration (empirical)
  02.01.0004  newtons_second_law (pattern, mechanistic)
  02.01.0007  normal_force (empirical)
  02.01.0008  inclined_plane_analysis (pattern, mechanistic)
  01.01.01.0301  right_triangle
  01.01.01.0302  pythagorean_theorem
  01.01.01.0305  sine_function
  01.01.01.0306  cosine_function
  01.01.02.0405  dot_product
  01.01.02.0410  basis_vectors
  01.01.02.0411  linear_independence
  01.01.02.0412  determinant_2x2

SUBDOMAIN FOR THIS BATCH:
[SUBDOMAIN INFO — e.g., "01.01.02 linear_algebra, next available ID: 0413"]

TOPIC LIST (generate files in this exact order):
[LIST EACH CONCEPT WITH: node_id, name, node_type, key_relations]

Output complete .md file contents ready to save. Not summaries.
Generate in batches of 4. Include cross-reference check after each batch.
````

---

## What to Bring Back After a Gemini Session

Before handing files to Claude Code for ingestion:
1. All files pass the cross-reference check (no dangling target_node_ids)
2. Update `schemas/id_registry.json` `next_available` for the subdomain
3. Include `_meta/questions.md` and `_meta/test_matrix.json` for new content
4. Note any relations you were uncertain about — flag them for review

Claude Code will run `python tools/yaml_linter.py --dataset ./dataset_v7` 
before ingestion. Fix all linter errors before handing over.