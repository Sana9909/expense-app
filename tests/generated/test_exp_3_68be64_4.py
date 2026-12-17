import pytest
from tests.support import as_user, valid_claim

pytestmark = pytest.mark.unit


@pytest.mark.case("C9057")
def test_description_trimmed_length_below_10_refused(api, record_property, reset_data):
    record_property("qaforge_case", "C9057")
    reset_data
    # Prepare claim data with description trimmed length below 10
    claim_data = valid_claim(amount="250.00", category="travel", description="  <US_PASSPORT>  ", receipt_ref="")
    headers = as_user("alex")  # employee user with permission to create claims

    # Attempt to save draft
    response = api.post("/api/claims", json={**claim_data, "status": "Draft"}, headers=headers)

    # Expect validation error with exact message
    assert response.status_code == 422 or response.status_code == 400
    json_resp = response.json()
    # The error message should mention description length
    errors = json_resp.get("detail", [])
    messages = [e.get("msg", "") for e in errors if isinstance(errors, list)]
    assert any("Description must be at least 10 characters" in msg for msg in messages), f"Unexpected errors: {messages}"

    # Confirm no claim stored with status Draft or Submitted
    list_resp = api.get("/api/claims", headers=headers)
    assert list_resp.status_code == 200
    claims = list_resp.json()
    for claim in claims:
        assert claim["description"].strip() != "<US_PASSPORT>", "Claim with invalid description was stored"


@pytest.mark.case("C9058")
def test_description_trimmed_length_exactly_10_accepted(api, record_property, reset_data):
    record_property("qaforge_case", "C9058")
    reset_data
    # Prepare claim data with description trimmed length exactly 10
    desc = "  <PHONE_NUMBER>  "
    claim_data = valid_claim(amount="250.00", category="travel", description=desc, receipt_ref="")
    headers = as_user("alex")  # employee user

    # Save draft
    response = api.post("/api/claims", json={**claim_data, "status": "Draft"}, headers=headers)
    assert response.status_code == 201
    claim_id = response.json().get("id")
    assert claim_id is not None

    # Open the created claim details
    detail_resp = api.get(f"/api/claims/{claim_id}", headers=headers)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()

    # Check status and description
    assert detail["status"] == "Draft"
    assert detail["description"] == desc


@pytest.mark.case("C9063")
def test_submitted_claim_appears_in_manager_approvals_with_two_decimal_amount_and_category(api, record_property, reset_data):
    record_property("qaforge_case", "C9063")
    reset_data
    # Employee user creates a submitted claim with amount 99.995, category travel
    emp_headers = as_user("alex")
    claim_data = valid_claim(amount="99.995", category="travel", description="Taxi to airport", receipt_ref="")
    claim_data["status"] = "Submitted"
    create_resp = api.post("/api/claims", json=claim_data, headers=emp_headers)
    assert create_resp.status_code == 201
    claim_id = create_resp.json().get("id")

    # Manager user opens approvals
    mgr_headers = as_user("morgan")
    approvals_resp = api.get("/api/approvals", headers=mgr_headers)
    assert approvals_resp.status_code == 200
    approvals = approvals_resp.json()

    # Find the claim in approvals
    found = None
    for claim in approvals:
        if claim.get("id") == claim_id:
            found = claim
            break
    assert found is not None, "Submitted claim not found in approvals"

    # Check category and amount formatting
    assert found["category"] == "travel"
    assert found["amount"] == "₹100.00"


@pytest.mark.case("C9066")
def test_submit_claim_accepts_valid_travel_and_approvals_show_submitted_with_two_decimal_amount(api, record_property, reset_data):
    record_property("qaforge_case", "C9066")
    reset_data
    # Employee user submits a valid travel claim
    emp_headers = as_user("alex")
    claim_data = valid_claim(amount="2500", category="travel", description="Airport transfer", receipt_ref="")
    claim_data["status"] = "Submitted"
    create_resp = api.post("/api/claims", json=claim_data, headers=emp_headers)
    assert create_resp.status_code == 201
    claim_id = create_resp.json().get("id")

    # Check claim detail
    detail_resp = api.get(f"/api/claims/{claim_id}", headers=emp_headers)
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["status"] == "Submitted"
    assert detail["amount"] == "₹2500.00"
    assert detail["category"] == "travel"
    assert detail["description"] == "Airport transfer"

    # Manager user checks approvals
    mgr_headers = as_user("morgan")
    approvals_resp = api.get("/api/approvals", headers=mgr_headers)
    assert approvals_resp.status_code == 200
    approvals = approvals_resp.json()

    # Find claim by id
    found = None
    for claim in approvals:
        if claim.get("id") == claim_id:
            found = claim
            break
    assert found is not None
    assert found["category"] == "travel"
    assert found["amount"] == "₹2500.00"


@pytest.mark.case("C9070")
def test_description_trimmed_before_min_length_validation_shows_exact_message(api, record_property, reset_data):
    record_property("qaforge_case", "C9070")
    reset_data
    # Prepare claim data with description "   taxi fare   " which trimmed is less than 10
    claim_data = valid_claim(amount="250", category="travel", description="   taxi fare   ", receipt_ref="")
    headers = as_user("alex")

    # Attempt to save draft
    response = api.post("/api/claims", json={**claim_data, "status": "Draft"}, headers=headers)

    # Expect validation error with exact message
    assert response.status_code == 422 or response.status_code == 400
    json_resp = response.json()
    errors = json_resp.get("detail", [])
    messages = [e.get("msg", "") for e in errors if isinstance(errors, list)]
    assert any("Description must be at least 10 characters" in msg for msg in messages), f"Unexpected errors: {messages}"

    # Confirm no claim stored with trimmed description
    list_resp = api.get("/api/claims", headers=headers)
    assert list_resp.status_code == 200
    claims = list_resp.json()
    for claim in claims:
        assert claim["description"].strip() != "taxi fare", "Claim with invalid trimmed description was stored"
