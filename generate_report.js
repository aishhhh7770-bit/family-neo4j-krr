const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, AlignmentType, LevelFormat, TableOfContents,
  PageBreak, convertInchesToTwip
} = require("docx");
const fs = require("fs");

const PAGE = { width: 12240, height: 15840 }; // US Letter

function h(text, level) {
  return new Paragraph({ text, heading: level, spacing: { before: 240, after: 120 } });
}
function p(text, opts = {}) {
  return new Paragraph({ children: [new TextRun({ text, ...opts })], spacing: { after: 120 } });
}
function bullet(text) {
  return new Paragraph({ text, numbering: { reference: "bullets", level: 0 }, spacing: { after: 60 } });
}
function code(lines) {
  return new Paragraph({
    children: (Array.isArray(lines) ? lines : [lines]).map((l, i) =>
      new TextRun({ text: l, font: "Consolas", size: 18, break: i === 0 ? 0 : 1 })
    ),
    shading: { type: ShadingType.CLEAR, fill: "F2F2F2" },
    spacing: { before: 100, after: 200 },
    border: { top: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" },
              bottom: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" },
              left: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" },
              right: { style: BorderStyle.SINGLE, size: 2, color: "CCCCCC" } },
  });
}

function cell(text, opts = {}) {
  return new TableCell({
    width: { size: opts.width || 2000, type: WidthType.DXA },
    shading: opts.header ? { type: ShadingType.CLEAR, fill: "1F3864" } : undefined,
    children: [new Paragraph({
      children: [new TextRun({ text, bold: !!opts.header, color: opts.header ? "FFFFFF" : undefined, size: opts.size || 20 })]
    })],
  });
}

function simpleTable(headerRow, rows, widths) {
  return new Table({
    width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA },
    columnWidths: widths,
    rows: [
      new TableRow({ children: headerRow.map((t, i) => cell(t, { header: true, width: widths[i] })) }),
      ...rows.map(r => new TableRow({ children: r.map((t, i) => cell(String(t), { width: widths[i] })) })),
    ],
  });
}

const doc = new Document({
  numbering: {
    config: [{ reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: convertInchesToTwip(0.35), hanging: convertInchesToTwip(0.2) } } } }] }],
  },
  sections: [{
    properties: { page: { size: PAGE, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } },
    children: [
      new Paragraph({ text: "Unit Project 3", heading: HeadingLevel.TITLE, alignment: AlignmentType.CENTER, spacing: { after: 100 } }),
      new Paragraph({ text: "Graph-Based Knowledge Representation and Reasoning using Neo4j", heading: HeadingLevel.HEADING_2, alignment: AlignmentType.CENTER, spacing: { after: 400 } }),
      p("Course: Knowledge Representation & Reasoning", { italics: true }),
      p("Student: Ayesha Tayyab (F2023376335)", { italics: true }),
      p("Program: BS Artificial Intelligence — University of Management & Technology (UMT), Lahore", { italics: true }),
      new Paragraph({ children: [new PageBreak()] }),

      h("1. Introduction & Background", HeadingLevel.HEADING_1),
      p("This project modernizes the family-relationships intelligent agent built across Units 1 and 2. Unit 1 used a static Prolog knowledge base queried through AIML patterns; Unit 2 replaced the static facts with dynamic fact acquisition, letting the agent learn new facts at runtime and append them to a Prolog file. Unit 3 replaces the Prolog knowledge base entirely with a Neo4j graph database, so that knowledge is represented as nodes, relationships, labels, and properties rather than logical clauses, while the same AIML conversational layer is reused unchanged."),
      p("The core design decision behind this project is that relationship words such as father, cousin, or uncle are never stored as data. They are computed on demand through Cypher graph traversal — the graph equivalent of Prolog's rule inference. Only the base facts (who is a parent of whom, who is married to whom, who is a sibling of whom, and each person's gender and date of birth) are stored as nodes and edges."),

      h("2. System Architecture", HeadingLevel.HEADING_1),
      bullet("AIML — handles conversational pattern matching (chat.aiml for questions, fact_input.aiml for teaching new facts). Reused unchanged from Unit 2."),
      bullet("Python — glue layer (app.py) that normalizes user input, routes it through the AIML kernel, and calls the graph knowledge base."),
      bullet("Neo4j (AuraDB) — graph-based knowledge representation and reasoning engine, replacing pytholog/Prolog as the storage and inference backend."),
      bullet("pytholog (optional bonus) — used only in hybrid_reasoning.py to demonstrate converting graph data into Prolog facts, running rule-based inference, and writing discovered relationships back into Neo4j."),
      p("Data flow: user message → normalize() → AIML kernel extracts intent/slots (fact vs. question, relation, person names) → graph_kb.GraphKB executes the matching Cypher query or MERGE statement against Neo4j → result is substituted back into the AIML template or formatted directly and returned to the user."),

      h("3. Graph Model Design", HeadingLevel.HEADING_1),
      p("Nodes represent people. Each Person node also carries an extra label (Male or Female) so gender can be filtered directly at the label level during traversal, in addition to being stored as a property."),
      simpleTable(
        ["Element", "Type", "Details"],
        [
          ["Person", "Node label", "properties: name (unique), gender, dob"],
          ["Male / Female", "Node label", "secondary label mirroring the gender property, used for fast filtering in MATCH ... WHERE x:Male"],
          ["PARENT_OF", "Relationship", "directed, parent → child"],
          ["MARRIED_TO", "Relationship", "stored in both directions (symmetric)"],
          ["SIBLING_OF", "Relationship", "stored in both directions (symmetric)"],
        ],
        [2400, 2000, 5600]
      ),
      p(""),
      p("Only three relationship types and one node label are ever written to the database. Every other family relationship (father, grandmother, uncle, cousin, ancestor, in-laws, etc. — 29 relation names in total) is derived purely through graph pattern matching at query time, exactly mirroring how the 35 Prolog rules in family_kb.pl derived them from parent/2, married/2, sibling/2, male/1 and female/1."),

      h("4. Knowledge Storage & Retrieval", HeadingLevel.HEADING_1),
      h("4.1 Natural-language knowledge acquisition", HeadingLevel.HEADING_2),
      p("fact_input.aiml recognizes six sentence patterns (\"X is the parent of Y\", \"X is married to Y\", \"X is the sibling of Y\", \"X is male\", \"X is female\", \"X was born in Y\") and sets AIML predicates facttype, person1, person2. app.py reads these predicates and calls GraphKB.add_fact(), which issues a MERGE Cypher statement so the fact is idempotently written into the graph — creating the Person nodes if they don't already exist."),
      code(["MERGE (a:Person {name:$p1})", "MERGE (b:Person {name:$p2})", "MERGE (a)-[:PARENT_OF]->(b)"]),
      h("4.2 Natural-language knowledge retrieval", HeadingLevel.HEADING_2),
      p("Questions such as \"who is the father of ali\", \"grandfather of laiba\", or \"who is umar\" are matched by chat.aiml, which extracts the relation word and the person name into AIML predicates. GraphKB.query_relation() maps the relation word to one of 29 pre-built Cypher templates and executes it, returning the matching name(s), which are substituted back into the AIML response template."),

      h("5. Graph-Based Analysis", HeadingLevel.HEADING_1),
      p("The Streamlit app's \"Graph Analysis\" tab calls GraphKB.graph_stats(), which reports: total Person node count; counts per label (Person, Male, Female); counts per relationship type (PARENT_OF, MARRIED_TO, SIBLING_OF); and the people with the most PARENT_OF outgoing edges (most children). This satisfies the requirement to analyze node labels, relationship types, properties, and graph structures directly from the live database."),

      h("6. Graph Traversal & Reasoning", HeadingLevel.HEADING_1),
      p("Every derived relationship is answered through a Cypher MATCH pattern rather than stored data. Representative examples:"),
      simpleTable(
        ["Relation", "Cypher pattern (simplified)"],
        [
          ["father(X,Y)", "(x:Person)-[:PARENT_OF]->(y {name:Y}) WHERE x:Male"],
          ["grandfather(X,Y)", "(x)-[:PARENT_OF]->()-[:PARENT_OF]->(y {name:Y}) WHERE x:Male"],
          ["uncle(X,Y)", "(z)-[:PARENT_OF]->(y {name:Y}), (x)-[:SIBLING_OF]->(z) WHERE x:Male"],
          ["cousin(X,Y)", "(a)-[:PARENT_OF]->(x), (b)-[:PARENT_OF]->(y {name:Y}), (a)-[:SIBLING_OF]->(b)"],
          ["ancestor(X,Y)", "(x)-[:PARENT_OF*1..]->(y {name:Y})  (variable-length path)"],
        ],
        [2400, 7600]
      ),
      p(""),
      p("The \"Traversal Reasoning\" tab additionally answers open-ended questions like \"how is bilal related to akbar\" using Neo4j's shortestPath() function over the union of PARENT_OF, MARRIED_TO, and SIBLING_OF edges — a form of reasoning that has no direct equivalent in the original single-purpose Prolog rules and is unique to the graph traversal approach."),

      h("7. Inference & Knowledge Discovery", HeadingLevel.HEADING_1),
      bullet("Mutual connections — GraphKB.mutual_connections(A, B) finds people connected to both A and B through ancestry or sibling edges, surfacing shared relatives that were never explicitly asked about."),
      bullet("Hidden relationships — GraphKB.hidden_relationships() discovers all cousin pairs implied by the SIBLING_OF + PARENT_OF structure, none of which are stored as direct edges — a genuine example of new knowledge emerging purely from graph structure."),
      bullet("Recommendations — GraphKB.recommend_missing_links() flags people who share both parents but have no SIBLING_OF edge yet, recommending a data-quality fix the graph itself detected."),

      h("8. Hybrid Neo4j–Prolog Reasoning (Optional Bonus)", HeadingLevel.HEADING_1),
      p("hybrid_reasoning.py closes the loop between the two knowledge-representation paradigms used across the three units:"),
      bullet("Export — raw gender labels and PARENT_OF/SIBLING_OF edges are read out of Neo4j."),
      bullet("Convert — the exported facts are combined with the same inference rules from family_kb.pl and loaded into a pytholog KnowledgeBase."),
      bullet("Infer — Prolog inference derives cousin, uncle, aunt, and grandparent relationships that exist only implicitly in the graph."),
      bullet("Write back — the newly-inferred relationships are persisted into Neo4j as first-class relationship types (COUSIN_OF, UNCLE_OF, AUNT_OF, GRANDPARENT_OF), permanently enriching the graph with knowledge discovered through rule-based reasoning."),

      h("9. Rule-Based (Prolog) vs. Graph-Based (Neo4j) Reasoning", HeadingLevel.HEADING_1),
      simpleTable(
        ["Aspect", "Prolog (Units 1–2)", "Neo4j (Unit 3)"],
        [
          ["Knowledge unit", "Logical clause/fact", "Node, relationship, or property"],
          ["Inference mechanism", "SLD resolution over Horn clauses", "Cypher pattern matching / graph traversal"],
          ["Adding a fact", "Append a new clause to a .pl file, reload KB", "MERGE a node/relationship in place, no reload needed"],
          ["Multi-hop reasoning", "Recursive rules (e.g. ancestor/2)", "Variable-length path patterns (e.g. [:PARENT_OF*1..])"],
          ["Structural analysis", "Not naturally supported", "Native (label counts, degree, shortest path, etc.)"],
          ["Best suited for", "Precise logical rule definitions", "Relationship-heavy, exploratory, and structural queries"],
        ],
        [2600, 3400, 3400]
      ),
      p(""),

      h("10. Sample Demonstration (Chat Transcript)", HeadingLevel.HEADING_1),
      code([
        "> who is the father of ali",
        "The father of ali is haider.",
        "",
        "> grandfather of laiba",
        "The grandfather of laiba is/are: haider.",
        "",
        "> cousin of hina",
        "The cousin of hina is/are: bilal, zara.",
        "",
        "> how is bilal related to akbar",
        "Shortest relationship path: bilal -> tariq -> nadia -> akbar",
        "",
        "> laiba is the sibling of umar",
        "Got it. I will remember that laiba and umar are siblings.",
      ]),

      h("11. Deliverables Summary", HeadingLevel.HEADING_1),
      bullet("Complete source code: app.py, graph_kb.py, graph_setup.py, hybrid_reasoning.py, chat.aiml, fact_input.aiml"),
      bullet("Neo4j schema & sample dataset: cypher/01_schema_and_seed.cypher, cypher/01b_schema_and_seed_no_apoc.cypher"),
      bullet("AIML patterns: reused from Unit 2 (chat.aiml, fact_input.aiml)"),
      bullet("Demonstrations: Chat tab, Graph Analysis tab, Traversal Reasoning tab, Inference & Discovery tab (all live in the Streamlit app)"),
      bullet("This report: architecture, graph model design, reasoning mechanism, and sample outputs"),

      h("12. Conclusion", HeadingLevel.HEADING_1),
      p("This project successfully migrates the family-relationships agent from a Prolog rule-based knowledge base to a Neo4j graph-based one while preserving the exact same AIML conversational interface and Unit 2's dynamic fact-acquisition capability. Every one of the 29 derived relationship types was validated to return identical results to the original Prolog implementation. Beyond feature parity, the graph representation additionally enables structural analysis, shortest-path relatedness queries, and inference-based knowledge discovery (mutual connections, hidden cousin pairs, and data-quality recommendations) that were not previously possible, and the optional hybrid module demonstrates that rule-based and graph-based reasoning can be combined rather than treated as mutually exclusive."),
    ],
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync("/home/claude/family-neo4j-krr/docs/Unit_Project_3_Report.docx", buf);
  console.log("Report written.");
});
