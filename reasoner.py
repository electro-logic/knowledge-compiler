"""
Reasoning engine orchestrator for Knowledge Compiler v7.12.

Coordinates entity analysis, graph traversal, law enforcement, and evidence
synthesis. Heavy lifting is delegated to sub-modules in reasoning/.

Split architecture: phi4:14b handles fast entity/role classification;
deepseek-r1:14b handles final synthesis. This saves ~4 min per 13-question
batch by avoiding <think> overhead on simple JSON tasks.

v7.12: intent-aware direction selection was removed (Phase 0c showed
forward never wins on correctness; both-direction works universally on this
corpus). Traversal direction is hardcoded to "both"; the intent field is
no longer extracted by _analyze_query. See logs/v7.12/phase1_decision.md.
"""
import json
import logging
import time
from typing import Any, Callable, Dict, Optional, Set

from reasoning.evidence import EvidenceFormatter
from reasoning.law_enforcer import LawEnforcer
from reasoning.traversal import GraphTraversal


class ReasoningEngine:
    """Physics-aware, law-enforced knowledge graph reasoning engine."""

    def __init__(
        self,
        llm_client: Any,
        compiler: Any,
        prompt_manager: Any,
        schema_path: str = "./domain_schema.json",
        analysis_llm_client: Any = None,
    ) -> None:
        # Use a dedicated fast model for analysis if provided; fall back to main.
        self.llm_client = llm_client
        self.analysis_llm = analysis_llm_client or llm_client
        self.compiler = compiler
        self.prompts = prompt_manager
        self.graph_store = compiler.graph_store
        self.vector_store = compiler.vector_store
        self.logger = logging.getLogger("ReasoningEngine")

        # Load schema once; sub-components receive what they need.
        try:
            with open(schema_path, "r") as f:
                schema = json.load(f)
            layers = schema.get("hierarchy", {}).get("layers", {})
            structured_laws = schema.get("structured_laws", [])
            physical_laws = schema.get("physical_laws", [])
        except Exception as e:
            self.logger.warning(f"Schema load failed: {e}. Defaulting to empty hierarchy.")
            layers = {}
            structured_laws = []
            physical_laws = []

        # Compose behaviour from focused single-responsibility components.
        self._traversal = GraphTraversal(
            graph_store=self.graph_store,
            vector_store=self.vector_store,
            top_k_candidates=12,
            max_depth=4,
            weight_decay=0.90,
        )
        self._enforcer = LawEnforcer(
            structured_laws=structured_laws,
            layers=layers,
            physical_laws=physical_laws,
        )
        self._formatter = EvidenceFormatter()

    # ── Public API ────────────────────────────────────────────────────────────

    def ask(
        self,
        query: str,
        lexicon: str = "",
        trace_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        **kwargs,
    ) -> Dict[str, Any]:
        """Executes intent-aware, law-enforced traversal and returns a synthesised answer.

        Returns a dict with keys: answer, nodes, edges, mentions, intent.
        If trace_callback is provided it is called once before returning with
        {intent, entry_node_ids, traversed_node_ids, traversed_edge_ids, response_time_seconds}.
        Existing callers that pass no callback are unaffected.
        """
        _t0 = time.perf_counter()
        # 1. Entity / functional-role extraction (fast model).
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [])
        target_role = analysis.get("functional_role", None)

        # 2. Consensus-boosted vector retrieval.
        entry_node_ids: Set[str] = self._traversal.get_entry_nodes(
            entities, query, target_role
        )
        if not entry_node_ids:
            return {
                "answer": "Insufficient verified knowledge for this query.",
                "nodes": [], "edges": [],
            }

        # 3. Bidirectional BFS graph walk (v7.12).
        # v7.10/v7.11 selected direction per intent ("both" for root_cause,
        # "forward" otherwise) but the v7.11 baseline showed every query
        # collapsing to root_cause, so direction was effectively "both" for all.
        # v7.12 Phase 0c diagnostics confirmed "both" works universally on this
        # corpus (numeric 4/4 in either direction; forward ⊂ both for every
        # query's trace; no correctness win for forward) and removed the
        # per-intent selector. See logs/v7.12/phase1_decision.md.
        subgraph = self._traversal.get_subgraph(sorted(entry_node_ids), "both")

        # 4. Ontology law enforcement.
        nodes, edges = self._enforcer.enforce(
            subgraph.get("nodes", []),
            subgraph.get("edges", []),
            query,
            entry_node_ids=entry_node_ids,
        )
        if not nodes:
            return {
                "answer": "Graph walk found data, but it violated strict ontology/physics laws and was pruned.",
                "nodes": list(entry_node_ids),
                "edges": [],
            }

        # 4b. Physical-law mediator smell test (warning only, never blocks answer).
        self._enforcer.check_physical_laws(nodes, edges)

        # 5. Build evidence matrix and synthesise (deep model).
        evidence_matrix = self._formatter.format(nodes, edges, entry_node_ids=entry_node_ids)
        synthesis_rules = self.prompts.get_synthesis_instructions()

        reasoning_prompt = (
            "### KNOWLEDGE COMPILER EVIDENCE MATRIX\n"
            "Use ONLY the following validated nodes and relationships to answer.\n\n"
            f"{evidence_matrix}\n\n"
            f"### USER QUERY\n{query}\n\n"
            f"### ARBITRATION & SYNTHESIS RULES\n{synthesis_rules}"
        )
        answer = self.llm_client.generate(reasoning_prompt, json_mode=False)

        result = {
            "answer": answer,
            "nodes": [n["id"] for n in nodes],
            # Flat [src, tgt] pairs kept for graph highlighting (backward compatible).
            "edges": [[e["source"], e["target"]] for e in edges],
            # Full edge dicts for programmatic provenance rendering in the UI.
            "trace_edges": [
                {
                    "source":   e["source"],
                    "target":   e["target"],
                    "relation": e.get("relation", ""),
                    "weight":   float(e.get("weight", 1.0)),
                }
                for e in edges
            ],
            "mentions": list(entry_node_ids),
            # v7.12: intent classification removed (Outcome C in
            # logs/v7.12/phase1_decision.md). Field kept as a literal stub
            # so historical eval JSONs and the analyzer still parse.
            "intent": "removed_in_v7.12",
        }

        if trace_callback is not None:
            try:
                trace_callback({
                    "entry_node_ids": list(entry_node_ids),
                    "traversed_node_ids": [n["id"] for n in nodes],
                    "traversed_edge_ids": [e["id"] for e in edges],
                    "response_time_seconds": time.perf_counter() - _t0,
                })
            except Exception as _tc_err:
                self.logger.warning(f"trace_callback raised an exception: {_tc_err}")

        return result

    # ── Private helpers ───────────────────────────────────────────────────────

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """Extracts entities and functional_role using the fast model.

        Using phi4:14b here instead of deepseek-r1 avoids 15-25 s of <think>
        token overhead on a simple JSON classification task.

        v7.12: intent extraction removed (Outcome C). The prompt previously
        also asked for 'intent' (root_cause/fix/alternative/explanation) but
        every query collapsed to root_cause on this corpus, and Phase 0c
        showed direction selection adds no correctness value. The intent
        field is no longer extracted, classified, or coerced.
        """
        prompt = (
            "Analyze this hardware query. Output JSON with:\n"
            "- 'functional_role': (power, timing, reset, cdc, radiation_hardening, or null)\n"
            "- 'entities': [list of key terms]\n"
            f"Query: {query}"
        )
        try:
            response = self.analysis_llm.generate(prompt, json_mode=True)
            result = json.loads(response) if isinstance(response, str) else response
            if not isinstance(result, dict):
                raise ValueError(f"Expected dict from analysis LLM, got {type(result)}")
            return self._coerce_analysis(result)
        except Exception as e:
            self.logger.warning(f"Query analysis failed ({e}); using safe defaults.")
            return {"entities": [], "functional_role": None}

    def _coerce_analysis(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitises LLM analysis output to known types.

        The fast model occasionally returns functional_role as a list
        (e.g. ["timing","reset"]) when a query spans multiple domains.
        Passing a list into _apply_role_bias's `target_role in node_id`
        check causes: TypeError: 'in <string>' requires string as left
        operand, not list. We take the first element; if empty, treat as null.
        """
        role = raw.get("functional_role")
        if isinstance(role, list):
            raw["functional_role"] = role[0] if role else None
        elif role is not None and not isinstance(role, str):
            raw["functional_role"] = str(role)

        # Guard entities: must be a flat list of non-empty strings.
        entities = raw.get("entities", [])
        if isinstance(entities, str):
            entities = [entities]
        elif not isinstance(entities, list):
            entities = []
        raw["entities"] = [str(e) for e in entities if e]

        return raw
