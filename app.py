import os
import re
import streamlit as st
import aiml

from graph_kb import GraphKB

st.set_page_config(page_title="Family Graph KRR Chatbot", page_icon="👨‍👩‍👧‍👦", layout="centered")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ── Neo4j connection settings ─────────────────────────────────
# Preferred: put NEO4J_URI / NEO4J_PASSWORD in Streamlit secrets
# or environment variables. Falls back to a local creds .txt file
# for the format used during development (see test_connection.py).
NEO4J_CREDS_FILE = os.environ.get("NEO4J_CREDS_FILE")  # optional


# ── Load AIML bot (same patterns as Unit 2 — unchanged) ───────
@st.cache_resource
def load_bot():
    bot = aiml.Kernel()
    bot.learn(os.path.join(BASE_DIR, "chat.aiml"))
    bot.learn(os.path.join(BASE_DIR, "fact_input.aiml"))
    return bot


# ── Connect to Neo4j graph KB (replaces pytholog KnowledgeBase) ─
@st.cache_resource
def load_kb():
    if NEO4J_CREDS_FILE:
        return GraphKB(creds_file=NEO4J_CREDS_FILE)
    return GraphKB(
        uri=st.secrets.get("NEO4J_URI", os.environ.get("NEO4J_URI")),
        password=st.secrets.get("NEO4J_PASSWORD", os.environ.get("NEO4J_PASSWORD")),
    )


bot = load_bot()
kb = load_kb()

PERSON_ROLES = {
    "akbar": "Grandfather (paternal)", "zainab": "Grandmother (paternal)",
    "haider": "Father of Ali & Hina", "sara": "Mother of Ali & Hina",
    "tariq": "Father of Bilal & Zara", "nadia": "Mother of Bilal & Zara, sister of Haider",
    "ali": "Father of Laiba & Umar", "hina": "Sister of Ali",
    "bilal": "Son of Tariq & Nadia", "zara": "Daughter of Tariq & Nadia",
    "laiba": "Daughter of Ali", "umar": "Son of Ali",
}

ALIASES = {
    "dad": "father", "papa": "father", "baba": "father",
    "mom": "mother", "mama": "mother", "ammi": "mother", "mum": "mother",
    "grandpa": "grandfather", "nana": "grandfather", "dada": "grandfather",
    "grandma": "grandmother", "nani": "grandmother", "dadi": "grandmother",
    "bro": "brother", "sis": "sister",
    "paternal grandfather": "paternal_grandfather",
    "paternal grandmother": "paternal_grandmother",
    "maternal grandfather": "maternal_grandfather",
    "maternal grandmother": "maternal_grandmother",
    "father in law": "father_inlaw", "father-in-law": "father_inlaw",
    "mother in law": "mother_inlaw", "mother-in-law": "mother_inlaw",
    "brother in law": "brother_inlaw", "brother-in-law": "brother_inlaw",
    "sister in law": "sister_inlaw", "sister-in-law": "sister_inlaw",
}


def normalize(text: str) -> str:
    text = text.replace('"', "").replace("'", "").strip().lower()
    for phrase, replacement in sorted(ALIASES.items(), key=lambda x: -len(x[0])):
        text = text.replace(phrase, replacement)
    return text


def _profile_text(name: str) -> str:
    name = name.strip().lower()
    header = f"**{name.capitalize()}**"
    role = PERSON_ROLES.get(name)
    body_lines = [header]
    if role:
        body_lines.append(f"*{role}*")
    dob = kb.query_dob(name)
    if dob:
        body_lines.append(f"📅 Born: {dob}")
    for rel in ["father", "mother", "spouse", "brother", "sister",
                "son", "daughter", "grandfather", "grandmother"]:
        ans = kb.query_relation(rel, name)
        if ans:
            body_lines.append(f"• {rel.capitalize()}: {ans}")
    return "\n".join(body_lines)


# ── Main response handler (chat + fact acquisition) ────────────
def get_response(user_input: str) -> str:
    normalized = normalize(user_input)

    # ── Fact statement? ("akbar is the parent of haider") ──
    bot.respond(normalized)
    facttype = bot.getPredicate("facttype")
    person1 = bot.getPredicate("person1")
    person2 = bot.getPredicate("person2")

    if facttype and person1:
        success, message = kb.add_fact(facttype, person1, person2)
        bot.setPredicate("facttype", "")
        bot.setPredicate("person1", "")
        bot.setPredicate("person2", "")
        return message

    # ── "who is X" ──
    m = re.match(r"^who is (\w+)$", normalized.strip())
    if m:
        name = m.group(1)
        if kb.person_exists(name):
            return _profile_text(name)
        return f"❓ I don't know who '{name}' is. Known members: {', '.join(kb.known_persons())}."

    # ── "tell me about X" ──
    m = re.match(r"^(?:tell me about|info(?:rmation)? (?:about|on)|describe) (\w+)$", normalized.strip())
    if m:
        name = m.group(1)
        if kb.person_exists(name):
            return _profile_text(name)
        return f"❓ I don't have info on '{name}'."

    # ── "how is X related to Y" — multi-hop traversal reasoning ──
    m = re.match(r"^how is (\w+) related to (\w+)$", normalized.strip())
    if m:
        p1, p2 = m.group(1), m.group(2)
        if kb.person_exists(p1) and kb.person_exists(p2):
            path = kb.relationship_path(p1, p2)
            if path:
                names, rels = path
                hops = " → ".join(f"{n} --{r}--> " for n, r in zip(names, rels + [""]))
                return f"Shortest relationship path: {' -> '.join(names)} (via {', '.join(rels)})"
            return f"No relationship path found between {p1} and {p2}."

    # ── "list all X of Y" / "what are the X of Y" ──
    m = re.match(r"^(?:list all |what are the |who are the )?(\w+) of (\w+)$", normalized.strip())
    if m:
        relation, person = m.group(1), m.group(2)
        if kb.person_exists(person):
            ans = kb.query_relation(relation, person)
            if ans:
                return f"The {relation} of {person.capitalize()} is/are: **{ans}**."
            return f"No {relation} found for {person.capitalize()} in the family graph."

    # ── AIML flow: "who is the RELATION of PERSON" ──
    bot.respond(normalized)
    person1 = bot.getPredicate("p1")
    relation = bot.getPredicate("rel")
    if person1 and relation:
        answer = kb.query_relation(relation, person1)
        bot.setPredicate("p2", answer if answer else f"unknown — '{relation}' not found for '{person1}'")
        reply = bot.respond(normalized)
        if reply:
            return reply

    return (
        "❓ I didn't understand that. Try:\n"
        "- *who is the father of ali*\n"
        "- *who is umar*\n"
        "- *grandfather of laiba*\n"
        "- *cousin of hina*\n"
        "- *how is bilal related to akbar*\n"
        "- *akbar is the parent of haider* (to teach a new fact)"
    )


# ── UI ───────────────────────────────────────────────────────
st.title("👨‍👩‍👧‍👦 Family Graph Knowledge Base Chatbot")
st.caption("Unit Project 3 — AIML + Neo4j graph-based reasoning")

tab_chat, tab_analysis, tab_traversal, tab_discovery = st.tabs(
    ["💬 Chat", "📊 Graph Analysis", "🧭 Traversal Reasoning", "🔍 Inference & Discovery"]
)

# ── TAB 1: Chat ──────────────────────────────────────────────
with tab_chat:
    with st.expander("📊 Family Members"):
        st.markdown("""
| Person | Role |
|--------|------|
| Akbar  | Grandfather (paternal) |
| Zainab | Grandmother (paternal) |
| Haider | Father of Ali & Hina |
| Sara   | Mother of Ali & Hina |
| Tariq  | Father of Bilal & Zara |
| Nadia  | Mother of Bilal & Zara, Sister of Haider |
| Ali    | Father of Laiba & Umar |
| Hina   | Sister of Ali |
| Bilal  | Son of Tariq & Nadia |
| Zara   | Daughter of Tariq & Nadia |
| Laiba  | Daughter of Ali |
| Umar   | Son of Ali |
""")

    with st.expander("💡 Example Questions"):
        st.markdown("""
**Ask questions:**
- who is umar
- who is the father of ali
- mother of hina
- grandfather of laiba
- uncle of bilal
- cousin of hina
- how is bilal related to akbar

**Teach new facts:**
- akbar is the parent of haider
- akbar is male
- akbar is married to zainab
- umar was born in 2024
""")

    if "messages" not in st.session_state:
        st.session_state.messages = [
            {"role": "assistant", "content": "Hello! Ask me about family relationships, or teach me a new fact like *akbar is the parent of haider*."}
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if prompt := st.chat_input("Ask a family question or teach me a fact..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        response = get_response(prompt)
        st.session_state.messages.append({"role": "assistant", "content": response})
        with st.chat_message("assistant"):
            st.markdown(response)

# ── TAB 2: Graph Analysis ────────────────────────────────────
with tab_analysis:
    st.subheader("Graph structure analysis")
    st.caption("Analyzes node labels, relationship types, properties, and structure.")
    if st.button("Run analysis", key="analysis_btn"):
        stats = kb.graph_stats()
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Person nodes", stats["node_count"])
            st.write("**Label counts**")
            st.table(stats["label_counts"])
        with col2:
            st.write("**Relationship type counts**")
            st.table(stats["rel_counts"])
        st.write("**Most children (top 3)**")
        st.table(stats["most_children"])

# ── TAB 3: Traversal Reasoning ────────────────────────────────
with tab_traversal:
    st.subheader("Graph traversal reasoning")
    st.caption("Find the shortest relational path between any two people.")
    persons = kb.known_persons()
    c1, c2 = st.columns(2)
    p1 = c1.selectbox("Person A", persons, key="trav_a")
    p2 = c2.selectbox("Person B", persons, index=min(1, len(persons) - 1), key="trav_b")
    if st.button("Find path"):
        path = kb.relationship_path(p1, p2)
        if path:
            names, rels = path
            st.success(" → ".join(names))
            st.write("Relationship types traversed:", ", ".join(rels))
        else:
            st.warning("No path found.")

# ── TAB 4: Inference & Discovery ──────────────────────────────
with tab_discovery:
    st.subheader("Inference and knowledge discovery")

    st.markdown("**Mutual connections** — people related to both A and B")
    persons = kb.known_persons()
    c1, c2 = st.columns(2)
    ma = c1.selectbox("Person A", persons, key="mut_a")
    mb = c2.selectbox("Person B", persons, index=min(1, len(persons) - 1), key="mut_b")
    if st.button("Find mutual connections"):
        results = kb.mutual_connections(ma, mb)
        st.write(results if results else "No mutual connections found.")

    st.divider()
    st.markdown("**Hidden relationships** — cousin pairs implied by multi-hop structure, not stored directly")
    if st.button("Discover hidden relationships"):
        hidden = kb.hidden_relationships()
        st.table(hidden if hidden else [{"info": "none found"}])

    st.divider()
    st.markdown("**Recommendations** — siblings sharing both parents with no SIBLING_OF edge yet")
    if st.button("Get recommendations"):
        recs = kb.recommend_missing_links()
        st.table(recs if recs else [{"info": "no gaps found"}])
