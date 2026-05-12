"""
Reasoning engine orchestrator for Knowledge Compiler v6.7.

Coordinates intent analysis, graph traversal, law enforcement, and evidence
synthesis. Heavy lifting is delegated to sub-modules in reasoning/.

Split architecture: phi4:14b handles fast intent/entity classification;
deepseek-r1:14b handles final synthesis. This saves ~4 min per 13-question
batch by avoiding <think> overhead on simple JSON tasks.

# TODO(v6.8): Parallelise _analyze_query and initial vector search using
# asyncio so entry-node candidates are ready by the time analysis completes.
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
        # 1. Intent and entity extraction (fast model).
        analysis = self._analyze_query(query)
        entities = analysis.get("entities", [])
        intent = analysis.get("intent", "explanation")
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

        # 3. Directional BFS graph walk (v7.10).
        # root_cause: bidirectional union — backward picks up causes upstream,
        #   forward picks up related propagation (e.g. LIN-Q25's eigenvector →
        #   span edge). The v7.9 backward-only walk dropped that edge and
        #   produced a wrong answer; v7.10 restores both.
        # other intents (explanation/fix/alternative): forward-only is the
        #   default exploratory walk from the anchor outward; weight_decay and
        #   per-tier decay prune distant noise.
        # v7.11 attempted an intent-classifier rewrite + per-intent direction
        # map, but two prompt-engineering iterations diverged in opposite
        # directions on this corpus; reverted to the v7.10 selector. See
        # logs/v7.11/phase2_revert.md.
        direction = "both" if intent == "root_cause" else "forward"
        subgraph = self._traversal.get_subgraph(sorted(entry_node_ids), direction)

        # 4. Ontology law enforcement.
        nodes, edges = self._enforcer.enforce(
            subgraph.get("nodes", []),
            subgraph.get("edges", []),
            intent,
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
            "intent": intent,
        }

        if trace_callback is not None:
            try:
                trace_callback({
                    "intent": intent,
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
        """Extracts intent, entities, and functional role using the fast model.

        Using phi4:14b here instead of deepseek-r1 avoids 15-25 s of <think>
        token overhead on a simple JSON classification task.

        v7.11 note: the analyzer prompt could load from
        domain_prompts.json's `reasoning.intent_analysis_prompt` via
        self.prompts.get_reasoning_intent_prompt(), but the v7.11
        prompt-engineering attempt to introduce a 5-category vocabulary
        diverged on this corpus (two iterations converged in opposite
        directions). Reverted to the v7.10 inline prompt + taxonomy.
        Future v7.12+ work may revisit with model-side investigation.
        """
        prompt = (
            "Analyze this hardware query. Output JSON with:\n"
            "- 'intent': (root_cause, fix, alternative, explanation)\n"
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
            return {"entities": [], "intent": "explanation", "functional_role": None}

    def _coerce_analysis(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitises LLM analysis output to known types.

        The fast model occasionally returns functional_role as a list
        (e.g. ["timing","reset"]) when a query spans multiple domains.
        Passing a list into _apply_role_bias's `target_role in node_id`
        check causes: TypeError: 'in <string>' requires string as left operand, not list.
        We take the first element; if empty, treat as null.

        Intent is supposed to be one of {root_cause, fix, alternative,
        explanation} but phi4 (v7.7 baseline diagnostic confirmed in v7.9
        Phase 0a) often returns it as a single-key dict whose KEY is the
        label and whose VALUE is a sentence-long description, e.g.
        `{"root_cause": "A setup time violation ..."}`. Without coercion
        the direction check at ask() line 110 (`intent == "root_cause"`)
        is always False — every query gets the bidirectional BFS sweep,
        which is exactly the over-traversal v7.9 is trying to narrow.
        Take the first key when intent is a dict; coerce other non-string
        values to string; default to "explanation".
        """
        role = raw.get("functional_role")
        if isinstance(role, list):
            raw["functional_role"] = role[0] if role else None
        elif role is not None and not isinstance(role, str):
            raw["functional_role"] = str(role)

        intent = raw.get("intent")
        if isinstance(intent, dict):
            raw["intent"] = next(iter(intent.keys()), "explanation")
        elif intent is None:
            raw["intent"] = "explanation"
        elif not isinstance(intent, str):
            raw["intent"] = str(intent)

        # Guard entities: must be a flat list of non-empty strings.
        entities = raw.get("entities", [])
        if isinstance(entities, str):
            entities = [entities]
        elif not isinstance(entities, list):
            entities = []
        raw["entities"] = [str(e) for e in entities if e]

        return raw
