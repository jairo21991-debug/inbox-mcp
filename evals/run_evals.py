"""Retrieval evals for inbox-mcp's search_messages tool.

Most people ship LLM tools with no evaluation. This is a tiny, honest harness:
a labeled set of queries (evals/cases.jsonl), each with the conversation(s) a
good search should surface. We measure conversation-level Hit@k, Recall@k and
MRR, and exit non-zero if quality drops below a threshold — so it can gate CI.

Usage:
    python -m evals.run_evals            # k=5, threshold 0.9 hit rate
    python -m evals.run_evals --k 3
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from inbox_mcp.db import DB_PATH, build
from inbox_mcp.server import search_messages

CASES = Path(__file__).resolve().parent / "cases.jsonl"


def _ranked_conversations(query: str, k: int) -> list[int]:
    """Top-k unique conversation ids for a query, in BM25 rank order."""
    results = search_messages(query, limit=k * 4)
    seen: list[int] = []
    for r in results:
        cid = r["conversation_id"]
        if cid not in seen:
            seen.append(cid)
        if len(seen) >= k:
            break
    return seen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--threshold", type=float, default=0.9, help="min mean Hit@k to pass")
    args = ap.parse_args()

    if not DB_PATH.exists():
        build()

    cases = [json.loads(line) for line in CASES.read_text().splitlines() if line.strip()]

    hits, recalls, rrs = [], [], []
    print(f"\n  Retrieval evals — k={args.k}, {len(cases)} cases\n" + "  " + "-" * 58)
    for c in cases:
        query = c["query"]
        relevant = set(c["relevant_conversations"])
        ranked = _ranked_conversations(query, args.k)

        found = [cid for cid in ranked if cid in relevant]
        hit = 1.0 if found else 0.0
        recall = len(set(ranked) & relevant) / len(relevant)
        rr = 0.0
        for i, cid in enumerate(ranked, start=1):
            if cid in relevant:
                rr = 1.0 / i
                break

        hits.append(hit)
        recalls.append(recall)
        rrs.append(rr)
        mark = "✓" if hit else "✗"
        print(f"  {mark}  rr={rr:0.2f}  got={ranked}  want={sorted(relevant)}  · {query[:38]}")

    n = len(cases)
    hit_rate = sum(hits) / n
    mean_recall = sum(recalls) / n
    mrr = sum(rrs) / n
    print("  " + "-" * 58)
    print(f"  Hit@{args.k}: {hit_rate:0.3f}   Recall@{args.k}: {mean_recall:0.3f}   MRR: {mrr:0.3f}\n")

    if hit_rate < args.threshold:
        print(f"  FAIL — Hit@{args.k} {hit_rate:0.3f} < threshold {args.threshold}\n")
        return 1
    print("  PASS\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
