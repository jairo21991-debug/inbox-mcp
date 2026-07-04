"""A tiny scripted demo of an agent using inbox-mcp's tools to answer questions.

Runs the REAL tools against the demo database — the tool outputs below are not
mocked. The "Agent" lines are what an LLM would synthesize from those results.
Run: python demo.py   (build the DB first: python -m inbox_mcp.db)
"""
from __future__ import annotations

import time

from inbox_mcp import server as s

# ANSI styling
B, DIM, CY, GR, YE, R = "\033[1m", "\033[2m", "\033[36m", "\033[32m", "\033[33m", "\033[0m"


def pause(sec: float = 0.9) -> None:
    time.sleep(sec)


def user(n: int, q: str) -> None:
    print(f"\n{B}{YE}{n}  User:{R} {B}{q}{R}")
    pause()


def call(line: str, result: str) -> None:
    print(f"   {CY}→ {line}{R}")
    print(f"     {DIM}{result}{R}")
    pause(0.7)


def agent(text: str) -> None:
    print(f"   {GR}{B}Agent:{R} {GR}{text}{R}")
    pause(1.1)


print(f"{B}inbox-mcp{R} {DIM}· live demo — an agent grounding answers in real inbox data{R}")
print(f"{DIM}{'-' * 62}{R}")
pause()

# ── 1: multi-hop lookup ────────────────────────────────────────────────
user(1, "Did we ever refund Devon, and what for?")
c = s.search_contacts("Devon")[0]
call(f'search_contacts("Devon")', f"{c['handle']} · {c['company']} (id {c['id']})")
conv = s.list_conversations(c["id"])[0]
call(f'list_conversations({c["id"]})', f"\"{conv['subject']}\" · {conv['status']}")
full = s.get_conversation(conv["id"])
call(f'get_conversation({conv["id"]})', f"{len(full['messages'])} messages retrieved")
agent("Yes — Devon Clarke was charged twice in April. On Apr 3 we issued a full")
agent("$49 refund for the duplicate; he confirmed he saw it pending.")

# ── 2: full-text retrieval across the inbox ────────────────────────────
user(2, "Which customer asked about EU data residency?")
hit = s.search_messages("EU data residency compliance", limit=1)[0]
call('search_messages("EU data residency compliance")',
     f"#1  [{hit['contact_name']}]  {hit['snippet'][:44]}…  (conv {hit['conversation_id']})")
agent(f"{hit['contact_name']} asked about EU-only data residency for compliance.")

# ── 3: another retrieval ───────────────────────────────────────────────
user(3, "Anyone reporting webhook signature problems?")
hit = s.search_messages("webhook signature HMAC", limit=1)[0]
call('search_messages("webhook signature HMAC")',
     f"#1  [{hit['contact_name']}]  {hit['snippet'][:44]}…  (conv {hit['conversation_id']})")
agent("Priya Nair — her handler rejected events; root cause was parsing the body")
agent("before verifying the HMAC. Resolved.")

print(f"\n{DIM}{'-' * 62}{R}")
print(f"{DIM}Retrieval quality is measured — see: python -m evals.run_evals{R}\n")
