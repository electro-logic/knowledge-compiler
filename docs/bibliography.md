# Bibliography

This bibliography compiles canonical literature across hardware design, information extraction, vector embeddings, and Retrieval-Augmented Generation (RAG). It serves as the academic foundation for the Knowledge Compiler's architecture and the specific hardware constraints (e.g., Clock Domain Crossing, Metastability) modeled in the dataset.

## 1. Hardware Engineering & Clock Domain Crossing (CDC)
[1] Cummings, C. E. (2001). "Synthesis and Scripting Techniques for Designing Multi-Asynchronous Clock Designs." *SNUG (Synopsys Users Group) Proceedings*. (Canonical industry standard on CDC, Asynchronous FIFOs, and Two-Flip-Flop Synchronizers).
[2] Dally, W. J., & Poulton, J. W. (1998). *Digital Systems Engineering*. Cambridge University Press. (Fundamental physics of metastability, setup/hold times, and signal propagation).
[3] Wakerly, J. F. (2005). *Digital Design: Principles and Practices* (4th ed.). Pearson Prentice Hall. (Core academic text on finite state machines, sequential logic, and debouncing).

## 2. Knowledge Graphs & Intermediate Representation (IR)
[4] Hogan, A., Blomqvist, E., Cochez, M., d’Amato, C., Melo, G. D., Gutierrez, C., ... & Zimmermann, A. (2021). "Knowledge Graphs." *ACM Computing Surveys (CSUR)*, 54(4), 1-37.
[5] Pan, S., Luo, L., Wang, Y., Chen, C., Wang, J., & Wu, X. (2024). "Unifying Large Language Models and Knowledge Graphs: A Paradigm Shift." *IEEE Transactions on Knowledge and Data Engineering*.
[6] Ji, S., Pan, S., Cambria, E., Marttinen, P., & Yu, P. S. (2021). "A Survey on Knowledge Graphs: Representation, Acquisition, and Applications." *IEEE Transactions on Neural Networks and Learning Systems*, 33(2), 494-514.

## 3. Graph-RAG & Advanced Inference
[7] Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., ... & Yih, W. T. (2020). "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks." *Advances in Neural Information Processing Systems*, 33, 9459-9474.
[8] Edge, D., Trinh, H., Cheng, X., Bradley, J., Chao, A., Mody, A., ... & Larson, K. (2024). "From Local to Global: A Graph RAG Approach to Query-Focused Summarization." *arXiv preprint arXiv:2404.16130* (Microsoft Research).
[9] Wei, J., Wang, X., Schuurmans, D., Bosma, M., Xia, F., Chi, E., ... & Zhou, D. (2022). "Chain-of-Thought Prompting Elicits Reasoning in Large Language Models." *Advances in Neural Information Processing Systems*, 35, 24824-24837.

## 4. Vector Embeddings & Semantic Search
[10] Nussbaum, Z., Morris, J. X., Dinh, L., et al. (2024). "Nomic Embed: Training a Reproducible Long Context Text Embedder." *arXiv preprint arXiv:2402.01613*. (Architecture underlying the lightweight embedding selection).
[11] Xiao, S., Liu, J., Zhao, P., et al. (2023). "C-Pack: Packaged Resources To Advance General Chinese Embedding." *arXiv preprint arXiv:2309.07597* (Foundation for BGE-M3 models).
[12] Johnson, J., Douze, M., & Jégou, H. (2019). "Billion-Scale Similarity Search with GPUs." *IEEE Transactions on Big Data*, 7(3), 535-547. (Principles of high-dimensional vector search).

## 5. System Architecture & Software Tooling
[13] Qwen Team. (2024). "Qwen2.5-Coder Technical Report." *arXiv preprint*. (Validating the use of Qwen2.5 for highly-structured, strict JSON logic extraction).
[14] Qdrant Team. (2024). *Qdrant: Vector Database for Next-Generation AI Applications.* https://qdrant.tech/
[15] Pydantic. (2024). *Pydantic: Data validation using Python type hints.* https://docs.pydantic.dev/