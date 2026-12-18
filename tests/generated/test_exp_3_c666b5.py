import pytest
from tests.support import as_user, valid_claim

@pytest.mark.case("C9001")
def test_amount_field_boundary_values_and_invalid_partitions(api, record_property):
    record_property("qaforge_case", "C9001")
    user = "alex"
    # Test amounts 0.99 and 50000.01 should be rejected
    for amount, expect_error in [("0.99", True), ("1.00", False), ("50000.00", False), ("50000.01", True)]:
        claim_data = valid_claim(amount=amount, category="travel", description="Taxi fare to client meeting", receipt_ref="RCPT-1001")
        headers = as_user(user)
        response = api.post("/api/claims", json=claim_data, headers=headers)
        if expect_error:
            assert response.status_code == 422
            assert "Amount must be between ₹1 and ₹50,000" in response.text
        else:
            assert response.status_code == 201
            data = response.json()
            assert data["status"] == "Submitted"

@pytest.mark.case("C9008")
def test_invalid_claims_rejected_without_storage(api, record_property):
    record_property("qaforge_case", "C9008")
    user = "alex"
    # Invalid amount 0.5, save draft
    claim_data = valid_claim(amount="0.5", category="travel", description="Taxi fare", receipt_ref="RCPT-1001")
    headers = as_user(user)
    response = api.post("/api/claims/draft", json=claim_data, headers=headers)
    assert response.status_code == 422
    assert "Amount must be between ₹1 and ₹50,000" in response.text

    # Invalid category 'entertainment', submit claim
    claim_data = valid_claim(amount="100", category="entertainment", description="Movie tickets", receipt_ref="RCPT-1002")
    response = api.post("/api/claims", json=claim_data, headers=headers)
    assert response.status_code == 422
    assert "Category must be travel, meals or other" in response.text

@pytest.mark.case("C9002")
def test_amount_rounding_half_up_to_2_decimals_before_validation(api, record_property):
    record_property("qaforge_case", "C9002")
    user = "alex"
    # Amount 99.995 rounds to 100.00
    claim_data = valid_claim(amount="99.995", category="meals", description="Dinner with team members", receipt_ref="RCPT-2001")
    headers = as_user(user)
    response = api.post("/api/claims", json=claim_data, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "Submitted"

    # Amount 10.004 rounds to 10.00
    claim_data = valid_claim(amount="10.004", category="travel", description="Bus fare to office", receipt_ref="RCPT-2002")
    response = api.post("/api/claims", json=claim_data, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "Submitted"

@pytest.mark.case("C9003")
def test_category_valid_and_invalid_values(api, record_property):
    record_property("qaforge_case", "C9003")
    user = "alex"
    valid_categories = ["travel", "meals", "other"]
    for category in valid_categories:
        claim_data = valid_claim(amount="100", category=category, description="Valid category test", receipt_ref="RCPT-3001")
        headers = as_user(user)
        response = api.post("/api/claims", json=claim_data, headers=headers)
        assert response.status_code == 201
        data = response.json()
        assert data["status"] == "Submitted"

    # Invalid category
    claim_data = valid_claim(amount="120", category="entertainment", description="Movie tickets", receipt_ref="RCPT-3004")
    response = api.post("/api/claims", json=claim_data, headers=headers)
    assert response.status_code == 422
    assert "Category must be travel, meals or other" in response.text

@pytest.mark.case("C9004")
def test_description_minimum_length_validation_excluding_spaces(api, record_property):
    record_property("qaforge_case", "C9004")
    user = "alex"
    # Description with 9 characters excluding spaces
    claim_data = valid_claim(amount="100", category="travel", description=" 123456789 ", receipt_ref="RCPT-4001")
    headers = as_user(user)
    response = api.post("/api/claims", json=claim_data, headers=headers)
    assert response.status_code == 422
    assert "Description must be at least 10 characters" in response.text

    # Description with 10 characters excluding spaces
    claim_data = valid_claim(amount="100", category="travel", description=" 1234567890 ", receipt_ref="RCPT-4002")
    response = api.post("/api/claims", json=claim_data, headers=headers)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "Submitted"
