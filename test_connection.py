"""
test_connection.py
────────────────────────────────────────────────────────────────
Quick sanity check that your AuraDB credentials work before
running graph_setup.py or launching app.py.

Usage:
    python test_connection.py "C:\\Users\\hp\\Downloads\\Neo4j-81d478da-Created-2026-06-20.txt"
"""

import sys
from neo4j import GraphDatabase

CREDS_FILE = sys.argv[1] if len(sys.argv) > 1 else \
    r"C:\Users\hp\Downloads\Neo4j-81d478da-Created-2026-06-20.txt"

with open(CREDS_FILE) as f:
    content = f.read()

creds = {}
for line in content.splitlines():
    if "=" in line and not line.startswith("#"):
        key, value = line.split("=", 1)
        creds[key.strip()] = value.strip()

URI = creds["NEO4J_URI"]
USERNAME = creds.get("NEO4J_USERNAME", "neo4j")
PASSWORD = creds["NEO4J_PASSWORD"]

print("URI:", URI)
print("Username:", USERNAME)
print("Password length:", len(PASSWORD))

driver = GraphDatabase.driver(URI, auth=(USERNAME, PASSWORD))
driver.verify_connectivity()
print("✅ Connection successful!")
driver.close()
