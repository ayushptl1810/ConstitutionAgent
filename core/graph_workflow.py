from typing import TypedDict, Annotated, List, Dict, Any, Union
from langgraph.graph import StateGraph, END
import time

# Import our existing services (Reusing logic!)
from services.query_decomposition import QueryDecomposerService
from services.graph_planner import GraphPlannerService
from services.hybrid_retrieval import HybridRetrievalService
from services.context_organization import ContextOrganizationService
from services.legal_reasoner import LegalReasonerService
from services.quality_assurance import QualityAssuranceService
from services.neo4j import get_neo4j_driver
from core.search import SearchService

# 1. Start with State Definition
class AgentState(TypedDict):
    # Inputs
    query: str
    
    # Internal State
    intent: str
    classification: Dict[str, Any]
    
    graph_plan: Dict[str, Any]
    qdrant_scope: Dict[str, Any] # New field for Tree Routing scope
    graph_results: List[Dict[str, Any]]
    
    retrieved_chunks: List[Dict[str, Any]]
    context_data: Dict[str, Any]
    
    draft_answer: Dict[str, Any]
    critique: Dict[str, Any]
    
    # Metadata
    retry_count: int
    trace: List[str]

# 2. Define Services Wrapper (Singleton access would be better, but init here is fine for now)
# Ideally these should be initialized once outside and passed in, but we'll init inside the nodes or globally.
# For thread safety in a real app, these should be global singletons.
class ServiceContainer:
    def __init__(self):
        self.decomposer = QueryDecomposerService()
        self.planner = GraphPlannerService()
        self.retriever = HybridRetrievalService()
        self.organizer = ContextOrganizationService()
        self.reasoner = LegalReasonerService()
        self.qa = QualityAssuranceService()
        self.neo4j = get_neo4j_driver()
        self.vector_search = SearchService()

# Global container instance
services = ServiceContainer()

# 3. Define Nodes
def node_classify(state: AgentState) -> AgentState:
    print("--- Node: Classify ---")
    classification = services.decomposer.decompose(state["query"])
    return {
        "classification": classification,
        "intent": classification.get("intent", "unknown"),
        "trace": state.get("trace", []) + ["Classify"]
    }

def node_plan_graph(state: AgentState) -> AgentState:
    print("--- Node: Graph Tree Router ---")
    plan = services.planner.generate_plan(state["classification"])
    
    # Execute Neo4j Traversal
    queries = plan.get("cypher_queries", [])
    results = []
    
    try:
        with services.neo4j.session() as session:
            for q in queries:
                if "DELETE" in q or "DETACH" in q: continue
                res = session.run(q)
                results.extend([r.data() for r in res])
    except Exception as e:
        print(f"Neo4j Error: {e}")
        
    return {
        "graph_plan": plan,
        "qdrant_scope": plan.get("qdrant_scope", {}),
        "graph_results": results,
        "trace": state["trace"] + ["GraphPlan"]
    }

def node_retrieve(state: AgentState) -> AgentState:
    print(f"--- Node: Tree-Scoped Retrieve (Retry {state.get('retry_count', 0)}) ---")
    query = state["query"]
    scope = state.get("qdrant_scope", {})
    
    # If retrying, maybe slightly broaden scope or just rely on re-ranking
    # For now, we trust the Tree Router.
    
    # Use expected_chunks from plan as limit, default to 15
    limit = state.get("graph_plan", {}).get("expected_chunks", 12)
    if state.get("retry_count", 0) > 0:
        limit += 5 # Fetch a bit more on retry
    
    print(f"Executing Scoped Search with Scope: {scope}")
    raw_chunks = services.vector_search.search(query, scope=scope, limit=limit)
    
    # We still use the Coordinator to re-rank/filter the scoped chunks based on exact query alignment
    retrieval_output = services.retriever.coordinate_retrieval(
        state["query"], 
        state["graph_results"],
        raw_chunks
    )
    
    return {
        "retrieved_chunks": retrieval_output.get("final_selected_chunks", []),
        "trace": state["trace"] + ["Retrieve"]
    }

def node_organize(state: AgentState) -> AgentState:
    print("--- Node: Organize ---")
    chunks = [c["full_chunk"] for c in state["retrieved_chunks"] if "full_chunk" in c]
    if not chunks and state["retrieved_chunks"]: 
        # Fallback if structure is different or mocked
        chunks = state["retrieved_chunks"]
        
    context = services.organizer.organize_context(chunks)
    return {
        "context_data": context,
        "trace": state["trace"] + ["Organize"]
    }

def node_reason(state: AgentState) -> AgentState:
    print("--- Node: Reason ---")
    answer = services.reasoner.generate_answer(state["query"], state["context_data"])
    return {
        "draft_answer": answer,
        "trace": state["trace"] + ["Reason"]
    }

def node_validate(state: AgentState) -> AgentState:
    print("--- Node: Validate ---")
    critique = services.qa.validate_answer(
        state["query"], 
        state["draft_answer"], 
        state["graph_results"]
    )
    return {
        "critique": critique,
        "trace": state["trace"] + ["Validate"]
    }

# 4. Define Conditional Logic
def should_continue(state: AgentState) -> str:
    critique = state.get("critique", {})
    retry = state.get("retry_count", 0)
    
    if critique.get("quality_grade") == "REFINE" and retry < 1: # Max 1 retry
        return "retry"
    return "end"

# 5. Build Graph
workflow = StateGraph(AgentState)

workflow.add_node("classify", node_classify)
workflow.add_node("graph_plan", node_plan_graph)
workflow.add_node("retrieve", node_retrieve)
workflow.add_node("organize", node_organize)
workflow.add_node("reason", node_reason)
workflow.add_node("validate", node_validate)
workflow.add_node("update_retry", lambda x: {"retry_count": x["retry_count"] + 1})

# Edges
workflow.set_entry_point("classify")
workflow.add_edge("classify", "graph_plan")
workflow.add_edge("graph_plan", "retrieve")
workflow.add_edge("retrieve", "organize")
workflow.add_edge("organize", "reason")
workflow.add_edge("reason", "validate")

workflow.add_conditional_edges(
    "validate",
    should_continue,
    {
        "retry": "update_retry",
        "end": END
    }
)
workflow.add_edge("update_retry", "retrieve")

# Compile
app = workflow.compile()
