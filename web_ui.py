"""
Enterprise Dashboard for Knowledge Compiler.
v6.3: Added Dynamic Physics Controls, Semantic Filtering, and Interactive Legends.
"""
import os
import json
import sqlite3
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network
from typing import Dict, Any, List, Set, Tuple

from llm_client import get_llm
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel
from graph.resolver import ConceptResolver
from glossary_loader import GlossaryLoader

DB_DIR: str = "./data"
DATASET_DIR: str = "./dataset_local"
REASONER_MODEL: str = "deepseek-r1:14b"
EMBEDDING_MODEL: str = "mxbai-embed-large"

st.set_page_config(page_title="Knowledge Compiler", page_icon="🧠", layout="wide")

st.markdown("""
    <style>
    .stApp { background-color: #0E1117; color: #E0E0E0; }
    .stChatMessage { border-radius: 12px; border: 1px solid #30363d; margin-bottom: 10px; }
    .stButton button { width: 100%; border-radius: 8px; }
    .trace-header { color: #38bdf8; font-weight: bold; font-size: 0.9em; margin-bottom: 5px; }
    .trace-item { font-size: 0.85em; color: #94a3b8; font-family: monospace; }
    .legend-box { display: inline-block; width: 12px; height: 12px; margin-right: 5px; border-radius: 3px; }
    </style>
""", unsafe_allow_html=True)

@st.cache_resource
def load_system() -> Tuple[SQLiteGraphStore, ReasoningEngine, str]:
    """Initializes the Knowledge Compiler engine and establishes singleton connections."""
    sqlite_path: str = os.path.join(DB_DIR, "knowledge_graph.db")
    qdrant_path: str = os.path.join(DB_DIR, "vector_store")
    os.makedirs(qdrant_path, exist_ok=True)
    
    try:
        lexicon_string: str = ""
        glossary_path: str = os.path.join(DATASET_DIR, "glossary.md")
        if os.path.exists(glossary_path):
            loader = GlossaryLoader(glossary_path)
            lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)
            
        llm = get_llm(provider="ollama", model=REASONER_MODEL, context_window=8192)
        embedding = OllamaEmbeddingModel(model_name=EMBEDDING_MODEL)
        
        graph_store = SQLiteGraphStore(db_path=sqlite_path)
        
        try:
            vector_store = QdrantVectorStore(embedding_model=embedding, storage_path=qdrant_path)
        except Exception as q_err:
            if "already accessed" in str(q_err):
                st.error("Qdrant database is locked by another process. Close other instances and retry.")
                st.stop()
            raise q_err
            
        resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.90)
        compiler = KnowledgeCompiler(None, graph_store, vector_store, resolver)
        reasoner = ReasoningEngine(llm_client=llm, compiler=compiler, prompt_manager=None) # Note: Ensure prompt_manager is passed if required by v6.3
        
        return graph_store, reasoner, lexicon_string
        
    except Exception as error:
        st.error(f"Initialization Failed: {error}")
        if st.button("Attempt Cache Reset"):
            st.cache_resource.clear()
            st.rerun()
        st.stop()

def build_provenance_html(rel: str, weight: float, citations: int, edge_data: dict, src_meta: dict, tgt_meta: dict) -> str:
    """Constructs the HTML payload for the interactive edge inspection overlay."""
    src_origin = src_meta.get("domain", "Unknown")
    tgt_origin = tgt_meta.get("domain", "Unknown")
    context_scope = edge_data.get("context_scope", "Universal")
    reasoning = edge_data.get("reasoning", "No explicit mathematical reasoning recorded.")
    
    html = f"<div style='margin-bottom: 8px;'><strong>Relation:</strong> <span style='color:#facc15;'>{rel}</span></div>"
    html += f"<div style='margin-bottom: 4px;'><strong>Consensus Weight:</strong> {weight:.2f}</div>"
    html += f"<div style='margin-bottom: 4px;'><strong>Source Citations:</strong> {citations}</div>"
    html += f"<div style='margin-bottom: 12px;'><strong>Context Scope:</strong> <span style='color:#fb923c;'>{context_scope}</span></div>"
    html += f"<div style='border-top: 1px dashed #475569; padding-top: 12px; margin-bottom: 12px;'>"
    html += f"<div style='color: #a7f3d0; margin-bottom: 4px;'><strong>Source Domain:</strong> {src_origin}</div>"
    html += f"<div style='color: #a7f3d0;'><strong>Target Domain:</strong> {tgt_origin}</div>"
    html += "</div>"
    html += f"<div style='border-top: 1px dashed #475569; padding-top: 12px; color: #94a3b8; font-style: italic;'>"
    html += f"<strong>Reasoner Matrix:</strong> {reasoning}</div>"
    return html

graph_store, reasoner, lexicon = load_system()

# State Management
if "messages" not in st.session_state: st.session_state.messages = []
if "highlight_nodes" not in st.session_state: st.session_state.highlight_nodes = []
if "highlight_edges" not in st.session_state: st.session_state.highlight_edges = []
if "mentions" not in st.session_state: st.session_state.mentions = []
if "intent" not in st.session_state: st.session_state.intent = None
if "focus_target" not in st.session_state: st.session_state.focus_target = None

# Sidebar Controls
with st.sidebar:
    st.title("🧠 System Control")
    is_fullscreen: bool = st.toggle("Full Screen Explorer", value=False)
    show_only_path: bool = st.toggle("Isolate Reasoning Path", value=False)
    
    st.subheader("🎛️ Graph Filters")
    search_query = st.text_input("Search Nodes (Name or ID)", "").lower()
    selected_types = st.multiselect("Visible Node Types", ["concept", "pattern", "failure"], default=["concept", "pattern", "failure"])
    
    st.subheader("⚛️ Physics Engine")
    physics_gravity = st.slider("Gravity", min_value=-200, max_value=-10, value=-60, step=10)
    physics_spring = st.slider("Spring Length", min_value=50, max_value=300, value=130, step=10)
    
    st.divider()
    col1, col2 = st.columns(2)
    if col1.button("🗑️ Clear Chat"):
        st.session_state.messages = []
        st.session_state.highlight_nodes = []
        st.session_state.highlight_edges = []
        st.session_state.mentions = []
        st.rerun()
    if col2.button("♻️ Reset All"):
        st.session_state.clear()
        st.rerun()

    st.divider()
    try:
        stats = graph_store.get_connectivity_stats()
        st.metric("Total Nodes", stats['total_nodes'])
        st.metric("Consensus Edges", stats['total_edges'])
        st.metric("Isolated Islands", stats['isolated_count'])
        ratio = stats['connected_count'] / stats['total_nodes'] if stats['total_nodes'] > 0 else 0
        st.progress(ratio)
        st.caption(f"Graph Saturation: {ratio:.2%}")
    except Exception:
        st.warning("Metrics Unavailable")

st.title("Knowledge Compiler Dashboard")
st.divider()

col_graph, col_chat = st.columns([100, 0.001]) if is_fullscreen else st.columns([1.6, 1], gap="large")

with col_graph:
    # Color Legend
    st.markdown("""
        <div style='margin-bottom: 10px; font-size: 0.9em; color: #cbd5e1;'>
            <strong>Legend:</strong> 
            <span class='legend-box' style='background-color:#3b82f6;'></span> Concept &nbsp;&nbsp;
            <span class='legend-box' style='background-color:#10b981;'></span> Pattern &nbsp;&nbsp;
            <span class='legend-box' style='background-color:#ef4444;'></span> Failure
        </div>
    """, unsafe_allow_html=True)
    
    net = Network(height="700px", width="100%", bgcolor="#0E1117", font_color="white", directed=True, notebook=False, cdn_resources="in_line")
    net.force_atlas_2based(gravity=physics_gravity, central_gravity=0.01, spring_length=physics_spring, spring_strength=0.07, damping=0.5)
    
    conn = sqlite3.connect(graph_store.db_path)
    cursor = conn.cursor()
    
    # Process Nodes
    cursor.execute("SELECT id, type, data FROM nodes")
    node_metadata: Dict[str, dict] = {}
    added_node_ids: Set[str] = set()
    
    for n_id, n_type, raw_data in cursor.fetchall():
        meta = json.loads(raw_data)
        node_metadata[n_id] = meta
        
        # Apply Filters
        if n_type not in selected_types:
            continue
        label = meta.get("name", n_id.split('_', 1)[-1].replace('_', ' ').title())
        if search_query and search_query not in label.lower() and search_query not in n_id.lower():
            continue
            
        is_active: bool = n_id in st.session_state.highlight_nodes
        if show_only_path and not is_active:
            continue
            
        color = "#10b981" if n_type == "pattern" else ("#ef4444" if n_type == "failure" else "#3b82f6")
        
        net.add_node(
            n_id, 
            label=label,
            size=35 if is_active else 22,
            borderWidth=6 if is_active else 2,
            color={"background": color, "border": "#facc15" if is_active else color},
            font={'size': 14, 'color': 'white'}
        )
        added_node_ids.add(n_id)
        
    # Process Edges
    cursor.execute("SELECT id, source, target, relation, weight, citation_count, data FROM edges")
    for e_id, src, tgt, rel, weight, citations, raw_data in cursor.fetchall():
        if src in added_node_ids and tgt in added_node_ids:
            is_active_edge: bool = (src, tgt) in [tuple(e) for e in st.session_state.highlight_edges]
            if show_only_path and not is_active_edge:
                continue
                
            edge_meta = json.loads(raw_data)
            provenance_html = build_provenance_html(
                rel, weight, citations, edge_meta, 
                node_metadata.get(src, {}), node_metadata.get(tgt, {})
            )
            
            calc_width = min(12.0, max(1.0, float(weight) * 2.0))
            if is_active_edge: calc_width += 4.0 
            
            net.add_edge(
                src, tgt, 
                id=e_id,
                label=rel, 
                title="Click to inspect provenance matrix",
                color="rgba(250, 204, 21, 0.9)" if is_active_edge else "rgba(150, 150, 150, 0.4)",
                width=calc_width,
                arrows="to",
                provenance_html=provenance_html
            )
            
    conn.close()
    
    # Interactive HTML Generation
    html_content: str = net.generate_html()
    overlay_html = """
    <div id="edge-overlay" style="display: none; position: absolute; top: 20px; left: 20px; width: 340px; background: rgba(15, 23, 42, 0.95); border: 1px solid #3b82f6; border-radius: 12px; padding: 16px; color: #f8fafc; font-family: sans-serif; z-index: 9999; box-shadow: 0px 10px 25px rgba(0,0,0,0.7); backdrop-filter: blur(8px);">
        <h4 style="margin-top: 0; color: #38bdf8; font-size: 16px; border-bottom: 1px solid #334155; padding-bottom: 8px;">Edge Provenance Matrix</h4>
        <div id="edge-content" style="font-size: 13px; line-height: 1.5;"></div>
        <button onclick="document.getElementById('edge-overlay').style.display='none'" style="margin-top: 16px; width: 100%; padding: 8px; background: #3b82f6; border: none; border-radius: 6px; color: white; cursor: pointer; font-weight: bold; transition: 0.2s;">Dismiss</button>
    </div>
    """
    interactive_js = f"""
    network.once("afterDrawing", function() {{
        {f'network.focus("{st.session_state.focus_target}", {{ scale: 1.8, animation: {{ duration: 1000, easingFunction: "easeInOutQuad" }} }}); network.selectNodes(["{st.session_state.focus_target}"]);' if st.session_state.focus_target else ''}
    }});
    network.on("click", function(params) {{
        const overlay = document.getElementById("edge-overlay");
        const content = document.getElementById("edge-content");
        if (params.edges.length === 1 && params.nodes.length === 0) {{
            const edgeId = params.edges[0];
            const edge = edges.get(edgeId);
            if (edge && edge.provenance_html) {{
                content.innerHTML = edge.provenance_html;
                overlay.style.display = "block";
            }}
        }} else {{
            overlay.style.display = "none";
        }}
    }});
    """
    html_content = html_content.replace("<body>", f"<body>\n{overlay_html}")
    html_content = html_content.replace("</script>", f"{interactive_js}\n</script>")
    html_content = html_content.replace(
        'https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.css',
        'https://unpkg.com/vis-network/styles/vis-network.min.css'
    ).replace(
        'https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.min.js',
        'https://unpkg.com/vis-network/standalone/umd/vis-network.min.js'
    )
    
    components.html(html_content, height=720, scrolling=False)

if not is_fullscreen:
    with col_chat:
        st.subheader("💬 Reasoning Engine")
        
        if st.session_state.mentions:
            st.caption("📍 Precision Entry Points (Extracted Core Concepts)")
            chip_cols = st.columns(min(len(st.session_state.mentions), 4))
            for i, node_id in enumerate(st.session_state.mentions[:4]):
                label = node_id.split('_', 1)[-1].replace('_', ' ').title()
                if chip_cols[i].button(f"🔍 {label[:12]}...", key=f"btn_{node_id}", help=label):
                    st.session_state.focus_target = node_id
                    st.rerun()
                    
        chat_box = st.container(height=520, border=True)
        with chat_box:
            if not st.session_state.messages:
                st.info("System Grounded. Enter a query to observe intent-aware traversal.")
                
            for msg in st.session_state.messages:
                if msg["role"] == "user":
                    st.chat_message("user").markdown(msg["content"])
                else:
                    with st.chat_message("assistant"):
                        st.markdown(msg["content"])
                        if "trace" in msg and msg["trace"]["edges"]:
                            with st.expander("🔍 System Auditing Trace"):
                                st.markdown(f"<div class='trace-header'>Traversal Intent: {msg['trace']['intent'].upper()}</div>", unsafe_allow_html=True)
                                st.markdown("<div class='trace-header'>Active Causal Pathways:</div>", unsafe_allow_html=True)
                                for src, tgt in msg["trace"]["edges"]:
                                    st.markdown(f"<div class='trace-item'>• {src} ➔ {tgt}</div>", unsafe_allow_html=True)
                                    
        if prompt := st.chat_input("Query the physics-aware graph..."):
            st.session_state.focus_target = None
            st.session_state.messages.append({"role": "user", "content": prompt})
            st.rerun()
            
        # Process LLM Request
        if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
            prompt_to_process = st.session_state.messages[-1]["content"]
            with chat_box.chat_message("assistant"):
                with st.spinner("Calculating consensus matrices..."):
                    result = reasoner.ask(prompt_to_process, lexicon=lexicon)
                    
                    st.session_state.highlight_nodes = result.get("nodes", [])
                    st.session_state.highlight_edges = result.get("edges", [])
                    st.session_state.mentions = result.get("mentions", [])
                    st.session_state.intent = result.get("intent", "unknown")
                    
                    st.markdown(result["answer"])
                    
            st.session_state.messages.append({
                "role": "assistant", 
                "content": result["answer"],
                "trace": {
                    "edges": result.get("edges", []),
                    "intent": result.get("intent", "unknown")
                }
            })
            st.rerun()