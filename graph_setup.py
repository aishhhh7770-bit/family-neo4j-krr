"""
graph_setup.py
────────────────────────────────────────────────────────────────
Run this once to (re)create the schema + seed dataset in your
Neo4j AuraDB instance (FamilyDB). Safe to re-run: it wipes
existing :Person nodes first.

Usage:
    python graph_setup.py --creds "C:\\path\\to\\Neo4j-....txt"
    # or, if NEO4J_URI / NEO4J_PASSWORD env vars are set:
    python graph_setup.py
"""

import argparse
from graph_kb import GraphKB

STATEMENTS = [
    # constraint
    "CREATE CONSTRAINT person_name_unique IF NOT EXISTS "
    "FOR (p:Person) REQUIRE p.name IS UNIQUE",

    # wipe
    "MATCH (n:Person) DETACH DELETE n",

    # male persons
    """UNWIND [
        {name:'akbar',  dob:1950}, {name:'haider', dob:1975},
        {name:'tariq',  dob:1972}, {name:'ali',    dob:2000},
        {name:'bilal',  dob:2001}, {name:'umar',   dob:2024}
    ] AS row
    CREATE (p:Person:Male {name: row.name, gender: 'male', dob: row.dob})""",

    # female persons
    """UNWIND [
        {name:'zainab', dob:1953}, {name:'sara',   dob:1978},
        {name:'nadia',  dob:1977}, {name:'hina',   dob:2003},
        {name:'zara',   dob:2005}, {name:'laiba',  dob:2022}
    ] AS row
    CREATE (p:Person:Female {name: row.name, gender: 'female', dob: row.dob})""",

    # parent_of
    """UNWIND [
        ['akbar','haider'], ['akbar','nadia'],
        ['zainab','haider'], ['zainab','nadia'],
        ['haider','ali'], ['haider','hina'],
        ['sara','ali'], ['sara','hina'],
        ['tariq','bilal'], ['tariq','zara'],
        ['nadia','bilal'], ['nadia','zara'],
        ['ali','laiba'], ['ali','umar']
    ] AS pair
    MATCH (parent:Person {name: pair[0]}), (child:Person {name: pair[1]})
    MERGE (parent)-[:PARENT_OF]->(child)""",

    # married_to
    """UNWIND [
        ['akbar','zainab'], ['haider','sara'], ['tariq','nadia']
    ] AS pair
    MATCH (a:Person {name: pair[0]}), (b:Person {name: pair[1]})
    MERGE (a)-[:MARRIED_TO]->(b)
    MERGE (b)-[:MARRIED_TO]->(a)""",

    # sibling_of
    """UNWIND [
        ['haider','nadia'], ['ali','hina'], ['bilal','zara']
    ] AS pair
    MATCH (a:Person {name: pair[0]}), (b:Person {name: pair[1]})
    MERGE (a)-[:SIBLING_OF]->(b)
    MERGE (b)-[:SIBLING_OF]->(a)""",
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--creds", help="Path to Neo4j Aura credentials .txt file", default=None)
    args = parser.parse_args()

    kb = GraphKB(creds_file=args.creds) if args.creds else GraphKB()
    with kb.driver.session() as session:
        for i, stmt in enumerate(STATEMENTS, start=1):
            print(f"[{i}/{len(STATEMENTS)}] running statement...")
            session.run(stmt)
    print("✅ Schema + seed dataset loaded into Neo4j.")
    print("People in graph:", kb.known_persons())
    kb.close()


if __name__ == "__main__":
    main()
