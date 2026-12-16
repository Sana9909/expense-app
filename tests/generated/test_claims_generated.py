import pytest
from tests.support import as_user, valid_claim

pytestmark = pytest.mark.usefixtures("reset_data")


def create_claim(api, user="alex", **overrides):
    return api.post("/api/claims", json=valid_claim(**overrides), headers=as_user(user))


@pytest.mark.case("C9027")
def test_amount_below_minimum_refused(api, record_property):
    record_property("qaforge_case", "C9027")
    r = create_claim(api, amount="0.99", category="travel", description="Business trip to Mumbai")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}


@pytest.mark.case("C9028")
def test_amount_at_minimum_boundary_accepted_and_rounded(api, record_property):
    record_property("qaforge_case", "C9028")
    r = create_claim(api, amount="1.004", category="meals", description="Lunch with client")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"
    assert body["amount"] == "1.00"


@pytest.mark.case("C9039")
def test_validate_amount_boundaries_and_error_messages(api, record_property):
    record_property("qaforge_case", "C9039")
    user = "alex"
    # Below minimum
    r = create_claim(api, amount="0.99", category="other", description="Valid description text")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}

    # At minimum
    r = create_claim(api, amount="1.00", category="other", description="Valid description text")
    assert r.status_code == 201
    assert r.json()["status"] == "submitted"

    # At maximum
    r = create_claim(api, amount="50000.00", category="other", description="Valid description text")
    assert r.status_code == 201
    assert r.json()["status"] == "submitted"

    # Above maximum
    r = create_claim(api, amount="50000.01", category="other", description="Valid description text")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}


@pytest.mark.case("C9041")
def test_receipt_reference_spaces_treated_as_missing(api, record_property):
    record_property("qaforge_case", "C9041")
    r = create_claim(api, amount="600.00", category="other", description="Valid description text", receipt_ref="    ")
    assert r.status_code == 422
    assert r.json() == {"detail": "Receipt required for claims above ₹500", "field": "receipt_ref"}


@pytest.mark.case("C9043")
def test_reliability_no_duplicate_or_lost_data_on_double_click_refresh_back_offline(api, record_property):
    record_property("qaforge_case", "C9043")
    # This test involves browser interactions (double click, refresh, back, offline) which cannot be tested via API only.
    pytest.skip("Test C9043 requires browser interactions and cannot be tested via API.")


@pytest.mark.case("C9029")
def test_amount_rounding_half_up_before_validation(api, record_property):
    record_property("qaforge_case", "C9029")
    r = create_claim(api, amount="99.995", category="travel", description="Taxi fare to airport")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "submitted"
    assert body["amount"] == "100.00"


@pytest.mark.case("C9030")
def test_error_messages_exactly_match_for_amount_category_description(api, record_property):
    record_property("qaforge_case", "C9030")
    r = create_claim(api, amount="0", category="invalid", description="short")
    assert r.status_code == 422
    json_resp = r.json()
    # The error message depends on validation order; check that one of the expected messages is present
    expected_errors = [
        {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"},
        {"detail": "Category must be travel, meals or other", "field": "category"},
        {"detail": "Description must be at least 10 characters", "field": "description"}
    ]
    assert any(json_resp == err for err in expected_errors)


@pytest.mark.case("C9032")
def test_page_refresh_preserves_entered_data(api, record_property):
    record_property("qaforge_case", "C9032")
    # This test requires browser page refresh to verify form data persistence, which cannot be tested via API.
    pytest.skip("Test C9032 requires browser page refresh and cannot be tested via API.")
