import json
from groq import Groq
from utils.config import settings

class QualityAssuranceService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def validate_answer(self, query: str, answer_json: dict, graph_entities: list, context_data: dict = None) -> dict:
        # Convert inputs to strings for prompt
        answer_str = json.dumps(answer_json, indent=2)
        graph_str = json.dumps(graph_entities[:20], indent=2) # Limit context
        context_str = json.dumps(context_data, indent=2) if context_data else "{}"
        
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
7. **Check: Graph Data Coverage** - Examine the graph results for THREE types of data:
   - **Direct Changes**: Entries with "target_id", "relationship", "details" fields (direct modifications to the article)
   - **Multi-Hop Changes**: Entries with "via_article", "modification", "effect" fields (changes to OTHER articles that impact the target)
   - **Related Article Changes**: Entries with "related_article", "change_type", "impact_on_target" fields (constitutional provisions affecting the target)
   
   For each type present in graph results, verify the answer mentions it IF IT IS RELEVANT to the user's query. Do NOT flag issues for omitting irrelevant graph nodes (e.g. general history when asking about a specific amendment).
   
8. Estimate FINAL CONFIDENCE

Return ONLY valid JSON:

{{
  "validation_results": {{
    "all_amendments_covered": true|false,
    "current_law_clear": true|false,
    "all_sources_cited": true|false,
    "no_contradictions": true|false,
    "citations_accurate": true|false,
    "graph_data_fully_used": true|false
  }},
  "quality_issues": [
    "Missing Amendment X",
    "Citation format incorrect",
    "Article X not explained",
    "Multi-hop relationships (e.g., via Article 358) found in graph but not mentioned in answer",
    "Related article modifications (e.g., Article 31 impact) found in graph but not discussed"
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
- PASS: All checks ✓, confidence > 0.90, graph data fully used
- REVIEW: 1-2 issues, confidence 0.75-0.90, or graph data partially missing from answer
- REFINE: >2 issues, confidence < 0.75, or critical graph data missing → trigger retry

Retry type guidance:
- Use "retry_type": "retrieve" if graph results are incomplete (missing multi-hop or related data) OR vector context is insufficient
- Use "retry_type": "reason" if graph/vector data is complete but answer failed to use it properly (e.g., multi-hop relationships present but not mentioned)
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
