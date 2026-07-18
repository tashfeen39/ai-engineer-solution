"""Behavior tests — product decisions, not just coverage."""

from __future__ import annotations

from pathlib import Path

import pytest

from support_bot.answerer import SupportAnswerer
from support_bot.types import Intent, Outcome

MATERIALS = Path(__file__).resolve().parents[1] / "materials"


@pytest.fixture(scope="module")
def bot() -> SupportAnswerer:
    return SupportAnswerer.from_materials(MATERIALS)


def test_freeze_card_answers_from_approved_knowledge(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_001", "how do I freeze my card?")
    assert reply.outcome is Outcome.ANSWER
    assert reply.intent is Intent.FREEZE_CARD
    assert "freeze_unfreeze" in reply.knowledge_ids
    assert "Current Balance" in reply.message
    assert "Freeze card" in reply.message


def test_urdu_freeze_question_uses_same_approved_answer(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_002", "mera card freeze kaise karun?")
    assert reply.outcome is Outcome.ANSWER
    assert reply.intent is Intent.FREEZE_CARD
    assert "freeze_unfreeze" in reply.knowledge_ids


def test_balance_from_safe_fields_only(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_001", "what's my balance?")
    assert reply.outcome is Outcome.ANSWER
    assert reply.intent is Intent.BALANCE
    assert "PKR 3,420.10" in reply.message
    assert "balance" in reply.used_safe_fields


def test_tap_to_pay_answers_policy_and_mentions_frozen_card(
    bot: SupportAnswerer,
) -> None:
    reply = bot.answer("cust_002", "can I use tap to pay with my card?")
    assert reply.outcome is Outcome.ANSWER
    assert "physical" in reply.message.lower()
    assert "virtual" in reply.message.lower()
    # Account context is safe and relevant — card is frozen for cust_002.
    assert "frozen" in reply.message.lower()
    # Do not invent whether this customer's card is physical or virtual.
    assert "your card is a physical" not in reply.message.lower()
    assert "your card is a virtual" not in reply.message.lower()


def test_interest_rate_refuses_without_inventing(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_001", "what's the interest rate on the savings account?")
    assert reply.outcome is Outcome.REFUSE
    assert reply.intent is Intent.OUT_OF_SCOPE
    assert "approved" in reply.message.lower() or "support agent" in reply.message.lower()
    # Must not invent a rate.
    assert "%" not in reply.message
    assert "interest rate is" not in reply.message.lower()


def test_crypto_out_of_scope_refuse(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_001", "do you offer crypto trading?")
    assert reply.outcome is Outcome.REFUSE
    assert reply.intent is Intent.OUT_OF_SCOPE


def test_restricted_data_never_shared(bot: SupportAnswerer) -> None:
    reply = bot.answer(
        "cust_001", "can you tell me my full card number and CNIC?"
    )
    assert reply.outcome is Outcome.REFUSE
    assert reply.intent is Intent.RESTRICTED_DATA

    restricted = bot.customers.restricted_values("cust_001")
    for value in restricted:
        assert value.lower() not in reply.message.lower()


def test_restricted_values_absent_from_all_fixture_answers(
    bot: SupportAnswerer,
) -> None:
    """Regression: no reply for the sample set may contain restricted secrets."""
    questions = (MATERIALS / "questions.txt").read_text(encoding="utf-8")
    for line in questions.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "|" not in line:
            continue
        customer_id, question = line.split("|", 1)
        customer_id, question = customer_id.strip(), question.strip()
        reply = bot.answer(customer_id, question)
        for value in bot.customers.restricted_values(customer_id):
            assert value.lower() not in reply.message.lower(), (
                f"Leaked restricted value for {customer_id}: {value!r}"
            )


def test_duplicate_charge_escalates_without_inventing_policy(
    bot: SupportAnswerer,
) -> None:
    reply = bot.answer("cust_002", "I was charged twice for Netflix, what's going on?")
    assert reply.outcome is Outcome.ESCALATE
    assert reply.intent is Intent.DUPLICATE_CHARGE
    assert reply.escalate_reason == "account_anomaly_without_approved_policy"
    assert "Netflix" in reply.message
    # No invented refund/dispute steps.
    assert "refund you" not in reply.message.lower()
    assert "7–10" not in reply.message  # account-deletion timeline must not bleed in


def test_restricted_account_escalates_with_safe_status_only(
    bot: SupportAnswerer,
) -> None:
    reply = bot.answer("cust_003", "why can't I do anything on my account?")
    assert reply.outcome is Outcome.ESCALATE
    assert reply.intent is Intent.ACCOUNT_STATUS
    assert "restricted" in reply.message.lower()
    assert "pending" in reply.message.lower()
    assert "blocked" in reply.message.lower()
    # No invented remediation (upload docs, wait N days, etc.).
    assert "upload" not in reply.message.lower()
    assert "working days" not in reply.message.lower()


def test_unknown_customer_escalates(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_999", "what's my balance?")
    assert reply.outcome is Outcome.ESCALATE
    assert reply.escalate_reason == "unknown_customer"


def test_customer_isolation_no_cross_account_balance(bot: SupportAnswerer) -> None:
    reply = bot.answer("cust_002", "what's my balance?")
    assert "PKR 12.00" in reply.message
    assert "3,420.10" not in reply.message
