from groq import Groq
from utils.config import settings
import json

class ContextOrganizationService:
    def __init__(self):
        self.provider = "groq"
        
        if settings.GROQ_API_KEY:
            self.provider = "groq"
            self.client = Groq(api_key=settings.GROQ_API_KEY)
            self.model_name = settings.GROQ_MODEL
            print(f"ContextOrganizationService initialized with Groq model: {self.model_name}")
        else:
            raise ValueError("GROQ_API_KEY is not set.")

    def organize_context(self, chunks: list) -> dict:
        chunks_json = json.dumps(chunks, indent=2)
        
        prompt = f"""
You are a context organizer for constitutional law. You have retrieved chunks and must structure them for LLM reasoning.

RETRIEVED CHUNKS (top 8-10):
{chunks_json}

Your task:
1. Organize chunks CHRONOLOGICALLY by amendment year (1950 → now)
2. Group by ARTICLE (separate sections for each article)
3. Identify RELATIONSHIPS between chunks (which refer to which)
4. Add TEMPORAL CONTEXT (evolution narrative)
5. Flag CRITICAL CLAUSES (especially amendments)

Output structure in JSON:

{{
  "temporal_narrative": [
    {{
      "year": 1950,
      "article": "19",
      "amendment": 0,
      "content": "original text",
      "significance": "base right"
    }},
    {{
      "year": 1978,
      "article": "19",
      "amendment": 44,
      "content": "modified text",
      "significance": "expanded restrictions"
    }}
  ],
  "article_hierarchy": {{
    "Article 19": {{
      "versions": [1950, 1951, 1978],
      "primary_amendment": 44,
      "related_articles": ["14", "21"]
    }}
  }},
  "context_block": "Formatted text for LLM: chronological narrative with section breaks",
  "relationships": {{
    "Article 19": ["REFERS_TO Article 14", "MODIFIED_BY Amendment 44"]
  }},
  "critical_clauses": [
    {{"year": 1978, "text": "...", "importance": "high"}}
  ]
}}

Context Block Format:
[1950 - ORIGINAL]
Article 19(1)(a): "All citizens shall have..."

[1951 - 1ST AMENDMENT]
Added: "...subject to..."

[1978 - 44TH AMENDMENT]
Modified: "...friendly relations..."

[RELATED ARTICLES]
Article 14: Equality foundation...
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

            # Clean markdown
            if result_text.startswith("```json"):
                result_text = result_text[7:]
            if result_text.endswith("```"):
                result_text = result_text[:-3]
            
            return json.loads(result_text.strip())
        except Exception as e:
            print(f"Error in context organization: {e}")
            # Fallback output
            return {
                "context_block": "\n\n".join([c.get('text', '') for c in chunks]),
                "error": str(e)
            }
