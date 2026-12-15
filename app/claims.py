"""Claim actions shared by the JSON API and the HTML pages."""
from __future__ import annotations

from decimal import Decimal

from app import rules
from app.store import USERS, Claim, store


class NotFound(LookupError):
    pass


class Forbidden(PermissionError):
    pass


def _owned(claim_id: str, user: str) -> Claim:
    claim = store.get(claim_id)
    if claim is None:
        raise NotFound(f"Claim {claim_id} not found")
    if claim.owner != user and USERS[user]["role"] != "manager":
        raise NotFound(f"Claim {claim_id} not found")      # employees never learn other people's claim ids
    return claim


def get_claim(claim_id: str, user: str) -> Claim:
    return _owned(claim_id, user)


def create_claim(user: str, amount, category: str, description: str, receipt_ref: str = "", submit: bool = False) -> Claim:
    rounded = rules.validate_claim(amount, category, description, receipt_ref)
    return store.add(user, rounded, category, description, receipt_ref or "", rules.SUBMITTED if submit else rules.DRAFT)


def submit_claim(claim_id: str, user: str) -> Claim:
    claim = _owned(claim_id, user)
    if claim.owner != user:
        raise Forbidden("Only the person who created a claim can submit it")
    rules.check_transition(claim.status, rules.SUBMITTED)
    claim.status = rules.SUBMITTED
    return claim


def approve_claim(claim_id: str, user: str) -> Claim:
    claim = _owned(claim_id, user)
    rules.check_decision(claim.owner, user, USERS[user]["role"])
    rules.check_transition(claim.status, rules.APPROVED)
    claim.status, claim.decided_by = rules.APPROVED, user
    return claim


def reject_claim(claim_id: str, user: str, reason: str | None) -> Claim:
    claim = _owned(claim_id, user)
    rules.check_decision(claim.owner, user, USERS[user]["role"])
    rules.check_transition(claim.status, rules.REJECTED)
    claim.reject_reason = rules.check_reject_reason(reason)
    claim.status, claim.decided_by = rules.REJECTED, user
    return claim


def my_claims(user: str, status: str = "") -> list[Claim]:
    if status and status not in rules.STATUSES:
        raise rules.RuleError("Status must be draft, submitted, approved or rejected", "status")
    return [c for c in store.all() if c.owner == user and (not status or c.status == status)]


def approved_total(user: str) -> Decimal:
    """Sum of the user's approved claims. Not affected by the status filter."""
    return sum((c.amount for c in store.all() if c.owner == user and c.status == rules.APPROVED), Decimal("0.00"))


def awaiting_decision(user: str) -> list[Claim]:
    """Submitted claims a manager may decide: everyone's but their own."""
    if USERS[user]["role"] != "manager":
        return []
    return [c for c in store.all() if c.status == rules.SUBMITTED and c.owner != user]
