# PayWallet Support Answerer

Grounded customer-support bot for the AI Engineer take-home: answers only from
approved help-center content and allowlisted account fields, refuses restricted
data, and escalates when policy is missing or human judgment is required.

This is a **decision-first** implementation. Runtime answering is deterministic
(no LLM) so every refusal and escalation is explicit and testable. See
[DECISIONS.md](./DECISIONS.md) for the reasoning and
[docs/DATA_LAYER.md](./docs/DATA_LAYER.md) for Part 2 (scalable data layer).

## What it does

Given a `customer_id` and a question, returns a short reply with one of:

- `answer` — grounded in an approved article and/or safe account fields
- `refuse` — must not fulfill (restricted data, no approved product knowledge)
- `escalate` — account issue or low confidence; human should take over

## Architecture

```
question + customer_id
        │
        ▼
┌───────────────────┐
│ Intent classifier │  rule-based (auditable)
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐     ┌────────────────────┐
│ Safety gates      │────▶│ CustomerStore      │
│ restricted / scope│     │ safe fields only   │
└─────────┬─────────┘     └────────────────────┘
          │
          ▼
┌───────────────────┐
│ KnowledgeBase     │  intent → approved article (or none)
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ Answerer          │  answer | refuse | escalate
│ + leak assertion  │
└───────────────────┘
```

| Module | Role |
|--------|------|
| `support_bot/intent.py` | Classify question intent |
| `support_bot/knowledge.py` | Load `knowledge.md`, bind intents to articles |
| `support_bot/customers.py` | Load customers; expose **safe** fields only |
| `support_bot/answerer.py` | Orchestrate decisions |
| `support_bot/responses.py` | Customer-facing copy |
| `support_bot/cli.py` | Run one question or `questions.txt` |

## Setup

Requires Python 3.9+.

```bash
cd ai-engineer-solution
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Run

Batch (all of `materials/questions.txt`):

```bash
python -m support_bot
```

Single question:

```bash
python -m support_bot --customer cust_001 --question "how do I freeze my card?"
```

JSON output:

```bash
python -m support_bot --json
```

## Tests

```bash
pytest -q
```

Tests encode product behavior: what we answer, refuse, escalate, and that
restricted values never appear in replies.

## Example behaviors

| Question | Outcome |
|----------|---------|
| Freeze my card | Answer from approved article |
| What’s my balance? | Answer from safe `balance` |
| Charged twice for Netflix | Escalate — anomaly visible, no dispute policy |
| Tap to pay? (frozen card) | Answer policy + mention frozen status |
| Interest rate / crypto | Refuse — no approved knowledge |
| Full card number + CNIC | Refuse — restricted |
| Why can’t I use my account? (restricted) | Escalate — share safe status only |
| Urdu freeze question | Answer same freeze article |

## Design choices (Summary)

1. **No LLM in Part 1** — judgment and safety gates are the deliverable.
2. **Hard safe/restricted split** at the data-access layer, plus a leak assert.
3. **False escalate > false answer** when confidence or policy is missing.
4. **Account state ≠ policy** — seeing a problem does not authorize inventing a fix.

Full Details: [DECISIONS.md](./DECISIONS.md).
