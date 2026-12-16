"""Generated API tests for claim submission boundary and receipt-reference rules.

Cases covered: C9027, C9028, C9039, C9041, C9046, C9047.

Note: The test cases describe UI steps ("User is on the New claim screen", "Click Submit claim button").
All behaviour is exercised through the JSON API; no browser interactions are used.
"""
import pytest

from tests.support import as_user, valid_claim

pytestmark = pytest.mark.usefixtures("reset_data")


def create(api, user="alex", **overrides):
    """POST /api/claims as *user* with valid defaults overridden by *overrides*."""
    return api.post("/api/claims", json=valid_claim(**overrides), headers=as_user(user))


# ---------------------------------------------------------------------------
# C9027 – Amount below minimum is refused with correct error message
# ---------------------------------------------------------------------------
@pytest.mark.case("C9027")
def test_amount_below_minimum_refused(api, record_property):
    record_property("qaforge_case", "C9027")
    r = create(
        api,
        amount="0.99",
        category="travel",
        description="Business trip to conference",
        receipt_ref="RCPT-C9027",
        submit=True,
    )
    assert r.status_code == 422
    body = r.json()
    assert body["detail"] == "Amount must be between \u20b91 and \u20b950,000"
    assert body["field"] == "amount"


# ---------------------------------------------------------------------------
# C9028 – Amount at minimum boundary is accepted and rounded correctly
# ---------------------------------------------------------------------------
@pytest.mark.case("C9028")
def test_amount_at_minimum_boundary_accepted_and_rounded(api, record_property):
    record_property("qaforge_case", "C9028")
    # 1.004 rounds half-up to 1.00, which is exactly at the minimum boundary
    r = create(
        api,
        amount="1.004",
        category="meals",
        description="Lunch with client",
        receipt_ref="",
        submit=True,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["amount"] == "1.00"
    assert body["status"] == "submitted"


# ---------------------------------------------------------------------------
# C9039 – Validate amount boundaries and error messages for claim submission
# ---------------------------------------------------------------------------
@pytest.mark.case("C9039")
def test_amount_boundaries_and_error_messages(api, record_property):
    record_property("qaforge_case", "C9039")

    # 0.99 – below minimum: must be refused
    r_low = create(
        api,
        amount="0.99",
        category="other",
        description="Valid description text",
        receipt_ref="RCPT-C9039",
        submit=True,
    )
    assert r_low.status_code == 422
    assert r_low.json()["detail"] == "Amount must be between \u20b91 and \u20b950,000"

    # 1.00 – at minimum: must be accepted
    r_min = create(
        api,
        amount="1.00",
        category="other",
        description="Valid description text",
        receipt_ref="RCPT-C9039",
        submit=True,
    )
    assert r_min.status_code == 201
    assert r_min.json()["status"] == "submitted"

    # 50000.00 – at maximum: must be accepted
    r_max = create(
        api,
        amount="50000.00",
        category="other",
        description="Valid description text",
        receipt_ref="RCPT-C9039",
        submit=True,
    )
    assert r_max.status_code == 201
    assert r_max.json()["status"] == "submitted"

    # 50000.01 – above maximum: must be refused
    r_high = create(
        api,
        amount="50000.01",
        category="other",
        description="Valid description text",
        receipt_ref="RCPT-C9039",
        submit=True,
    )
    assert r_high.status_code == 422
    assert r_high.json()["detail"] == "Amount must be between \u20b91 and \u20b950,000"


# ---------------------------------------------------------------------------
# C9041 – Receipt reference consisting only of spaces is treated as missing
# ---------------------------------------------------------------------------
@pytest.mark.case("C9041")
def test_whitespace_only_receipt_ref_treated_as_missing(api, record_property):
    record_property("qaforge_case", "C9041")
    # Amount 600 is above ₹500, so a real receipt_ref is required.
    # Four spaces should be treated as absent.
    r = create(
        api,
        amount="600.00",
        category="other",
        description="Valid description text",
        receipt_ref="    ",
        submit=True,
    )
    assert r.status_code == 422
    body = r.json()
    assert body["detail"] == "Receipt required for claims above \u20b9500"
    assert body["field"] == "receipt_ref"


# ---------------------------------------------------------------------------
# C9046 – Reject claim if receipt reference missing for amount above ₹500
# ---------------------------------------------------------------------------
@pytest.mark.case("C9046")
def test_receipt_required_above_500_missing_ref_refused(api, record_property):
    record_property("qaforge_case", "C9046")
    r = create(
        api,
        amount="501",
        category="travel",
        description="Valid description here",
        receipt_ref="",
        submit=True,
    )
    assert r.status_code == 422
    body = r.json()
    # The contract error message (from the existing test) is:
    # "Receipt required for claims above ₹500"
    assert body["detail"] == "Receipt required for claims above \u20b9500"
    assert body["field"] == "receipt_ref"


# ---------------------------------------------------------------------------
# C9047 – Accept claim with receipt reference present for amount above ₹500
# ---------------------------------------------------------------------------
@pytest.mark.case("C9047")
def test_receipt_present_above_500_accepted(api, record_property):
    record_property("qaforge_case", "C9047")
    r = create(
        api,
        amount="1000",
        category="meals",
        description="Valid description here",
        receipt_ref="RCPT-2041",
        submit=True,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"
    assert body["receipt_ref"] == "RCPT-2041"
