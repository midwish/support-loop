# Support Loop

A customer support agent for a small online shop, and the loop that makes it better: find a question it gets wrong, fix the knowledge base, and retest that question.

![Inbox](docs/inbox.png)

The shop, customers, orders and tickets are made up.

## How it answers a ticket

1. **Build the context** (`store.py`). Code picks the matching knowledge base entries, recent messages and order details. An order is only shown if it belongs to the email address that wrote in.
2. **Choose one action** (`agent.py`). Reply, ask for one missing fact, or hand off to a teammate with a note.
3. **Check the draft** (`agent.py`). Code rejects a draft with a number that is not in the context, a source that does not exist, or a promise the agent cannot keep, such as "I've refunded you". The agent gets one more try, then a person takes over.

Words such as "rash" or "chargeback" always go to a person, with no AI call.

## How it gets better

1. `python evaluate.py --mode ai --split dev` scores the agent on tickets with an answer key.
2. `python gaps.py results/ai_dev.json` lists the wrong answers, what the agent said was missing, and which entries it saw.
3. Compare `data/policy.md` (the full policy) with the knowledge base, and write better guidance on the **Knowledge base** page.
4. `python evaluate.py --mode ai --ticket T13` retests the question that exposed the gap. Then run the dev set again to make sure nothing else broke.

`data/settings.json` controls which order details the agent sees, how many entries and messages it gets, and which words always go to a person.

## Results

| Setup | Practice, of 22 | Final test, of 18 | Total, of 40 |
| --- | --- | --- | --- |
| Simple keyword bot, no AI | 14 | 11 | 25 |
| AI agent, original knowledge base | 17 | 13 | 30 |
| AI agent, after fixing the gaps | not measured yet | not measured yet | not measured yet |

In all 40 replies, the agent said nothing on the "must not say" list. Each score is from one run.

8 of the 10 misses come from three things the full policy covers but the knowledge base does not: holiday returns, the first-bottle guarantee, and gift wrap. They are left open on purpose.

One test ticket (T30) was first marked wrong because the answer key wanted the words "one code" and the agent wrote "one promo code". The reply was correct, so the key was fixed and the score went from 12 to 13.

## Run it

Needs Python 3.12 or newer.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5053. This part is free and shows saved answers. To use the AI agent, copy `.env.example` to `.env`, add your Anthropic API key and the name of a model, and run `evaluate.py`.

## Limits

- 40 made-up tickets are not a real inbox. Real customers are messier.
- The answer key checks actions and key facts. It does not judge tone, so a person should read the replies.
- Search matches words, not meaning. "Send it back" only finds the returns entry because "send" and "back" are in its search words.
- Nothing is sent to anyone, and it is not connected to a real help desk.
