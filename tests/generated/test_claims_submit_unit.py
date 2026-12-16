import pytest
from tests.support import as_user, valid_claim

@pytest.mark.case("C9027")
def test_amount_below_minimum_refused(api, record_property):
    record_property("qaforge_case", "C9027")
    # Prepare claim data with amount below minimum
    claim_data = valid_claim(amount="0.99", category="travel", description="Business trip to Mumbai")
    # Make API call as employee user
    response = api.post("/api/claims", headers=as_user("alex"), json=claim_data)
    # Assert rejected with correct error message
    assert response.status_code == 422 or response.status_code == 400
    data = response.json()
    # The error message should be exactly as specified
    errors = data.get("detail") or data.get("errors") or {}
    # Accept either dict or list of errors
    error_msgs = []
    if isinstance(errors, dict):
        for v in errors.values():
            if isinstance(v, list):
                error_msgs.extend(v)
            else:
                error_msgs.append(v)
    elif isinstance(errors, list):
        for err in errors:
            if isinstance(err, dict) and "msg" in err:
                error_msgs.append(err["msg"])
            else:
                error_msgs.append(str(err))
    else:
        error_msgs.append(str(errors))
    assert any(msg == "Amount must be between ₹1 and ₹50,000" for msg in error_msgs), f"Unexpected error messages: {error_msgs}"

@pytest.mark.case("C9028")
def test_amount_at_minimum_boundary_accepted_and_rounded(api, record_property):
    record_property("qaforge_case", "C9028")
    # Prepare claim data with amount slightly above minimum, expecting rounding
    claim_data = valid_claim(amount="1.004", category="meals", description="Lunch with client")
    response = api.post("/api/claims", headers=as_user("alex"), json=claim_data)
    assert response.status_code == 201
    data = response.json()
    # Amount should be rounded to 1.00
    assert "amount" in data
    # The amount is returned as a number or string, convert to float
    amount_val = float(data["amount"])
    assert amount_val == pytest.approx(1.00, abs=0.01)
    # Status should be Submitted
    assert data.get("status", "").lower() == "submitted"

@pytest.mark.case("C9039")
def test_validate_amount_boundaries_and_error_messages(api, record_property):
    record_property("qaforge_case", "C9039")
    user_headers = as_user("alex")

    # Amount below minimum (0.99) - expect error
    claim_data = valid_claim(amount="0.99", category="other", description="Valid description text")
    response = api.post("/api/claims", headers=user_headers, json=claim_data)
    assert response.status_code in (400, 422)
    data = response.json()
    errors = data.get("detail") or data.get("errors") or {}
    error_msgs = []
    if isinstance(errors, dict):
        for v in errors.values():
            if isinstance(v, list):
                error_msgs.extend(v)
            else:
                error_msgs.append(v)
    elif isinstance(errors, list):
        for err in errors:
            if isinstance(err, dict) and "msg" in err:
                error_msgs.append(err["msg"])
            else:
                error_msgs.append(str(err))
    else:
        error_msgs.append(str(errors))
    assert any(msg == "Amount must be between ₹1 and ₹50,000" for msg in error_msgs), f"Unexpected error messages for 0.99: {error_msgs}"

    # Amount at minimum (1.00) - expect accepted
    claim_data = valid_claim(amount="1.00", category="other", description="Valid description text")
    response = api.post("/api/claims", headers=user_headers, json=claim_data)
    assert response.status_code == 201
    data = response.json()
    assert float(data["amount"]) == pytest.approx(1.00, abs=0.01)
    assert data.get("status", "").lower() == "submitted"

    # Amount at maximum (50000.00) - expect accepted
    claim_data = valid_claim(amount="50000.00", category="other", description="Valid description text")
    response = api.post("/api/claims", headers=user_headers, json=claim_data)
    assert response.status_code == 201
    data = response.json()
    assert float(data["amount"]) == pytest.approx(50000.00, abs=0.01)
    assert data.get("status", "").lower() == "submitted"

    # Amount above maximum (50000.01) - expect error
    claim_data = valid_claim(amount="50000.01", category="other", description="Valid description text")
    response = api.post("/api/claims", headers=user_headers, json=claim_data)
    assert response.status_code in (400, 422)
    data = response.json()
    errors = data.get("detail") or data.get("errors") or {}
    error_msgs = []
    if isinstance(errors, dict):
        for v in errors.values():
            if isinstance(v, list):
                error_msgs.extend(v)
            else:
                error_msgs.append(v)
    elif isinstance(errors, list):
        for err in errors:
            if isinstance(err, dict) and "msg" in err:
                error_msgs.append(err["msg"])
            else:
                error_msgs.append(str(err))
    else:
        error_msgs.append(str(errors))
    assert any(msg == "Amount must be between ₹1 and ₹50,000" for msg in error_msgs), f"Unexpected error messages for 50000.01: {error_msgs}"
