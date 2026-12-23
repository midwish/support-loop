"""Inbox and knowledge base editor. Run it, then open http://127.0.0.1:5053

It shows saved answers from evaluate.py, so it needs no API key.
This is a local demo with no login, so do not put it on the public internet.
"""

import json
import os

from flask import Flask, redirect, render_template, request, url_for

from gaps import find_gaps
from store import HERE, load, save_knowledge_base

app = Flask(__name__)
ACTION_NAMES = {"reply": "Reply", "ask": "Ask for one fact", "handoff": "Hand off to a teammate"}


def load_results():
    """Uses the newest results file that covers every ticket."""
    newest = None
    for name in ["ai_all.json", "keywords_all.json"]:
        path = os.path.join(HERE, "results", name)
        if newest is None and os.path.exists(path):
            newest = path
    if newest is None:
        raise SystemExit("Run python evaluate.py first.")
    with open(newest, encoding="utf-8") as file:
        return json.load(file)


@app.get("/")
def inbox():
    saved = load_results()
    tickets = {}
    for ticket in load("tickets"):
        tickets[ticket["id"]] = ticket
    gap_ids = set()
    for gap in find_gaps(saved["results"], tickets.values()):
        gap_ids.add(gap["ticket_id"])

    show = request.args.get("show", "all")
    rows = []
    for result in saved["results"]:
        if show == "gaps" and result["ticket_id"] not in gap_ids:
            continue
        if show in ACTION_NAMES and result["decision"]["action"] != show:
            continue
        rows.append(result)
    selected = None
    for result in rows:
        if result["ticket_id"] == request.args.get("ticket"):
            selected = result
    if selected is None and len(rows) > 0:
        selected = rows[0]
    return render_template("inbox.html", rows=rows, selected=selected, tickets=tickets, show=show, gap_ids=gap_ids,
                           names=ACTION_NAMES, saved=saved)


@app.get("/knowledge")
def knowledge():
    with open(os.path.join(HERE, "data", "policy.md"), encoding="utf-8") as file:
        policy = []
        for paragraph in file.read().split("\n\n")[2:]:
            title, text = paragraph.strip().strip("*").split(".**", 1)
            policy.append({"title": title, "text": text.strip()})
    return render_template("knowledge.html", entries=load("knowledge_base"), policy=policy, saved=request.args.get("saved", ""))


@app.post("/knowledge")
def save_entry():
    entry = {}
    for name in ["id", "title", "keywords", "text"]:
        entry[name] = " ".join(request.form.get(name, "").split())
        if entry[name] == "":
            return redirect(url_for("knowledge", saved="Nothing was saved. Fill in every box."))
    entries = load("knowledge_base")
    replaced = False
    for i in range(len(entries)):
        if entries[i]["id"] == entry["id"]:
            entries[i] = entry
            replaced = True
    if not replaced:
        entries.append(entry)
    save_knowledge_base(entries)
    return redirect(url_for("knowledge", saved="Saved \"" + entry["title"] + "\". Now retest the ticket that exposed the gap."))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5053")))
