class ReasoningEngine:
    def __init__(self, llm_client: Any, compiler: Any) -> None:
        self.llm = llm_client
        self.compiler = compiler

    def _format_context(self, context: List[Dict[str, Any]]) -> str:
        formatted = []
        for item in context:
            node_name = item["entry_node"].get("name", "Unknown")
            formatted.append(f"Primary Concept: {node_name}")
            
            for path in item.get("paths", []):
                # Format path as: [Node A] --relation--> [Node B]
                chain = " -> ".join([f"[{e['source']}] --{e['relation']}--> [{e['target']}]" for e in path])
                formatted.append(f"  Reasoning Path: {chain}")
        return "\n".join(formatted)

    def ask(self, question: str) -> str:
        # Retrieve multi-hop graph context
        context_data = self.compiler.vector_store.semantic_expand(
            query=question, 
            graph_store=self.compiler.graph_store
        )
        
        context_str = self._format_context(context_data)
        
        prompt = f"""
            You are a Hardware Engineering Reasoning Engine. 
            Use the following logical paths from the Knowledge Graph to answer the user question.
            
            Knowledge Graph Paths:
            {context_str}
            
            Question: {question}
            
            Instructions:
            1. Trace the logical paths provided to form your answer.
            2. If a path explains a 'cause' or a 'fix', emphasize that relationship.
            3. Cite the node IDs in brackets, e.g., [concept_metastability].
            4. If the provided paths do not contain the answer, say you don't know.
        """
        return self.llm.generate(prompt)

    def _format_context(self, raw_results: Dict[str, Any]) -> str:
        """
        Strips unnecessary vector scores to save context window and formats as JSON.
        """
        clean_context: Dict[str, Any] = {}
        
        for node_id, data in raw_results.items():
            if "graph_context" in data and data["graph_context"]:
                clean_context[node_id] = data["graph_context"]
                
        return json.dumps(clean_context, indent=2)

    def _build_prompt(self, question: str, context_str: str) -> str:
        """
        Constructs the strict synthesis prompt enforcing citations and graph adherence.
        """
        return f"""
        You are an expert technical system. 
        Answer the user's question using ONLY the provided structured graph knowledge.

        GRAPH KNOWLEDGE:
        {context_str}

        RULES:
        1. Base your answer strictly on the provided nodes, failures, patterns, and their relationships.
        2. If the answer cannot be deduced from the graph, explicitly state "I lack the knowledge to answer this."
        3. You MUST cite your sources by appending the exact node ID in brackets (e.g., [concept_metastability] or [failure_fifo_failure]).
        4. Focus heavily on failure modes and patterns if they are relevant to the question.
        5. Do not include conversational filler; output only the technical answer.

        USER QUESTION: 
        {question}

        ANSWER:
        """