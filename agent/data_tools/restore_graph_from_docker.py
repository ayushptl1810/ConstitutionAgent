"""Restore the knowledge graph into the Neo4j in .env from the backup Docker image.

Usage (from agent/, Docker running):
    docker run -d --name old_graph -p 17687:7687 ayushpatel1810/constitution-graph:v1
    PYTHONPATH=. python data_tools/restore_graph_from_docker.py
    docker rm -f old_graph

WIPES the destination database first. Source auth is the image's local default (neo4j/password).
"""
from collections import defaultdict

from neo4j import GraphDatabase

from services.neo4j import get_neo4j_driver
from utils.config import settings

SRC_URI, SRC_AUTH = "bolt://localhost:17687", ("neo4j", "password")
BATCH = 200


def main() -> None:
    src = GraphDatabase.driver(SRC_URI, auth=SRC_AUTH)
    with src.session() as s:
        nodes = s.run("MATCH (n) RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS props").data()
        rels = s.run(
            "MATCH (a)-[r]->(b) RETURN elementId(a) AS a, elementId(b) AS b, type(r) AS t, properties(r) AS props"
        ).data()
    print(f"source: {len(nodes)} nodes, {len(rels)} relationships")

    by_labels = defaultdict(list)
    for n in nodes:
        by_labels[tuple(sorted(n["labels"]))].append({"id": n["id"], "props": n["props"]})
    by_type = defaultdict(list)
    for r in rels:
        by_type[r["t"]].append({"a": r["a"], "b": r["b"], "props": r["props"]})
    labels = {label for group in by_labels for label in group}

    dst = get_neo4j_driver()
    with dst.session(database=settings.NEO4J_DATABASE) as d:
        d.run("MATCH (n) DETACH DELETE n").consume()
        for label in labels:  # temp index so the relationship MATCHes below are fast
            d.run(f"CREATE INDEX tmp_oid_{label.lower()} IF NOT EXISTS FOR (n:`{label}`) ON (n._oid)").consume()
        for group, rows in by_labels.items():
            lab = ":".join(f"`{label}`" for label in group)
            for i in range(0, len(rows), BATCH):
                d.run(
                    f"UNWIND $rows AS r CREATE (n:{lab}) SET n = r.props, n._oid = r.id", rows=rows[i : i + BATCH]
                ).consume()
        for rel_type, rows in by_type.items():
            for i in range(0, len(rows), BATCH):
                d.run(
                    f"UNWIND $rows AS r MATCH (a {{_oid: r.a}}), (b {{_oid: r.b}}) "
                    f"CREATE (a)-[x:`{rel_type}`]->(b) SET x = r.props",
                    rows=rows[i : i + BATCH],
                ).consume()
        d.run("MATCH (n) REMOVE n._oid").consume()
        for label in labels:
            d.run(f"DROP INDEX tmp_oid_{label.lower()} IF EXISTS").consume()
        for q in (
            "CREATE CONSTRAINT IF NOT EXISTS FOR (a:Article) REQUIRE a.number IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (am:Amendment) REQUIRE am.number IS UNIQUE",
            "CREATE INDEX IF NOT EXISTS FOR (a:Article) ON (a.part)",
            "CREATE INDEX IF NOT EXISTS FOR (c:Clause) ON (c.id)",
        ):
            d.run(q).consume()
        n = d.run("MATCH (n) RETURN count(n) AS c").single()["c"]
        r = d.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
    print(f"destination: {n} nodes, {r} relationships")
    assert (n, r) == (len(nodes), len(rels)), "count mismatch"


if __name__ == "__main__":
    main()
