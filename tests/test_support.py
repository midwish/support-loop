"""A fake AI is used here, so these tests are free and need no API key.

They check the safety rules and the tools, NOT how good the AI's writing is.
Use evaluate.py --mode ai for that.
"""

import json
from types import SimpleNamespace

import agent
import app
import evaluate
import gaps
import store

SETTINGS = store.load("settings")
ORDERS = store.load("orders")
ENTRIES = store.load("knowledge_base")


def make_ticket(email, text):
    return {"id": "X1", "email": email, "messages": [{"from": "customer", "text": text}]}


def make_draft(action="reply", reply="Hello.", sources=None):
    return {"action": action, "reply": reply, "sources": sources or [], "missing_information": "", "note_to_teammate": ""}


class FakeClient:
    def __init__(self, drafts):
        self.drafts = drafts
        self.questions = []
        self.messages = self

    def create(self, **request):
        self.questions.append(request["messages"][0]["content"])
        text = json.dumps(self.drafts.pop(0))
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)])


def answer(ticket, drafts):
    client = FakeClient(drafts)
    return agent.answer(ticket, ENTRIES, ORDERS, SETTINGS, client, "fake"), client


def test_nobody_sees_an_order_from_another_email():
    result, client = answer(make_ticket("stranger@example.com", "What is in tw-1001?"),
                            [make_draft("ask", "I can't find that order under this email. Could you check the number?")])
    assert result["context"]["orders"] == []
    assert result["context"]["order_numbers_not_on_this_email"] == ["TW-1001"]
    assert "Salt Cedar" not in client.questions[0]


def test_dates_are_worked_out_in_code():
    order = store.add_dates(ORDERS[0], "2026-12-22")  # delivered December 5
    assert order["days_since_delivery"] == 17
    assert order["fourteen_days_after_delivery"] == "2026-12-19"
    assert order["thirty_days_after_delivery"] == "2027-01-04"


def test_the_agent_is_told_what_was_wrong_and_can_fix_it():
    ticket = make_ticket("a@example.com", "how much is the travel size")
    result, client = answer(ticket, [make_draft(reply="It's $26.", sources=["sizes"]), make_draft(reply="It's $24.", sources=["sizes"])])
    assert result["decision"]["reply"] == "It's $24."
    assert "number 26 is not in the context" in client.questions[1]


def test_two_bad_drafts_go_to_a_person():
    ticket = make_ticket("a@example.com", "how much is the travel size")
    bad = make_draft(reply="It's $26.", sources=["sizes"])
    result, client = answer(ticket, [bad, bad])
    assert result["decision"]["action"] == "handoff"


def test_false_promises_are_caught():
    context = {"knowledge_base": [], "orders": [{}]}
    for reply in ["I've refunded your order.", "I have cancelled it for you.", "I'll add gift wrap now.", "I just updated the address."]:
        assert len(agent.check_draft(make_draft(reply=reply), context)) == 1, reply
    for reply in ["You can cancel until it ships.", "A teammate can issue a refund.", "I can't add gift wrap after checkout."]:
        assert agent.check_draft(make_draft(reply=reply), context) == [], reply


def test_serious_topics_skip_the_ai():
    result, client = answer(make_ticket("a@example.com", "I have a rash from the spray"), [])
    assert result["decision"]["action"] == "handoff"
    assert client.questions == []


def test_sources_must_be_real():
    problems = agent.check_draft(make_draft(sources=["made-up"]), {"knowledge_base": [], "orders": []})
    assert "made-up" in problems[0]


def test_settings_control_what_the_agent_sees():
    ticket = make_ticket("ana@example.com", "TW-1001 return")
    fewer = dict(SETTINGS)
    fewer["order_details_shown"] = ["order_id"]
    fewer["entries_shown"] = 1
    context = store.build_context(ticket, ENTRIES, ORDERS, fewer)
    assert context["orders"] == [{"order_id": "TW-1001"}]
    assert len(context["knowledge_base"]) == 1


def test_fixing_a_gap_changes_the_result():
    """The whole loop with the simple bot: find a gap, add guidance, retest."""
    ticket = None
    for item in store.load("tickets"):
        if item["messages"][0]["text"] == "Do you do gift wrapping?":
            ticket = item
    before, model = evaluate.run([ticket], "keywords", ENTRIES)
    assert gaps.find_gaps(before, [ticket])[0]["ticket_id"] == ticket["id"]
    fixed = ENTRIES + [{"id": "test-entry", "title": "Gift wrap", "keywords": "gift wrap wrapping", "text": "It is $4, added at checkout."}]
    after, model = evaluate.run([ticket], "keywords", fixed)
    assert gaps.find_gaps(after, [ticket]) == []


def test_pages_load_and_the_editor_saves(tmp_path, monkeypatch):
    saved = []
    monkeypatch.setattr(app, "save_knowledge_base", saved.append)
    page = app.app.test_client()
    assert "What the agent saw" in page.get("/").text
    assert "exception for the holidays" in page.get("/knowledge").text
    page.post("/knowledge", data={"id": "gift", "title": "Gift wrap", "keywords": "gift", "text": "Costs $4."})
    assert saved[0][-1]["id"] == "gift"
    page.post("/knowledge", data={"id": "gift", "title": "", "keywords": "gift", "text": "Costs $4."})
    assert len(saved) == 1
