"""Integration tests for EXP-3 description-length boundary and approvals display.

Cases: C9057, C9058, C9063, C9066, C9070
"""
from __future__ import annotations

import pytest

from tests.support import as_user, valid_claim

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# C9057 – Description whose trimmed length is below 10 is refused
# ---------------------------------------------------------------------------
@pytest.mark.case("C9057")
def test_description_trimmed_below_10_is_refused(api, reset_data, record_property):
    """A description that is only whitespace + 5 real chars (trimmed < 10) must be rejected."""
    record_property("qaforge_case", "C9057")

    # "  short  " trims to "short" (5 chars) – below the 10-char minimum
    body = valid_claim(
        amount="250.00",
        category="travel",
        description="  short  ",
        receipt_ref="",
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code == 422, (
        f"Expected 422 for short description, got {r.status_code}: {r.text}"
    )
    detail = r.json()
    # The error message must be exactly as specified
    error_text = str(detail)
    assert "Description must be at least 10 characters" in error_text, (
        f"Expected exact error message not found in: {detail}"
    )


# ---------------------------------------------------------------------------
# C9058 – Description whose trimmed length is exactly 10 is accepted
# ---------------------------------------------------------------------------
@pytest.mark.case("C9058")
def test_description_trimmed_exactly_10_is_accepted(api, reset_data, record_property):
    """A description that trims to exactly 10 chars must be stored as Draft."""
    record_property("qaforge_case", "C9058")

    # "  1234567890  " trims to "1234567890" (exactly 10 chars)
    description = "  1234567890  "
    body = valid_claim(
        amount="250.00",
        category="travel",
        description=description,
        receipt_ref="",
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code == 201, (
        f"Expected 201 for 10-char trimmed description, got {r.status_code}: {r.text}"
    )
    claim = r.json()
    assert claim["status"] == "draft", (
        f"Expected status 'draft', got {claim.get('status')!r}"
    )
    assert claim["description"] == description, (
        f"Expected description {description!r}, got {claim.get('description')!r}"
    )

    # Verify the claim is retrievable via GET
    claim_id = claim["id"]
    r2 = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r2.status_code == 200
    detail = r2.json()
    assert detail["status"] == "draft"
    assert detail["description"] == description


# ---------------------------------------------------------------------------
# C9063 – Submitted claim appears in manager approvals with 2-decimal amount
# ---------------------------------------------------------------------------
@pytest.mark.case("C9063")
def test_submitted_claim_in_approvals_with_two_decimal_amount(api, reset_data, record_property):
    """Amount 99.995 rounds to 100.00; the approvals list must show category and ₹100.00."""
    record_property("qaforge_case", "C9063")

    # Step 1: employee creates a draft claim with amount 99.995
    body = valid_claim(
        amount="99.995",
        category="travel",
        description="Taxi to airport",
        receipt_ref="",
    )
    r_create = api.post("/api/claims", json=body, headers=as_user("alex"))
    assert r_create.status_code == 201, (
        f"Claim creation failed: {r_create.status_code} {r_create.text}"
    )
    claim_id = r_create.json()["id"]

    # Step 2: employee submits the claim
    r_submit = api.post(f"/api/claims/{claim_id}/submit", headers=as_user("alex"))
    assert r_submit.status_code == 200, (
        f"Submit failed: {r_submit.status_code} {r_submit.text}"
    )
    assert r_submit.json()["status"] == "submitted"

    # Step 3: manager views approvals list
    r_approvals = api.get("/api/approvals", headers=as_user("morgan"))
    assert r_approvals.status_code == 200, (
        f"Approvals fetch failed: {r_approvals.status_code} {r_approvals.text}"
    )
    approvals = r_approvals.json()

    # Find the submitted claim in the approvals list
    matching = [a for a in approvals if a.get("id") == claim_id]
    assert len(matching) == 1, (
        f"Expected claim {claim_id} in approvals, found {len(matching)}. "
        f"All ids: {[a.get('id') for a in approvals]}"
    )
    row = matching[0]

    assert row["category"] == "travel", (
        f"Expected category 'travel', got {row.get('category')!r}"
    )
    # Amount must be displayed to 2 decimal places (rounded from 99.995 → 100.00)
    amount_val = row.get("amount")
    # Accept numeric 100.0 / 100.00 or string representations
    try:
        amount_float = float(amount_val)
    except (TypeError, ValueError):
        pytest.fail(f"Amount is not numeric: {amount_val!r}")
    assert abs(amount_float - 100.00) < 0.005, (
        f"Expected amount ~100.00, got {amount_val!r}"
    )


# ---------------------------------------------------------------------------
# C9066 – Submit travel claim; detail shows Submitted + 2-decimal amount;
#          approvals list shows same claim
# ---------------------------------------------------------------------------
@pytest.mark.case("C9066")
def test_submit_travel_claim_detail_and_approvals(api, reset_data, record_property):
    """Employee submits a travel claim; detail and approvals both reflect correct values."""
    record_property("qaforge_case", "C9066")

    # Step 1: create and immediately submit (submit=True)
    body = valid_claim(
        amount="2500",
        category="travel",
        description="Airport transfer",
        receipt_ref="",
        submit=True,
    )
    r_create = api.post("/api/claims", json=body, headers=as_user("alex"))
    assert r_create.status_code == 201, (
        f"Claim creation/submit failed: {r_create.status_code} {r_create.text}"
    )
    claim = r_create.json()
    claim_id = claim["id"]

    # Step 2: verify claim detail
    r_detail = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r_detail.status_code == 200, (
        f"Detail fetch failed: {r_detail.status_code} {r_detail.text}"
    )
    detail = r_detail.json()

    assert detail["status"] == "submitted", (
        f"Expected status 'submitted', got {detail.get('status')!r}"
    )
    assert detail["category"] == "travel", (
        f"Expected category 'travel', got {detail.get('category')!r}"
    )
    assert detail["description"] == "Airport transfer", (
        f"Expected description 'Airport transfer', got {detail.get('description')!r}"
    )
    try:
        amount_float = float(detail["amount"])
    except (TypeError, ValueError):
        pytest.fail(f"Amount is not numeric: {detail.get('amount')!r}")
    assert abs(amount_float - 2500.00) < 0.005, (
        f"Expected amount 2500.00, got {detail.get('amount')!r}"
    )

    # Step 3: manager views approvals list and finds the claim
    r_approvals = api.get("/api/approvals", headers=as_user("morgan"))
    assert r_approvals.status_code == 200, (
        f"Approvals fetch failed: {r_approvals.status_code} {r_approvals.text}"
    )
    approvals = r_approvals.json()

    matching = [a for a in approvals if a.get("id") == claim_id]
    assert len(matching) == 1, (
        f"Expected claim {claim_id} in approvals, found {len(matching)}. "
        f"All ids: {[a.get('id') for a in approvals]}"
    )
    row = matching[0]

    assert row["category"] == "travel", (
        f"Expected category 'travel' in approvals row, got {row.get('category')!r}"
    )
    try:
        row_amount = float(row["amount"])
    except (TypeError, ValueError):
        pytest.fail(f"Approvals row amount is not numeric: {row.get('amount')!r}")
    assert abs(row_amount - 2500.00) < 0.005, (
        f"Expected approvals amount 2500.00, got {row.get('amount')!r}"
    )


# ---------------------------------------------------------------------------
# C9070 – Description with leading/trailing spaces trimmed before min-length check
# ---------------------------------------------------------------------------
@pytest.mark.case("C9070")
def test_description_spaces_trimmed_before_min_length_check(api, reset_data, record_property):
    """'   taxi fare   ' trims to 'taxi fare' (9 chars) – below 10 – must be refused."""
    record_property("qaforge_case", "C9070")

    # "   taxi fare   " trims to "taxi fare" which is 9 characters – below the 10-char minimum
    body = valid_claim(
        amount="250",
        category="travel",
        description="   taxi fare   ",
        receipt_ref="",
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code == 422, (
        f"Expected 422 for description trimming to 9 chars, got {r.status_code}: {r.text}"
    )
    detail = r.json()
    error_text = str(detail)
    assert "Description must be at least 10 characters" in error_text, (
        f"Expected exact error message not found in: {detail}"
    )
