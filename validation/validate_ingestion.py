"""
Validation script to verify graph ingestion quality
"""
import json
import os
import sys

# Ensure project root is in sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.neo4j import get_neo4j_driver

def validate_ingestion():
    """
    Validates the graph ingestion by checking:
    1. All expected amendments are present
    2. Key relationships exist (especially removed content)
    3. Article 358 "internal disturbance" is captured
    4. Multi-hop relationships are complete
    """
    driver = get_neo4j_driver()
    
    print("\n" + "="*70)
    print("GRAPH INGESTION VALIDATION")
    print("="*70 + "\n")
    
    results = {
        "passed": [],
        "failed": [],
        "warnings": []
    }
    
    with driver.session() as session:
        # Test 1: Count amendments
        print("Test 1: Checking amendment nodes...")
        result = session.run("MATCH (a:Amendment) RETURN count(a) as count").single()
        count = result["count"]
        if count >= 100:
            results["passed"].append(f"✓ Found {count} amendments (expected ~106)")
            print(f"  ✓ PASS: {count} amendments found\n")
        else:
            results["failed"].append(f"✗ Only {count} amendments found (expected ~106)")
            print(f"  ✗ FAIL: Only {count} amendments\n")
        
        # Test 2: Count relationships
        print("Test 2: Checking relationships...")
        result = session.run("MATCH ()-[r]->() RETURN count(r) as count").single()
        rel_count = result["count"]
        if rel_count > 0:
            results["passed"].append(f"✓ Found {rel_count} relationships")
            print(f"  ✓ PASS: {rel_count} relationships found\n")
        else:
            results["failed"].append("✗ No relationships found")
            print(f"  ✗ FAIL: No relationships\n")
        
        # Test 3: Check Amendment 44 -> Article 358 relationship
        print("Test 3: Checking Amendment 44 -> Article 358...")
        result = session.run("""
            MATCH (am:Amendment {number: 44})-[r]->(a:Article {number: '358'})
            RETURN type(r) as rel_type, r.details as details, r.removed_text as removed_text
        """).data()
        
        if result:
            print(f"  ✓ PASS: Found {len(result)} relationship(s)")
            for rel in result:
                print(f"    - {rel['rel_type']}: {rel['details'][:80]}...")
                if rel.get('removed_text'):
                    # Check if "internal disturbance" is captured
                    if "internal disturbance" in rel['removed_text'].lower():
                        results["passed"].append("✓ 'internal disturbance' captured in removed text")
                        print(f"    ✓ Contains 'internal disturbance'")
                    else:
                        results["warnings"].append("⚠ 'internal disturbance' not in removed text")
                        print(f"    ⚠ 'internal disturbance' not found in removed text")
            print()
        else:
            results["failed"].append("✗ No Amendment 44 -> Article 358 relationship")
            print(f"  ✗ FAIL: No relationship found\n")
        
        # Test 4: Check Amendment 44 -> Article 352 relationship
        print("Test 4: Checking Amendment 44 -> Article 352...")
        result = session.run("""
            MATCH (am:Amendment {number: 44})-[r]->(a:Article {number: '352'})
            RETURN type(r) as rel_type, r.details as details
        """).data()
        
        if result:
            results["passed"].append(f"✓ Amendment 44 -> Article 352 relationship exists")
            print(f"  ✓ PASS: Found {len(result)} relationship(s)")
            for rel in result:
                print(f"    - {rel['rel_type']}: {rel['details'][:80]}...")
            print()
        else:
            results["failed"].append("✗ No Amendment 44 -> Article 352 relationship")
            print(f"  ✗ FAIL: No relationship found\n")
        
        # Test 5: Check for DELETES_CLAUSE relationships
        print("Test 5: Checking DELETES_CLAUSE relationships...")
        result = session.run("""
            MATCH ()-[r:DELETES_CLAUSE]->()
            RETURN count(r) as count
        """).single()
        
        delete_count = result["count"]
        if delete_count > 0:
            results["passed"].append(f"✓ Found {delete_count} DELETES_CLAUSE relationships")
            print(f"  ✓ PASS: {delete_count} deletion relationships found\n")
        else:
            results["warnings"].append("⚠ No DELETES_CLAUSE relationships (might be expected)")
            print(f"  ⚠ WARNING: No DELETES_CLAUSE relationships\n")
        
        # Test 6: Check for semantic relationships (SUSPENDS, OVERRIDES, etc.)
        print("Test 6: Checking semantic relationships...")
        result = session.run("""
            MATCH ()-[r]->()
            WHERE type(r) IN ['SUSPENDS', 'OVERRIDES', 'RESTRICTS', 'REFERS_TO']
            RETURN type(r) as rel_type, count(*) as count
            ORDER BY count DESC
        """).data()
        
        if result:
            total_semantic = sum(r['count'] for r in result)
            results["passed"].append(f"✓ Found {total_semantic} semantic relationships")
            print(f"  ✓ PASS: {total_semantic} semantic relationships")
            for rel in result:
                print(f"    - {rel['rel_type']}: {rel['count']}")
            print()
        else:
            results["warnings"].append("⚠ No semantic relationships (SUSPENDS, OVERRIDES, etc.)")
            print(f"  ⚠ WARNING: No semantic relationships\n")
        
        # Test 7: Sample Amendment 44 complete graph
        print("Test 7: Sample Amendment 44 complete relationships...")
        result = session.run("""
            MATCH (am:Amendment {number: 44})-[r]->(target)
            RETURN labels(target)[0] as target_type, 
                   COALESCE(target.number, target.id) as target_id,
                   type(r) as relationship,
                   count(*) as count
            ORDER BY count DESC
            LIMIT 10
        """).data()
        
        if result:
            print(f"  Top 10 Amendment 44 relationships:")
            for rel in result:
                print(f"    - {rel['relationship']} -> {rel['target_type']} {rel['target_id']}: {rel['count']}x")
            print()
        
    # Final summary
    print("="*70)
    print("VALIDATION SUMMARY")
    print("="*70)
    print(f"\n✓ PASSED: {len(results['passed'])}")
    for item in results['passed']:
        print(f"  {item}")
    
    if results['warnings']:
        print(f"\n⚠ WARNINGS: {len(results['warnings'])}")
        for item in results['warnings']:
            print(f"  {item}")
    
    if results['failed']:
        print(f"\n✗ FAILED: {len(results['failed'])}")
        for item in results['failed']:
            print(f"  {item}")
        print("\n❌ VALIDATION FAILED")
    else:
        print("\n✅ ALL CRITICAL TESTS PASSED")
    
    print("="*70 + "\n")
    
    driver.close()
    return len(results['failed']) == 0


if __name__ == "__main__":
    validate_ingestion()
