import json
from groq import Groq
from utils.config import settings

class GraphPlannerService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def generate_plan(self, classification_json: dict) -> dict:
        prompt = f"""
You are a Constitution Tree Router. Your goal is to navigate the Constitution's hierarchical structure (Part → Article → Clause → Amendment) to scope the search.

Query: "{classification_json.get('raw_query', '')}"
Intent: {classification_json.get('intent')}
Entities: {json.dumps(classification_json.get('entities'))}

THE CONSTITUTION TREE:
- PART (e.g., PART III: Fundamental Rights)
  - ARTICLE (e.g., Article 19)
    - CLAUSE (e.g., 19(1)(a))
      - VERSION (Original 1950, Amended 1978)
    - RELATED (Article 19 REFERS_TO Article 14)

Your Job:
1. Pick STARTING TREE NODE: Specific Article? Whole Part? Specific Schedule?
2. List TRAVERSAL moves:
   - "stay" (just the node)
   - "related_articles" (follow REFERS_TO)
   - "amendment_versions" (find Amendments modifying this article)
3. Generate CYPHER to traverse this path.
4. Define QDRANT SCOPE (Metadata filters for vector search).

Return ONLY valid JSON:
{{
  "tree_start_node": "Article 19",
  "traversal": ["related_articles", "amendment_versions"],
  "cypher_queries": [
    "MATCH (a:Article {{number:'19'}})<-[:MODIFIES]-(am:Amendment) RETURN am.number",
    "MATCH (a:Article {{number:'19'}})-[:REFERS_TO]->(related) RETURN related.number"
  ],
  "qdrant_scope": {{
    "article_numbers": ["19", "14"],
    "parts": ["PART III"],
    "amendment_ids": [],
    "include_amendments": true
  }},
  "expected_chunks": 15
}}

Logic Examples:
- "Article 21 privacy": Start "Article 21", Traversal ["amendment_versions"], Scope article_numbers=["21"]
- "Fundamental Rights": Start "PART III", Scope parts=["PART III"]
- "42nd Amendment changes": Start "Amendment 42", Traversal ["modifies_articles"], Scope amendment_ids=["42"]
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
            print(f"Error in graph planning: {e}")
            return {
                "cypher_queries": [],
                "tree_start_node": "Unknown",
                "traversal": [],
                "qdrant_scope": {"article_numbers": [], "parts": [], "include_amendments": False},
                "error": str(e)
            }
