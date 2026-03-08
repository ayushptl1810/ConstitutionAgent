import os
import json
import glob
import time
from typing import List
from core.graph_ingestion import GraphIngestionService

class TargetedGraphIngestion(GraphIngestionService):
    def ingest_specific(self, target_amendments: List[int]):
        """Runs graph ingestion ONLY for the specified amendment numbers."""
        self.setup_schema()
        
        print(f"🚀 Starting Targeted Ingestion for Amendments: {target_amendments}")
        
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        extracted_dir = os.path.join(root_dir, "extracted_data")
        
        all_files = sorted(glob.glob(os.path.join(extracted_dir, "**", "*.json"), recursive=True))
        
        # Filter files to only those matching target_amendments
        target_files = []
        for file_path in all_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                am_num = data.get("metadata", {}).get("amendment_number")
                if am_num in target_amendments:
                    target_files.append(file_path)
            except:
                continue

        print(f"Found {len(target_files)} relevant files.")
        
        rel_count = 0
        amendments_processed = 0

        with self.driver.session() as session:
            # First, clean up existing data for these amendments
            for am_num in target_amendments:
                print(f"🧹 Clearing existing data for Amendment {am_num}...")
                # 1. Delete the Amendment node and all relationships directly attached to it
                session.run("MATCH (am:Amendment {number: $num}) DETACH DELETE am", {"num": am_num})
                # 2. Deleting relationships between articles that were created by this amendment
                # (This assumes they were tagged with origin_amendment, 
                # but since they weren't before, we can't easily find them.
                # Moving forward, we will tag them.)
                session.run("""
                    MATCH ()-[r]->() 
                    WHERE r.origin_amendment = $num 
                    DELETE r
                """, {"num": am_num})

            for i, file_path in enumerate(target_files):
                print(f"[{i+1}/{len(target_files)}] Processing: {os.path.basename(file_path)}")
                
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    metadata = data.get("metadata", {})
                    content = data.get("content", "")
                    doc_type = metadata.get("type", "")
                    current_am_num = int(metadata.get("amendment_number"))
                    
                    # Create/Update Amendment Node
                    session.run("""
                        MERGE (am:Amendment {number: $am_num})
                        SET am.year = $year, am.title = $title
                    """, {
                        "am_num": current_am_num,
                        "year": metadata.get("year"),
                        "title": metadata.get("amendment_title")
                    })
                    
                    # Only do semantic extraction for summaries
                    if doc_type == "amendment_summary" and self.groq_client:
                        print(f"  🔍 Extracting Semantics for Amd {current_am_num}...")
                        amendments_processed += 1
                        
                        # Added same rate limit protection as main script
                        try:
                            relationships = self.extract_with_validation(
                                metadata.get("amendment_title"), 
                                content,
                                max_retries=2
                            )
                        except Exception as e:
                            err_str = str(e).lower()
                            if "429" in err_str or "rate_limit" in err_str or "insufficient_balance" in err_str:
                                print(f"🛑 RATE LIMIT HIT at Amd {current_am_num}. Stopping.")
                                return
                            raise e

                        for rel in relationships:
                            s_raw = rel.get("source", "CURRENT_AMENDMENT")
                            t_raw = rel.get("target")
                            r_type = rel.get("relation", "AMENDS").upper().replace(" ", "_")
                            details = rel.get("details", "")
                            
                            if not t_raw: continue
                            
                            # Resolve Nodes
                            current_year = int(metadata.get("year", 1950))
                            sType, sProps = self.resolve_entity(session, s_raw, current_am_num, current_year)
                            tType, tProps = self.resolve_entity(session, t_raw, current_am_num, current_year)
                            
                            if sType and tType:
                                s_ident = "number" if "number" in sProps else "id"
                                t_ident = "number" if "number" in tProps else "id"
                                
                                query = f"""
                                MATCH (s:{sType} {{{s_ident}: $sVal}})
                                MATCH (t:{tType} {{{t_ident}: $tVal}})
                                MERGE (s)-[r:{r_type}]->(t)
                                SET r.details = $details, 
                                    r.source = 'llm_extraction',
                                    r.origin_amendment = $origin
                                """
                                session.run(query, {
                                    "sVal": sProps[s_ident],
                                    "tVal": tProps[t_ident],
                                    "details": details,
                                    "origin": current_am_num
                                })
                                rel_count += 1
                                
                except Exception as e:
                    print(f"  ❌ Error processing {file_path}: {e}")

        print("\n" + "="*50)
        print(f"TARGETED INGESTION COMPLETE")
        print(f"Amendments processed: {amendments_processed}")
        print(f"Relationships created: {rel_count}")
        print("="*50 + "\n")

if __name__ == "__main__":
    # EXAMPLE USAGE: Update this list with the amendments you want to re-run
    TARGETS = [35] # e.g. [1, 2, 42]
    
    service = TargetedGraphIngestion()
    try:
        service.ingest_specific(TARGETS)
    finally:
        service.close()
