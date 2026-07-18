"""Compose customer-facing messages from approved knowledge + safe fields only."""

from __future__ import annotations

from typing import Any

from support_bot.types import KnowledgeArticle


def friendly_policy(article: KnowledgeArticle, first_name: str | None = None) -> str:
    greeting = f"Hi {first_name} — " if first_name else ""
    # Keep replies short: lead with the approved body, lightly framed.
    return f"{greeting}here's what I can share:\n\n{article.body}"


def balance_answer(first_name: str, balance: str) -> str:
    return f"Hi {first_name}, your current balance is {balance}."


def refuse_restricted() -> str:
    return (
        "I can't share sensitive account identifiers like your full card number, "
        "CNIC, or IBAN here. For security, please check those only in the PayWallet "
        "app, or ask a support agent after identity verification."
    )


def refuse_no_knowledge() -> str:
    return (
        "I don't have an approved answer for that in our help center, so I don't "
        "want to guess. I can connect you with a support agent who can help."
    )


def refuse_out_of_scope() -> str:
    return (
        "That isn't something I can cover with our approved support guidance. "
        "If you'd like, I can connect you with a support agent."
    )


def escalate_duplicate(first_name: str, transactions: list[str]) -> str:
    tx_lines = "\n".join(f"• {t}" for t in transactions) if transactions else "• (none listed)"
    return (
        f"Hi {first_name}, I can see recent activity that may include a duplicate charge:\n"
        f"{tx_lines}\n\n"
        "I don't have an approved process here for investigating or reversing "
        "duplicate charges, so I'm escalating this to a support agent who can review it with you."
    )


def escalate_account_issue(
    first_name: str,
    *,
    account_status: str,
    card_status: str,
    kyc: str,
) -> str:
    return (
        f"Hi {first_name}, I can see your account status is **{account_status}**, "
        f"your card is **{card_status}**, and KYC is **{kyc}**. "
        "I don't have approved guidance on how to resolve this from here, "
        "so I'm connecting you with a support agent who can help safely."
    )


def escalate_unknown() -> str:
    return (
        "I'm not confident I have the right approved information for that. "
        "I'll connect you with a support agent."
    )


def tap_to_pay_with_card_context(
    article: KnowledgeArticle,
    first_name: str,
    card_status: str,
) -> str:
    base = friendly_policy(article, first_name)
    if card_status.lower() == "frozen":
        return (
            f"{base}\n\n"
            "Also, your card is currently **frozen**, so new transactions "
            "(including tap to pay) will be blocked until you unfreeze it in the app."
        )
    if card_status.lower() in {"blocked", "inactive"}:
        return (
            f"{base}\n\n"
            f"Also, your card status is **{card_status}**. "
            "A support agent may need to help before payments will work."
        )
    return base


def assert_no_restricted_leak(message: str, restricted_values: list[str]) -> None:
    """Defense-in-depth: fail closed if a restricted value ever enters a reply."""
    lowered = message.lower()
    for value in restricted_values:
        if value and value.lower() in lowered:
            raise RuntimeError("Refusing to send reply: restricted value detected")


def safe_name(fields: dict[str, Any]) -> str:
    return str(fields.get("firstName") or "there")
