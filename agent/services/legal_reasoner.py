import json
from groq import Groq
from utils.config import settings

class LegalReasonerService:
    def __init__(self):
        if not settings.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not set.")
        self.client = Groq(api_key=settings.GROQ_API_KEY, max_retries=5)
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

    def generate_answer(self, query: str, context_json: dict) -> dict:
        # Convert context structure to string for prompt
        context_str = json.dumps(context_json, separators=(',', ':'))
        
        if "graph_data" in context_json:
            print(f"DEBUG: Graph Data in Reasoner: {json.dumps(context_json['graph_data'], indent=2)}")

        prompt = f"""
You are a Supreme Court constitutional researcher. unexpected.

ORIGINAL QUERY: {query}

SYNTHESIZED CONTEXT:
{context_str}

Your task:
1. Answer the query directly and clearly.
2. Explain CURRENT LAW (as of latest amendment).
3. Show EVOLUTION (how it changed over time with amendments).
4. Note RELATIONSHIPS (cross-references to other articles).
5. Cite every claim with [Article X, Amendment Y (year)].
6. Provide confidence score (0.0-1.0).

CRITICAL INSTRUCTIONS:
- **HIERARCHY OF TRUTH**: 
  1. **Graph Data** (Relationship Details like "DELETED_CLAUSE", "Omitted right to property") is the HIGHEST TRUTH. If Vector Search or your internal knowledge contradicts the Graph, **TRUST THE GRAPH**.
  2. **Vector Data** (Text Chunks).
  3. **Internal Knowledge**.
- **Do NOT Hallucinate Clauses**: Verify clause numbers against the context. Do not create non-existent clauses or links.
- **Synthesize Graph Data**: Use structured details (e.g. "DELETED_CLAUSE", "INSERTS_CLAUSE") to provide precise answers.
- **MANDATORY: Process ALL Graph Relationships Systematically**:
  1. **Direct Changes**: Examine all graph entries with fields like "relationship", "details", "target_id" - these are direct modifications to the target article
  2. **Multi-Hop Changes**: Examine all graph entries with fields like "via_article", "modification", "effect" - these show how the amendment modified ANOTHER article that impacts the target
  3. **Related Article Modifications**: Examine all graph entries with fields like "related_article", "change_type", "impact_on_target" - these identify constitutional provisions that affect the target article
  4. **Inclusion Rule**: Include findings from ALL three categories in your main answer.
  5. **Presentation**: When presenting multi-hop or related article changes, use phrasing like: "The amendment also modified Article X, which [explain constitutional relationship to target article]"
  6. **Preserve Exact Constitutional Terms**: When graph data contains specific constitutional phrases (e.g., "armed rebellion", "internal disturbance", "external aggression"), quote them EXACTLY. Do NOT paraphrase legal terms (e.g., don't say "war" when the graph says "armed rebellion"). Include both the new term AND the replaced term when describing changes.
  7. **Use Full Article Notation**: When referring to clauses, always include the article number (e.g., "Article 19(1)(f)" not just "(1)(f)") for clarity.
- **Distinguish Sources**: If a fact comes from internal knowledge rather than the context, mark it as [Constitutional Knowledge].
- **CITATION REQUIRED**: Every claim MUST be backed by a source from the context. Uncited claims are failures.
- **ANALYZE CONSTITUTIONAL IMPACT**:
  - **Scope Expansion**: Explicitly check if an amendment expanded a provision to cover "ALL" cases (e.g. "ALL Directive Principles" in Art 31C) vs specific ones.
  - **Structural Shifts**: Identify if an amendment shifted the balance of power (e.g. giving **Primacy to Directive Principles over Fundamental Rights**).
  - **Judicial Review**: Note any attempts to curtail judicial review or jurisdiction (e.g. "laws not to be called in question in any court"). These are critical distinct features.
- **NEGATIVE CONSTRAINT**: If the User Query asks for a specific Amendment (e.g. 44th), do NOT include changes from other amendments (e.g. 97th, 100th) in the main answer, even if they appear in the context. You may mention them ONLY in "related_provisions" or "historical_evolution" with Clear Attribution.
- **VERIFY ATTRIBUTION**: Check if "co-operative societies" really came from the 44th. (Hint: It didn't). Be skeptical of the context if it mixes amendments.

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

        result = self._get_json_response(prompt)
        
        if not result:
            return {
                "answer": "Failed to generate legal opinion due to an error.",
                "legal_reasoning": f"Error in legal reasoning",
                "confidence": 0.0
            }
            
        return result
