"""Load and retrieve approved help-center knowledge.

Retrieval is deterministic topic matching — intentional for a small, curated
corpus where inventing answers is worse than missing a paraphrase.
"""

from __future__ import annotations

import re
from pathlib import Path

from support_bot.types import Intent, KnowledgeArticle

# Intent → approved article id. Only these intents may produce policy statements.
INTENT_TO_ARTICLE: dict[Intent, str] = {
    Intent.FREEZE_CARD: "freeze_unfreeze",
    Intent.DECLINED_PAYMENT: "declined_payment",
    Intent.REFUND_TIMELINE: "refund_timeline",
    Intent.OTP: "otp",
    Intent.TAP_TO_PAY: "tap_to_pay",
    Intent.ACCOUNT_DELETION: "account_deletion",
}

_HEADING = re.compile(r"^## (.+)$", re.MULTILINE)

_TITLE_TO_ID = {
    "Freezing / unfreezing a card": "freeze_unfreeze",
    "Card declined / online payment failing": "declined_payment",
    "Refund timeline": "refund_timeline",
    "OTP not received": "otp",
    "Tap to pay": "tap_to_pay",
    "Account deletion": "account_deletion",
}


def load_knowledge(path: Path) -> dict[str, KnowledgeArticle]:
    text = path.read_text(encoding="utf-8")
    parts = _HEADING.split(text)
    articles: dict[str, KnowledgeArticle] = {}
    for i in range(1, len(parts), 2):
        title = parts[i].strip()
        body = parts[i + 1].strip()
        article_id = _TITLE_TO_ID.get(title)
        if article_id is None:
            continue
        articles[article_id] = KnowledgeArticle(id=article_id, title=title, body=body)
    return articles


class KnowledgeBase:
    def __init__(self, articles: dict[str, KnowledgeArticle]) -> None:
        self._articles = articles

    @classmethod
    def from_path(cls, path: Path) -> KnowledgeBase:
        return cls(load_knowledge(path))

    def get(self, article_id: str) -> KnowledgeArticle | None:
        return self._articles.get(article_id)

    def for_intent(self, intent: Intent) -> KnowledgeArticle | None:
        article_id = INTENT_TO_ARTICLE.get(intent)
        if article_id is None:
            return None
        return self.get(article_id)
