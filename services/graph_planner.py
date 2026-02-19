import json
from groq import Groq
from utils.config import settings

class GraphPlannerService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY)
        self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"

    def _get_json_response(self, prompt: str) -> dict:
        """Robust method to get JSON response, handling API errors and Markdown"""
        import re
        import time
        
        for attempt in range(3):
            try:
                # Primary Strategy: Strict JSON Mode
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
                    content = chat_completion.choices[0].message.content
                    return json.loads(content.strip())
                except Exception as api_err:
                    # Fallback Strategy: Text Mode if JSON validation fails
                    if "400" in str(api_err) or "json_validate_failed" in str(api_err):
                        print(f"JSON Mode failed. Falling back to Text Mode (Attempt {attempt+1})...")
                        chat_completion = self.client.chat.completions.create(
                            messages=[
                                {"role": "system", "content": "You are a helpful assistant that outputs JSON."},
                                {"role": "user", "content": prompt + "\n\nOUTPUT RAW JSON ONLY. NO MARKDOWN."}
                            ],
                            model=self.model,
                            temperature=0
                        )
                        content = chat_completion.choices[0].message.content
                        
                        # Strip Markdown Code Blocks
                        match = re.search(r"```(?:json)?(.*?)```", content, re.DOTALL)
                        if match:
                            content = match.group(1)
                        
                        return json.loads(content.strip())
                    raise api_err
                    
            except Exception as e:
                print(f"Error in LLM request (Attempt {attempt+1}): {e}")
                if attempt < 2:
                    time.sleep(2)
                else:
                    return {}
        return {}

    def generate_plan(self, classification_json: dict) -> dict:
        prompt = f"""
You are a Constitution Graph Router. Map the user query to specific Graph Database (Neo4j) queries.

User Query: "{classification_json.get('raw_query', '')}"
Entities: {json.dumps(classification_json.get('entities'))}

YOUR TOOLBOX (Graph Schema):
- Nodes: 
  - `Amendment` (property: `number` (int))
  - `Article` (property: `number` (string)) (e.g. "19", "21A")
  - `Clause` (property: `id` (string)) (e.g. "19(1)(a)")
  - `Schedule` (property: `id` (string))
- Relationships (Directed):
  - `(Amendment)-[:MODIFIES|DELETES_CLAUSE|INSERTS_CLAUSE|REPEALS|RESTRICTS|OVERRIDES|SUBSTITUTES_ARTICLE|RESTORES_CLAUSE]->(Article|Clause)`
  - `(Article)-[:REFERS_TO|SUSPENDS|RESTRICTS|OVERRIDES]->(Article)`
  - `(Clause)-[:PART_OF]->(Article)`

YOUR GOAL:
Generate 3 distinct Cypher queries:
1. **Direct Changes**: Find changes to the Article OR its Clauses.
   - Use `target.number` for Articles and `target.id` for Clauses.
   - Preferred Pattern: `MATCH (am:Amendment {{number: ...}})-[r]->(a:Article {{number: '...'}}) RETURN am.number as amendment, type(r) as relationship, r.details as details, a.number as target_id UNION MATCH (am:Amendment {{number: ...}})-[r]->(c:Clause)-[:PART_OF]->(a:Article {{number: '...'}}) RETURN am.number as amendment, type(r) as relationship, r.details as details, c.id as target_id`
2. **Contextual Changes (Multi-hop)**: Find if the Amendment modified *another* Article (like 358) that impacts the target Article (like 19).
   - Pattern: `MATCH (am:Amendment {{number: ...}})-[r1]->(other:Article)-[r2]->(target:Article {{number: '...'}}) RETURN am.number as amendment, other.number as via_article, r1.details as modification, type(r2) as effect`
3. **Related Provisions (Smart Expansion)**: Find articles that constitutionally affect the target, then check if the amendment modified those related articles.
   - Pattern: `MATCH (related:Article)-[r_impact:SUSPENDS|OVERRIDES|REFERS_TO]->(target:Article {{number: '...'}}) WITH related, r_impact MATCH (am:Amendment {{number: ...}})-[r_change]->(related) RETURN am.number as amendment, related.number as related_article, type(r_change) as change_type, r_change.details as change_details, type(r_impact) as impact_on_target`

CRITICAL INSTRUCTIONS:
- **Explicit Returns**: ALWAYS return specific properties (e.g. `r.details`, `target.id`), NOT the whole object (e.g. `r`). Objects serialize poorly.
- **Filtering**: If the user asks for "Amendment 44", YOU MUST FILTER `WHERE am.number = 44`.
- **Targeting**: Always check for changes to `Clauses` of an Article, not just the Article itself.
- **Query 3 Logic**: First find articles that affect the target (e.g., Article 358 SUSPENDS Article 19), then check if the amendment changed those articles or their dependencies (e.g., Amendment 44 changed Article 352 which Article 358 relies on).
- **Single String Rule**: Each Cypher query must be a SINGLE string in the `cypher_queries` list. Do NOT split one query into multiple list items. Use `\n` for line breaks inside the string.

RETURN FORMAT (JSON ONLY):
{{
  "tree_start_node": "Article 19",
  "cypher_queries": [
    "MATCH ... RETURN ...", 
    "MATCH ... RETURN ...",
    "MATCH ... RETURN ..."
  ],
  "qdrant_scope": {{
    "article_numbers": ["19"],
    "amendment_ids": [44],
    "include_amendments": true
  }}
}}
        """

        result = self._get_json_response(prompt)
        
        if not result:
             return {
                "cypher_queries": [],
                "tree_start_node": "Unknown",
                "traversal": [],
                "qdrant_scope": {"article_numbers": [], "parts": [], "include_amendments": False},
                "error": "Error in graph planning"
            }
            
        # Sanitize queries
        raw_queries = result.get("cypher_queries", [])
        clean_queries = []
        if isinstance(raw_queries, list):
            for q in raw_queries:
                if isinstance(q, str):
                    clean_queries.append(q)
                elif isinstance(q, dict) and "query" in q:
                    clean_queries.append(q["query"])
                    
        result["cypher_queries"] = clean_queries
        return result
