import json
from groq import Groq
from utils.config import settings
from sentence_transformers import CrossEncoder

class HybridRetrievalService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
             raise ValueError("GROQ_API_KEY is not set.")
        try:
             # Using BAAI reranker as requested (base version for balance)
             self.reranker = CrossEncoder('BAAI/bge-reranker-base', max_length=512)
        except Exception as e:
             print(f"Warning: Reranker model BAAI/bge-reranker-base failed ({e}). Falling back to 'cross-encoder/ms-marco-MiniLM-L-6-v2'")
             self.reranker = CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2', max_length=512)
             
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model_name = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def coordinate_retrieval(self, query: str, graph_results: list, sample_chunks: list) -> dict:
        
        # 1. Coordinate using LLM (Strategy Planning)
        graph_summary = json.dumps(graph_results[:10], indent=2) 
        sample_chunk_summary = json.dumps(sample_chunks[:5], indent=2)

        prompt = f"""
You are a hybrid retriever coordinator. Analyze the query to guide reranking.

1. GRAPH RESULTS: {graph_summary}
2. ORIGINAL QUERY: {query}

Task: Return strategy JSON.
{{
  "retrieval_strategy": "graph_first|hybrid|semantic_first",
  "graph_identified_articles": [list of articles from Neo4j],
  "graph_identified_amendments": [list of amendments from Neo4j in graph results],
  "semantic_search_query": "reworded query"
}}
        """

        try:
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that outputs JSON."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model_name,
                temperature=0,
                response_format={"type": "json_object"}
            )
            result_text = chat_completion.choices[0].message.content
            llm_plan = json.loads(result_text.strip())
        except Exception:
            llm_plan = {"retrieval_strategy": "hybrid", "graph_identified_articles": [], "graph_identified_amendments": []}

        # 2. PERFORM RERANKING
        reranked_chunks = []
        
        if self.reranker and sample_chunks:
            pairs = [[query, chunk['text']] for chunk in sample_chunks]
            scores = self.reranker.predict(pairs)
            
            # Find max year for "latest" logic
            years = [c.get('metadata', {}).get('year', 0) or 0 for c in sample_chunks]
            max_year = max(years) if years else 0

            for i, chunk in enumerate(sample_chunks):
                # BGE Reranker outputs logits. We apply sigmoid to get 0-1 for consistent boosting/thresholding
                import math
                def sigmoid(x):
                  return 1 / (1 + math.exp(-x))
                
                initial_score_logit = float(scores[i])
                initial_score = sigmoid(initial_score_logit)
                
                # Apply boosting logic
                boost_factor = 1.0
                reasons = []
                
                meta = chunk.get('metadata', {})
                am_num = meta.get('amendment_number', 0)
                year = meta.get('year', 0) or 0
                
                query_lower = query.lower()
                
                # Rule 1: Amendment query
                if am_num > 0 and ("amendment" in query_lower or "changed" in query_lower):
                    boost_factor *= 1.3
                    reasons.append("Amendment query")

                # Rule 2: Current/Latest
                if ("current" in query_lower or "latest" in query_lower) and year == max_year and max_year > 1950:
                    boost_factor *= 1.2
                    reasons.append("Latest amendment")

                # Rule 3: Base Article
                if am_num == 0:
                    boost_factor *= 1.1
                    reasons.append("Base article")
                    
                # Rule 4: Cross-reference (boost if graph identified this article but it's not the main one? or check content)
                # Heuristic: If this article matches a REFERS_TO target in graph results
                # We simply check if chunk text contains "Article X" and likely refers to another
                if "Article" in chunk['text'] and "shall be" not in chunk['text']: # Simple heuristic for reference clause
                    boost_factor *= 1.05
                    reasons.append("Cross-reference potential")

                final_score = initial_score * boost_factor
                # Cap at 1.0 (optional, but realistic)
                final_score = min(final_score, 0.999)
                
                reranked_chunks.append({
                    "chunk_id": chunk.get('id', str(i)),
                    "content_preview": chunk.get('text', '')[:50] + "...",
                    "initial_score": round(initial_score, 3),
                    "boost_factor": round(boost_factor, 2),
                    "final_score": round(final_score, 3),
                    "boost_reason": ", ".join(reasons) if reasons else "Relevance",
                    "article": meta.get('article_number'),
                    "amendment": am_num,
                    "year": year,
                    "full_chunk": chunk 
                })
        
        # Sort and Filter
        reranked_chunks.sort(key=lambda x: x['final_score'], reverse=True)
        
        # Threshold: 0.65
        selected_chunks = [c for c in reranked_chunks if c['final_score'] > 0.65]
        
        # Fallback: If nothing passes, take top 3
        filtering_reason = "Score > 0.65"
        if not selected_chunks and reranked_chunks:
             selected_chunks = reranked_chunks[:3]
             filtering_reason = "Fallback (Top 3 below 0.65)"
        else:
             selected_chunks = selected_chunks[:10] # Cap at 10

        return {
            "retrieval_strategy": llm_plan.get("retrieval_strategy"),
            "graph_identified_articles": llm_plan.get("graph_identified_articles"),
            "graph_identified_amendments": llm_plan.get("graph_identified_amendments"),
            "initial_chunks_combined": len(sample_chunks),
            "reranking_applied": True,
            "reranker_model": "BAAI/bge-reranker-base",
            "chunk_rerank_details": [{k:v for k,v in c.items() if k != "full_chunk"} for c in selected_chunks],
            "final_selected_chunks": selected_chunks, 
            "total_chunks_selected": len(selected_chunks),
            "filtering_reason": filtering_reason
        }
