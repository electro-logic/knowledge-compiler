"""
Knowledge Compiler Web UI - Enterprise Edition
v4.2: Integrated Multi-Pass Stats, Polished Visuals, and Robust CDN Rendering.
"""
import os
import sqlite3
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

# Import Backend Components
from llm_client import get_llm
from pipeline.compile import KnowledgeCompiler
from reasoner import ReasoningEngine
from graph.sqlite_store import SQLiteGraphStore
from vector.qdrant_store import QdrantVectorStore
from vector.embeddings import OllamaEmbeddingModel
from graph.resolver import ConceptResolver
from glossary_loader import GlossaryLoader

# --- CONFIGURATION ---
DB_DIR = "./data"
DATASET_DIR = "./dataset1"
REASONER_MODEL = "deepseek-r1:14b"
EMBEDDING_MODEL = "mxbai-embed-large"

st.set_page_config(page_title="Knowledge Compiler", page_icon="🧠", layout="wide")

# Modern UI Styling
st.markdown("""
    <style>
    .stApp { background-color: #0E1117; color: #E0E0E0; }
    .stChatMessage { border-radius: 12px; border: 1px solid #30363d; margin-bottom: 10px; }
    .st-emotion-cache-16idsys p { font-size: 1.05rem; }
    </style>
""", unsafe_allow_html=True)

@st.cache_resource
def load_system():
    """Wired for v4.0 Multi-Pass Architecture."""
    sqlite_path = os.path.join(DB_DIR, "knowledge_compiler.db")
    qdrant_path = os.path.join(DB_DIR, "qdrant_data")
    
    lexicon_string = ""
    glossary_path = os.path.join(DATASET_DIR, "glossary.md")
    if os.path.exists(glossary_path):
        loader = GlossaryLoader(glossary_path)
        lexicon_string = loader.load_lexicon(strip_comments=True, terms_only=False)

    llm = get_llm(provider="ollama", model=REASONER_MODEL, context_window=6144)
    embedding = OllamaEmbeddingModel(model_name=EMBEDDING_MODEL)
    graph_store = SQLiteGraphStore(database_path=sqlite_path)
    vector_store = QdrantVectorStore(embedding_model=embedding, storage_path=qdrant_path)
    
    resolver = ConceptResolver(vector_store=vector_store, semantic_threshold=0.70)
    compiler = KnowledgeCompiler(None, graph_store, vector_store, resolver)
    reasoner = ReasoningEngine(llm_client=llm, compiler=compiler)
    
    return graph_store, reasoner, lexicon_string

# --- LOAD BACKEND ---
try:
    graph_store, reasoner, lexicon = load_system()
except Exception as e:
    st.error(f"Critical System Failure: {e}")
    st.stop()

# --- SIDEBAR: GRAPH HEALTH ---
with st.sidebar:
    st.title("⚙️ Engine Metrics")
    try:
        stats = graph_store.get_connectivity_stats()
        st.metric("Total Nodes", stats['total_nodes'])
        st.metric("Causal Edges", stats['total_edges'])
        st.divider()
        st.metric("Connected", stats['connected_count'])
        st.metric("Isolated", stats['isolated_count'], delta_color="inverse")
        st.progress(stats['connected_count'] / stats['total_nodes'] if stats['total_nodes'] > 0 else 0)
        st.caption("Graph Saturation (Connectivity Ratio)")
    except Exception:
        st.warning("Stats unavailable.")
    
    if st.button("🔄 Force UI Refresh"):
        st.cache_resource.clear()
        st.rerun()

# --- DASHBOARD HEADER ---
st.title("Knowledge Compiler: Causal Reasoning Dashboard")
st.markdown("Digital Logic & FPGA Engineering Intelligence System")
st.divider()

col_graph, col_chat = st.columns([1.6, 1], gap="large")

# --- LEFT: INTERACTIVE EXPLORER ---
with col_graph:
    st.subheader("🕸️ Graph Topology Explorer")
    st.caption("Physics-based view of extracted multi-hop relationships.")
    
    # Setup PyVis with Modern CDN links for stability
    net = Network(height="650px", width="100%", bgcolor="#0E1117", font_color="white", directed=True, notebook=False)
    net.force_atlas_2based(gravity=-60, central_gravity=0.01, spring_length=120, spring_strength=0.06, damping=0.5)
    
    try:
        conn = sqlite3.connect(graph_store.db_path)
        cursor = conn.cursor()
        
        # Load Nodes with Type-based styling
        cursor.execute("SELECT id, type FROM nodes")
        for n_id, n_type in cursor.fetchall():
            if n_type == "pattern":
                color, b_color = "#10b981", "#059669" # Emerald
            elif n_type == "failure":
                color, b_color = "#ef4444", "#b91c1c" # Rose
            else:
                color, b_color = "#3b82f6", "#1d4ed8" # Blue
                
            label = n_id.split('_', 1)[-1].replace('_', ' ').title()
            net.add_node(n_id, label=label, color={"background": color, "border": b_color}, 
                         size=22, borderWidth=2, font={'size': 14, 'color': 'white'})
        
        # Load Edges with transparency for dense clusters
        cursor.execute("SELECT source, target, relation FROM edges")
        for src, tgt, rel in cursor.fetchall():
            if src in net.get_nodes() and tgt in net.get_nodes():
                net.add_edge(src, tgt, label=rel, color="rgba(150,150,150,0.4)", arrows="to", width=1.5)
        conn.close()
    except Exception as e:
        st.error(f"Visualization Error: {e}")

    # Generate and inject robust HTML
    html_content = net.generate_html()
    html_content = html_content.replace(
        'https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.css',
        'https://unpkg.com/vis-network/styles/vis-network.min.css'
    ).replace(
        'https://cdnjs.cloudflare.com/ajax/libs/vis/4.16.1/vis.min.js',
        'https://unpkg.com/vis-network/standalone/umd/vis-network.min.js'
    )
    
    components.html(html_content, height=670)

# --- RIGHT: REASONING CHAT ---
with col_chat:
    st.subheader("💬 Reasoner Output")
    st.caption(f"Strict Mode Active | Model: {REASONER_MODEL}")
    
    if "messages" not in st.session_state:
        st.session_state.messages = []

    chat_box = st.container(height=580, border=True)
    with chat_box:
        if not st.session_state.messages:
            st.info("System Ready. Ask about CDC chains, Metastability, or Reset Synchronizers.")
        
        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

    if prompt := st.chat_input("Enter engineering query..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with chat_box:
            with st.chat_message("user"):
                st.markdown(prompt)
                
            with st.chat_message("assistant"):
                with st.spinner("Traversing Knowledge Graph..."):
                    answer = reasoner.ask(prompt, lexicon=lexicon, strict_mode=True)
                st.markdown(answer)
        
        st.session_state.messages.append({"role": "assistant", "content": answer})