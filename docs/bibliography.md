# Bibliography

This bibliography compiles canonical literature across hardware design, information extraction, vector embeddings, knowledge graphs, and Retrieval-Augmented Generation (RAG). It serves as the academic foundation for the Knowledge Compiler's architecture and the specific hardware constraints (e.g., Clock Domain Crossing, Metastability) modeled in the dataset.

---

## 1. Hardware Engineering & Clock Domain Crossing (CDC)
[1] Cummings, C. E. (2001). "Synthesis and Scripting Techniques for Designing Multi-Asynchronous Clock Designs." *SNUG (Synopsys Users Group) Proceedings*. (Canonical industry standard on CDC, Asynchronous FIFOs, and Two‑Flip‑Flop Synchronizers).
[2] Dally, W. J., & Poulton, J. W. (1998). *Digital Systems Engineering*. Cambridge University Press. (Fundamental physics of metastability, setup/hold times, and signal propagation).
[3] Wakerly, J. F. (2005). *Digital Design: Principles and Practices* (4th ed.). Pearson Prentice Hall. (Core academic text on finite state machines, sequential logic, and debouncing).

---

## 2. Knowledge Graphs & Intermediate Representation (IR)
[4] Hogan, A., Blomqvist, E., Cochez, M., d'Amato, C., Melo, G. D., Gutierrez, C., ... & Zimmermann, A. (2021). "Knowledge Graphs." *ACM Computing Surveys (CSUR)*, 54(4), 1-37.
[5] Pan, S., Luo, L., Wang, Y., Chen, C., Wang, J., & Wu, X. (2024). "Unifying Large Language Models and Knowledge Graphs: A Paradigm Shift." *IEEE Transactions on Knowledge and Data Engineering*.
[6] Ji, S., Pan, S., Cambria, E., Marttinen, P., & Yu, P. S. (2021). "A Survey on Knowledge Graphs: Representation, Acquisition, and Applications." *IEEE Transactions on Neural Networks and Learning Systems*, 33(2), 494-514.

---

## 3. Graph‑RAG & Advanced Inference
[7] Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., ... & Yih, W. T. (2020). "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks." *Advances in Neural Information Processing Systems*, 33, 9459-9474.
[8] Edge, D., Trinh, H., Cheng, X., Bradley, J., Chao, A., Mody, A., ... & Larson, K. (2024). "From Local to Global: A Graph RAG Approach to Query-Focused Summarization." *arXiv preprint arXiv:2404.16130* (Microsoft Research).
[9] Wei, J., Wang, X., Schuurmans, D., Bosma, M., Xia, F., Chi, E., ... & Zhou, D. (2022). "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models." *Advances in Neural Information Processing Systems*, 35, 24824-24837.

---

## 4. Vector Embeddings & Semantic Search
[10] Nussbaum, Z., Morris, J. X., Dinh, L., et al. (2024). "Nomic Embed: Training a Reproducible Long Context Text Embedder." *arXiv preprint arXiv:2402.01613*. (Architecture underlying the lightweight embedding selection).
[11] Xiao, S., Liu, J., Zhao, P., et al. (2023). "C-Pack: Packaged Resources To Advance General Chinese Embedding." *arXiv preprint arXiv:2309.07597* (Foundation for BGE‑M3 models).
[12] Johnson, J., Douze, M., & Jégou, H. (2019). "Billion-Scale Similarity Search with GPUs." *IEEE Transactions on Big Data*, 7(3), 535-547. (Principles of high-dimensional vector search).

---

## 5. System Architecture & Software Tooling
[13] Qwen Team. (2024). "Qwen2.5-Coder Technical Report." *arXiv preprint*. (Validating the use of Qwen2.5 for highly-structured, strict JSON logic extraction).
[14] Qdrant Team. (2024). *Qdrant: Vector Database for Next-Generation AI Applications.* https://qdrant.tech/
[15] Pydantic. (2024). *Pydantic: Data validation using Python type hints.* https://docs.pydantic.dev/

---

## 6. Recent Books on LLMs & Knowledge Graphs
[16] Montagna, F., Futia, G., Negro, A., et al. (2025). *Knowledge Graphs and LLMs in Action*. Manning Publications. (A practical, code‑rich guide on extracting, structuring, and representing knowledge from text using both KGs and LLMs).
[17] Miller, Z. (2025). *Knowledge Graphs for LLMs: Harnessing Structured Intelligence for Smarter AI Systems*. Independently Published. (End‑to‑end technical roadmap for designing KGs to improve LLM systems).
[18] Ortiz-Rodriguez, F., et al. (2025). *LLMs, Knowledge Graphs, and the Semantic Web*. IGI Global. (Explores the convergence of LLMs, KGs, and Semantic Web technologies).
[19] Vireo, I. (2025). *Building Intelligent Knowledge Graphs: A Practical Guide to Neo4j and Ollama Integration*. Independently Published. (Focuses on graph data modeling, vector embeddings, and local‑first RAG systems).
[20] Bratanič, T., & Hane, O. (2025). *Essential GraphRAG*. Manning Publications. (Practical guide to upgrading RAG applications with knowledge graphs and hybrid retrieval).
[21] Hitzler, P., et al. (2025). *Handbook on Neurosymbolic AI and Knowledge Graphs*. IOS Press. (Comprehensive volume on the convergence of LLMs and symbolic representations).

---

## 7. Key Research Papers on Generative Information Extraction

### Foundational Methods
[22] Josifoski, M., et al. (2022). "GenIE: Generative Information Extraction." *Proceedings of NAACL 2022*. (Frames IE as an end‑to‑end generative task).
[23] Wang, X., et al. (2023). "InstructUIE: Multi-task Instruction Tuning for Unified Information Extraction." *arXiv preprint arXiv:2304.08085*. (Blueprint for unified extraction of multiple node types).
[24] Sainz, O., et al. (2023). "GoLLIE: Annotation Guidelines improve Zero-Shot Information Extraction." *arXiv preprint arXiv:2311.02962*. (Demonstrates that detailed schema guidelines dramatically improve zero‑shot performance).
[25] Li, P., et al. (2023). "CODEIE: Large Code Generation Models are Better Few-Shot Information Extractors." *Proceedings of ACL 2023*. (Shows code‑trained models excel at structured JSON output).

### Relation Extraction & Knowledge Graph Construction
[26] Zhang, K., et al. (2024). "Meta In-Context Learning Makes Large Language Models Better Zero and Few-Shot Relation Extractors." *Proceedings of IJCAI 2024*. (Advanced prompting techniques for relation extraction).
[27] Chen, X., et al. (2024). "RAG4RE: Retrieval-Augmented Generation-Based Relation Extraction." *arXiv preprint arXiv:2404.17809*. (Uses existing knowledge to improve new relation extraction).
[28] Li, B., et al. (2023). "Revisiting Large Language Models as Zero-shot Relation Extractors." *arXiv preprint arXiv:2310.05028*. (Practical analysis of LLM prompting for relation extraction).
[29] Zhang, Y., et al. (2023). "Set Learning for Generative Information Extraction." *Proceedings of EMNLP 2023*. (Treats extraction as unordered set prediction to avoid order bias).

### Advanced Reasoning & Retrieval
[30] Gao, Y., et al. (2025). "ParallaxRAG: Solving Multi-Hop Problems via Multi-View Knowledge-Graph-Based Retrieval-Augmented Generation." *arXiv preprint*. (Multi‑view retrieval for complex questions).
[31] Li, S., et al. (2025). "ORACLE: Ontology-Driven Multi-Hop Reasoning in LLMs." *arXiv preprint*. (Training‑free framework combining LLMs with KG reasoning chains).
[32] Liu, J., et al. (2025). "Towards Practical GraphRAG: Efficient Knowledge Graph Construction and Hybrid Retrieval at Scale." *arXiv preprint*. (Scalable GraphRAG framework for enterprise environments).

### Surveys & Position Papers
[33] Pan, J., et al. (2025). "LLM-empowered knowledge graph construction: A survey." *arXiv preprint*. (Comprehensive overview of LLM‑based KG construction).
[34] Sun, K., et al. (2025). "From Symbolic to Neural and Back: Exploring Knowledge Graph-Large Language Model Synergies." *arXiv preprint*. (Framework for KG‑LLM integration).
[35] Zhou, Y., et al. (2025). "Neuro-Symbolic Artificial Intelligence: Towards Improving the Reasoning Abilities of Large Language Models." *Proceedings of IJCAI 2025*. (Reviews neuro‑symbolic methods for enhancing LLM reasoning).