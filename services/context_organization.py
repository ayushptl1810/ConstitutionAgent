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
                        model=self.model_name,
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
                            model=self.model_name,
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

    def filter_content(self, query: str, chunks: list, graph_data: list) -> tuple:
        """Step 1: Filter irrelevant content using a cheap prompt."""
        candidates_map = {}
        prompt_lines = []
        
        # 1. Chunk Candidates
        for i, c in enumerate(chunks):
            cid = f"C{i}"
            # Metadata implies topic
            meta = c.get("metadata", {})
            ref = f"{meta.get('article_number', '')} {meta.get('amendment_title', '')}"
            text = (c.get("text") or "")[:300].replace("\n", " ")
            prompt_lines.append(f"[{cid}] [Text] Source: {ref} | Content: {text}...")
            candidates_map[cid] = c

        # 2. Graph Candidates
        for i, g in enumerate(graph_data):
            gid = f"G{i}"
            # Graph relationships are compact
            rel = f"{g.get('source_year', '')} {g.get('relation', '')} {g.get('details', '')}"
            prompt_lines.append(f"[{gid}] [Graph] {rel}")
            candidates_map[gid] = g
            
        candidates_block = "\n".join(prompt_lines[:50]) # Max 50 candidates
        
        prompt = f"""
        Query: "{query}"
        
        Select the Information IDs (e.g. ["C0", "G2"]) that are MOST relevant to answering this query.
        Ignore irrelevant or repetitive info.
        
        Candidates:
        {candidates_block}
        
        Return JSON: {{ "selected_ids": ["C0", ...] }}
        """

        result = self._get_json_response(prompt)
        sel = result.get("selected_ids", [])
        
        # Fallback if nothing selected (or error)
        if not sel:
            # If error, return subset
            return chunks, graph_data # Return ALL to be safe? Or failing filtering is fine.
            
        final_chunks = [candidates_map[mid] for mid in sel if mid.startswith("C") and mid in candidates_map]
        final_graph = [candidates_map[mid] for mid in sel if mid.startswith("G") and mid in candidates_map]
        
        if not final_chunks and not final_graph:
            return chunks, graph_data
            
        return final_chunks, final_graph

    def organize_context(self, query: str, chunks: list, graph_data: list = None) -> dict:
        # Step 1: Filter ONLY Text Chunks (Graph Data is always relevant)
        filtered_chunks, _ = self.filter_content(query, chunks, [])
        
        # Step 2: Structure (Reduced Context)
        # Aggressive Sanitization for Final Layer
        sanitized_chunks = []
        for c in filtered_chunks:
            text_preview = (c.get("text") or "")[:1500] 
            source_meta = c.get("metadata", {})
            clean_chunk = {
                "text": text_preview,
                "ref": f"{source_meta.get('article_number', '?')} (Amd {source_meta.get('amendment_number', '?')})"
            }
            sanitized_chunks.append(clean_chunk)

        chunks_json = json.dumps(sanitized_chunks, indent=2)
        # Pass ALL graph data directly
        graph_json = json.dumps(graph_data or [], indent=2)
        
        prompt = f"""
You are a context organizer for constitutional law. Format the provided Context for the Answer Engine.

QUERY: {query}

FILTERED CONTEXT CHUNKS:
{chunks_json}

FILTERED GRAPH KNOWLEDGE:
{graph_json}

Your task:
1. Organize data CHRONOLOGICALLY by year.
2. Group by ARTICLE.
3. Identify RELATIONSHIPS and CRITICAL CLAUSES irrelevant to the query.

CRITICAL ATTRIBUTION RULE:
- Check if the QUERY asks for a specific Amendment (e.g. "44th Amendment").
- If YES, you MUST EXCLUDE any chunks or graph nodes that belong to a DIFFERENT Amendment.
- Do NOT merge facts from different amendments.

CRITICAL CONTENT RULE:
- Check GRAPH DATA for **Indirect/Contextual Changes** (e.g. modifications to Article 358/359 that suspend/restrict Article 19).
- IF FOUND, YOU **MUST** INCLUDE THEM in the `context_block`.
- **PRESERVE EXACT WORDING**: Maintain exact phrases showing "Scope Expansion" (e.g. "ALL Directive Principles") and "Structural Shifts" (e.g. "Primacy of Part IV over Part III"). Do NOT summarize these specific details away.
- Use explicit terms like "Expanded scope to ALL cases" or "Established Primacy".

Output structure in JSON:
{{
  "temporal_narrative": [ {{ "year": ..., "content": "..." }} ],
  "article_hierarchy": {{ "Article 19": {{ ... }} }},
  "context_block": "Comprehensive, clean narrative for the LLM to write the final answer. MUST include specific details like 'ALL Directive Principles'.",
  "critical_clauses": []
}}
        """

        result = self._get_json_response(prompt)
        
        if not result or not result.get("context_block"):
             return {
                "context_block": "\n\n".join([c.get('text', '') for c in sanitized_chunks] + [json.dumps(graph_data or [])]),
                "error": "Failed to organize context"
            }
            
        return result
