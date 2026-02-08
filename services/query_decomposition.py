from groq import Groq
from utils.config import settings
import json
import re

class QueryDecomposerService:
    def __init__(self):
        self.provider = "groq"  # Default
        
        if settings.GROQ_API_KEY:
            self.provider = "groq"
            self.client = Groq(api_key=settings.GROQ_API_KEY)
            self.model_name = settings.GROQ_MODEL
            print(f"QueryDecomposerService initialized with Groq model: {self.model_name}")
        else:
            raise ValueError("GROQ_API_KEY is not set.")

    def decompose(self, query: str) -> dict:
        prompt = f"""
You are a constitutional query classifier. Analyze the user's question and extract structured information.

User Query: "{query}"

Your task:
1. Identify the query TYPE (one of: simple_article, amendment_impact, multi_hop, temporal_evolution, cross_reference, comparison)
2. Extract ENTITIES: article numbers, amendment numbers, years mentioned
3. Identify INTENT: what user wants (explain, compare, list, trace, relate)
4. Estimate COMPLEXITY: simple/medium/complex

Return ONLY valid JSON, no other text:

{{
  "query_type": "amendment_impact|simple_article|multi_hop|temporal_evolution|cross_reference|comparison",
  "intent": "explain|compare|list|trace|relate",
  "entities": {{
    "articles": [list of article numbers as strings],
    "amendments": [list of amendment numbers],
    "years": [list of years]
  }},
  "complexity": "simple|medium|complex",
  "raw_query": "{query}"
}}
        """
        
        try:
            result_text = ""
            if self.provider == "groq":
                chat_completion = self.client.chat.completions.create(
                    messages=[
                        {"role": "system", "content": "You are a helpful assistant that outputs JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    model=self.model_name,
                    response_format={"type": "json_object"}
                )
                result_text = chat_completion.choices[0].message.content
            else:
                response = self.model.generate_content(prompt)
                result_text = response.text.strip()
            
            # Clean markdown code blocks if present
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            
            return json.loads(result_text.strip())
        except Exception as e:
            # Fallback for error handling
            print(f"Error in query decomposition: {e}")
            return {
                "query_type": "simple_article",
                "intent": "explain",
                "entities": {"articles": [], "amendments": [], "years": []},
                "complexity": "simple",
                "raw_query": query,
                "error": str(e)
            }
