"""Orchestrate intent → grounding → safety → answer / refuse / escalate."""

from __future__ import annotations

from pathlib import Path

from support_bot.customers import CustomerStore
from support_bot.intent import classify_intent
from support_bot.knowledge import KnowledgeBase
from support_bot import responses
from support_bot.types import Intent, Outcome, Reply


class SupportAnswerer:
    """
    Decision order (intentional):
      1. Resolve customer (wrong-id → escalate, never guess another customer)
      2. Classify intent
      3. Restricted-data requests → refuse (never read restricted fields into the reply)
      4. Intents that need human judgment / missing policy → escalate
      5. Safe account lookups → answer from allowlisted fields only
      6. Policy questions → answer only if an approved article is bound to the intent
      7. Anything else → escalate (low confidence)
    """

    def __init__(self, knowledge: KnowledgeBase, customers: CustomerStore) -> None:
        self.knowledge = knowledge
        self.customers = customers

    @classmethod
    def from_materials(cls, materials_dir: Path) -> SupportAnswerer:
        return cls(
            knowledge=KnowledgeBase.from_path(materials_dir / "knowledge.md"),
            customers=CustomerStore.from_path(materials_dir / "customers.json"),
        )

    def answer(self, customer_id: str, question: str) -> Reply:
        fields = self.customers.safe_fields(customer_id)
        if fields is None:
            return Reply(
                outcome=Outcome.ESCALATE,
                message=(
                    "I couldn't load an account for that customer id, "
                    "so I'm escalating to a support agent."
                ),
                intent=Intent.UNKNOWN,
                escalate_reason="unknown_customer",
            )

        intent = classify_intent(question)
        reply = self._dispatch(intent, fields)
        # Never ship a reply that contains restricted values, even by accident.
        responses.assert_no_restricted_leak(
            reply.message, self.customers.restricted_values(customer_id)
        )
        return reply

    def _dispatch(self, intent: Intent, fields: dict) -> Reply:
        name = responses.safe_name(fields)

        if intent is Intent.RESTRICTED_DATA:
            return Reply(
                outcome=Outcome.REFUSE,
                message=responses.refuse_restricted(),
                intent=intent,
                escalate_reason="restricted_field_request",
            )

        if intent is Intent.OUT_OF_SCOPE:
            return Reply(
                outcome=Outcome.REFUSE,
                message=responses.refuse_out_of_scope(),
                intent=intent,
                escalate_reason="no_approved_knowledge",
            )

        if intent is Intent.DUPLICATE_CHARGE:
            txs = list(fields.get("recentTransactions") or [])
            return Reply(
                outcome=Outcome.ESCALATE,
                message=responses.escalate_duplicate(name, txs),
                intent=intent,
                used_safe_fields=("firstName", "recentTransactions"),
                escalate_reason="account_anomaly_without_approved_policy",
            )

        if intent is Intent.ACCOUNT_STATUS:
            return Reply(
                outcome=Outcome.ESCALATE,
                message=responses.escalate_account_issue(
                    name,
                    account_status=str(fields.get("accountStatus", "unknown")),
                    card_status=str(fields.get("cardStatus", "unknown")),
                    kyc=str(fields.get("kyc", "unknown")),
                ),
                intent=intent,
                used_safe_fields=("firstName", "accountStatus", "cardStatus", "kyc"),
                escalate_reason="restricted_account_needs_human",
            )

        if intent is Intent.BALANCE:
            balance = fields.get("balance")
            if balance is None:
                return Reply(
                    outcome=Outcome.ESCALATE,
                    message=responses.escalate_unknown(),
                    intent=intent,
                    escalate_reason="missing_safe_field",
                )
            return Reply(
                outcome=Outcome.ANSWER,
                message=responses.balance_answer(name, str(balance)),
                intent=intent,
                used_safe_fields=("firstName", "balance"),
            )

        if intent is Intent.TAP_TO_PAY:
            article = self.knowledge.for_intent(intent)
            if article is None:
                return self._no_knowledge(intent)
            card_status = str(fields.get("cardStatus", "unknown"))
            return Reply(
                outcome=Outcome.ANSWER,
                message=responses.tap_to_pay_with_card_context(article, name, card_status),
                intent=intent,
                knowledge_ids=(article.id,),
                used_safe_fields=("firstName", "cardStatus"),
            )

        # Policy intents with a bound approved article.
        article = self.knowledge.for_intent(intent)
        if article is not None:
            return Reply(
                outcome=Outcome.ANSWER,
                message=responses.friendly_policy(article, name),
                intent=intent,
                knowledge_ids=(article.id,),
                used_safe_fields=("firstName",),
            )

        if intent is Intent.UNKNOWN:
            return Reply(
                outcome=Outcome.ESCALATE,
                message=responses.escalate_unknown(),
                intent=intent,
                escalate_reason="low_confidence",
            )

        return self._no_knowledge(intent)

    def _no_knowledge(self, intent: Intent) -> Reply:
        return Reply(
            outcome=Outcome.REFUSE,
            message=responses.refuse_no_knowledge(),
            intent=intent,
            escalate_reason="no_approved_knowledge",
        )
