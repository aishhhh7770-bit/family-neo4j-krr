# Unit Project 3 — Graph-Based KRR using Neo4j

Family relationships chatbot, migrated from Prolog (Units 1–2) to a Neo4j
graph database, with the same AIML conversational layer.

## Files

| File | Purpose |
|---|---|
| `app.py` | Streamlit app — chat + graph analysis + traversal + inference tabs |
| `graph_kb.py` | `GraphKB` class — all Cypher queries (retrieval, fact writing, analysis, inference) |
| `graph_setup.py` | One-time script to load the seed dataset into AuraDB |
| `hybrid_reasoning.py` | Optional bonus: Neo4j → Prolog → Neo4j inference loop |
| `chat.aiml` / `fact_input.aiml` | AIML patterns, reused unchanged from Unit 2 |
| `test_connection.py` | Quick AuraDB credential/connectivity check |
| `cypher/01_schema_and_seed.cypher` | Reference schema (APOC version) |
| `cypher/01b_schema_and_seed_no_apoc.cypher` | Same, no APOC dependency (what `graph_setup.py` runs) |
| `docs/Unit_Project_3_Report.docx` | Full project report |

## Setup

```bash
pip install -r requirements.txt
```

Set your AuraDB credentials one of three ways:

1. Environment variables: `NEO4J_URI`, `NEO4J_PASSWORD`
2. `.env` file based on `.env.example`
3. Point `NEO4J_CREDS_FILE` at your downloaded Aura credentials `.txt`

## Run

```bash
# 1. Verify connectivity
python test_connection.py "path/to/Neo4j-....txt"

# 2. Load schema + seed data (safe to re-run, wipes and reloads)
python graph_setup.py --creds "path/to/Neo4j-....txt"

# 3. Launch the chatbot
streamlit run app.py

# 4. (Optional bonus) run hybrid Prolog<->Neo4j inference
python hybrid_reasoning.py --creds "path/to/Neo4j-....txt"       # dry run, prints only
python hybrid_reasoning.py --creds "path/to/Neo4j-....txt" --write  # persists inferred edges
```

## Try asking

- `who is the father of ali`
- `grandfather of laiba`
- `cousin of hina`
- `how is bilal related to akbar`
- `akbar is the parent of haider` (teaches a new fact)
