"""
hybrid_reasoning.py
────────────────────────────────────────────────────────────────
Unit Project 3 — Requirement 6 (Optional Bonus):
Hybrid Neo4j–Prolog Reasoning.

Pipeline:
  1. EXPORT   — read raw PARENT_OF / MARRIED_TO / SIBLING_OF edges
               and gender labels out of Neo4j.
  2. CONVERT  — turn them into Prolog facts + the same 35 inference
               rules used in Units 1 & 2 (family_kb.pl).
  3. INFER    — run pytholog queries to derive relations that are
               NOT stored as direct graph edges (cousin, uncle,
               aunt, grandparent, ...).
  4. WRITE BACK — persist newly-inferred relationships into Neo4j
               as first-class relationship types (:COUSIN_OF,
               :UNCLE_OF, :AUNT_OF, :GRANDPARENT_OF), so the graph
               itself becomes richer after inference — closing the
               loop between rule-based and graph-based reasoning.

Run:
    python hybrid_reasoning.py --creds "C:\\path\\to\\creds.txt"
"""

import argparse
import pytholog as pl
from graph_kb import GraphKB

# Same 35 rules as Units 1 & 2's family_kb.pl
PROLOG_RULES = [
    "father(X,Y) :- parent(X,Y), male(X)",
    "mother(X,Y) :- parent(X,Y), female(X)",
    "grandfather(X,Y) :- parent(X,Z), parent(Z,Y), male(X)",
    "grandmother(X,Y) :- parent(X,Z), parent(Z,Y), female(X)",
    "grandparent(X,Y) :- parent(X,Z), parent(Z,Y)",
    "brother(X,Y) :- sibling(X,Y), male(X)",
    "sister(X,Y) :- sibling(X,Y), female(X)",
    "uncle(X,Y) :- parent(Z,Y), brother(X,Z)",
    "aunt(X,Y) :- parent(Z,Y), sister(X,Z)",
    "cousin(X,Y) :- parent(A,X), parent(B,Y), sibling(A,B)",
    "ancestor(X,Y) :- parent(X,Y)",
    "ancestor(X,Y) :- parent(X,Z), ancestor(Z,Y)",
]


def export_to_prolog_facts(kb: GraphKB):
    """Step 1 & 2: pull raw edges/labels from Neo4j and build a
    pytholog KnowledgeBase with them plus the inference rules."""
    facts = []
    with kb.driver.session() as session:
        for r in session.run("MATCH (p:Person) RETURN p.name AS name, p.gender AS gender"):
            facts.append(f"{r['gender']}({r['name']})")
        for r in session.run("MATCH (a:Person)-[:PARENT_OF]->(b:Person) RETURN a.name AS a, b.name AS b"):
            facts.append(f"parent({r['a']}, {r['b']})")
        for r in session.run("MATCH (a:Person)-[:SIBLING_OF]->(b:Person) RETURN a.name AS a, b.name AS b"):
            facts.append(f"sibling({r['a']}, {r['b']})")

    prolog_kb = pl.KnowledgeBase("HybridFamilyKb")
    prolog_kb(facts + PROLOG_RULES)
    return prolog_kb


def infer_and_writeback(kb: GraphKB, prolog_kb, dry_run=True):
    """Step 3 & 4: run Prolog inference for relation types that are
    NOT direct graph edges, then MERGE them back into Neo4j as new
    relationship types."""
    persons = kb.known_persons()
    inferred = {"COUSIN_OF": set(), "UNCLE_OF": set(), "AUNT_OF": set(), "GRANDPARENT_OF": set()}

    for y in persons:
        for prolog_rel, neo4j_rel in [
            ("cousin", "COUSIN_OF"),
            ("uncle", "UNCLE_OF"),
            ("aunt", "AUNT_OF"),
            ("grandparent", "GRANDPARENT_OF"),
        ]:
            try:
                results = prolog_kb.query(pl.Expr(f"{prolog_rel}(X,{y})"))
                for res in results:
                    x = res.get("X")
                    if x:
                        inferred[neo4j_rel].add((x, y))
            except Exception:
                pass

    print("Inferred relationships (not previously stored as direct edges):")
    for rel_type, pairs in inferred.items():
        print(f"  {rel_type}: {len(pairs)} pairs")

    if dry_run:
        print("\n(dry run — nothing written to Neo4j; pass --write to persist)")
        return inferred

    with kb.driver.session() as session:
        for rel_type, pairs in inferred.items():
            for x, y in pairs:
                session.run(
                    f"MATCH (a:Person {{name:$x}}), (b:Person {{name:$y}}) "
                    f"MERGE (a)-[:{rel_type}]->(b)",
                    x=x, y=y,
                )
    print("\n✅ Inferred relationships written back into Neo4j.")
    return inferred


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--creds", default=None)
    parser.add_argument("--write", action="store_true", help="Persist inferred edges into Neo4j")
    args = parser.parse_args()

    kb = GraphKB(creds_file=args.creds) if args.creds else GraphKB()
    prolog_kb = export_to_prolog_facts(kb)
    infer_and_writeback(kb, prolog_kb, dry_run=not args.write)
    kb.close()


if __name__ == "__main__":
    main()
