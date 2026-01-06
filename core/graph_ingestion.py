import os
import json
import glob
import re
from typing import List, Set
from services.neo4j import get_neo4j_driver
from utils.config import settings

class GraphIngestionService:
    def __init__(self):
        print("Initializing Graph Ingestion Service...")
        self.driver = get_neo4j_driver()
        
    def close(self):
        self.driver.close()
        
    def setup_schema(self):
        print("Setting up Neo4j Schema (Constraints)...")
        with self.driver.session() as session:
            # unique constraints
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (a:Article) REQUIRE a.number IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (am:Amendment) REQUIRE am.number IS UNIQUE")
            session.run("CREATE INDEX IF NOT EXISTS FOR (a:Article) ON (a.part)")
            
    def clear_database(self):
        print("Clearing Neo4j Database...")
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def extract_references(self, text: str) -> List[str]:
        """
        Scan text for 'Article X', 'Article 368', 'article 14'.
        Returns a list of article numbers found.
        """
        # Regex for "Article <number>[A-Z]?"
        # Case insensitive "article"
        pattern = r'article\s+(\d+[A-Z]?)'
        matches = re.findall(pattern, text, re.IGNORECASE)
        # Unique and valid numbers (e.g. ignore 0 if typo)
        return list(set([m for m in matches if m != '0']))

    def ingest_all(self):
        self.setup_schema()
        # Ensure clean state ? Or append? Typically clean for dev.
        # self.clear_database() # Uncomment if you want fresh start every time.
        
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        extracted_dir = os.path.join(root_dir, "extracted_data")
        
        # We need to process Amendments first, then Articles to link them properly?
        # Actually Cypher MERGE handles order independence nicely.
        
        all_files = glob.glob(os.path.join(extracted_dir, "**", "*.json"), recursive=True)
        all_files = sorted(all_files)
        
        print(f"Found {len(all_files)} files for Graph Ingestion.")
        
        with self.driver.session() as session:
            for file_path in all_files:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    metadata = data.get("metadata", {})
                    content = data.get("content", "")
                    
                    am_num = metadata.get("amendment_number")
                    year = metadata.get("year")
                    art_num = metadata.get("article_number")
                    part_ref = metadata.get("affected_part")
                    
                    # 1. Create Amendment Node
                    if am_num is not None:
                        session.run("""
                            MERGE (am:Amendment {number: $am_num})
                            SET am.year = $year, am.date = $date, am.title = $title
                        """, {
                            "am_num": am_num,
                            "year": year,
                            "date": metadata.get("date"),
                            "title": metadata.get("amendment_title")
                        })
                    
                    # 2. Create Article Node & Link (if this file is an Article update)
                    if art_num:
                        # Ensure Article exists
                        session.run("""
                            MERGE (a:Article {number: $art_num})
                            SET a.part = $part
                        """, {"art_num": art_num, "part": part_ref})
                        
                        # Link Amendment -> Article
                        session.run("""
                            MATCH (am:Amendment {number: $am_num})
                            MATCH (a:Article {number: $art_num})
                            MERGE (am)-[r:MODIFIES]->(a)
                            SET r.year = $year
                        """, {"am_num": am_num, "art_num": art_num, "year": year})
                        
                    # 3. Extract Cross-References (REFERS_TO) from text
                    # "Nothing in Article 13 shall apply..." -> (Current Article)-[:REFERS_TO]->(Article 13)
                    # Note: We need a source article. If art_num is missing (Fragment), we can link Amendment->Article Ref?
                    # Or Article(FragmentSource)->Article Ref?
                    # Sticking to strictly Article->Article references for now.
                    
                    if art_num and content:
                        refs = self.extract_references(content)
                        for ref_art_num in refs:
                            if ref_art_num == art_num: continue # Self-ref ignore
                            
                            # Ensure target exists (stub)
                            session.run("""
                                MERGE (target:Article {number: $ref_num})
                            """, {"ref_num": ref_art_num})
                            
                            # Link
                            session.run("""
                                MATCH (source:Article {number: $art_num})
                                MATCH (target:Article {number: $ref_num})
                                MERGE (source)-[:REFERS_TO]->(target)
                            """, {"art_num": art_num, "ref_num": ref_art_num})

                except Exception as e:
                    print(f"Error processing {file_path}: {e}")

        print("Graph Ingestion Complete!")

if __name__ == "__main__":
    # Ensure Docker is accessible. Typically relying on port forwarding.
    try:
        service = GraphIngestionService()
        service.ingest_all()
        service.close()
    except Exception as e:
        print(f"Failed to run graph ingestion. Is Neo4j running? {e}")
