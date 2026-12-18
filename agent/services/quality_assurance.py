import json
from groq import Groq
from utils.config import settings

class QualityAssuranceService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY, max_retries=5)
        self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def validate_answer(self, query: str, answer_json: dict, graph_entities: list, context_data: dict = None) -> dict:
        # Convert inputs to strings for prompt
        answer_str = json.dumps(answer_json, separators=(',', ':'))
        graph_str = json.dumps(graph_entities[:10], separators=(',', ':')) # Limit context
        context_str = json.dumps(context_data, separators=(',', ':')) if context_data else "{}"
        
        prompt = f"""
You are a quality assurance agent for constitutional answers. Validate completeness and accuracy.

GENERATED ANSWER:
{answer_str}

ORIGINAL QUERY:
{query}

NEO4J GRAPH RESULTS (entities found):
{graph_str}

VECTOR CONTEXT (Qdrant chunks):
{context_str}

Your task:
1. Check: Did answer cover RELEVANT amendments identified by graph? (Ignore unrelated data)
2. Check: Is current law explained clearly?
3. Check: Are all sources cited properly and identically match the narrative text?
4. Check: Any missing key articles?
5. **Check: Amendment Years** - Ensure the year assigned to an amendment EXACTLY matches the source data (graph or vector context). Penalize any hallucinated or unprovided years.
6. **Check: Citations Accuracy** - Ensure that the cited `sources` actually support the claim and don't contradict the generated answer.
7. **Check: Context Sufficiency** - Does the provided Graph Data and Vector Context actually contain enough information to answer the user's specific query? 
   - If the query is complex (multi-hop, temporal), does the context provide the necessary connections?
   - If the query is simple, is the direct information complete?
   - **DO NOT** penalize the answer for missing "multi-hop" or "related" data if the query does not constitutionally require it.
   
8. Estimate FINAL CONFIDENCE

Return ONLY valid JSON:

{{
  "validation_results": {{
    "all_amendments_covered": true|false,
    "current_law_clear": true|false,
    "all_sources_cited": true|false,
    "no_contradictions": true|false,
    "citations_accurate": true|false,
    "context_sufficient_for_query": true|false
  }},
  "quality_issues": [
    "Missing Amendment X",
    "Citation format incorrect",
    "Answer contradicts Graph data source Y",
    "Information gap: Query asks for Z but context only provides W"
  ],
  "missing_entities": {{
    "amendments": [],
    "articles": []
  }},
  "refinement_needed": true|false,
  "retry_type": "retrieve|reason",
  "suggested_retrieval": "MATCH (am:Amendment)-[:MODIFIES]->(a) WHERE a.number='19' AND am.number NOT IN [1,44,97]",
  "final_confidence": 0.95,
  "quality_grade": "PASS|REVIEW|REFINE"
}}

Quality thresholds:
- PASS: All checks ✓, confidence > 0.90, sufficient context provided
- REVIEW: 1-2 minor issues, confidence 0.75-0.90, answer is mostly correct
- REFINE: Material information missing from context OR answer contains major inaccuracies → trigger retry

Retry type guidance:
- Use "retry_type": "retrieve" if the context (graph/vector) is fundamentally missing the answer to the query.
- Use "retry_type": "reason" if the context HAS the answer, but the Reasoner LLM ignored it or hallucinated.
        """

        try:
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that outputs JSON."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
                temperature=0,
                response_format={"type": "json_object"}
            )
            result_text = chat_completion.choices[0].message.content
            
            return json.loads(result_text.strip())
        except Exception as e:
            print(f"Error in quality assurance: {e}")
            return {
                "validation_results": {},
                "quality_grade": "REVIEW",
                "final_confidence": 0.0,
                "error": str(e)
            }
