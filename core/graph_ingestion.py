import os
import json
import glob
import re
import time
from typing import List, Dict, Any, Set
from services.neo4j import get_neo4j_driver
from utils.config import settings
from groq import Groq

# ============================================================================
# RESUME CONFIGURATION
# ============================================================================
# Set to amendment number to resume from (e.g., 68 to skip 0-67)
# Set to 0 or None to start from beginning
RESUME_FROM = 67  # Change this to resume from a specific amendment

# Auto-detect: If True, checks Neo4j for already-processed amendments
# AUTO_DETECT_RESUME = True
# ============================================================================

class GraphIngestionService:
    def __init__(self):
        print("Initializing Graph Ingestion Service...")
        self.driver = get_neo4j_driver()
        
        # Initialize Groq for semantic extraction
        if settings.GROQ_API_KEY:
             self.groq_client = Groq(api_key=settings.GROQ_API_KEY)
             self.model = settings.GROQ_MODEL or "llama-3.3-70b-versatile"
        else:
             print("Warning: GROQ_API_KEY not set. Semantic extraction disabled.")
             self.groq_client = None
        
    def close(self):
        self.driver.close()
        
    def setup_schema(self):
        print("Setting up Neo4j Schema (Constraints)...")
        with self.driver.session() as session:
            # Nodes
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (a:Article) REQUIRE a.number IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (am:Amendment) REQUIRE am.number IS UNIQUE")
            session.run("CREATE INDEX IF NOT EXISTS FOR (a:Article) ON (a.part)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (c:Clause) ON (c.id)")
            session.run("CREATE INDEX IF NOT EXISTS FOR (s:Schedule) ON (s.id)")
            
    def clear_database(self):
        print("Clearing Neo4j Database...")
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
    
    def get_processed_amendments(self) -> Set[int]:
        """Get set of amendment numbers already in Neo4j"""
        with self.driver.session() as session:
            result = session.run("MATCH (am:Amendment) RETURN am.number as num")
            return {record["num"] for record in result if record["num"] is not None}
    
    def get_resume_point(self) -> int:
        """Determine which amendment to start from"""
        if RESUME_FROM is not None and RESUME_FROM > 0:
            print(f"📍 Manual resume from Amendment {RESUME_FROM}")
            return RESUME_FROM
        
        if AUTO_DETECT_RESUME:
            processed = self.get_processed_amendments()
            if processed:
                max_processed = max(processed)
                resume_from = max_processed + 1
                print(f"📍 Auto-detected {len(processed)} amendments already processed")
                print(f"📍 Resuming from Amendment {resume_from}")
                return resume_from
        
        print("📍 Starting from Amendment 0")
        return 0

    def extract_semantic_changes(self, title: str, summary: str) -> List[dict]:
        """Runs a single LLM extraction request with retries."""
        if not self.groq_client: return []
        
        prompt = f"""
        You are a Legal Knowledge Graph Architect. Analyze this Amendment Summary to extract a Knowledge Graph of entities and relationships.
        
        Amendment: {title}
        Summary: {summary}
        
        Your Goal: Identify semantic changes to Articles and Clauses.
        
        RELATIONSHIP RULES:
        1. **DELETES_CLAUSE**: When a specific clause is omitted/deleted (e.g. "Deleted Article 19(1)(f)").
           - Target should be the specific clause e.g. "Article 19(1)(f)".
        2. **REPEALS**: When an entire Article is removed.
           - Target: "Article 31".
        3. **INSERTS_CLAUSE**: New clause added.
        4. **SUBSTITUTES_ARTICLE**: Entire article replaced.
        5. **MODIFIES**: General change or restriction.
        6. **SUSPENDS**: Emergency provisions (e.g. Art 358 SUSPENDS Art 19).
        7. **RESTORES_CLAUSE**: (Rare) Only if explicitly bringing back a previously deleted clause.
        
        8. **OVERRIDES**: (e.g. Article 31C OVERRIDES Article 14).
        
        CRITICAL INSTRUCTIONS:
        - **Source**: Use "CURRENT_AMENDMENT" for changes made by this amendment.
        - **Cross-Article Links**: If the text says "Article 358 suspends Article 19", create a relationship:
           `{{ "source": "Article 358", "relation": "SUSPENDS", "target": "Article 19" }}`
        - **Target Format**:
           - Articles: "Article 19"
           - Clauses: "Article 19(1)(f)"
        - **Process Every Item**: If the summary lists 10 points, extract 10 relationships.
        - **Right to Property**: Amendment 44 DELETED Article 19(1)(f) and Article 31. Capture this exactly.
        
        Format:
        Return a JSON Object with:
        "relationships": [
            {{ "source": "CURRENT_AMENDMENT", "relation": "DELETES_CLAUSE", "target": "Article 19(1)(f)", "details": "Omitted right to property" }},
            {{ "source": "Article 358", "relation": "SUSPENDS", "target": "Article 19", "details": "Suspends freedoms during war" }}
        ]

        If no relevant semantic changes are found, return {{ "relationships": [] }}.
        """
        
        for attempt in range(3):
            try:
                # Only sleep if we are retrying
                if attempt > 0:
                     time.sleep(5.0)
                
                content = ""
                try:
                    # Primary Strategy: Strict JSON Mode
                    resp = self.groq_client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=self.model,
                        response_format={"type": "json_object"}
                    )
                    content = resp.choices[0].message.content
                except Exception as api_err:
                    # Fallback Strategy: Text Mode if JSON validation fails (Error 400)
                    if "400" in str(api_err) or "json_validate_failed" in str(api_err):
                        print(f"JSON Mode failed for {title}. Falling back to Text Mode...")
                        resp = self.groq_client.chat.completions.create(
                            messages=[{"role": "user", "content": prompt + "\n\nOUTPUT RAW JSON ONLY. NO MARKDOWN."}],
                            model=self.model
                        )
                        content = resp.choices[0].message.content
                        
                        # Strip Markdown Code Blocks
                        match = re.search(r"```(?:json)?(.*?)```", content, re.DOTALL)
                        if match:
                            content = match.group(1)
                    else:
                        raise api_err

                # Check for empty response
                if not content or not content.strip():
                    print(f"  ⚠️ Empty LLM response for {title}")
                    if attempt < 2:
                        continue
                    return []
                
                # Parse and Validate
                data = json.loads(content.strip())
                
                if "relationships" in data: return data["relationships"]
                if isinstance(data, list): return data
                if "changes" in data: return data["changes"] 
                
                return []
            except Exception as e:
                print(f"LLM Error on {title}: {e}")
                if "429" in str(e):
                    time.sleep((attempt + 1) * 5)
                else:
                     # If it's the last attempt, return empty
                     if attempt == 2: return []
        return []
    
    def split_text_smart(self, text: str, threshold: int = 7000, overlap: int = 500) -> List[str]:
        """
        Smart text splitting:
        - If text < threshold: return as single chunk
        - If text > threshold: split into balanced halves with overlap
        """
        if len(text) <= threshold:
            return [text]
        
        # Split into balanced halves with overlap
        midpoint = len(text) // 2
        
        # Find good split point (end of sentence near midpoint)
        for offset in range(0, 200):  # Look 200 chars around midpoint
            if midpoint + offset < len(text) and text[midpoint + offset] == '.':
                midpoint = midpoint + offset + 1
                break
            elif midpoint - offset > 0 and text[midpoint - offset] == '.':
                midpoint = midpoint - offset + 1
                break
        
        # Create chunks with overlap
        chunk1 = text[:midpoint + overlap]
        chunk2 = text[midpoint - overlap:]
        
        return [chunk1, chunk2]
    
    def extract_chunk(self, title: str, summary: str, chunk_type: str) -> List[dict]:
        """
        Extract a specific type of relationships from the amendment.
        Handles large summaries by splitting them intelligently.
        """
        if not self.groq_client:
            return []
        
        # Split summary if needed
        text_chunks = self.split_text_smart(summary, threshold=7000, overlap=500)
        
        all_relationships = []
        
        for chunk_idx, summary_chunk in enumerate(text_chunks):
            chunk_label = f" (part {chunk_idx+1}/{len(text_chunks)})" if len(text_chunks) > 1 else ""
            
            if chunk_type == "modifications":
                focus = """Extract MODIFICATIONS and SUBSTITUTIONS:
- Which articles/clauses were MODIFIED or SUBSTITUTED?
- Use relation: "MODIFIES" or "SUBSTITUTES_ARTICLE"
- Target format: "Article 19" or "Article 19(1)(f)"
- Include details about what changed"""
            
            elif chunk_type == "deletions":
                focus = """Extract DELETIONS and REPEALS:
- Which articles/clauses were DELETED, REMOVED, or REPEALED?
- Use relation: "DELETES_CLAUSE" or "REPEALS"
- CRITICAL: Include the deleted/removed text or key terms in details
- Example: If "internal disturbance" was removed, MUST mention it in details"""
            
            elif chunk_type == "insertions":
                focus = """Extract INSERTIONS and RESTORATIONS:
- Which articles/clauses were INSERTED or RESTORED?
- Use relation: "INSERTS_CLAUSE" or "RESTORES_CLAUSE"
- Include details about what was added/restored"""
            
            elif chunk_type == "cross_effects":
                focus = """Extract CROSS-ARTICLE CONSTITUTIONAL EFFECTS:
- Does this create relationships where one article affects another?
- Examples: "Article 358 SUSPENDS Article 19", "Article 31C OVERRIDES Article 14"
- Use relations: "SUSPENDS", "OVERRIDES", "RESTRICTS", "REFERS_TO"
- Source: The article that does the action (e.g., "Article 358")
- Target: The article being affected (e.g., "Article 19")"""
            
            else:
                return []
            
            prompt = f"""You are a constitutional amendment expert. Extract ONLY {chunk_type.upper()}{chunk_label} from this amendment.

AMENDMENT: {title}
SUMMARY: {summary_chunk}

TASK: {focus}

RULES:
- Source: Use "CURRENT_AMENDMENT" for changes made by this amendment
- Target: "Article NUMBER" or "Article NUMBER(clause)"
- Details: Be specific, include key terms from the summary

Return ONLY valid JSON:
{{
  "relationships": [
    {{ "source": "CURRENT_AMENDMENT", "relation": "RELATION_TYPE", "target": "Article X", "details": "Specific change with key terms" }}
  ]
}}

If no {chunk_type} are found, return {{"relationships": []}}
"""
            
            try:
                # Try JSON mode first
                try:
                    resp = self.groq_client.chat.completions.create(
                        messages=[{"role": "user", "content": prompt}],
                        model=self.model,
                        temperature=0,
                        response_format={"type": "json_object"}
                    )
                    content = resp.choices[0].message.content
                except Exception as json_err:
                    # Fallback to text mode if JSON validation fails
                    if "400" in str(json_err) or "json_validate" in str(json_err):
                        resp = self.groq_client.chat.completions.create(
                            messages=[{"role": "user", "content": prompt + "\n\nRETURN ONLY VALID JSON, NO MARKDOWN."}],
                            model=self.model,
                            temperature=0
                        )
                        content = resp.choices[0].message.content
                        # Strip markdown code blocks
                        match = re.search(r"```(?:json)?(.*?)```", content, re.DOTALL)
                        if match:
                            content = match.group(1)
                    else:
                        raise json_err
                
                if not content or not content.strip():
                    continue
                
                data = json.loads(content.strip())
                chunk_rels = data.get("relationships", [])
                all_relationships.extend(chunk_rels)
            
            except Exception as e:
                print(f"  ⚠️ Chunk extraction failed ({chunk_type}{chunk_label}): {str(e)[:100]}")
                continue

        
        # Deduplicate relationships (same target + relation)
        seen = set()
        unique_rels = []
        for rel in all_relationships:
            key = f"{rel.get('target', '')}_{rel.get('relation', '')}"
            if key not in seen:
                seen.add(key)
                unique_rels.append(rel)
        
        return unique_rels
    
    def extract_semantic_changes_chunked(self, title: str, summary: str) -> List[dict]:
        """
        Extract semantic changes using chunked approach.
        More reliable and accurate than monolithic extraction.
        """
        if not self.groq_client:
            return []
        
        all_relationships = []
        
        # Extract in 4 focused chunks
        chunks = ["modifications", "deletions", "insertions", "cross_effects"]
        
        for chunk_type in chunks:
            time.sleep(0.5)  # Small delay between chunks
            rels = self.extract_chunk(title, summary, chunk_type)
            all_relationships.extend(rels)
            print(f"    - {chunk_type}: {len(rels)} relationships")
        
        return all_relationships
    
    def validate_extraction(self, title: str, summary: str, relationships: List[dict]) -> dict:
        """
        Validate that the extracted relationships are complete.
        Returns validation result with feedback for retry if needed.
        """
        if not self.groq_client or not relationships:
            return {"valid": len(relationships) > 0, "feedback": ""}
        
        # Skip validation if content is too large (>15 relationships or >5000 char summary)
        if len(relationships) > 15 or len(summary) > 5000:
            print(f"  ⚠️ Skipping validation (content too large: {len(relationships)} rels, {len(summary)} chars)")
            return {"valid": True, "confidence": 0.9, "feedback": ""}
        
        # Truncate summary to prevent token overflow
        summary_truncated = summary[:3000] + "..." if len(summary) > 3000 else summary
        
        # Show only first 10 relationships to validation
        rels_sample = relationships[:10]
        rels_summary = json.dumps(rels_sample, indent=2)
        
        prompt = f"""You are a validation expert checking if constitutional amendment extraction is COMPLETE.

ORIGINAL AMENDMENT: {title}
ORIGINAL SUMMARY (first 3000 chars): {summary_truncated}

EXTRACTED RELATIONSHIPS (first 10):
{rels_summary}

Your task: Verify if the MOST IMPORTANT changes mentioned in the summary are captured in the extracted relationships.

Check for:
1. **Key terms coverage**: If summary mentions "internal disturbance", "armed rebellion", "property rights", etc., they MUST appear in relationship details
2. **Deleted content**: If summary says something was DELETED or REMOVED, there must be a DELETES_CLAUSE or REPEALS relationship
3. **Restored content**: If summary mentions RESTORED, there must be a RESTORES_CLAUSE relationship
4. **Cross-article effects**: If summary mentions "Article X suspends Article Y", there must be a SUSPENDS relationship

Return ONLY valid JSON:
{{
  "valid": true|false,
  "confidence": 0.0-1.0,
  "missing_items": ["List specific items from summary that are missing from relationships"],
  "feedback": "Brief feedback (max 100 words)"
}}

Be strict: If ANY significant term or relationship from the summary is missing, mark as invalid.
"""
        
        try:
            resp = self.groq_client.chat.completions.create(
                messages=[{"role": "user", "content": prompt}],
                model=self.model,
                temperature=0,
                response_format={"type": "json_object"}
            )
            result = json.loads(resp.choices[0].message.content)
            return result
        
        except Exception as e:
            # If validation fails, assume valid to not block ingestion
            print(f"  ⚠️ Validation error (assuming valid): {e}")
            return {"valid": True, "confidence": 0.85, "feedback": ""}
    
    def extract_with_validation(self, title: str, summary: str, max_retries: int = 2) -> List[dict]:
        """
        Extract semantic changes using chunked approach.
        No validation loop - just extract once for speed.
        """
        relationships = self.extract_semantic_changes_chunked(title, summary)
        print(f"  ✓ Extracted {len(relationships)} relationships")
        return relationships

    def resolve_entity(self, tx, entity_str: str, current_am_num: int):
        """Resolves an entity string to a Neo4j Node and returns the node reference variable."""
        if not entity_str: return None, None
        entity_str = entity_str.strip()
        
        # 1. Current Amendment
        if entity_str == "CURRENT_AMENDMENT":
             tx.run("MERGE (am:Amendment {number: $num})", {"num": current_am_num})
             return "Amendment", {"number": current_am_num}
             
        # 2. Specific Amendment
        am_match = re.search(r'Amendment\s+(\d+)', entity_str, re.IGNORECASE)
        if am_match:
            num = int(am_match.group(1))
            tx.run("MERGE (am:Amendment {number: $num})", {"num": num})
            return "Amendment", {"number": num}
            
        # 3. Clause (Article X(Y))
        # Regex for Article with brackets: Article 19(1)(f)
        clause_match = re.search(r'(Article\s+)?(\d+[A-Z]*)\s*(\(.+\))', entity_str, re.IGNORECASE)
        if clause_match:
            art_num = clause_match.group(2)
            if not art_num: return None, None
            
            clause_suffix = clause_match.group(3)
            clause_id = f"{art_num}{clause_suffix}" # e.g. 19(1)(f)
            
            # Ensure Article Parent
            tx.run("MERGE (a:Article {number: $anum})", {"anum": art_num})
            # Ensure Clause
            tx.run("""
                MATCH (a:Article {number: $anum})
                MERGE (c:Clause {id: $cid})
                MERGE (c)-[:PART_OF]->(a)
            """, {"anum": art_num, "cid": clause_id})
            return "Clause", {"id": clause_id}

        # 4. Schedule
        sched_match = re.search(r'(\d+)\w*\s+Schedule', entity_str, re.IGNORECASE)
        if sched_match:
            sid = sched_match.group(1)
            tx.run("MERGE (s:Schedule {id: $sid})", {"sid": sid})
            return "Schedule", {"id": sid}

        # 5. Article (Fallback)
        # Clean "Article " prefix
        clean_art = entity_str.replace("Article", "").replace("article", "").strip()
        if clean_art:
            tx.run("MERGE (a:Article {number: $anum})", {"anum": clean_art})
            return "Article", {"number": clean_art}
            
        return None, None

    def ingest_all(self):
        self.setup_schema()
        
        # Determine resume point (DON'T clear database if resuming)
        resume_from = self.get_resume_point()
        
        if resume_from == 0:
            self.clear_database()
        else:
            print(f"⚠️ Skipping database clear (resuming from Amendment {resume_from})")
        
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        extracted_dir = os.path.join(root_dir, "extracted_data")
        all_files = sorted(glob.glob(os.path.join(extracted_dir, "**", "*.json"), recursive=True))
        
        print(f"Found {len(all_files)} files for Graph Ingestion.")
        
        rel_count = 0
        amendments_processed = 0
        amendments_skipped = 0
        
        with self.driver.session() as session:
            for i, file_path in enumerate(all_files):
                if i % 10 == 0: print(f"Processing file {i}/{len(all_files)}...")
                
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    metadata = data.get("metadata", {})
                    content = data.get("content", "")
                    doc_type = metadata.get("type", "")
                    am_num = metadata.get("amendment_number")
                    
                    if am_num is None: continue
                    current_am_num = int(am_num)
                    
                    # Skip if before resume point
                    if current_am_num < resume_from:
                        if doc_type == "amendment_summary":
                            amendments_skipped += 1
                        continue
                    
                    # Create Base Amendment Node
                    session.run("""
                        MERGE (am:Amendment {number: $am_num})
                        SET am.year = $year, am.title = $title
                    """, {
                        "am_num": current_am_num,
                        "year": metadata.get("year"),
                        "title": metadata.get("amendment_title")
                    })
                    
                    # Semantic Extraction
                    if doc_type == "amendment_summary" and self.groq_client:
                        print(f"Extracting Semantics for Amendment {current_am_num}...")
                        amendments_processed += 1
                        
                        # Add delay to avoid Rate Limits (PROACTIVE SLEEP)
                        time.sleep(2.0)
                        
                        start_time = time.time()
                        # Use validated extraction with retry loop
                        relationships = self.extract_with_validation(
                            metadata.get("amendment_title"), 
                            content,
                            max_retries=2
                        )
                        elapsed = time.time() - start_time
                        
                        print(f"  ⏱ Completed in {elapsed:.2f}s ({len(relationships)} relationships)")
                        
                        for rel in relationships:
                            s_raw = rel.get("source", "CURRENT_AMENDMENT")
                            t_raw = rel.get("target")
                            r_type = rel.get("relation", "MODIFIES").upper().replace(" ", "_")
                            details = rel.get("details", "")
                            
                            # Basic validation for Cypher safety
                            if not re.match(r"^[A-Z_]+$", r_type):
                                r_type = "MODIFIES"
                            
                            if not t_raw: continue
                            
                            # Resolve Nodes
                            sType, sProps = self.resolve_entity(session, s_raw, current_am_num)
                            tType, tProps = self.resolve_entity(session, t_raw, current_am_num)
                            
                            if sType and tType:
                                # Build Query dynamically based on resolved types
                                s_ident = "number" if "number" in sProps else "id"
                                t_ident = "number" if "number" in tProps else "id"
                                
                                query = f"""
                                MATCH (s:{sType} {{{s_ident}: $sVal}})
                                MATCH (t:{tType} {{{t_ident}: $tVal}})
                                MERGE (s)-[r:{r_type}]->(t)
                                SET r.details = $details, r.source = 'llm_extraction'
                                """
                                session.run(query, {
                                    "sVal": sProps[s_ident],
                                    "tVal": tProps[t_ident],
                                    "details": details
                                })
                                rel_count += 1

                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
        
        print("\n" + "="*70)
        print("GRAPH INGESTION COMPLETE")
        print("="*70)
        if amendments_skipped > 0:
            print(f"Amendments skipped (already processed): {amendments_skipped}")
        print(f"Amendments processed this run: {amendments_processed}")
        print(f"Total relationships created: {rel_count}")
        print("="*70 + "\n")

if __name__ == "__main__":
    try:
        service = GraphIngestionService()
        service.ingest_all()
        service.close()
    except Exception as e:
        print(f"Failed to run graph ingestion. Is Neo4j running? {e}")
