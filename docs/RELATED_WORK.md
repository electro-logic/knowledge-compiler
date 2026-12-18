# Related work

This note collects projects that overlap with Knowledge Compiler. It comes from a short survey run on 19 December 2026, after the project closed. Its purpose is to place KC among what exists, not to rank the other projects.

**Method:**
- **Searches:** four web searches restricted to github.com:
  1. hybrid GraphRAG with typed LLM extraction;
  2. contradiction detection across sources;
  3. neuro-symbolic knowledge graphs from documents;
  4. "compiling" notes into a linked wiki.
- **Established projects:** added from prior knowledge, because they use generic names and did not rank in those searches.
- **Repository data:** stars, last push and license for every repository were read from the GitHub API on the same day.
- **What was read:** only search summaries and repository metadata. No code was read or run, so the descriptions below are the projects' own claims.

## Established projects

These have large communities and recent activity. Together they cover KC's core mechanics: LLM extraction into a graph, and graph plus vector retrieval.

| project | stars | license | what it does | overlap with KC |
|---|---|---|---|---|
| [microsoft/graphrag](https://github.com/microsoft/graphrag) | 37,141 | MIT | LLM entity extraction, community summaries, global and local search | The reference "graph beats RAG" system. Untyped entity graph; no conflict handling. |
| [HKUDS/LightRAG](https://github.com/HKUDS/LightRAG) | 41,224 | MIT | Lighter GraphRAG with combined graph and vector retrieval | Closest to KC's hybrid mode (`tools/hybrid_rag_graph.py`). |
| [getzep/graphiti](https://github.com/getzep/graphiti) | 33,668 | Apache-2.0 | Temporal knowledge graph for agent memory; new facts invalidate old ones, with validity intervals | Closest established project to conflict handling. It settles conflicts by time; KC was designed to settle them by context and consensus across sources. |
| [topoteretes/cognee](https://github.com/topoteretes/cognee) | 34,075 | Apache-2.0 | Memory and graph framework for agents | Adding contradiction detection at ingestion ([PR #3799](https://github.com/topoteretes/cognee/pull/3799), [issue #3699](https://github.com/topoteretes/cognee/issues/3699)). The issue proposes keeping both facts and linking them, as KC's `contradicts` edge does. |
| [neo4j-labs/llm-graph-builder](https://github.com/neo4j-labs/llm-graph-builder) | 5,346 | Apache-2.0 | Documents to a Neo4j graph with an LLM | Commodity version of KC's compile step. |
| [run-llama/llama_index](https://github.com/run-llama/llama_index) (PropertyGraphIndex) | 53,294 | MIT | Property-graph extraction and retrieval as a library feature | Typed extraction against a schema, as a building block. |
| [langchain-ai/langchain](https://github.com/langchain-ai/langchain) (LLMGraphTransformer) | 150,954 | MIT | Graph extraction as a library feature | Same as above. |

## Smaller projects found by the searches

Most are recent personal projects: 13 of the 26 repositories have no stars, and only four have more than 1,000. They are listed because their ideas are close to KC's, not because they are adopted.

### Hybrid GraphRAG with typed relations

| project | stars | last push | idea relevant to KC |
|---|---|---|---|
| [iamsammy-ak/graphrag-knowledge-pipeline](https://github.com/iamsammy-ak/graphrag-knowledge-pipeline) | 0 | 2026-11-20 | Every edge cites its source sentence; benchmarked against vector RAG. |
| [darrshangovender/rag-graph](https://github.com/darrshangovender/rag-graph) | 0 | 2026-12-14 | Alias merging; vector kNN plus graph BFS, like KC's hybrid. |
| [AhmedkhalilDAOUDI/CRAG](https://github.com/AhmedkhalilDAOUDI/CRAG) | 0 | 2026-12-04 | Drops any relation whose supporting quote is not found in the chunk. |
| [ontogr/agentic-graphrag](https://github.com/ontogr/agentic-graphrag) | 209 | 2026-12-18 | Local GLiNER first, LLM only for uncertain chunks; relation types limited to a declared schema. |
| [stevereiner/flexible-graphrag](https://github.com/stevereiner/flexible-graphrag) | 208 | 2026-12-17 | Large framework: many graph, vector and search backends, ontologies. |
| [satejrajeshirke/graph-rag](https://github.com/satejrajeshirke/graph-rag) | 0 | 2026-12-06 | LLM typed triples, with an offline co-occurrence baseline for comparison. |
| [maryem37/hybrid-graphrag-platform](https://github.com/maryem37/hybrid-graphrag-platform) | 0 | 2026-12-07 | Neo4j plus vectors, merged with Reciprocal Rank Fusion. |
| [axon011/graphrag-agent](https://github.com/axon011/graphrag-agent) | 0 | 2026-12-11 | k-hop subgraph retrieval with citations. |
| [atareao/graphrag](https://github.com/atareao/graphrag) | 3 | 2026-12-05 | Graph plus vectors over Markdown notes, in a single Rust binary. |

### Contradictions and conflicting sources

This is the closest group to KC's consensus goal.

| project | stars | last push | idea relevant to KC |
|---|---|---|---|
| [simon-lesperance/verinode](https://github.com/simon-lesperance/verinode) | 0 | 2026-11-27 | Checks LLM claims against sourced, confidence-scored facts. Its README reports that retrieval is the bottleneck: 48% of contradictions found by the full pipeline, against 80% when the LLM is shown the right pair. (The search found it as `Delta025/verinode`, which now redirects here.) |
| [manikantaraju12/contradiction-aware-graph](https://github.com/manikantaraju12/contradiction-aware-graph) | 0 | 2026-09-26 | Facts with provenance; each gets an agree, conflict or single-source status. |
| [ecladatta/KONTRAST](https://github.com/ECLADATTA/KONTRAST) | 4 | 2026-11-23 | Research code: inconsistencies across text, tables and knowledge graphs, with an LLM judge. |
| [datarootsio/knowledgebase_guardian](https://github.com/datarootsio/knowledgebase_guardian) | 23 | 2023-07-14 | Before adding a document, asks an LLM whether it conflicts with similar ones. |
| [ashvin-to/fact-knowledge-layer](https://github.com/ashvin-to/fact-knowledge-layer) | 0 | 2026-09-08 | Atomic facts from PDFs, cross-document comparison, a second LLM pass on contradictions. |
| [SamurAIGPT/llm-wiki-agent](https://github.com/SamurAIGPT/llm-wiki-agent) | 3,799 | 2026-12-14 | Self-maintaining wiki; flags a new source that conflicts with an existing claim. |
| [hrustalq/knowledge, issue #81](https://github.com/hrustalq/knowledge/issues/81) | — | — | A proposal, not code: candidate selection, then an LLM judge, then stored conflict records. |

### Neuro-symbolic: LLM extraction checked by rules

| project | stars | last push | idea relevant to KC |
|---|---|---|---|
| [sbhakim/CTIForge](https://github.com/sbhakim/CTIForge) | 0 | 2026-11-12 | LLM extraction, deterministic validation, per-triple provenance, local models. Cyber-threat intelligence, but the closest design to KC's. |
| [Sanjay-020206/Neuro_Symbolic_LLM](https://github.com/Sanjay-020206/Neuro_Symbolic_LLM) | 0 | 2026-10-12 | Small demo: a rule engine checks LLM-extracted facts, with an audit trail. |
| [neurosymbolic-ai/symbolic-ai-engines](https://github.com/neurosymbolic-ai/symbolic-ai-engines) | 0 | 2026-12-09 | Reference comparison of solvers (Datalog, Z3, Lean, and others); relevant to the executable layer in [`FUTURE_IDEAS.md`](FUTURE_IDEAS.md). |
| [robert-mcdermott/ai-knowledge-graph](https://github.com/robert-mcdermott/ai-knowledge-graph) | 3,149 | 2026-12-01 | Documents to a graph, local endpoint support. Not symbolic. |
| [rahulnyk/knowledge_graph](https://github.com/rahulnyk/knowledge_graph) | 4,188 | 2026-08-15 | Text to a concept graph with a local LLM; an early, widely copied example. |
| [jamilgafur/Knowledge_Graph](https://github.com/jamilgafur/Knowledge_Graph) | 0 | 2026-12-09 | Folders of documents to a graph whose edges carry quotes and page numbers. |

### Compiling documents into atomic notes

A fast-growing group, most citing Andrej Karpathy's "LLM Wiki" idea.

| project | stars | last push | idea relevant to KC |
|---|---|---|---|
| [kasimlohar/engram](https://github.com/kasimlohar/engram) | 37 | 2026-12-17 | Atomic Markdown nodes in Git, deterministic validation, hybrid search. Closest in spirit to KC's atomic files. |
| [ussumant/llm-wiki-compiler](https://github.com/ussumant/llm-wiki-compiler) | 332 | 2026-08-21 | Compiles Markdown into a topic wiki with incremental recompiles, like KC's stale-file detection. |
| [kenforthewin/atomic](https://github.com/kenforthewin/atomic) | 2,025 | 2026-12-04 | Self-hosted "atoms": notes chunked, embedded, tagged and linked. |
| [jyothivenkat-hub/llm-knowledge-base](https://github.com/jyothivenkat-hub/llm-knowledge-base) | 6 | 2026-04-13 | Papers split into atomic claims linked across papers. |
| [gavischneider/awesome-llm-wiki](https://github.com/gavischneider/awesome-llm-wiki) | 335 | 2026-12-18 | Curated list of this category. |

## Where KC stands

1. **The core mechanics are mainstream.** Extracting a graph with an LLM, and retrieving with graph plus vectors, are well served by GraphRAG, LightRAG and the library integrations. KC's hybrid result (better than RAG on 12 questions, worse on 2) agrees with them; it doesn't compete with them.
2. **Per-edge provenance and incremental compiling are common** in the smaller projects.
3. **Not seen in this survey:**
   - typed edges that carry both a **context scope** and a **consensus weight** derived from several sources;
   - domain laws applied at query time;
   - a published evaluation in which the graph *alone* loses to RAG and the graph *on top of* RAG wins.

   The nearest are Graphiti (conflicts settled by time), cognee (contradiction markers, in progress) and verinode (confidence-scored facts). Four searches cannot prove absence; this only says these features were not found.
4. **Verinode's finding matches KC's:** the limit is finding the right facts, not the LLM's judgement.
5. **The practical next step,** if the work continues, is not a new engine. It is a conflict and consensus layer on top of an established graph-RAG system such as LightRAG or Graphiti, tested on the conflicting-sources corpus described in [`v8/CLOSING.md`](v8/CLOSING.md).
