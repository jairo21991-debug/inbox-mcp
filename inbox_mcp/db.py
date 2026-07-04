"""SQLite-backed demo inbox: contacts, conversations, messages + FTS5 search.

All data here is SYNTHETIC — no real people. It stands in for the kind of
CRM / support-inbox data an agent would query in production (the pattern this
server generalizes from a real multi-tenant SaaS I built).

Run `python -m inbox_mcp.db` to (re)build the database at data/inbox.db.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "data" / "inbox.db"

SCHEMA = """
CREATE TABLE contacts (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    handle     TEXT NOT NULL UNIQUE,
    company    TEXT,
    country    TEXT,
    tags       TEXT
);
CREATE TABLE conversations (
    id              INTEGER PRIMARY KEY,
    contact_id      INTEGER NOT NULL REFERENCES contacts(id),
    channel         TEXT NOT NULL,
    subject         TEXT NOT NULL,
    status          TEXT NOT NULL,
    last_message_at TEXT NOT NULL
);
CREATE TABLE messages (
    id              INTEGER PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id),
    direction       TEXT NOT NULL,           -- 'in' (from contact) | 'out' (from us)
    sender          TEXT NOT NULL,
    body            TEXT NOT NULL,
    created_at      TEXT NOT NULL
);
CREATE VIRTUAL TABLE messages_fts USING fts5(
    body,
    content='messages',
    content_rowid='id'
);
CREATE TRIGGER messages_ai AFTER INSERT ON messages BEGIN
    INSERT INTO messages_fts(rowid, body) VALUES (new.id, new.body);
END;
"""

# --- Synthetic dataset -----------------------------------------------------
# (contact_id, name, handle, company, country, tags)
CONTACTS = [
    (1, "Marta Ríos", "marta.rios", "Nimbus Analytics", "ES", "trial,enterprise-lead"),
    (2, "Devon Clarke", "devonc", "Harbor Freight Co", "US", "customer,priority"),
    (3, "Aiko Tanaka", "aiko.t", "Tanaka Robotics", "JP", "customer"),
    (4, "Luis Fernández", "lferns", "Cafetal SAS", "CO", "trial"),
    (5, "Priya Nair", "priyan", "Kettle Labs", "IN", "customer,priority"),
    (6, "Tom Becker", "tbecker", "Becker & Sons", "DE", "lead"),
    (7, "Sofia Marín", "sofiam", "Marín Studio", "MX", "customer"),
    (8, "Owen Wright", "owenw", "Wright Logistics", "US", "customer,at-risk"),
    (9, "Chen Wei", "chenwei", "Weilong Tech", "CN", "trial"),
    (10, "Nadia Haddad", "nadiah", "Cedar Retail", "AE", "customer"),
]

# (contact_handle, channel, subject, status, [(direction, sender, body, day)])
CONVERSATIONS = [
    ("marta.rios", "email", "Enterprise pricing for 40 seats", "open", [
        ("in", "Marta Ríos", "Hi — we're evaluating your platform for a 40-seat team. Can you share enterprise pricing and whether annual billing gets a discount?", 1),
        ("out", "Support", "Happy to help! Enterprise starts at $32/seat/month; annual billing gets 2 months free. I can set up a call to walk through volume discounts.", 1),
        ("in", "Marta Ríos", "Great. Does the enterprise plan include SSO/SAML and audit logs? That's a hard requirement for our security team.", 2),
        ("out", "Support", "Yes — SSO/SAML, SCIM provisioning and audit logs are all included on enterprise. I'll send the security whitepaper.", 2),
    ]),
    ("devonc", "whatsapp", "Refund for duplicate charge", "resolved", [
        ("in", "Devon Clarke", "I was charged twice this month for the same subscription. Can I get a refund for the duplicate?", 3),
        ("out", "Support", "Sorry about that! I can see the duplicate charge on Apr 3. I've issued a full refund of $49 — it'll land in 5-7 business days.", 3),
        ("in", "Devon Clarke", "Perfect, thank you. Confirmed I see the pending refund.", 4),
    ]),
    ("aiko.t", "email", "API rate limits on the bulk endpoint", "open", [
        ("in", "Aiko Tanaka", "We're hitting 429 errors on the bulk import API around 300 requests/min. What are the documented rate limits and can they be raised?", 5),
        ("out", "Support", "The default is 240 req/min per token. Enterprise tokens can be raised to 1000 req/min. I can bump yours now if you'd like.", 5),
        ("in", "Aiko Tanaka", "Please raise it to 1000. Also, is there a batch endpoint so we don't send one request per record?", 6),
    ]),
    ("lferns", "whatsapp", "Trial expiring — how to extend", "open", [
        ("in", "Luis Fernández", "Mi trial vence en 2 días pero todavía estamos probando la integración. ¿Se puede extender una semana?", 6),
        ("out", "Support", "Claro, te extendí el trial 7 días más. Avísame si necesitas ayuda con la integración.", 6),
    ]),
    ("priyan", "email", "Webhook signature verification failing", "open", [
        ("in", "Priya Nair", "Our webhook handler is rejecting your events — the HMAC signature doesn't match. We're using the signing secret from the dashboard. Any known issues?", 7),
        ("out", "Support", "Make sure you compute the HMAC over the raw request body before any JSON parsing — that's the most common cause. Also check you're using the v2 secret, not the legacy one.", 7),
        ("in", "Priya Nair", "That was it — we were parsing before verifying. Signatures match now. Thanks!", 8),
    ]),
    ("tbecker", "email", "Does it integrate with Salesforce?", "open", [
        ("in", "Tom Becker", "Before we start a trial: do you have a native Salesforce integration, or is it API-only? We sync contacts both ways.", 8),
        ("out", "Support", "We have a native two-way Salesforce sync (contacts, accounts, activities) plus a REST API for anything custom. I can share the setup guide.", 8),
    ]),
    ("sofiam", "whatsapp", "Feature request: dark mode", "open", [
        ("in", "Sofia Marín", "Love the product! Any plans for a dark mode? My team stares at the dashboard all day.", 9),
        ("out", "Support", "It's on the roadmap for Q3. I've added your vote — I'll let you know when it ships.", 9),
    ]),
    ("owenw", "email", "Considering cancelling — too slow", "open", [
        ("in", "Owen Wright", "Honestly we're thinking of cancelling. The reports page takes 15+ seconds to load with our data volume and it's blocking the team.", 10),
        ("out", "Support", "I really don't want to lose you over performance. We shipped a reports caching layer last week that cut load time ~90%. Can I enable it on your account and check back Friday?", 10),
        ("in", "Owen Wright", "Okay, worth a shot. Please enable it.", 11),
    ]),
    ("chenwei", "email", "Data residency — where is data stored?", "open", [
        ("in", "Chen Wei", "For compliance we need to know: which region is customer data stored in, and do you offer EU-only data residency?", 11),
        ("out", "Support", "Default storage is us-east. EU and ap-southeast residency are available on enterprise; data never leaves the chosen region.", 11),
    ]),
    ("nadiah", "whatsapp", "Onboarding — importing existing contacts", "resolved", [
        ("in", "Nadia Haddad", "We just signed up. What's the best way to import our existing 12k contacts from a CSV?", 12),
        ("out", "Support", "Use Settings → Import → CSV; map the columns and it'll dedupe by email. For 12k it takes about a minute. Ping me if any rows fail.", 12),
        ("in", "Nadia Haddad", "Imported cleanly, 12,041 contacts. Great onboarding experience.", 13),
    ]),
]

_BASE_DATE = "2026-04-0"  # day is appended (1..13) → 2026-04-01 .. 2026-04-13


def connect() -> sqlite3.Connection:
    """Open (or create) the demo DB with row access by column name."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def build() -> Path:
    """(Re)create the database from the synthetic dataset. Idempotent."""
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = connect()
    conn.executescript(SCHEMA)

    conn.executemany(
        "INSERT INTO contacts (id, name, handle, company, country, tags) VALUES (?,?,?,?,?,?)",
        CONTACTS,
    )
    handle_to_id = {c[2]: c[0] for c in CONTACTS}

    conv_id = 0
    msg_id = 0
    for handle, channel, subject, status, msgs in CONVERSATIONS:
        conv_id += 1
        last_day = max(m[3] for m in msgs)
        conn.execute(
            "INSERT INTO conversations (id, contact_id, channel, subject, status, last_message_at) VALUES (?,?,?,?,?,?)",
            (conv_id, handle_to_id[handle], channel, subject, status, f"{_BASE_DATE}{last_day} 12:00:00"),
        )
        for direction, sender, body, day in msgs:
            msg_id += 1
            conn.execute(
                "INSERT INTO messages (id, conversation_id, direction, sender, body, created_at) VALUES (?,?,?,?,?,?)",
                (msg_id, conv_id, direction, sender, body, f"{_BASE_DATE}{day} 12:00:00"),
            )

    conn.commit()
    counts = {
        t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("contacts", "conversations", "messages")
    }
    conn.close()
    print(f"Built {DB_PATH} — {counts}")
    return DB_PATH


if __name__ == "__main__":
    build()
