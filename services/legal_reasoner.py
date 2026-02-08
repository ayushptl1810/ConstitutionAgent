import json
from groq import Groq
from utils.config import settings

class LegalReasonerService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def generate_answer(self, query: str, context_json: dict) -> dict:
        # Convert context structure to string for prompt
        context_str = json.dumps(context_json, indent=2)
        
        prompt = f"""
You are a Supreme Court constitutional researcher. Generate a comprehensive legal answer using structured context.

ORIGINAL QUERY: {query}

SYNTHESIZED CONTEXT:
{context_str}

Your task:
1. Answer the query directly and clearly
2. Explain CURRENT LAW (as of latest amendment)
3. Show EVOLUTION (how it changed over time with amendments)
4. Note RELATIONSHIPS (cross-references to other articles)
5. Cite every claim with [Article X, Amendment Y (year)]
6. Provide confidence score (0.0-1.0)

Return ONLY valid JSON:

{{
  "answer": "Direct answer to user query, written as legal explanation",
  "constitutional_status": "Current Law|Historical Context|Amended|Superseded",
  "current_position": "Exact current law as of latest amendment",
  "historical_evolution": [
    {{
      "year": 1950,
      "text": "Original provision",
      "amendment": 0,
      "change_type": "original"
    }},
    {{
      "year": 1978,
      "text": "What changed",
      "amendment": 44,
      "change_type": "expansion|restriction|clarification"
    }}
  ],
  "related_provisions": [
    {{
      "article": "14",
      "relationship": "foundational equality principle",
      "relevance": "provides equality context"
    }}
  ],
  "sources": [
    {{
      "article": "19",
      "amendment": 44,
      "year": 1978,
      "clause": "19(2)",
      "text_used": "exact quote from chunk"
    }}
  ],
  "confidence": 0.95,
  "legal_reasoning": "Step-by-step constitutional analysis"
}}

Citation format: [Article X, Amendment Y (year)]
Example: [Article 19, 44th Amendment (1978)]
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
            print(f"Error in legal reasoning: {e}")
            return {
                "answer": "Failed to generate legal opinion due to an error.",
                "legal_reasoning": f"Error: {str(e)}",
                "confidence": 0.0
            }
