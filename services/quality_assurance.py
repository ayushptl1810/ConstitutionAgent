import json
from groq import Groq
from utils.config import settings

class QualityAssuranceService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def validate_answer(self, query: str, answer_json: dict, graph_entities: list) -> dict:
        # Convert inputs to strings for prompt
        answer_str = json.dumps(answer_json, indent=2)
        graph_str = json.dumps(graph_entities[:20], indent=2) # Limit context
        
        prompt = f"""
You are a quality assurance agent for constitutional answers. Validate completeness and accuracy.

GENERATED ANSWER:
{answer_str}

ORIGINAL QUERY:
{query}

NEO4J GRAPH RESULTS (entities found):
{graph_str}

Your task:
1. Check: Did answer cover ALL amendments identified by graph?
2. Check: Is current law explained clearly?
3. Check: Are all sources cited properly?
4. Check: Any missing key articles?
5. Check: Are citations accurate?
6. Estimate FINAL CONFIDENCE

Return ONLY valid JSON:

{{
  "validation_results": {{
    "all_amendments_covered": true|false,
    "current_law_clear": true|false,
    "all_sources_cited": true|false,
    "no_contradictions": true|false,
    "citations_accurate": true|false
  }},
  "quality_issues": [
    "Missing Amendment X",
    "Citation format incorrect",
    "Article X not explained"
  ],
  "missing_entities": {{
    "amendments": [],
    "articles": []
  }},
  "refinement_needed": true|false,
  "suggested_retrieval": "MATCH (am:Amendment)-[:MODIFIES]->(a) WHERE a.number='19' AND am.number NOT IN [1,44,97]",
  "final_confidence": 0.95,
  "quality_grade": "PASS|REVIEW|REFINE"
}}

Quality thresholds:
- PASS: All checks ✓, confidence > 0.90
- REVIEW: 1-2 issues, confidence 0.75-0.90
- REFINE: >2 issues, confidence < 0.75 → trigger new retrieval
        """

        try:
            chat_completion = self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that outputs JSON."},
                    {"role": "user", "content": prompt}
                ],
                model=self.model,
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
