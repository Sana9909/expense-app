"""Integration tests for EXP-3 amount boundary validation on claim submission.

Cases covered: C9027, C9028, C9039, C9050, C9051, C9052.
All tests use the API fixture (JSON API) to exercise the business-logic layer.
The `reset_data` fixture is used to ensure a clean state before each test.
"""
from __future__ import annotations

import pytest

from tests.support import as_user, valid_claim

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# C9027 – amount below minimum (0.99) is refused
# ---------------------------------------------------------------------------
@pytest.mark.case("C9027")
def test_amount_below_minimum_refused(api, reset_data, record_property):
    """Amount 0.99 is below the ₹1 minimum; the API must reject it."""
    record_property("qaforge_case", "C9027")

    payload = valid_claim(
        amount="0.99",
        category="travel",
        description="Business trip to conference",
        submit=True,
    )
    r = api.post("/api/claims", json=payload, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Expected rejection but got {r.status_code}: {r.text}"
    )
    body = r.text
    assert "Amount must be between" in body or r.status_code in (400, 422), (
        f"Expected amount-range error, got: {r.status_code} {body}"
    )


# ---------------------------------------------------------------------------
# C9028 – amount at minimum boundary (1.004 → rounds to 1.00) is accepted
# ---------------------------------------------------------------------------
@pytest.mark.case("C9028")
def test_amount_at_minimum_boundary_accepted(api, reset_data, record_property):
    """Amount 1.004 rounds to ₹1.00 (half-up); claim must be created with status 'submitted'."""
    record_property("qaforge_case", "C9028")

    payload = valid_claim(
        amount="1.004",
        category="meals",
        description="Lunch with client",
        submit=True,
    )
    r = api.post("/api/claims", json=payload, headers=as_user("alex"))

    assert r.status_code == 201, (
        f"Expected 201 but got {r.status_code}: {r.text}"
    )
    data = r.json()
    assert data["status"] == "submitted", (
        f"Expected status 'submitted', got '{data.get('status')}'"
    )
    # Amount should be rounded to 1.00
    stored_amount = float(data["amount"])
    assert stored_amount == 1.00, (
        f"Expected amount 1.00 after rounding, got {stored_amount}"
    )


# ---------------------------------------------------------------------------
# C9039 – boundary sweep: 0.99 rejected, 1.00 accepted, 50000.00 accepted,
#          50000.01 rejected
# ---------------------------------------------------------------------------
@pytest.mark.case("C9039")
def test_amount_boundary_sweep(api, reset_data, record_property):
    """Validate all four boundary points in a single test."""
    record_property("qaforge_case", "C9039")

    # --- 0.99: must be rejected ---
    r_low = api.post(
        "/api/claims",
        json=valid_claim(
            amount="0.99",
            category="other",
            description="Valid description text",
            submit=True,
        ),
        headers=as_user("alex"),
    )
    assert r_low.status_code != 201, (
        f"Amount 0.99 should be rejected, got {r_low.status_code}: {r_low.text}"
    )

    # --- 1.00: must be accepted ---
    r_min = api.post(
        "/api/claims",
        json=valid_claim(
            amount="1.00",
            category="other",
            description="Valid description text",
            submit=True,
        ),
        headers=as_user("alex"),
    )
    assert r_min.status_code == 201, (
        f"Amount 1.00 should be accepted, got {r_min.status_code}: {r_min.text}"
    )
    assert r_min.json()["status"] == "submitted"

    # --- 50000.00: must be accepted ---
    r_max = api.post(
        "/api/claims",
        json=valid_claim(
            amount="50000.00",
            category="other",
            description="Valid description text",
            submit=True,
        ),
        headers=as_user("alex"),
    )
    assert r_max.status_code == 201, (
        f"Amount 50000.00 should be accepted, got {r_max.status_code}: {r_max.text}"
    )
    assert r_max.json()["status"] == "submitted"

    # --- 50000.01: must be rejected ---
    r_over = api.post(
        "/api/claims",
        json=valid_claim(
            amount="50000.01",
            category="other",
            description="Valid description text",
            submit=True,
        ),
        headers=as_user("alex"),
    )
    assert r_over.status_code != 201, (
        f"Amount 50000.01 should be rejected, got {r_over.status_code}: {r_over.text}"
    )


# ---------------------------------------------------------------------------
# C9050 – save draft with 0.995 (rounds up to 1.00) → stored as Draft
# ---------------------------------------------------------------------------
@pytest.mark.case("C9050")
def test_save_draft_amount_rounds_up_to_minimum(api, reset_data, record_property):
    """Amount 0.995 rounds to ₹1.00; saving as draft (submit=False) must succeed."""
    record_property("qaforge_case", "C9050")

    payload = valid_claim(
        amount="0.995",
        category="travel",
        description="Client taxi",
        receipt_ref="",
        submit=False,
    )
    r = api.post("/api/claims", json=payload, headers=as_user("alex"))

    assert r.status_code == 201, (
        f"Expected 201 for draft with amount 0.995, got {r.status_code}: {r.text}"
    )
    data = r.json()
    assert data["status"] == "draft", (
        f"Expected status 'draft', got '{data.get('status')}'"
    )
    stored_amount = float(data["amount"])
    assert stored_amount == 1.00, (
        f"Expected amount 1.00 after rounding 0.995, got {stored_amount}"
    )

    # Verify the claim is retrievable and shows the same values
    claim_id = data["id"]
    r2 = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r2.status_code == 200
    detail = r2.json()
    assert detail["status"] == "draft"
    assert float(detail["amount"]) == 1.00


# ---------------------------------------------------------------------------
# C9051 – submit with 0.994 (rounds down to 0.99) → rejected
# ---------------------------------------------------------------------------
@pytest.mark.case("C9051")
def test_submit_amount_rounds_down_below_minimum_rejected(api, reset_data, record_property):
    """Amount 0.994 rounds to ₹0.99 which is below ₹1; submission must be refused."""
    record_property("qaforge_case", "C9051")

    payload = valid_claim(
        amount="0.994",
        category="meals",
        description="Team dinner",
        receipt_ref="",
        submit=True,
    )
    r = api.post("/api/claims", json=payload, headers=as_user("alex"))

    assert r.status_code != 201, (
        f"Amount 0.994 (rounds to 0.99) should be rejected, got {r.status_code}: {r.text}"
    )
    # Confirm no claim was stored with draft or submitted status by checking
    # that the list does not grow with a new entry for this description
    r_list = api.get("/api/claims", headers=as_user("alex"))
    assert r_list.status_code == 200
    claims = r_list.json()
    matching = [
        c for c in claims
        if c.get("description", "").strip() == "Team dinner"
        and float(c.get("amount", 0)) < 1.00
    ]
    assert len(matching) == 0, (
        f"A claim with amount below ₹1 was stored: {matching}"
    )


# ---------------------------------------------------------------------------
# C9052 – submit with 49999.995 (rounds to 50000.00) → accepted
# ---------------------------------------------------------------------------
@pytest.mark.case("C9052")
def test_submit_amount_rounds_up_to_upper_boundary_accepted(api, reset_data, record_property):
    """Amount 49999.995 rounds to ₹50000.00 (within limit); claim must be created as submitted."""
    record_property("qaforge_case", "C9052")

    payload = valid_claim(
        amount="49999.995",
        category="other",
        description="Conference registration",
        receipt_ref="",
        submit=True,
    )
    r = api.post("/api/claims", json=payload, headers=as_user("alex"))

    assert r.status_code == 201, (
        f"Expected 201 for amount 49999.995 (rounds to 50000.00), got {r.status_code}: {r.text}"
    )
    data = r.json()
    assert data["status"] == "submitted", (
        f"Expected status 'submitted', got '{data.get('status')}'"
    )
    stored_amount = float(data["amount"])
    assert stored_amount == 50000.00, (
        f"Expected amount 50000.00 after rounding 49999.995, got {stored_amount}"
    )

    # Verify via detail endpoint
    claim_id = data["id"]
    r2 = api.get(f"/api/claims/{claim_id}", headers=as_user("alex"))
    assert r2.status_code == 200
    detail = r2.json()
    assert detail["status"] == "submitted"
    assert float(detail["amount"]) == 50000.00
