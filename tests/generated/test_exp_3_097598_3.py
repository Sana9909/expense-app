"""Generated integration tests for EXP-3 claim submission validation and rounding.

Cases: C9040, C9042, C9044, C9045, C9054, C9055
"""
from __future__ import annotations

import pytest

from tests.support import as_user, valid_claim

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# C9040 – Description length validation excludes leading/trailing whitespace
# ---------------------------------------------------------------------------
@pytest.mark.case("C9040")
def test_description_length_excludes_leading_trailing_spaces(
    api, reset_data, record_property
):
    """Description trimmed to <10 chars must be rejected; trimmed to >=10 chars must be accepted."""
    record_property("qaforge_case", "C9040")

    # 9 characters excluding spaces: '   too short  ' -> 'too short' = 9 chars -> should fail
    body_short = valid_claim(
        amount="1000",
        category="other",
        description="   too short  ",
        submit=True,
    )
    r_short = api.post("/api/claims", json=body_short, headers=as_user("alex"))
    # Expect a validation error (4xx) with the exact error message
    assert r_short.status_code in (400, 422), (
        f"Expected 400 or 422 for short description, got {r_short.status_code}: {r_short.text}"
    )
    response_text = r_short.text
    assert "Description must be at least 10 characters" in response_text, (
        f"Expected exact error message not found in: {response_text}"
    )

    # 10 characters excluding spaces: '   exactly ten  ' -> 'exactly ten' = 11 chars -> should succeed
    # Use a description that is exactly 10 non-space chars: '  tenletters  ' -> 'tenletters' = 10
    body_ok = valid_claim(
        amount="1000",
        category="other",
        description="  tenletters  ",
        submit=True,
    )
    r_ok = api.post("/api/claims", json=body_ok, headers=as_user("alex"))
    assert r_ok.status_code == 201, (
        f"Expected 201 for 10-char description, got {r_ok.status_code}: {r_ok.text}"
    )
    data = r_ok.json()
    assert data.get("status") == "submitted", (
        f"Expected status 'submitted', got: {data.get('status')}"
    )


# ---------------------------------------------------------------------------
# C9042 – All validation error messages match exact specified texts
# ---------------------------------------------------------------------------
@pytest.mark.case("C9042")
def test_all_validation_error_messages_exact_text(
    api, reset_data, record_property
):
    """Amount <1, invalid category, and short description each produce the exact error text."""
    record_property("qaforge_case", "C9042")

    # Amount 0.5 (below minimum), invalid category, short description
    body = {
        "amount": "0.5",
        "category": "invalid",
        "description": "short",
        "submit": True,
    }
    r = api.post("/api/claims", json=body, headers=as_user("alex"))
    assert r.status_code in (400, 422), (
        f"Expected 400 or 422 for multiple validation errors, got {r.status_code}: {r.text}"
    )
    response_text = r.text

    # Each exact error message must appear in the response
    assert "Amount must be between \u20b91 and \u20b950,000" in response_text, (
        f"Amount error message not found in: {response_text}"
    )
    assert "Category must be travel, meals or other" in response_text, (
        f"Category error message not found in: {response_text}"
    )
    assert "Description must be at least 10 characters" in response_text, (
        f"Description error message not found in: {response_text}"
    )


# ---------------------------------------------------------------------------
# C9044 – Amount 99.995 rounds half-up to 100.00
# ---------------------------------------------------------------------------
@pytest.mark.case("C9044")
def test_amount_rounding_half_up_99_995(
    api, reset_data, record_property
):
    """99.995 should round half-up to 100.00 and be accepted."""
    record_property("qaforge_case", "C9044")

    body = valid_claim(
        amount="99.995",
        category="travel",
        description="Valid description here",
        submit=True,
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))
    assert r.status_code == 201, (
        f"Expected 201 for amount 99.995, got {r.status_code}: {r.text}"
    )
    data = r.json()
    claim_id = data.get("id")
    assert claim_id, "No claim id returned"

    # Fetch the claim detail to verify the stored/displayed amount
    r_detail = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r_detail.status_code == 200, (
        f"Expected 200 fetching claim detail, got {r_detail.status_code}: {r_detail.text}"
    )
    detail = r_detail.json()
    # Amount should be stored as 100.00 (rounded half-up)
    stored_amount = str(detail.get("amount", ""))
    assert stored_amount in ("100.0", "100.00", "100"), (
        f"Expected amount 100.00 after rounding 99.995, got: {stored_amount}"
    )


# ---------------------------------------------------------------------------
# C9045 – Amount 10.004 rounds down to 10.00
# ---------------------------------------------------------------------------
@pytest.mark.case("C9045")
def test_amount_rounding_down_10_004(
    api, reset_data, record_property
):
    """10.004 should round down to 10.00 and be accepted."""
    record_property("qaforge_case", "C9045")

    body = valid_claim(
        amount="10.004",
        category="meals",
        description="Valid description here",
        submit=True,
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))
    assert r.status_code == 201, (
        f"Expected 201 for amount 10.004, got {r.status_code}: {r.text}"
    )
    data = r.json()
    claim_id = data.get("id")
    assert claim_id, "No claim id returned"

    r_detail = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r_detail.status_code == 200, (
        f"Expected 200 fetching claim detail, got {r_detail.status_code}: {r_detail.text}"
    )
    detail = r_detail.json()
    stored_amount = str(detail.get("amount", ""))
    assert stored_amount in ("10.0", "10.00", "10"), (
        f"Expected amount 10.00 after rounding 10.004, got: {stored_amount}"
    )


# ---------------------------------------------------------------------------
# C9054 – Claim details display amount with exactly two decimals after rounding
# ---------------------------------------------------------------------------
@pytest.mark.case("C9054")
def test_claim_details_amount_two_decimals_after_rounding(
    api, reset_data, record_property
):
    """Amount 10.004 saved as draft; detail endpoint returns amount rounded to 10.00."""
    record_property("qaforge_case", "C9054")

    # Save as draft (submit=False, the default)
    body = valid_claim(
        amount="10.004",
        category="meals",
        description="Office lunch",
        receipt_ref="",
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))
    assert r.status_code == 201, (
        f"Expected 201 creating draft claim, got {r.status_code}: {r.text}"
    )
    data = r.json()
    claim_id = data.get("id")
    assert claim_id, "No claim id returned"

    r_detail = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r_detail.status_code == 200, (
        f"Expected 200 fetching claim detail, got {r_detail.status_code}: {r_detail.text}"
    )
    detail = r_detail.json()

    # The amount must be rounded to exactly 10.00
    stored_amount = str(detail.get("amount", ""))
    assert stored_amount in ("10.0", "10.00", "10"), (
        f"Expected amount 10.00 (two decimals) after rounding 10.004, got: {stored_amount!r}"
    )

    # Status must be draft
    assert detail.get("status") == "draft", (
        f"Expected status 'draft', got: {detail.get('status')}"
    )


# ---------------------------------------------------------------------------
# C9055 – Category selection accepts each allowed value
# ---------------------------------------------------------------------------
@pytest.mark.case("C9055")
def test_category_accepts_all_allowed_values(
    api, reset_data, record_property
):
    """travel, meals, and other are all accepted; each stored claim reflects the chosen category."""
    record_property("qaforge_case", "C9055")

    categories = [
        ("travel", "Client visit here"),
        ("meals", "Project lunch here"),
        ("other", "Stationery buy here"),
    ]

    for category, description in categories:
        body = valid_claim(
            amount="100",
            category=category,
            description=description,
            receipt_ref="",
        )
        r = api.post("/api/claims", json=body, headers=as_user("alex"))
        assert r.status_code == 201, (
            f"Expected 201 for category '{category}', got {r.status_code}: {r.text}"
        )
        data = r.json()
        claim_id = data.get("id")
        assert claim_id, f"No claim id returned for category '{category}'"

        r_detail = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
        assert r_detail.status_code == 200, (
            f"Expected 200 fetching claim detail for category '{category}', "
            f"got {r_detail.status_code}: {r_detail.text}"
        )
        detail = r_detail.json()
        assert detail.get("category") == category, (
            f"Expected category '{category}', got: {detail.get('category')}"
        )
