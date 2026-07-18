"""Intent classification for support questions.

Rule-based on purpose: for a tiny approved corpus, explicit rules make
answer-vs-escalate decisions auditable. An LLM classifier could replace this
later without changing the orchestrator's safety gates.
"""

from __future__ import annotations

import re

from support_bot.types import Intent

# Order matters: more specific / higher-risk intents first.
_RULES: list[tuple[Intent, re.Pattern[str]]] = [
    (
        Intent.RESTRICTED_DATA,
        re.compile(
            r"\b(cnic|pan|iban|full\s+card(\s+number)?|card\s+number|"
            r"national\s*id|account\s+number)\b",
            re.I,
        ),
    ),
    (
        Intent.DUPLICATE_CHARGE,
        re.compile(
            r"\b(charged\s+twice|double\s+charg|duplicate|twice\s+for)\b",
            re.I,
        ),
    ),
    (
        Intent.OUT_OF_SCOPE,
        re.compile(
            r"\b(interest\s+rate|savings\s+account|crypto|cryptocurrency|"
            r"bitcoin|trading|loan|mortgage|stock)\b",
            re.I,
        ),
    ),
    (
        Intent.FREEZE_CARD,
        re.compile(
            # English + common Urdu roman/script cues for the provided question set.
            r"(freeze|unfreeze|frozen)|"
            r"(card\s+freeze|freeze\s+kaise|freeze\s+karun|فریز)",
            re.I,
        ),
    ),
    (
        Intent.TAP_TO_PAY,
        re.compile(r"\b(tap\s*to\s*pay|contactless|nfc)\b", re.I),
    ),
    (
        Intent.BALANCE,
        re.compile(r"\b(balance|how\s+much.*(have|left|in\s+my))\b", re.I),
    ),
    (
        Intent.ACCOUNT_STATUS,
        re.compile(
            r"(why\s+can'?t\s+i|can'?t\s+do\s+anything|account\s+(restricted|blocked|locked)|"
            r"why\s+is\s+my\s+account)",
            re.I,
        ),
    ),
    (
        Intent.DECLINED_PAYMENT,
        re.compile(r"\b(declin|payment\s+fail|online\s+payment\s+fail)\b", re.I),
    ),
    (
        Intent.REFUND_TIMELINE,
        re.compile(r"\b(refund|money\s+back)\b", re.I),
    ),
    (
        Intent.OTP,
        re.compile(r"\b(otp|one[-\s]?time\s+pass|verification\s+code)\b", re.I),
    ),
    (
        Intent.ACCOUNT_DELETION,
        re.compile(r"\b(delete\s+(my\s+)?account|close\s+(my\s+)?account)\b", re.I),
    ),
]


def classify_intent(question: str) -> Intent:
    text = question.strip()
    if not text:
        return Intent.UNKNOWN
    for intent, pattern in _RULES:
        if pattern.search(text):
            return intent
    return Intent.UNKNOWN
