# Samvidha: Constitutional Intelligence Agent

Samvidha is a state-of-the-art **GraphRAG (Graph Retrieval-Augmented Generation)** platform designed for high-precision constitutional legal research. It transforms the Indian Constitution into a dynamic, queryable intelligence network, allowing users to trace the evolution of laws across decades of amendments.

---

## 🗺️ Architecture Diagram

```mermaid
flowchart LR
    U([User]) --> FE["Frontend<br/>React + Vite"]
    FE -- "POST /search (SSE)<br/>GET /stats /timeline /graph/explore" --> API

    subgraph BE["Backend"]
        API["FastAPI + LangGraph"]
        subgraph PIPE["Agent pipeline"]
            direction TB
            C["Classify<br/>(gpt-oss-20b)"] --> P["Graph planner → Cypher"]
            C --> V["Vector search"]
            P --> CO["Coordinate + rerank<br/>(bge-reranker-base)"]
            V --> CO
            CO --> O["Organize context<br/>(dedupe · cap)"]
            O --> R["Legal reasoner<br/>(gpt-oss-120b)"]
            R --> QA["Quality check"]
            QA -- "gaps found" --> R
        end
        API --> PIPE
        Q[("Qdrant · embedded<br/>agent/qdrant_local<br/>2,079 chunks")]
    end

    P -. "Cypher over TLS" .-> N[("Neo4j<br/>572 nodes · 1,174 edges")]
    V -.-> Q
    R -. "LLM calls" .-> G["Groq API"]
    C -.-> G
```

| Component | Role |
| :-- | :-- |
| Frontend | 3D graph, legal dossier, live execution terminal. Reads `VITE_API_BASE_URL` at build time. |
| Backend | FastAPI app that runs the LangGraph pipeline and streams progress over SSE. |
| Neo4j | The amendment graph: which amendment changed which article or clause, and how the provisions relate. |
| Qdrant (embedded) | Dense-vector search over amendment and article text. Files live in the repo, so there is no server or account. |
| Groq | LLM inference for classification, planning, reasoning and the quality check. |

---

## 🏗️ System Architecture

Samvidha uses a multi-agent orchestration layer powered by **LangGraph**, combining the structural precision of a Graph Database with the semantic depth of Vector Search.

### The Intelligence Loop (LangGraph)

1.  **Intent Classification**: Decomposes user queries into constitutional entities (Articles, Amendments, Parts).
2.  **Parallel Retrieval**:
    - **Graph Routing (Neo4j)**: Executes multi-hop Cypher queries to find cross-references (e.g., "Article 358 suspends Article 19").
    - **Semantic Search (Qdrant)**: Fetches raw text chunks using dense vector embeddings.
3.  **Hybrid Reranking**: Uses a BGE-Reranker model to score and fuse results from both graph and vector paths.
4.  **Temporal Organization**: Chronologically sorts modifications to ensure the "Hierarchy of Truth" favors the latest amendments.
5.  **Legal Reasoning**: A specialized LLM synthesizes the context into a formal legal opinion with strict citation requirements.
6.  **Quality Assurance**: A critique agent validates the answer against the retrieved facts, triggering a recursive "Refine" loop if gaps are detected.

**⚡ Real-Time Intelligence Streaming**: The entire workflow is served via **Server-Sent Events (SSE)**. The frontend terminal streams execution traces live as agents complete their tasks, providing zero-latency feedback before the final opinion is even finished.

---

## 🛠️ Technology Stack

### Backend (Python / FastAPI)

- **Graph Database**: Neo4j (Aura Cloud, or local Docker for development).
- **Vector Database**: Qdrant in **embedded mode** (no server). Local Docker or Qdrant Cloud are optional.
- **Orchestration**: LangGraph (for complex node-based agent workflows).
- **Models**:
  - **Reasoning**: `openai/gpt-oss-120b` via Groq. **Fast** (classification, planning): `openai/gpt-oss-20b`.
  - **Reranking**: BAAI/bge-reranker-base (Cross-Encoder).
  - **Embeddings**: BAAI/bge-small-en-v1.5 (384-dim).

### Frontend (React / Vite)

- **3D Visualization**: `react-force-graph-3d` (Three.js) for interactive constitutional mapping.
- **State Management**: Zustand (real-time store for search results and execution traces).
- **Styling**: Vanilla CSS with a "Classified Dossier" aesthetic.

---

## 📂 Project Structure

```text
├── agent/
│   ├── core/              # LangGraph workflow definitions & Ingestion logic
│   ├── services/          # Core intelligence modules (Neo4j, Qdrant, Reasoner)
│   ├── utils/             # Configuration & system settings
│   ├── qdrant_local/      # Embedded Qdrant store (committed to the repo)
│   ├── data_tools/        # Maintenance scripts (incl. restore_graph_from_docker.py)
│   ├── .env.template      # Environment configuration template
│   └── main.py            # FastAPI entry point & Docker lifecycle management
├── frontend/
│   ├── src/
│   │   ├── components/    # 3D Graph, Legal Dossier, System Terminal
│   │   └── store/         # Zustand global state (LexStore)
├── Dockerfile.neo4j       # Legacy: Neo4j image with data baked in (Docker Hub backup)
└── Dockerfile.qdrant      # Legacy: Qdrant image with data baked in
```

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10+ and Node.js 20+
- A [Groq](https://console.groq.com) API key
- A Neo4j instance (free [Aura](https://console.neo4j.io) works) **or** Docker for a local one

### Backend

```bash
cd agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.template .env        # then fill it in (see below)
uvicorn main:app --reload
```

Minimal `.env` (Aura + embedded Qdrant, the production setup):

```bash
GROQ_API_KEY=gsk_...
GROQ_MODEL=openai/gpt-oss-120b          # optional, this is the default
GROQ_FAST_MODEL=openai/gpt-oss-20b      # optional, this is the default

NEO4J_URI=neo4j+s://<id>.databases.neo4j.io
NEO4J_USERNAME=<id>
NEO4J_PASSWORD=...
NEO4J_DATABASE=<id>

QDRANT_LOCAL_PATH=qdrant_local          # embedded Qdrant, no server needed
```

### Frontend

```bash
cd frontend
npm install
echo "VITE_API_BASE_URL=http://localhost:8000" > .env
npm run dev
```

### Vector and graph modes

| Store | Selected when | Behaviour |
| :-- | :-- | :-- |
| Qdrant embedded | `QDRANT_LOCAL_PATH` set | Reads `agent/qdrant_local/`. One backend process only (the folder is locked). **Default for production.** |
| Qdrant cloud | `QDRANT_ENDPOINT` set | Wins over the local path. Needs `QDRANT_API_KEY`. |
| Qdrant Docker | neither set | The API starts a container on boot. |
| Neo4j Aura | `NEO4J_URI` set | No Docker. TLS is verified against certifi's CA bundle. |
| Neo4j Docker | `NEO4J_URI` unset | The API starts a container on boot. |

### Rebuilding the data

```bash
cd agent
# Vector store (needs sentence-transformers; ~2 min on CPU). Rewrites agent/qdrant_local/
PYTHONPATH=. QDRANT_LOCAL_PATH=qdrant_local python core/ingestion.py
```

For the graph, **restore it from the Docker Hub backup** rather than re-extracting with the LLM. It is the original, cleaner graph (572 nodes / 1,174 relationships) and needs no Groq quota:

```bash
docker run -d --name old_graph -p 17687:7687 ayushpatel1810/constitution-graph:v1
PYTHONPATH=. python data_tools/restore_graph_from_docker.py   # WIPES the Neo4j in .env first
docker rm -f old_graph
```

`core/graph_ingestion.py` can still rebuild the graph from scratch with multi-pass LLM extraction (about 20 min, and it clears the database first), but the output is noisier and the Groq free tier will throttle it.

---

## 🔍 Knowledge Graph Relationships

Unlike traditional RAG systems that treat law as flat text, Samvidha models the Constitution as a **directed graph of legal effects**. Every node is an `Article`, `Clause` or `Amendment` (279 / 186 / 107), and every edge says *how* one provision acts on another. Most edges carry a `details` sentence quoting the effect, which is what the reasoner cites.

The graph has 1,174 edges across 16 relationship types. The counts below are from the live graph.

### Structural edges: what changed

| Relationship | Meaning | Typical direction | Count | Impact on answers |
| :-- | :-- | :-- | --: | :-- |
| **AMENDS** | Modifies the existing text of a provision without replacing it wholesale (new wording, extra restriction, changed threshold). | Amendment → Article / Clause | 325 | The backbone of the timeline. Each edge becomes one dated step in the "how this provision evolved" part of an answer. |
| **INSERTS** | Adds a new article, clause or schedule that did not exist before (e.g. Article 31A, Article 224A). | Amendment → Article / Clause | 138 | Marks when a provision *began* to exist. Anything inserted after a given year is correctly absent from earlier-year views. |
| **SUBSTITUTES** | Replaces the whole text of a provision with new text; the old wording is gone. | Amendment → Article / Clause | 20 | Tells the reasoner to answer from the *new* text only and to describe the old wording purely as history. |
| **REPEALS** | Removes a provision from the Constitution entirely. | Amendment → Article / Clause | 3 | The strongest signal. Matching chunks are tagged `[REPEALED/DELETED BY AMD n]` before they reach the LLM, so a deleted provision is not presented as current law. |
| **MODIFIES** | A softer, indirect change: it alters how a provision works or is read without rewriting its text. | Amendment / Article → Article / Clause | 6 | Surfaced as supporting context, so answers note a changed *effect* even when the wording is untouched. |

### Precedence edges: which provision wins

| Relationship | Meaning | Typical direction | Count | Impact on answers |
| :-- | :-- | :-- | --: | :-- |
| **OVERRIDES** | A "notwithstanding" relationship: the source takes precedence over the target when they conflict (e.g. Article 31C over Article 14). | Amendment / Article → Article / Clause | 148 | Drives the "which rule governs" part of an answer. The graph planner runs a dedicated query for articles that override the one being asked about, so conflicts are not missed. |
| **SUSPENDS** | Pauses the operation of the target for as long as a condition holds, most famously Article 358 pausing Article 19 during an Emergency. The target is not repealed; it is dormant. | Article / Clause → Article | 40 | Lets the answer say a right exists *but may be suspended*, instead of stating it as absolute. Also covered by the planner's "what affects this article" query. |
| **CONFLICTS_WITH** | The two provisions pull against each other and the text does not settle precedence by itself (e.g. Schedule 9 laws vs. reservation provisions). | Article → Clause | 1 | Included in the reasoner's evidence as an unresolved tension, so the answer can flag a conflict instead of presenting one provision as absolute. |
| **COUNTERS** | One provision acts as a check or remedy against another (e.g. Article 226 writs against rights suspended under Article 359). | Article → Article | 1 | Included in the reasoner's evidence, so a restriction can be presented together with the remedy that limits it. |
| **NARROWS** | Restricts the scope of the target without removing it (e.g. a revised definition in Article 366 limiting Article 358 to armed rebellion). | Article → Article | 2 | Included in the reasoner's evidence, so a provision's reduced scope is stated instead of its original, broader reach. |
| **REINFORCES** | Strengthens or supports the target's authority or reach. | Article → Article | 1 | Included in the reasoner's evidence as corroborating context for the target's standing. |
| **TRIGGERS** | Activates the target automatically when its own condition occurs (e.g. a national emergency under Article 352 bringing Article 359A into play). | Article → Article | 1 | Included in the reasoner's evidence, so a cascade (one provision's activation switching on another) can be explained. |

### Reference edges: how provisions connect

| Relationship | Meaning | Typical direction | Count | Impact on answers |
| :-- | :-- | :-- | --: | :-- |
| **REFERS_TO** | One provision cites or depends on another without changing it. | Amendment / Article / Clause → Article / Clause | 268 | Enables multi-hop retrieval. A question about one article also pulls the articles it relies on, and the planner includes it in the indirect-impact query. |
| **DEFINES** | The source supplies the meaning of a term used in the target (e.g. Article 233A defining a "Scheduled List"). | Amendment / Article → Article / Clause | 23 | Brings definitions along with the provision they interpret, so terms are explained rather than assumed. |
| **AFFECTS** | A looser downstream effect: a change to the source has consequences for the target even though the target's text is unchanged. | Article / Clause → Article / Clause | 11 | Captures ripple effects that a strict amends/overrides model would miss. |
| **PART_OF** | Containment: a clause belongs to its parent article (e.g. `19(1)(a)` → Article 19). | Clause → Article | 186 | Records which article each clause belongs to (`19(1)(a)` → Article 19). It is part of the schema the graph planner writes Cypher against, so clause-level edges can be tied back to their article. |

### How the agent uses them

1. The **graph planner** turns the question into a handful of Cypher queries over these edges: direct changes to the article, amendments touching it, and a third query for *other* articles that suspend, override or refer to it.
2. The **context organiser** de-duplicates near-identical edges, caps them at 25 so the prompt stays within the LLM's token budget, and tags repealed provisions.
3. The **legal reasoner** follows a strict hierarchy of truth: graph edges first, vector text chunks second, model knowledge last. If a chunk and an edge disagree (say a chunk shows old wording but an edge says it was substituted), the edge wins. Every claim must cite its article, amendment and year, and constitutional terms such as "armed rebellion" are quoted exactly as the edge's `details` states them.

---

## 🖥️ Interactive Visualization

The platform features a proprietary **Nexus Discovery Interface**:

- **3D Intelligence Map**: A live Three.js visualization of the entire constitutional network. Nodes are color-coded (Red: Amendment, Yellow: Article, Blue: Clause).
- **Temporal Timeline**: A scrubbable timeline that allows users to travel back to any year (e.g., 1976) and see exactly which provisions existed at that point in history.
- **System Execution Trace**: A real-time terminal readout of the LangGraph agent's thinking process, providing transparency into how the AI is fetching and validating facts.
- **Adaptive Architecture**: A fully responsive mobile experience that transforms the Legal Dossier into a Bottom Sheet and optimizes the 3D Graph into a low-power, non-interactive cinematic background on smaller viewports.

---

## 📜 Legal Disclaimer

Samvidha is an AI-powered intelligence tool designed for research assistance. While it maintains a high degree of precision through GraphRAG, it should be used to augment, not replace, professional legal consultation. **Please note that AI-generated answers may be incorrect, partially correct, or missing critical nuances; always verify findings against official Gazette notifications.**
