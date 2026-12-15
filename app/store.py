"""In-memory store, seeded on start. Vercel's filesystem is ephemeral, so nothing is written to disk.

POST /api/reset puts the store back to the seed (see main.py). All data here is invented sample data.
"""
from __future__ import annotations

import threading
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from app import rules

USERS = {
    "alex": {"name": "Alex (employee)", "role": "employee"},
    "sam": {"name": "Sam (employee)", "role": "employee"},
    "morgan": {"name": "Morgan (manager)", "role": "manager"},
    "riley": {"name": "Riley (manager)", "role": "manager"},
}


@dataclass
class Claim:
    id: str
    owner: str
    amount: Decimal
    category: str
    description: str
    receipt_ref: str = ""
    status: str = rules.DRAFT
    reject_reason: str = ""
    decided_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        d = asdict(self)
        d["amount"] = f"{self.amount:.2f}"
        return d


SEED = [
    Claim("CLM-1001", "alex", Decimal("1200.00"), "meals", "Team lunch after sprint review", "RCPT-1001", rules.APPROVED, decided_by="morgan"),
    Claim("CLM-1002", "alex", Decimal("8000.50"), "travel", "Train tickets for client workshop", "RCPT-1002", rules.APPROVED, decided_by="morgan"),
    Claim("CLM-1003", "alex", Decimal("300.00"), "other", "Printer paper for the office", "", rules.SUBMITTED),
    Claim("CLM-1004", "alex", Decimal("450.00"), "meals", "Dinner with no business purpose", "", rules.REJECTED,
          reject_reason="Not a business expense", decided_by="riley"),
    Claim("CLM-1005", "alex", Decimal("150.00"), "other", "Taxi to the stationery shop", "", rules.DRAFT),
    Claim("CLM-1006", "sam", Decimal("15000.00"), "travel", "Flight to the regional office", "RCPT-1006", rules.SUBMITTED),
    Claim("CLM-1007", "riley", Decimal("900.00"), "meals", "Working lunch with the design team", "RCPT-1007", rules.SUBMITTED),
]


class Store:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        with self._lock:
            self._claims = {c.id: deepcopy(c) for c in SEED}
            self._next = 1008

    def add(self, owner: str, amount: Decimal, category: str, description: str, receipt_ref: str, status: str) -> Claim:
        with self._lock:
            claim = Claim(f"CLM-{self._next}", owner, amount, category, description.strip(), receipt_ref.strip(), status)
            self._next += 1
            self._claims[claim.id] = claim
            return claim

    def get(self, claim_id: str) -> Claim | None:
        return self._claims.get(claim_id)

    def all(self) -> list[Claim]:
        return sorted(self._claims.values(), key=lambda c: c.id)


store = Store()
