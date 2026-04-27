"""
Enterprise Dashboard for Knowledge Compiler.
Orchestrates interactive probabilistic graph visualization, multi-hop reasoning, and causal path navigation.
v4.0: Upgraded to render Neuro-Symbolic weights and consensus pathways.
"""
import os
import sqlite3
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network
from typing import Dict, Any, List, Set, Optional, Tuple

from llm_client import get_llm
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel
from graph.resolver import ConceptResolver
from glossary_loader import GlossaryLoader

# --- CONFIGURATION ---
DB_DIR: str = "./data"
DATASET_DIR: str = "./dataset1"
REASONER_MODEL: str = "deepseek-r1:14b"
EMBEDDING_MODEL: str = "mxbai-embed-large"

st.set_page_config(page_title="Knowledge Compiler", page_icon="🧠", layout="wide")

# Modern UI Styling
st.markdown("""
    <style>
    .stApp { background-color: #0E1117; color: #E0E0E0; }
    .stChatMessage { border-radius: 12px; border: 1px solid #30363d; margin-bottom: 10px; }
    .stButton button { width: 100%; border-radius: 20px; }
    </style>
""", unsafe_allow_html=True)

@st.cache_resource
def load_system() -> Tuple[SQLiteGraphStore, ReasoningEngine, str]:
    """Initializes the backend with singleton protection for Qdrant storage."""
    sqlite_path: str = os.path.join(DB_DIR, "knowledge_compiler.db")
    qdrant_path: str = os.path.join(DB_DIR, "qdrant_data")
    os.makedirs(qdrant_path, exist_ok=True)

    try:
        lexicon_string: str = ""
        glossary_path: str = os.path.join(DATASET_DIR, "glossary.md")
        if os.path.exists(glossary_path):
            loader = GlossaryLoader(glossary_path)
            lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)

        llm = get_llm(provider="ollama", model=REASONER_MODEL, context_window=6144)
        embedding = OllamaEmbeddingModel(model_name=EMBEDDING_MODEL)
        
        graph_store = SQLiteGraphStore(database_path=sqlite_path)
        
        try:
            vector_store = QdrantVectorStore(embedding_model=embedding, storage_path=qdrant_path)
        except Exception as q_err:
            if "already accessed" in str(q_err):
                st.error("Qdrant database is locked by another process (e.g. main.py). Close other instances and retry.")
                st.stop()
            raise q_err

        resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.70)
        compiler = KnowledgeCompiler(None, graph_store, vector_store, resolver)
        reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)

        return graph_store, reasoner, lexicon_string

    except Exception as error:
        st.error(f"Initialization Failed: {error}")
        if st.button("Attempt Cache Reset"):
            st.cache_resource.clear()
            st.rerun()
        st.stop()

# --- STATE MANAGEMENT ---
graph_store, reasoner, lexicon = load_system()

if "messages" not in st.session_state: st.session_state.messages = []
if "highlight_nodes" not in st.session_state: st.session_state.highlight_nodes = []
if "highlight_edges" not in st.session_state: st.session_state.highlight_edges = []
if "mentions" not in st.session_state: st.session_state.mentions = []
if "focus_target" not in st.session_state: st.session_state.focus_target = None

# --- SIDEBAR: CONTROLS & METRICS ---
with st.sidebar:
    st.title("🧠 System Control")
    is_fullscreen: bool = st.toggle("Full Screen Explorer", value=False)
    show_only_path: bool = st.toggle("Isolate Reasoning Path", value=False)
    
    if st.button("🗑️ Reset Application State"):
        st.session_state.messages = []
        st.session_state.highlight_nodes = []
        st.session_state.highlight_edges = []
        st.session_state.mentions = []
        st.session_state.focus_target = None
        st.rerun()
        
    st.divider()
    try:
        stats = graph_store.get_connectivity_stats()
        st.metric("Total Nodes", stats['total_nodes'])
        st.metric("Probabilistic Edges", stats['total_edges'])
        st.divider()
        st.metric("Isolated Islands", stats['isolated_count'])
        ratio = stats['connected_count'] / stats['total_nodes'] if stats['total_nodes'] > 0 else 0
        st.progress(ratio)
        st.caption(f"Graph Saturation: {ratio:.2%}")
    except Exception:
        st.warning("Metrics Unavailable")

# --- UI LAYOUT ---
st.title("Knowledge Compiler Dashboard")
st.divider()

if is_fullscreen:
    col_graph, col_chat = st.columns([100, 0.001])
else:
    col_graph, col_chat = st.columns([1.6, 1], gap="large")

# --- LEFT: GRAPH EXPLORER ---
with col_graph:
    st.subheader("🕸️ Topology Explorer")
    net = Network(height="700px", width="100%", bgcolor="#0E1117", font_color="white", directed=True, notebook=False, cdn_resources="in_line")
    net.force_atlas_2based(gravity=-60, central_gravity=0.01, spring_length=130, spring_strength=0.07, damping=0.5)

    conn = sqlite3.connect(graph_store.db_path)
    cursor = conn.cursor()

    # Add Nodes
    cursor.execute("SELECT id, type FROM nodes")
    added_node_ids: Set[str] = set()
    for n_id, n_type in cursor.fetchall():
        is_active: bool = n_id in st.session_state.highlight_nodes
        if show_only_path and not is_active:
            continue
            
        color = "#10b981" if n_type == "pattern" else ("#ef4444" if n_type == "failure" else "#3b82f6")
        label = n_id.split('_', 1)[-1].replace('_', ' ').title()
        
        net.add_node(
            n_id, 
            label=label,
            size=35 if is_active else 22,
            borderWidth=6 if is_active else 2,
            color={"background": color, "border": "#facc15" if is_active else color},
            font={'size': 14, 'color': 'white'}
        )
        added_node_ids.add(n_id)

    # Add Edges (NOW WITH NEURAL WEIGHTS)
    cursor.execute("SELECT source, target, relation, weight, citation_count FROM edges")
    for src, tgt, rel, weight, citations in cursor.fetchall():
        if src in added_node_ids and tgt in added_node_ids:
            is_active_edge: bool = (src, tgt) in [tuple(e) for e in st.session_state.highlight_edges]
            
            if show_only_path and not is_active_edge:
                continue

            # Calculate dynamic thickness based on consensus weight
            calc_width = min(12.0, max(1.0, float(weight) * 1.5))
            if is_active_edge:
                calc_width += 4.0  # Visually boost active reasoning paths
                
            edge_tooltip = f"Relation: {rel}\nConsensus Weight: {weight:.2f}\nCitations: {citations}"

            net.add_edge(
                src, tgt, 
                label=rel, 
                title=edge_tooltip,
                color="rgba(250, 204, 21, 0.9)" if is_active_edge else "rgba(150, 150, 150, 0.4)",
                width=calc_width,
                arrows="to"
            )
            
    conn.close()

    html_content: str = net.generate_html()

    # JavaScript Bridge: Node Focusing and Zooming
    focus_js: str = ""
    if st.session_state.focus_target:
        focus_js = f"""
        network.once("afterDrawing", function() {{
            network.focus("{st.session_state.focus_target}", {{
                scale: 1.8,
                animation: {{ duration: 1000, easingFunction: "easeInOutQuad" }}
            }});
            network.selectNodes(["{st.session_state.focus_target}"]);
        }});
        """
    html_content = html_content.replace("</script>", f"{focus_js}\n</script>")

    # CDN Stability Fixes
    html_content = html_content.replace(
        'https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.css',
        'https://unpkg.com/vis-network/styles/vis-network.min.css'
    ).replace(
        'https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.min.js',
        'https://unpkg.com/vis-network/standalone/umd/vis-network.min.js'
    )
    components.html(html_content, height=720, scrolling=False)

# --- RIGHT: REASONING ENGINE ---
if not is_fullscreen:
    with col_chat:
        st.subheader("💬 Reasoning Engine")
        
        # Navigation Bridge: Render jump-to chips for cited nodes
        if st.session_state.mentions:
            st.caption("📍 Causal Path Navigation")
            chip_cols = st.columns(min(len(st.session_state.mentions), 4))
            for i, node_id in enumerate(st.session_state.mentions[:4]):
                label = node_id.split('_', 1)[-1].replace('_', ' ').title()
                if chip_cols[i].button(f"🔍 {label}", key=f"btn_{node_id}"):
                    st.session_state.focus_target = node_id
                    st.rerun()

        chat_box = st.container(height=520, border=True)
        with chat_box:
            if not st.session_state.messages:
                st.info("System Grounded. Enter a query to observe probabilistic multi-hop traversal.")
            for msg in st.session_state.messages:
                st.chat_message(msg["role"]).markdown(msg["content"])

        if prompt := st.chat_input("Query the knowledge graph..."):
            st.session_state.focus_target = None
            st.session_state.messages.append({"role": "user", "content": prompt})
            chat_box.chat_message("user").markdown(prompt)
            
            with chat_box.chat_message("assistant"):
                with st.spinner("Traversing probabilistic paths..."):
                    result = reasoner.ask(prompt, lexicon=lexicon, strict_mode=True)
                    
                    st.session_state.highlight_nodes = result.get("nodes", [])
                    st.session_state.highlight_edges = result.get("edges", [])
                    st.session_state.mentions = result.get("mentions", [])
                    
                    st.markdown(result["answer"])
                    
            st.session_state.messages.append({"role": "assistant", "content": result["answer"]})
            st.rerun()