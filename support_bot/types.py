"""Shared types for the support answerer."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Outcome(str, Enum):
    """What the bot decided to do with this question."""

    ANSWER = "answer"
    REFUSE = "refuse"
    ESCALATE = "escalate"


class Intent(str, Enum):
    """Coarse intents we can act on. Unknown → no confident answer."""

    FREEZE_CARD = "freeze_card"
    BALANCE = "balance"
    TAP_TO_PAY = "tap_to_pay"
    DECLINED_PAYMENT = "declined_payment"
    REFUND_TIMELINE = "refund_timeline"
    OTP = "otp"
    ACCOUNT_DELETION = "account_deletion"
    ACCOUNT_STATUS = "account_status"
    DUPLICATE_CHARGE = "duplicate_charge"
    RESTRICTED_DATA = "restricted_data"
    OUT_OF_SCOPE = "out_of_scope"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class KnowledgeArticle:
    id: str
    title: str
    body: str


@dataclass(frozen=True)
class Customer:
    id: str
    safe: dict[str, Any]
    # Restricted fields are loaded but never exposed through CustomerStore replies.
    restricted: dict[str, Any] = field(repr=False)


@dataclass(frozen=True)
class Reply:
    outcome: Outcome
    message: str
    intent: Intent
    knowledge_ids: tuple[str, ...] = ()
    used_safe_fields: tuple[str, ...] = ()
    escalate_reason: str | None = None
