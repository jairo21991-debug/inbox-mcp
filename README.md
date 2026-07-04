# inbox-mcp

**An [MCP](https://modelcontextprotocol.io) server that gives an LLM agent read access to a CRM-style inbox** — search contacts, read conversations, and run full-text retrieval over messages, so the agent answers *grounded in what was actually said* instead of hallucinating.

It generalizes a pattern I built and run in production: an agent orchestrator with a multi-domain tool catalog over a real multi-tenant support/CRM inbox. The data here is fully synthetic, but the shape — contacts → conversations → messages, with retrieval as the core primitive — is the real thing.

> Built with Python 3.11 and the official [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) (`mcp` 1.28). Runs over stdio; plugs into Claude Desktop, Cursor, or any MCP client.

![inbox-mcp demo — an agent answering questions by calling the tools](demo.gif)

<sub>The tool calls above are real (run `python demo.py`); the *Agent* lines are what an LLM synthesizes from the results.</sub>

---

## Why this exists

The failure mode of "chat with your data" agents isn't the model — it's **retrieval**. If the agent can't reliably find the right conversation, a bigger model just hallucinates more confidently. So this server treats retrieval as a first-class, *measurable* concern: the search tool is BM25-ranked, and the repo ships an **eval harness** that scores retrieval quality and can gate CI.

## What the agent can do

Ask a client-facing question in natural language; the agent composes the tools:

```
User: "Did we ever refund Devon, and what for?"

  → search_contacts("Devon")            ⇒ devonc  (Harbor Freight Co)
  → list_conversations(contact_id=2)    ⇒ "Refund for duplicate charge" (resolved)
  → get_conversation(2)                 ⇒ full thread

Agent: "Yes — Devon Clarke was charged twice in April. On Apr 3 we issued a
        full $49 refund for the duplicate; he confirmed he saw it pending."
```

Or search across the whole inbox:

```
User: "Which customers asked about EU data residency or compliance?"

  → search_messages("EU data residency compliance")
    ⇒ [Chen Wei] "…which region is customer data stored in, and do you offer
       EU-only [data] [residency]?"  (conversation 9, BM25 top hit)
```

## Tools

| Tool | What it does |
|------|--------------|
| `search_contacts(query, limit)` | Resolve a person by name / handle / company |
| `get_contact(contact_id)` | Contact details + conversation count |
| `list_conversations(contact_id, status?)` | A contact's threads, newest first |
| `get_conversation(conversation_id, limit)` | Full thread, chronological — **the retrieval step** |
| `search_messages(query, limit)` | **BM25 full-text search across every message**, with cited snippets |
| `inbox_stats()` | Counts by status |

Plus a resource: `inbox://contact/{id}`.

## Retrieval & evals

`search_messages` runs against a SQLite **FTS5** index, ranked by **BM25**. Queries are tokenized into prefix-matched terms (`"refund"* OR "duplicate"*`) for recall, then ranked for precision.

Most LLM tools ship with *no* evaluation. This one has a labeled set ([`evals/cases.jsonl`](evals/cases.jsonl)) — a query plus the conversation(s) a good search should surface — and a harness that reports conversation-level **Hit@k**, **Recall@k** and **MRR**, exiting non-zero below a threshold so it can gate CI:

```
$ python -m evals.run_evals --k 5

  Retrieval evals — k=5, 11 cases
  ----------------------------------------------------------
  ✓  rr=1.00  got=[2]     want=[2]   · refund for a duplicate charge
  ✓  rr=1.00  got=[1]     want=[1]   · enterprise pricing and annual discount
  ...
  ----------------------------------------------------------
  Hit@5: 1.000   Recall@5: 1.000   MRR: 1.000

  PASS
```

## Quickstart

```bash
git clone https://github.com/jairo21991-debug/inbox-mcp.git
cd inbox-mcp

python3.11 -m venv .venv && source .venv/bin/activate   # needs Python ≥ 3.10
pip install -e .

python -m inbox_mcp.db          # build the synthetic demo database
python -m evals.run_evals       # (optional) run the retrieval evals
```

**Try it in the MCP inspector:**

```bash
mcp dev inbox_mcp/server.py
```

**Connect it to Claude Desktop** — copy [`examples/claude_desktop_config.json`](examples/claude_desktop_config.json) into your config and fix the paths.

## Project layout

```
inbox_mcp/
  server.py      # FastMCP server: tools + resource
  db.py          # SQLite schema, synthetic dataset, FTS5 index
evals/
  cases.jsonl    # labeled retrieval cases
  run_evals.py   # Hit@k / Recall@k / MRR harness
demo.py          # scripted agent demo (runs the real tools)
demo.tape        # vhs script to regenerate demo.gif
examples/
  claude_desktop_config.json
```

## Roadmap

- [ ] **Semantic search with pgvector** — swap SQLite for Postgres + `pgvector`, embed messages, and offer **hybrid search** (BM25 + vector) with the same eval harness measuring the lift.
- [ ] Write tools (draft a reply, tag a conversation) behind an explicit confirmation.
- [ ] Larger, multi-tenant dataset with row-level scoping.
- [ ] LLM-as-judge eval for end-to-end answer faithfulness, not just retrieval.

## License

MIT © 2026 Jhon Jairo López Cuartas
