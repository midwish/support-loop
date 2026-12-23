"""Finds what the knowledge base is missing, using real answers from evaluate.py.

python gaps.py results/ai_dev.json

A gap is a ticket the agent got wrong, or handed off because nothing covered it.
For each one: read data/policy.md, fix data/knowledge_base.json, then retest that
ticket and the whole dev set, so the fix does not break something else.
"""

import json
import sys

from store import load


def find_gaps(results, tickets):
    by_id = {}
    for ticket in tickets:
        by_id[ticket["id"]] = ticket
    gaps = []
    for result in results:
        decision = result["decision"]
        missing = decision["missing_information"].strip()
        if len(result["mistakes"]) == 0 and missing == "":
            continue
        entries_seen = []
        for entry in result["context"]["knowledge_base"]:
            entries_seen.append(entry["id"])
        gaps.append({
            "ticket_id": result["ticket_id"], "question": by_id[result["ticket_id"]]["messages"][-1]["text"],
            "entries_seen": entries_seen, "agent_says_missing": missing, "mistakes": result["mistakes"],
        })
    # Wrong answers first. A handoff is slower, but a wrong answer costs trust.
    gaps.sort(key=lambda gap: len(gap["mistakes"]) == 0)
    return gaps


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python gaps.py results/ai_dev.json")
    with open(sys.argv[1], encoding="utf-8") as file:
        results = json.load(file)["results"]
    gaps = find_gaps(results, load("tickets"))
    if len(gaps) == 0:
        print("No gaps found.")
    for gap in gaps:
        print(gap["ticket_id"], "-", gap["question"][:110])
        if len(gap["mistakes"]) > 0:
            print("    Wrong:", "; ".join(gap["mistakes"]))
        if gap["agent_says_missing"] != "":
            print("    Agent says it's missing:", gap["agent_says_missing"])
        print("    Entries it saw:", ", ".join(gap["entries_seen"]) or "none")
        print("    Retest with: python evaluate.py --mode ai --ticket " + gap["ticket_id"])


if __name__ == "__main__":
    main()
