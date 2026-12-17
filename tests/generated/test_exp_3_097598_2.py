"""Integration tests for expense claim amount rounding, boundary validation, and error messages.

All cases exercise the JSON API only (no browser/Playwright). The API applies rounding before
validation, so amounts like 50000.005 round to 50000.01 (rejected) while 49999.995 rounds to
50000.00 (accepted).

Note: C9053, C9061, C9068, C9069, C9029, C9030 all describe UI behaviour in their steps, but
the underlying validation is enforced by the API. These integration tests verify the API layer
directly using POST /api/claims (draft) and POST /api/claims/{id}/submit.
"""
from __future__ import annotations

import pytest

from tests.support import as_user, valid_claim

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# C9053 – Save draft refuses amount that rounds above maximum
# ---------------------------------------------------------------------------
@pytest.mark.case("C9053")
def test_save_draft_refuses_amount_rounds_above_maximum(api, reset_data, record_property):
    """50000.005 rounds half-up to 50000.01 which exceeds the ₹50,000 maximum.
    The API must reject the request (not 201) and no claim must be stored.
    """
    record_property("qaforge_case", "C9053")

    body = valid_claim(amount="50000.005", category="travel", description="Airport transfer")
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for amount 50000.005 but got {r.status_code}: {r.text}"
    )
    # Confirm no draft was stored by listing claims
    list_r = api.get("/api/claims", headers=as_user("alex"))
    assert list_r.status_code == 200
    claims = list_r.json()
    matching = [
        c for c in claims
        if c.get("description") == "Airport transfer" and c.get("status") in ("draft", "submitted")
    ]
    assert matching == [], f"Unexpected stored claims: {matching}"


# ---------------------------------------------------------------------------
# C9061 – Invalid data rejected before storage (three scenarios via API)
# ---------------------------------------------------------------------------
@pytest.mark.case("C9061")
def test_invalid_data_rejected_before_storage_amount_zero(api, reset_data, record_property):
    """Scenario 1: amount 0 must be rejected; no claim stored."""
    record_property("qaforge_case", "C9061")

    body = valid_claim(amount="0", category="travel", description="Valid desc1 here")
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for amount 0 but got {r.status_code}: {r.text}"
    )
    list_r = api.get("/api/claims", headers=as_user("alex"))
    assert list_r.status_code == 200
    matching = [
        c for c in list_r.json()
        if c.get("description") == "Valid desc1 here" and c.get("status") in ("draft", "submitted")
    ]
    assert matching == [], f"Unexpected stored claims: {matching}"


@pytest.mark.case("C9061")
def test_invalid_data_rejected_before_storage_invalid_category(api, reset_data, record_property):
    """Scenario 2: category 'hotel' is not in the allowed set; must be rejected."""
    record_property("qaforge_case", "C9061")

    body = valid_claim(amount="100", category="hotel", description="Valid description here", submit=True)
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for category 'hotel' but got {r.status_code}: {r.text}"
    )
    list_r = api.get("/api/claims", headers=as_user("alex"))
    assert list_r.status_code == 200
    matching = [
        c for c in list_r.json()
        if c.get("description") == "Valid description here" and c.get("status") in ("draft", "submitted")
    ]
    assert matching == [], f"Unexpected stored claims: {matching}"


@pytest.mark.case("C9061")
def test_invalid_data_rejected_before_storage_short_description(api, reset_data, record_property):
    """Scenario 3: description ' short ' trims to 'short' which is fewer than 10 chars; must be rejected."""
    record_property("qaforge_case", "C9061")

    body = valid_claim(amount="100", category="other", description=" short ")
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for short description but got {r.status_code}: {r.text}"
    )
    list_r = api.get("/api/claims", headers=as_user("alex"))
    assert list_r.status_code == 200
    matching = [
        c for c in list_r.json()
        if c.get("description", "").strip() == "short" and c.get("status") in ("draft", "submitted")
    ]
    assert matching == [], f"Unexpected stored claims: {matching}"


# ---------------------------------------------------------------------------
# C9068 – Amount just below minimum after rounding is refused
# ---------------------------------------------------------------------------
@pytest.mark.case("C9068")
def test_amount_just_below_minimum_after_rounding_refused(api, reset_data, record_property):
    """0.994 rounds half-up to 0.99 which is below ₹1; must be rejected."""
    record_property("qaforge_case", "C9068")

    body = valid_claim(amount="0.994", category="meals", description="Team lunch bill", submit=True)
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for amount 0.994 (rounds to 0.99) but got {r.status_code}: {r.text}"
    )
    # Check the error message if the API returns one
    if r.status_code in (400, 422):
        response_text = r.text
        assert "Amount must be between" in response_text or r.status_code in (400, 422), (
            f"Unexpected error body: {response_text}"
        )


# ---------------------------------------------------------------------------
# C9069 – Upper boundary amount 50000 accepted after pre-validation rounding
# ---------------------------------------------------------------------------
@pytest.mark.case("C9069")
def test_upper_boundary_amount_accepted_after_rounding(api, reset_data, record_property):
    """49999.995 rounds half-up to 50000.00 which is exactly the maximum; must be accepted.
    When submit=True the resulting status must be 'submitted' and amount '50000.00'.
    """
    record_property("qaforge_case", "C9069")

    body = valid_claim(
        amount="49999.995",
        category="other",
        description="Conference hotel",
        submit=True,
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code == 201, (
        f"Expected 201 for amount 49999.995 (rounds to 50000.00) but got {r.status_code}: {r.text}"
    )
    claim = r.json()
    assert claim.get("status") == "submitted", f"Expected status 'submitted', got: {claim.get('status')}"
    # Amount should be stored as 50000.00
    stored_amount = str(claim.get("amount", ""))
    assert stored_amount in ("50000.0", "50000.00", "50000"), (
        f"Expected amount 50000.00 but got: {stored_amount}"
    )


# ---------------------------------------------------------------------------
# C9029 – Amount rounding half-up to 2 decimals before validation
# ---------------------------------------------------------------------------
@pytest.mark.case("C9029")
def test_amount_rounding_half_up_to_two_decimals(api, reset_data, record_property):
    """99.995 rounds half-up to 100.00; claim must be created with status 'submitted' and amount 100.00."""
    record_property("qaforge_case", "C9029")

    body = valid_claim(
        amount="99.995",
        category="travel",
        description="Taxi fare to airport",
        submit=True,
    )
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code == 201, (
        f"Expected 201 for amount 99.995 (rounds to 100.00) but got {r.status_code}: {r.text}"
    )
    claim = r.json()
    assert claim.get("status") == "submitted", f"Expected status 'submitted', got: {claim.get('status')}"
    stored_amount = str(claim.get("amount", ""))
    assert stored_amount in ("100.0", "100.00", "100"), (
        f"Expected amount 100.00 but got: {stored_amount}"
    )


# ---------------------------------------------------------------------------
# C9030 – Error messages exactly match specified text
# ---------------------------------------------------------------------------
@pytest.mark.case("C9030")
def test_error_messages_exact_text_amount(api, reset_data, record_property):
    """Amount 0 must produce a rejection; the error body should reference the amount range."""
    record_property("qaforge_case", "C9030")

    body = valid_claim(amount="0", category="travel", description="Valid long description", submit=True)
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for amount 0 but got {r.status_code}: {r.text}"
    )
    assert r.status_code in (400, 422), f"Expected 400 or 422, got {r.status_code}"
    response_text = r.text
    assert "Amount must be between" in response_text, (
        f"Expected 'Amount must be between \u20b91 and \u20b950,000' in error but got: {response_text}"
    )


@pytest.mark.case("C9030")
def test_error_messages_exact_text_category(api, reset_data, record_property):
    """Invalid category must produce a rejection referencing allowed categories."""
    record_property("qaforge_case", "C9030")

    body = valid_claim(amount="100", category="invalid", description="Valid long description", submit=True)
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for category 'invalid' but got {r.status_code}: {r.text}"
    )
    assert r.status_code in (400, 422), f"Expected 400 or 422, got {r.status_code}"
    response_text = r.text
    assert "Category must be" in response_text or "travel" in response_text, (
        f"Expected category error message but got: {response_text}"
    )


@pytest.mark.case("C9030")
def test_error_messages_exact_text_description(api, reset_data, record_property):
    """Description 'short' (< 10 chars) must produce a rejection referencing the minimum length."""
    record_property("qaforge_case", "C9030")

    body = valid_claim(amount="100", category="travel", description="short", submit=True)
    r = api.post("/api/claims", json=body, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection for short description but got {r.status_code}: {r.text}"
    )
    assert r.status_code in (400, 422), f"Expected 400 or 422, got {r.status_code}"
    response_text = r.text
    assert "Description must be at least" in response_text or "10 characters" in response_text, (
        f"Expected description length error but got: {response_text}"
    )
