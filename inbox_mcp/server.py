"""inbox-mcp — MCP server that gives an LLM agent read access to a CRM-style inbox.

Exposes tools to search contacts, read conversations, and run full-text
retrieval over messages so an agent can ground its answers in real inbox data
instead of hallucinating. Data is synthetic (see inbox_mcp/db.py).

Transport: stdio (the MCP default). Run with `python -m inbox_mcp.server`
or, for the inspector UI, `mcp dev inbox_mcp/server.py`.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Optional

from mcp.server.fastmcp import FastMCP

from .db import DB_PATH, connect

mcp = FastMCP("inbox-mcp")


def _require_db() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise RuntimeError(
            "Demo database not found. Build it first: `python -m inbox_mcp.db`"
        )
    return connect()


# Common words that add noise to BM25 ranking (they appear in most messages).
_STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "for", "in", "on", "with", "at",
    "by", "from", "as", "is", "are", "was", "were", "be", "been", "it", "its",
    "this", "that", "these", "those", "we", "our", "us", "you", "your", "i",
    "me", "my", "do", "does", "did", "can", "could", "would", "will", "has",
    "have", "had", "how", "what", "when", "where", "who", "which", "about",
    "any", "please", "hi", "hello", "want", "wants", "need", "needs",
}


def _fts_query(text: str) -> str:
    """Turn free text into a safe FTS5 MATCH expression.

    Drops stopwords (they pollute BM25 ranking), then prefix-matches the
    remaining content terms joined by OR for recall. Falls back to all tokens
    if the query is nothing but stopwords.
    """
    tokens = re.findall(r"\w+", text.lower())
    content = [t for t in tokens if t not in _STOPWORDS] or tokens
    if not content:
        return '""'
    return " OR ".join(f'"{t}"*' for t in content)


@mcp.tool()
def search_contacts(query: str, limit: int = 10) -> list[dict]:
    """Search contacts by name, handle or company (case-insensitive substring).

    Use this to resolve a person the user names before pulling their inbox.
    Returns id, name, handle, company, country and tags.
    """
    conn = _require_db()
    try:
        like = f"%{query.strip()}%"
        rows = conn.execute(
            """SELECT id, name, handle, company, country, tags
               FROM contacts
               WHERE name LIKE ? OR handle LIKE ? OR company LIKE ?
               ORDER BY name LIMIT ?""",
            (like, like, like, max(1, min(limit, 50))),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@mcp.tool()
def get_contact(contact_id: int) -> dict:
    """Get one contact's details plus a count of their conversations."""
    conn = _require_db()
    try:
        row = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        if row is None:
            return {"error": f"No contact with id {contact_id}"}
        n = conn.execute(
            "SELECT count(*) FROM conversations WHERE contact_id = ?", (contact_id,)
        ).fetchone()[0]
        return {**dict(row), "conversation_count": n}
    finally:
        conn.close()


@mcp.tool()
def list_conversations(contact_id: int, status: Optional[str] = None) -> list[dict]:
    """List a contact's conversations (optionally filtered by status: open/resolved).

    Returns most-recent first. Use get_conversation() to read the messages.
    """
    conn = _require_db()
    try:
        sql = "SELECT id, channel, subject, status, last_message_at FROM conversations WHERE contact_id = ?"
        params: list = [contact_id]
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY last_message_at DESC"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@mcp.tool()
def get_conversation(conversation_id: int, limit: int = 100) -> dict:
    """Read a full conversation: its metadata and messages in chronological order.

    This is the retrieval step — give the agent the actual thread so it can
    answer grounded in what was really said.
    """
    conn = _require_db()
    try:
        conv = conn.execute(
            """SELECT c.id, c.channel, c.subject, c.status, c.last_message_at,
                      ct.name AS contact_name, ct.handle AS contact_handle, ct.id AS contact_id
               FROM conversations c JOIN contacts ct ON ct.id = c.contact_id
               WHERE c.id = ?""",
            (conversation_id,),
        ).fetchone()
        if conv is None:
            return {"error": f"No conversation with id {conversation_id}"}
        msgs = conn.execute(
            """SELECT id, direction, sender, body, created_at
               FROM messages WHERE conversation_id = ?
               ORDER BY created_at, id LIMIT ?""",
            (conversation_id, max(1, min(limit, 500))),
        ).fetchall()
        return {**dict(conv), "messages": [dict(m) for m in msgs]}
    finally:
        conn.close()


@mcp.tool()
def search_messages(query: str, limit: int = 20) -> list[dict]:
    """Full-text search across ALL messages (FTS5, BM25-ranked).

    The core retrieval tool: find where a topic was discussed across every
    conversation. Returns the matching message, a highlighted snippet, and the
    contact/conversation it belongs to so the agent can cite its source.
    """
    conn = _require_db()
    try:
        rows = conn.execute(
            """SELECT m.id AS message_id, m.conversation_id, m.direction, m.sender,
                      m.created_at, m.body,
                      snippet(messages_fts, 0, '[', ']', ' … ', 12) AS snippet,
                      c.subject, ct.name AS contact_name, ct.handle AS contact_handle
               FROM messages_fts
               JOIN messages m ON m.id = messages_fts.rowid
               JOIN conversations c ON c.id = m.conversation_id
               JOIN contacts ct ON ct.id = c.contact_id
               WHERE messages_fts MATCH ?
               ORDER BY bm25(messages_fts)
               LIMIT ?""",
            (_fts_query(query), max(1, min(limit, 50))),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@mcp.tool()
def inbox_stats() -> dict:
    """High-level inbox counts: contacts, conversations (by status) and messages."""
    conn = _require_db()
    try:
        contacts = conn.execute("SELECT count(*) FROM contacts").fetchone()[0]
        messages = conn.execute("SELECT count(*) FROM messages").fetchone()[0]
        by_status = {
            r["status"]: r["n"]
            for r in conn.execute(
                "SELECT status, count(*) AS n FROM conversations GROUP BY status"
            ).fetchall()
        }
        return {
            "contacts": contacts,
            "messages": messages,
            "conversations_by_status": by_status,
            "conversations_total": sum(by_status.values()),
        }
    finally:
        conn.close()


@mcp.resource("inbox://contact/{contact_id}")
def contact_resource(contact_id: str) -> str:
    """Expose a contact as a readable resource (name, company, tags)."""
    conn = _require_db()
    try:
        row = conn.execute(
            "SELECT * FROM contacts WHERE id = ?", (int(contact_id),)
        ).fetchone()
        if row is None:
            return f"No contact with id {contact_id}"
        d = dict(row)
        return (
            f"{d['name']} (@{d['handle']})\n"
            f"Company: {d['company']} · Country: {d['country']}\n"
            f"Tags: {d['tags']}"
        )
    finally:
        conn.close()


def main() -> None:
    """Console entry point — runs the server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
