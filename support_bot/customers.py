"""Customer account access with a hard safe/restricted boundary."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from support_bot.types import Customer

# Fields the bot may read and, when relevant, mention to the authenticated customer.
SAFE_FIELD_ALLOWLIST = frozenset(
    {
        "firstName",
        "accountStatus",
        "balance",
        "cardStatus",
        "kyc",
        "recentTransactions",
    }
)

# Field names / aliases that must never appear in a reply payload.
RESTRICTED_FIELD_NAMES = frozenset(
    {
        "cnic",
        "pan",
        "iban",
        "national id",
        "nationalid",
        "card number",
        "full card",
        "full card number",
        "account number",
    }
)


class CustomerStore:
    def __init__(self, customers: dict[str, Customer]) -> None:
        self._customers = customers

    @classmethod
    def from_path(cls, path: Path) -> CustomerStore:
        raw = json.loads(path.read_text(encoding="utf-8"))
        customers: dict[str, Customer] = {}
        for row in raw["customers"]:
            customers[row["id"]] = Customer(
                id=row["id"],
                safe=dict(row["safe"]),
                restricted=dict(row.get("restricted", {})),
            )
        return cls(customers)

    def get(self, customer_id: str) -> Customer | None:
        return self._customers.get(customer_id)

    def safe_fields(self, customer_id: str) -> dict[str, Any] | None:
        """Return only allowlisted safe fields. Restricted keys are never included."""
        customer = self.get(customer_id)
        if customer is None:
            return None
        return {
            key: value
            for key, value in customer.safe.items()
            if key in SAFE_FIELD_ALLOWLIST
        }

    def restricted_values(self, customer_id: str) -> list[str]:
        """Values used only for leak-detection tests — not for answering."""
        customer = self.get(customer_id)
        if customer is None:
            return []
        values: list[str] = []
        for value in customer.restricted.values():
            if value is None:
                continue
            values.append(str(value))
            # Also catch partial PAN forms without spaces.
            values.append(str(value).replace(" ", ""))
        return values
