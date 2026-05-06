# dataset_v7 — Unified v7 Polymath Corpus

Production knowledge graph corpus for Knowledge Compiler v7.3+.

Merges all validated atomic corpora into a single dataset:

| Subdirectory          | Pillar                  | Nodes      | Source corpus              |
|-----------------------|-------------------------|------------|----------------------------|
| `02_natural_sciences/`| Classical mechanics     | 0001–0010  | dataset_mechanics_mini     |
| `03_applied_sciences/`| FPGA hardware design    | 0101–0142  | dataset_fpga_atomic        |
| `04_social_sciences/` | Organizational failure  | 0201–0202  | dataset_fpga_atomic        |

All files use schema_version 7.0 with YAML frontmatter.
Glossary definitions override LLM-extracted definitions (lexicon protection).
