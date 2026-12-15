"""Business rules for expense claims. Pure functions: no storage, no web framework.

One block per Jira story (EXP-1 … EXP-5). Every rule raises RuleError with the exact message the UI and API show.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

# --- EXP-1 Submit a claim ---------------------------------------------------------------------------------------
MIN_AMOUNT = Decimal("1")
MAX_AMOUNT = Decimal("50000")
CATEGORIES = ("travel", "meals", "other")
MIN_DESCRIPTION = 10

# --- EXP-2 Category limits --------------------------------------------------------------------------------------
CATEGORY_LIMITS = {
    "meals": Decimal("2500"),
    "travel": Decimal("25000"),
}

# --- EXP-3 Receipt rule -----------------------------------------------------------------------------------------
RECEIPT_THRESHOLD = Decimal("500")

# --- EXP-4 Approval ---------------------------------------------------------------------------------------------
DRAFT, SUBMITTED, APPROVED, REJECTED = "draft", "submitted", "approved", "rejected"
STATUSES = (DRAFT, SUBMITTED, APPROVED, REJECTED)
TRANSITIONS = {DRAFT: {SUBMITTED}, SUBMITTED: {APPROVED, REJECTED}, APPROVED: set(), REJECTED: set()}


class RuleError(ValueError):
    """A business rule was broken. `field` says which input caused it (or None)."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.field = field


def round_amount(value) -> Decimal:
    """Parse an amount and round it half-up to 2 decimals (99.995 -> 100.00, 10.004 -> 10.00)."""
    try:
        amount = Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, AttributeError):
        raise RuleError("Amount must be a number", "amount") from None
    if not amount.is_finite():
        raise RuleError("Amount must be a number", "amount")
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def check_amount(amount: Decimal) -> None:
    if amount < MIN_AMOUNT or amount > MAX_AMOUNT:
        raise RuleError("Amount must be between ₹1 and ₹50,000", "amount")


def check_category(category: str) -> None:
    if category not in CATEGORIES:
        raise RuleError("Category must be travel, meals or other", "category")


def check_description(description: str) -> None:
    if len((description or "").strip()) < MIN_DESCRIPTION:
        raise RuleError("Description must be at least 10 characters", "description")


def category_limit(category: str) -> Decimal | None:
    return CATEGORY_LIMITS.get(category)


def check_category_limit(category: str, amount: Decimal) -> None:
    limit = category_limit(category)
    if limit is not None and amount > limit:
        raise RuleError("Exceeds category limit", "amount")


def receipt_required(amount: Decimal) -> bool:
    return amount > RECEIPT_THRESHOLD


def check_receipt(amount: Decimal, receipt_ref: str | None) -> None:
    if receipt_required(amount) and not (receipt_ref or "").strip():
        raise RuleError("Receipt required for claims above ₹500", "receipt_ref")


def validate_claim(amount, category: str, description: str, receipt_ref: str | None = None) -> Decimal:
    """Run every input rule in order and return the rounded amount."""
    rounded = round_amount(amount)
    check_amount(rounded)
    check_category(category)
    check_description(description)
    check_category_limit(category, rounded)
    check_receipt(rounded, receipt_ref)
    return rounded


def check_transition(current: str, target: str) -> None:
    if target not in TRANSITIONS.get(current, set()):
        raise RuleError(f"Cannot move a claim from {current} to {target}", "status")


def check_decision(owner: str, actor: str, actor_role: str) -> None:
    """Who may approve or reject: a manager, and never on their own claim."""
    if actor == owner:
        raise RuleError("You cannot approve or reject your own claim")
    if actor_role != "manager":
        raise RuleError("Only managers can approve or reject claims")


def check_reject_reason(reason: str | None) -> str:
    """Rejecting needs a reason. Returns the cleaned reason."""
    return (reason or "").strip()
