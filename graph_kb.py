"""
graph_kb.py
────────────────────────────────────────────────────────────────
Unit Project 3 — Neo4j-backed Graph Knowledge Base for the
Family Relationships chatbot.

This module replaces the pytholog/Prolog KnowledgeBase used in
Unit Projects 1 & 2 with a Neo4j graph database. Relationship
words like "father", "cousin", "uncle" are NOT stored as facts —
they are computed on demand via Cypher graph traversal, exactly
the way `father(X,Y) :- parent(X,Y), male(X).` was computed by
Prolog inference in the earlier units.

Graph model
-----------
Nodes:   (:Person {name, gender, dob})   also labelled :Male / :Female
Edges:   (:Person)-[:PARENT_OF]->(:Person)
         (:Person)-[:MARRIED_TO]->(:Person)   (stored both directions)
         (:Person)-[:SIBLING_OF]->(:Person)   (stored both directions)
"""

import os
from neo4j import GraphDatabase


# ──────────────────────────────────────────────────────────────
# Cypher templates for every derived relation.
# Each query binds $person to Y and returns the set of X such
# that "relation(X, Y)" would have held true in the old Prolog KB.
# ──────────────────────────────────────────────────────────────
RELATION_QUERIES = {
    "father": """
        MATCH (x:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "mother": """
        MATCH (x:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "son": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(x:Person)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "daughter": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(x:Person)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "grandfather": """
        MATCH (x:Person)-[:PARENT_OF]->(:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "grandmother": """
        MATCH (x:Person)-[:PARENT_OF]->(:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "grandson": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(:Person)-[:PARENT_OF]->(x:Person)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "granddaughter": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(:Person)-[:PARENT_OF]->(x:Person)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "grandchild": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(:Person)-[:PARENT_OF]->(x:Person)
        RETURN DISTINCT x.name AS name""",

    "grandparent": """
        MATCH (x:Person)-[:PARENT_OF]->(:Person)-[:PARENT_OF]->(y:Person {name:$person})
        RETURN DISTINCT x.name AS name""",

    "brother": """
        MATCH (x:Person)-[:SIBLING_OF]->(y:Person {name:$person})
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "sister": """
        MATCH (x:Person)-[:SIBLING_OF]->(y:Person {name:$person})
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "uncle": """
        MATCH (z:Person)-[:PARENT_OF]->(y:Person {name:$person})
        MATCH (x:Person)-[:SIBLING_OF]->(z)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "aunt": """
        MATCH (z:Person)-[:PARENT_OF]->(y:Person {name:$person})
        MATCH (x:Person)-[:SIBLING_OF]->(z)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "nephew": """
        MATCH (z:Person)-[:SIBLING_OF]->(y:Person {name:$person})
        MATCH (z)-[:PARENT_OF]->(x:Person)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "niece": """
        MATCH (z:Person)-[:SIBLING_OF]->(y:Person {name:$person})
        MATCH (z)-[:PARENT_OF]->(x:Person)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "cousin": """
        MATCH (a:Person)-[:PARENT_OF]->(x:Person)
        MATCH (b:Person)-[:PARENT_OF]->(y:Person {name:$person})
        MATCH (a)-[:SIBLING_OF]->(b)
        WHERE x <> y
        RETURN DISTINCT x.name AS name""",

    "ancestor": """
        MATCH (x:Person)-[:PARENT_OF*1..]->(y:Person {name:$person})
        RETURN DISTINCT x.name AS name""",

    "descendant": """
        MATCH (y:Person {name:$person})-[:PARENT_OF*1..]->(x:Person)
        RETURN DISTINCT x.name AS name""",

    "spouse": """
        MATCH (x:Person)-[:MARRIED_TO]->(y:Person {name:$person})
        RETURN DISTINCT x.name AS name""",

    "husband": """
        MATCH (x:Person)-[:MARRIED_TO]->(y:Person {name:$person})
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "wife": """
        MATCH (x:Person)-[:MARRIED_TO]->(y:Person {name:$person})
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "paternal_grandfather": """
        MATCH (x:Person)-[:PARENT_OF]->(z:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Male AND z:Male
        RETURN DISTINCT x.name AS name""",

    "paternal_grandmother": """
        MATCH (x:Person)-[:PARENT_OF]->(z:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Female AND z:Male
        RETURN DISTINCT x.name AS name""",

    "maternal_grandfather": """
        MATCH (x:Person)-[:PARENT_OF]->(z:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Male AND z:Female
        RETURN DISTINCT x.name AS name""",

    "maternal_grandmother": """
        MATCH (x:Person)-[:PARENT_OF]->(z:Person)-[:PARENT_OF]->(y:Person {name:$person})
        WHERE x:Female AND z:Female
        RETURN DISTINCT x.name AS name""",

    "father_inlaw": """
        MATCH (y:Person {name:$person})-[:MARRIED_TO]->(z:Person)
        MATCH (x:Person)-[:PARENT_OF]->(z)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "mother_inlaw": """
        MATCH (y:Person {name:$person})-[:MARRIED_TO]->(z:Person)
        MATCH (x:Person)-[:PARENT_OF]->(z)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "brother_inlaw": """
        MATCH (y:Person {name:$person})-[:MARRIED_TO]->(z:Person)
        MATCH (x:Person)-[:SIBLING_OF]->(z)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "sister_inlaw": """
        MATCH (y:Person {name:$person})-[:MARRIED_TO]->(z:Person)
        MATCH (x:Person)-[:SIBLING_OF]->(z)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "son_inlaw": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(z:Person)
        WHERE z:Female
        MATCH (x:Person)-[:MARRIED_TO]->(z)
        WHERE x:Male
        RETURN DISTINCT x.name AS name""",

    "daughter_inlaw": """
        MATCH (y:Person {name:$person})-[:PARENT_OF]->(z:Person)
        WHERE z:Male
        MATCH (x:Person)-[:MARRIED_TO]->(z)
        WHERE x:Female
        RETURN DISTINCT x.name AS name""",

    "related": """
        MATCH (y:Person {name:$person})
        MATCH (x:Person)
        WHERE x <> y AND (
            (x)-[:PARENT_OF*1..]->(y) OR
            (y)-[:PARENT_OF*1..]->(x) OR
            (x)-[:SIBLING_OF]-(y)
        )
        RETURN DISTINCT x.name AS name""",
}


class GraphKB:
    """Thin wrapper around the Neo4j driver providing the same
    query surface the Prolog KnowledgeBase used to provide,
    plus graph analysis / traversal / inference extras."""

    def __init__(self, uri=None, user="neo4j", password=None, creds_file=None):
        if creds_file:
            uri, user, password = self._read_creds(creds_file)
        uri = uri or os.environ.get("NEO4J_URI")
        password = password or os.environ.get("NEO4J_PASSWORD")
        if not uri or not password:
            raise ValueError(
                "Neo4j URI/password not provided. Pass them directly, "
                "set NEO4J_URI / NEO4J_PASSWORD env vars, or pass creds_file=..."
            )
        self.driver = GraphDatabase.driver(uri, auth=(user, password))
        self.driver.verify_connectivity()

    @staticmethod
    def _read_creds(creds_file):
        creds = {}
        with open(creds_file) as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    creds[k.strip()] = v.strip()
        username = creds.get("NEO4J_USERNAME", "neo4j")
        return creds["NEO4J_URI"], username, creds["NEO4J_PASSWORD"]

    def close(self):
        self.driver.close()

    # ── 1 & 2. Natural-language knowledge acquisition/retrieval ──

    def query_relation(self, relation: str, person: str):
        """Return comma-joined names X such that relation(X, person)
        holds, computed live via Cypher graph traversal. Mirrors the
        old pytholog `query_kb(relation, person)` function signature."""
        relation = relation.strip().lower().replace(" ", "_")
        person = person.strip().lower()
        cypher = RELATION_QUERIES.get(relation)
        if not cypher:
            return None
        with self.driver.session() as session:
            result = session.run(cypher, person=person)
            names = [r["name"] for r in result]
        return ", ".join(names) if names else None

    def query_dob(self, person: str):
        person = person.strip().lower()
        with self.driver.session() as session:
            rec = session.run(
                "MATCH (p:Person {name:$name}) RETURN p.dob AS dob", name=person
            ).single()
        return rec["dob"] if rec else None

    def known_persons(self):
        with self.driver.session() as session:
            result = session.run("MATCH (p:Person) RETURN p.name AS name ORDER BY p.name")
            return [r["name"] for r in result]

    def person_exists(self, person: str) -> bool:
        person = person.strip().lower()
        with self.driver.session() as session:
            rec = session.run(
                "MATCH (p:Person {name:$name}) RETURN p LIMIT 1", name=person
            ).single()
        return rec is not None

    def add_fact(self, facttype: str, person1: str, person2: str = None):
        """Write a new fact into the graph from natural-language
        input (mirrors fact_writer.process_fact from Unit 2, but
        writes nodes/relationships instead of appending Prolog
        clauses to a .pl file)."""
        facttype = facttype.strip().lower()
        p1 = person1.strip().lower()
        p2 = person2.strip().lower() if person2 and person2 != "none" else None

        with self.driver.session() as session:
            if facttype == "parent":
                session.run(
                    "MERGE (a:Person {name:$p1}) "
                    "MERGE (b:Person {name:$p2}) "
                    "MERGE (a)-[:PARENT_OF]->(b)",
                    p1=p1, p2=p2,
                )
                return True, f"Got it. I will remember that {p1} is the parent of {p2}."

            if facttype == "married":
                session.run(
                    "MERGE (a:Person {name:$p1}) "
                    "MERGE (b:Person {name:$p2}) "
                    "MERGE (a)-[:MARRIED_TO]->(b) "
                    "MERGE (b)-[:MARRIED_TO]->(a)",
                    p1=p1, p2=p2,
                )
                return True, f"Got it. I will remember that {p1} is married to {p2}."

            if facttype == "sibling":
                session.run(
                    "MERGE (a:Person {name:$p1}) "
                    "MERGE (b:Person {name:$p2}) "
                    "MERGE (a)-[:SIBLING_OF]->(b) "
                    "MERGE (b)-[:SIBLING_OF]->(a)",
                    p1=p1, p2=p2,
                )
                return True, f"Got it. I will remember that {p1} and {p2} are siblings."

            if facttype in ("male", "female"):
                label = "Male" if facttype == "male" else "Female"
                other = "Female" if facttype == "male" else "Male"
                session.run(
                    f"MERGE (a:Person {{name:$p1}}) "
                    f"SET a.gender = $gender "
                    f"REMOVE a:{other} "
                    f"SET a:{label}",
                    p1=p1, gender=facttype,
                )
                return True, f"Got it. I will remember that {p1} is {facttype}."

            if facttype == "dob":
                session.run(
                    "MERGE (a:Person {name:$p1}) SET a.dob = $dob",
                    p1=p1, dob=int(p2),
                )
                return True, f"Got it. I will remember that {p1} was born in {p2}."

        return False, f"I don't know how to store a fact of type '{facttype}'."

    def person_profile(self, name: str) -> str:
        name = name.strip().lower()
        lines = [f"**{name.capitalize()}**"]
        dob = self.query_dob(name)
        if dob:
            lines.append(f"📅 Born: {dob}")
        for rel in ["father", "mother", "spouse", "brother", "sister",
                    "son", "daughter", "grandfather", "grandmother"]:
            ans = self.query_relation(rel, name)
            if ans:
                lines.append(f"• {rel.capitalize()}: {ans}")
        return "\n".join(lines)

    # ── 3. Graph-based analysis ──────────────────────────────────

    def graph_stats(self):
        """Node/label/relationship-type counts — 'analyze node
        labels, relationship types, properties, and graph structures.'"""
        with self.driver.session() as session:
            node_count = session.run("MATCH (p:Person) RETURN count(p) AS c").single()["c"]
            label_counts = session.run(
                "MATCH (p:Person) UNWIND labels(p) AS l "
                "RETURN l AS label, count(*) AS c ORDER BY c DESC"
            ).data()
            rel_counts = session.run(
                "MATCH ()-[r]->() RETURN type(r) AS rel_type, count(*) AS c ORDER BY c DESC"
            ).data()
            most_children = session.run(
                "MATCH (p:Person)-[:PARENT_OF]->(c:Person) "
                "RETURN p.name AS name, count(c) AS num_children "
                "ORDER BY num_children DESC LIMIT 3"
            ).data()
        return {
            "node_count": node_count,
            "label_counts": label_counts,
            "rel_counts": rel_counts,
            "most_children": most_children,
        }

    # ── 4. Graph traversal & reasoning: shortest relational path ──

    def relationship_path(self, person_a: str, person_b: str):
        """Shortest path between two people through any family
        relationship edge — demonstrates multi-hop graph traversal
        reasoning ('how is X related to Y')."""
        a, b = person_a.strip().lower(), person_b.strip().lower()
        cypher = """
            MATCH p = shortestPath(
                (x:Person {name:$a})-[:PARENT_OF|MARRIED_TO|SIBLING_OF*..6]-(y:Person {name:$b})
            )
            RETURN [n IN nodes(p) | n.name] AS names,
                   [r IN relationships(p) | type(r)] AS rels
        """
        with self.driver.session() as session:
            rec = session.run(cypher, a=a, b=b).single()
        if not rec:
            return None
        return rec["names"], rec["rels"]

    # ── 5. Inference and knowledge discovery ──────────────────────

    def mutual_connections(self, person_a: str, person_b: str):
        """Find people related to BOTH person_a and person_b
        (common ancestors / common relatives) — mutual-connection
        discovery."""
        a, b = person_a.strip().lower(), person_b.strip().lower()
        cypher = """
            MATCH (m:Person)
            WHERE m.name <> $a AND m.name <> $b
              AND ( (m)-[:PARENT_OF*1..]->(x:Person {name:$a})
                    OR (m)-[:SIBLING_OF]-(x1:Person {name:$a}) )
              AND ( (m)-[:PARENT_OF*1..]->(y:Person {name:$b})
                    OR (m)-[:SIBLING_OF]-(y1:Person {name:$b}) )
            RETURN DISTINCT m.name AS name
        """
        with self.driver.session() as session:
            result = session.run(cypher, a=a, b=b)
            return [r["name"] for r in result]

    def hidden_relationships(self):
        """Discover cousin pairs implied by the graph structure that
        are NOT stored as direct edges (i.e. relationships that only
        exist because of multi-hop inference, not raw data entry).
        This is the 'hidden relationships' discovery requirement."""
        cypher = """
            MATCH (a:Person)-[:PARENT_OF]->(x:Person),
                  (b:Person)-[:PARENT_OF]->(y:Person),
                  (a)-[:SIBLING_OF]->(b)
            WHERE x <> y AND x.name < y.name
            RETURN DISTINCT x.name AS person1, y.name AS person2
            ORDER BY person1, person2
        """
        with self.driver.session() as session:
            return session.run(cypher).data()

    def recommend_missing_links(self):
        """Recommendation engine: people who share both parents but
        have no SIBLING_OF edge yet (data-quality gap the graph can
        surface and suggest fixing) — 'recommendations' requirement."""
        cypher = """
            MATCH (p:Person)-[:PARENT_OF]->(a:Person),
                  (p)-[:PARENT_OF]->(b:Person)
            WHERE a.name < b.name
              AND NOT (a)-[:SIBLING_OF]-(b)
            RETURN DISTINCT a.name AS person1, b.name AS person2
        """
        with self.driver.session() as session:
            return session.run(cypher).data()
