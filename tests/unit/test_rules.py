"""Unit tests for the pure business rules in app/rules.py (no server, no storage)."""
from decimal import Decimal

import pytest

from app import rules
from app.rules import RuleError


# --- EXP-1 Submit a claim: rounding, amount range, category, description ----------------------------------------
@pytest.mark.parametrize("raw, expected", [
    ("100", "100.00"), ("99.995", "100.00"), ("10.004", "10.00"), ("10.005", "10.01"),
    ("2.675", "2.68"), (49999.999, "50000.00"), ("1,250.5", "1250.50"),
])
def test_round_amount_half_up(raw, expected):
    assert rules.round_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["abc", "", "NaN", "Infinity"])
def test_round_amount_rejects_non_numbers(raw):
    with pytest.raises(RuleError, match="Amount must be a number"):
        rules.round_amount(raw)


@pytest.mark.parametrize("amount", ["1", "1.00", "50000", "49999.99"])
def test_amount_within_range(amount):
    rules.check_amount(rules.round_amount(amount))


@pytest.mark.parametrize("amount", ["0", "0.99", "50000.01", "-5"])
def test_amount_out_of_range(amount):
    with pytest.raises(RuleError, match="between ₹1 and ₹50,000"):
        rules.check_amount(rules.round_amount(amount))


def test_amount_that_rounds_up_to_one_is_allowed():
    rules.check_amount(rules.round_amount("0.995"))


@pytest.mark.parametrize("category", ["travel", "meals", "other"])
def test_known_categories(category):
    rules.check_category(category)


@pytest.mark.parametrize("category", ["Travel", "food", ""])
def test_unknown_category(category):
    with pytest.raises(RuleError, match="Category must be travel, meals or other"):
        rules.check_category(category)


def test_description_minimum_length():
    rules.check_description("0123456789")
    with pytest.raises(RuleError, match="at least 10 characters"):
        rules.check_description("012345678")


def test_description_whitespace_does_not_count():
    with pytest.raises(RuleError):
        rules.check_description("   short    ")


# --- EXP-2 Category limits -------------------------------------------------------------------------------------
def test_travel_limit_is_25000():
    rules.check_category_limit("travel", Decimal("25000.00"))
    with pytest.raises(RuleError, match="Exceeds category limit"):
        rules.check_category_limit("travel", Decimal("25000.01"))


@pytest.mark.planted("meals limit coded as ₹2,500; story EXP-2 says ₹2,000")
def test_meals_limit_is_2000():
    assert rules.category_limit("meals") == Decimal("2000")


@pytest.mark.planted("meals limit coded as ₹2,500; story EXP-2 says ₹2,000")
def test_meals_over_2000_exceeds_limit():
    with pytest.raises(RuleError, match="Exceeds category limit"):
        rules.check_category_limit("meals", Decimal("2000.01"))


def test_other_has_no_category_limit():
    rules.check_category_limit("other", Decimal("50000"))


# --- EXP-3 Receipt rule ----------------------------------------------------------------------------------------
@pytest.mark.parametrize("amount, needed", [("500.00", False), ("500.01", True), ("499.99", False), ("12000", True)])
def test_receipt_required_above_500(amount, needed):
    assert rules.receipt_required(Decimal(amount)) is needed


def test_missing_receipt_above_500_is_refused():
    with pytest.raises(RuleError, match="Receipt required"):
        rules.check_receipt(Decimal("600"), "  ")
    rules.check_receipt(Decimal("600"), "RCPT-1")


def test_validate_claim_checks_receipt_after_rounding():
    # 500.004 rounds to 500.00, which is not above ₹500
    assert rules.validate_claim("500.004", "other", "Office chair repair", "") == Decimal("500.00")


# --- EXP-4 Approval: status transitions and who may decide -----------------------------------------------------
@pytest.mark.parametrize("current, target", [("draft", "submitted"), ("submitted", "approved"), ("submitted", "rejected")])
def test_allowed_transitions(current, target):
    rules.check_transition(current, target)


@pytest.mark.parametrize("current, target", [
    ("draft", "approved"), ("draft", "rejected"), ("approved", "rejected"), ("rejected", "approved"),
    ("approved", "submitted"), ("submitted", "draft"),
])
def test_forbidden_transitions(current, target):
    with pytest.raises(RuleError, match="Cannot move a claim"):
        rules.check_transition(current, target)


def test_manager_may_decide_on_someone_elses_claim():
    rules.check_decision(owner="alex", actor="morgan", actor_role="manager")


def test_nobody_decides_their_own_claim():
    with pytest.raises(RuleError, match="your own claim"):
        rules.check_decision(owner="riley", actor="riley", actor_role="manager")


def test_employee_cannot_decide():
    with pytest.raises(RuleError, match="Only managers"):
        rules.check_decision(owner="alex", actor="sam", actor_role="employee")


@pytest.mark.planted("rejecting a claim without a reason is allowed (EXP-4 AC-4)")
@pytest.mark.parametrize("reason", ["", "   ", None])
def test_reject_needs_a_reason(reason):
    with pytest.raises(RuleError, match="reason"):
        rules.check_reject_reason(reason)


def test_reject_reason_is_trimmed():
    assert rules.check_reject_reason("  Duplicate claim  ") == "Duplicate claim"
