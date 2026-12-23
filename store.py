"""Finds what the agent is allowed to see for one conversation.

This is "agent context": instructions, knowledge base entries, order details and
message history. Most wrong answers come from something missing or extra here.
"""

import json
import os
import re
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))

# Very common words that say nothing about the topic
SKIP_WORDS = set("a an and are as at be but by can do does for from have how i if in is it its me my not of on or "
                 "our please so that the this to was we what when with you your hi hey hello".split())


def load(name):
    with open(os.path.join(HERE, "data", name + ".json"), encoding="utf-8") as file:
        return json.load(file)


def save_knowledge_base(entries):
    with open(os.path.join(HERE, "data", "knowledge_base.json"), "w", encoding="utf-8") as file:
        json.dump(entries, file, indent=2, ensure_ascii=False)
        file.write("\n")


def words_in(text):
    words = set()
    for word in re.findall(r"[a-z]+", text.lower()):
        if word not in SKIP_WORDS and len(word) > 2:
            # Treat "returns" and "return" as the same word.
            if word.endswith("s") and not word.endswith("ss"):
                word = word[:-1]
            words.add(word)
    return words


def search_knowledge_base(question, entries, how_many):
    """Returns the entries that share the most words with the question."""
    question_words = words_in(question)
    scored = []
    for entry in entries:
        # A match in the keywords or title counts more than one in the text.
        strong = len(question_words & words_in(entry["keywords"] + " " + entry["title"]))
        weak = len(question_words & words_in(entry["text"]))
        score = strong * 2 + weak
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda pair: -pair[0])
    found = []
    for score, entry in scored[:how_many]:
        found.append(entry)
    return found


def customer_text(ticket):
    texts = []
    for message in ticket["messages"]:
        if message["from"] == "customer":
            texts.append(message["text"])
    return " ".join(texts)


def find_orders(ticket, orders):
    """Returns (orders this customer may ask about, order numbers that are not theirs).

    An order is only shown if it belongs to the email address that wrote to us.
    The agent never sees anyone else's order, so it cannot leak one.
    """
    mentioned = re.findall(r"TW-\d+", customer_text(ticket).upper())
    allowed = []
    not_theirs = []
    for order_id in mentioned:
        match = None
        for order in orders:
            if order["order_id"] == order_id and order["email"] == ticket["email"]:
                match = order
        if match is None:
            if order_id not in not_theirs:
                not_theirs.append(order_id)
        elif match not in allowed:
            allowed.append(match)
    return allowed, not_theirs


def add_dates(order, today):
    """Works out dates in code, because models often make mistakes with them."""
    order = dict(order)
    order["days_since_tracking_update"] = None
    order["days_since_delivery"] = None
    order["fourteen_days_after_delivery"] = None
    order["thirty_days_after_delivery"] = None
    now = date.fromisoformat(today)
    if order["last_tracking_update"] != "":
        order["days_since_tracking_update"] = (now - date.fromisoformat(order["last_tracking_update"])).days
    if order["delivered_on"] != "":
        delivered = date.fromisoformat(order["delivered_on"])
        order["days_since_delivery"] = (now - delivered).days
        order["fourteen_days_after_delivery"] = (delivered + timedelta(days=14)).isoformat()
        order["thirty_days_after_delivery"] = (delivered + timedelta(days=30)).isoformat()
    return order


def build_context(ticket, entries, orders, settings):
    """Collects everything the agent will see before it replies."""
    allowed, not_theirs = find_orders(ticket, orders)
    shown_orders = []
    for order in allowed:
        order = add_dates(order, settings["today"])
        shown = {}
        for name in settings["order_details_shown"]:
            shown[name] = order[name]
        shown_orders.append(shown)
    return {
        "today": settings["today"],
        "messages": ticket["messages"][-settings["messages_shown"]:],
        "orders": shown_orders,
        "order_numbers_not_on_this_email": not_theirs,
        "knowledge_base": search_knowledge_base(customer_text(ticket), entries, settings["entries_shown"]),
    }
