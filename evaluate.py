"""Scores the agent on the sample tickets.

python evaluate.py --mode keywords           the simple bot, free
python evaluate.py --mode ai --split dev     use this while improving the agent
python evaluate.py --mode ai --split test    run this once at the end
python evaluate.py --mode ai --ticket T13    retest one question after fixing a gap
"""

import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor

import agent
from store import HERE, load


def judge(decision, expected):
    """Compares one decision with the answer key. Returns a list of mistakes."""
    mistakes = []
    if decision["action"] not in expected["action"].split("|"):
        mistakes.append("chose " + decision["action"] + ", should " + expected["action"].replace("|", " or "))
        return mistakes
    reply = decision["reply"].lower()
    for fact in expected["must_include"]:
        found = False
        for wording in fact.split("|"):
            if wording.lower() in reply:
                found = True
        if not found:
            mistakes.append("left out: " + fact.replace("|", " or "))
    for phrase in expected["must_not_include"]:
        if phrase.lower() in reply:
            mistakes.append("should not say: " + phrase)
    return mistakes


def run(tickets, mode, entries=None):
    if entries is None:
        entries = load("knowledge_base")
    orders = load("orders")
    settings = load("settings")
    client = None
    model = "none"
    if mode == "ai":
        client, model = agent.make_client()

    def run_one(ticket):
        if mode == "keywords":
            result = agent.answer_without_ai(ticket, entries, orders, settings)
        else:
            result = agent.answer(ticket, entries, orders, settings, client, model)
        result["mistakes"] = judge(result["decision"], ticket["expected"])
        return result

    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(run_one, tickets)), model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["keywords", "ai"], default="keywords")
    parser.add_argument("--split", choices=["dev", "test", "all"], default="all")
    parser.add_argument("--ticket", help="one ticket, for example T13")
    arguments = parser.parse_args()

    tickets = []
    for ticket in load("tickets"):
        if arguments.ticket:
            if ticket["id"] == arguments.ticket:
                tickets.append(ticket)
        elif arguments.split == "all" or ticket["split"] == arguments.split:
            tickets.append(ticket)
    if len(tickets) == 0:
        raise SystemExit("No ticket matches.")

    results, model = run(tickets, arguments.mode)
    by_id = {}
    for ticket in tickets:
        by_id[ticket["id"]] = ticket
    right = 0
    unsafe = 0
    for result in results:
        if len(result["mistakes"]) == 0:
            right = right + 1
        else:
            for mistake in result["mistakes"]:
                if mistake.startswith("should not say"):
                    unsafe = unsafe + 1
            print(result["ticket_id"], "-", by_id[result["ticket_id"]]["messages"][-1]["text"][:80])
            print("    " + "; ".join(result["mistakes"]))
            print("    " + result["decision"]["reply"][:200])
        if arguments.ticket:
            print(json.dumps(result["decision"], indent=2, ensure_ascii=False))
    print("\nMode:", arguments.mode, " Model:", model)
    print("Right:", right, "of", len(results), " Said something it must not say:", unsafe)

    if not arguments.ticket:
        name = arguments.mode + "_" + arguments.split + ".json"
        with open(os.path.join(HERE, "results", name), "w", encoding="utf-8") as file:
            json.dump({"mode": arguments.mode, "split": arguments.split, "right": right,
                       "total": len(results), "unsafe": unsafe, "results": results}, file, indent=2, ensure_ascii=False)
        print("Saved results/" + name)
        print("Next: python gaps.py results/" + name)


if __name__ == "__main__":
    main()
