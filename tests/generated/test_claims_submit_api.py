import pytest
from tests.support import as_user, valid_claim

pytestmark = pytest.mark.usefixtures("reset_data")

# Helper to create claim via API

def create_claim(api, record_property, **overrides):
    r = api.post("/api/claims", json=valid_claim(**overrides), headers=as_user("alex"))
    return r

@pytest.mark.case("C9027")
def test_amount_below_minimum_refused(api, record_property):
    """Amount below minimum is refused with correct error message"""
    record_property("qaforge_case", "C9027")
    r = create_claim(api, record_property, amount="0.99", category="travel", description="Business trip to Mumbai")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}

@pytest.mark.case("C9028")
def test_amount_at_minimum_boundary_accepted_and_rounded(api, record_property):
    """Amount at minimum boundary is accepted and rounded correctly"""
    record_property("qaforge_case", "C9028")
    r = create_claim(api, record_property, amount="1.004", category="meals", description="Lunch with client")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"
    assert body["amount"] == "1.00"

@pytest.mark.case("C9039")
def test_validate_amount_boundaries_and_error_messages(api, record_property):
    """Validate amount boundaries and error messages for claim submission"""
    record_property("qaforge_case", "C9039")
    # Below minimum
    r = create_claim(api, record_property, amount="0.99", category="other", description="Valid description text")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}

    # Minimum accepted
    r = create_claim(api, record_property, amount="1.00", category="other", description="Valid description text", submit=True)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"

    # Maximum accepted
    r = create_claim(api, record_property, amount="50000.00", category="other", description="Valid description text", submit=True)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"

    # Above maximum
    r = create_claim(api, record_property, amount="50000.01", category="other", description="Valid description text")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}

@pytest.mark.case("C9041")
def test_receipt_reference_spaces_treated_as_missing(api, record_property):
    """Validate receipt reference consisting only of spaces is treated as missing"""
    record_property("qaforge_case", "C9041")
    r = create_claim(api, record_property, amount="600.00", category="other", description="Valid description text", receipt_ref="    ")
    assert r.status_code == 422
    assert r.json() == {"detail": "Receipt required for claims above ₹500", "field": "receipt_ref"}

@pytest.mark.case("C9043")
def test_reliability_no_duplicates_or_data_loss(api, record_property):
    """Verify reliability: no duplicate or lost data on double click, refresh, back or offline"""
    record_property("qaforge_case", "C9043")
    # This test involves browser interactions and offline simulation which cannot be tested via API alone.
    pytest.skip("Test C9043 requires browser interactions and offline simulation, not possible via API tests.")

@pytest.mark.case("C9046")
def test_reject_claim_if_receipt_reference_missing_above_500(api, record_property):
    """Reject claim if receipt reference missing for amount above ₹500"""
    record_property("qaforge_case", "C9046")
    r = create_claim(api, record_property, amount="501", category="travel", description="Valid description here", receipt_ref="")
    assert r.status_code == 422
    assert r.json() == {"detail": "Receipt reference is required for claims above ₹500", "field": "receipt_ref"}

@pytest.mark.case("C9047")
def test_accept_claim_with_receipt_reference_above_500(api, record_property):
    """Accept claim with receipt reference present for amount above ₹500"""
    record_property("qaforge_case", "C9047")
    r = create_claim(api, record_property, amount="1000", category="meals", description="Valid description here", receipt_ref="RCPT-2041")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"
    assert body["receipt_ref"] == "RCPT-2041"

@pytest.mark.case("C9029")
def test_amount_rounding_half_up_before_validation(api, record_property):
    """Amount rounding half-up to 2 decimals before validation"""
    record_property("qaforge_case", "C9029")
    r = create_claim(api, record_property, amount="99.995", category="travel", description="Taxi fare to airport")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"
    assert body["amount"] == "100.00"
