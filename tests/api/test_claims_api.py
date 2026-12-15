"""API tests for /api/claims. Run in-process (TestClient) or against a deployed app with BASE_URL and RESET_TOKEN."""
import pytest

from tests.support import as_user, valid_claim

pytestmark = pytest.mark.usefixtures("reset_data")


def create(api, user="alex", **overrides):
    return api.post("/api/claims", json=valid_claim(**overrides), headers=as_user(user))


# --- general --------------------------------------------------------------------------------------------------
def test_health(api):
    assert api.get("/api/health").json() == {"status": "ok"}


def test_unknown_user_is_refused(api):
    assert api.get("/api/claims", headers=as_user("mallory")).status_code == 401
    assert api.get("/api/claims").status_code == 401


def test_reset_needs_the_token(api):
    assert api.post("/api/reset", headers={"X-Reset-Token": "wrong"}).status_code == 403


# --- EXP-1 Submit a claim ---------------------------------------------------------------------------------------
def test_create_claim_as_draft(api):
    r = create(api)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "draft" and body["owner"] == "alex" and body["amount"] == "250.00"


def test_create_and_submit_in_one_step(api):
    assert create(api, submit=True).json()["status"] == "submitted"


def test_amount_is_rounded_half_up(api):
    assert create(api, amount="99.995").json()["amount"] == "100.00"
    assert create(api, amount=10.004).json()["amount"] == "10.00"


@pytest.mark.parametrize("amount", ["0.99", "50000.01", "0", "-10"])
def test_amount_outside_range_is_refused(api, amount):
    r = create(api, amount=amount, receipt_ref="RCPT-1")
    assert r.status_code == 422
    assert r.json() == {"detail": "Amount must be between ₹1 and ₹50,000", "field": "amount"}


@pytest.mark.parametrize("amount", ["1", "50000"])
def test_amount_at_the_edges_is_accepted(api, amount):
    assert create(api, amount=amount, receipt_ref="RCPT-1").status_code == 201


def test_unknown_category_is_refused(api):
    r = create(api, category="food")
    assert r.status_code == 422 and r.json()["field"] == "category"


def test_short_description_is_refused(api):
    r = create(api, description="too short")
    assert r.status_code == 422 and r.json()["detail"] == "Description must be at least 10 characters"


# --- EXP-2 Category limits ----------------------------------------------------------------------------------------
def test_travel_over_limit_is_refused(api):
    r = create(api, category="travel", amount="25000.01", receipt_ref="RCPT-9")
    assert r.status_code == 422 and r.json()["detail"] == "Exceeds category limit"


def test_travel_at_limit_is_accepted(api):
    assert create(api, category="travel", amount="25000", receipt_ref="RCPT-9").status_code == 201


@pytest.mark.planted("meals limit coded as ₹2,500; story EXP-2 says ₹2,000")
def test_meals_over_2000_is_refused(api):
    r = create(api, category="meals", amount="2100", receipt_ref="RCPT-7")
    assert r.status_code == 422 and r.json()["detail"] == "Exceeds category limit"


def test_meals_at_2000_is_accepted(api):
    assert create(api, category="meals", amount="2000", receipt_ref="RCPT-7").status_code == 201


# --- EXP-3 Receipt rule -----------------------------------------------------------------------------------------
def test_receipt_required_above_500(api):
    r = create(api, amount="500.01", receipt_ref="")
    assert r.status_code == 422
    assert r.json() == {"detail": "Receipt required for claims above ₹500", "field": "receipt_ref"}


def test_no_receipt_needed_at_500(api):
    assert create(api, amount="500", receipt_ref="").status_code == 201


def test_receipt_reference_is_stored(api):
    assert create(api, amount="800", receipt_ref="RCPT-2041").json()["receipt_ref"] == "RCPT-2041"


# --- EXP-4 Approval ---------------------------------------------------------------------------------------------
def test_submit_then_approve(api):
    cid = create(api).json()["id"]
    assert api.post(f"/api/claims/{cid}/submit", headers=as_user("alex")).json()["status"] == "submitted"
    r = api.post(f"/api/claims/{cid}/approve", headers=as_user("morgan"))
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["decided_by"] == "morgan"


def test_reject_with_reason(api):
    cid = create(api, submit=True).json()["id"]
    r = api.post(f"/api/claims/{cid}/reject", json={"reason": "Duplicate of CLM-1003"}, headers=as_user("riley"))
    assert r.json()["status"] == "rejected" and r.json()["reject_reason"] == "Duplicate of CLM-1003"


@pytest.mark.planted("rejecting a claim without a reason is allowed (EXP-4 AC-4)")
def test_reject_without_reason_is_refused(api):
    cid = create(api, submit=True).json()["id"]
    r = api.post(f"/api/claims/{cid}/reject", json={"reason": ""}, headers=as_user("morgan"))
    assert r.status_code == 422
    assert api.get(f"/api/claims/{cid}", headers=as_user("alex")).json()["status"] == "submitted"


def test_draft_cannot_be_approved(api):
    cid = create(api).json()["id"]
    r = api.post(f"/api/claims/{cid}/approve", headers=as_user("morgan"))
    assert r.status_code == 422 and "Cannot move a claim from draft to approved" in r.json()["detail"]


def test_approved_claim_cannot_be_rejected(api):
    r = api.post("/api/claims/CLM-1001/reject", json={"reason": "Changed my mind"}, headers=as_user("morgan"))
    assert r.status_code == 422


def test_manager_cannot_approve_own_claim(api):
    r = api.post("/api/claims/CLM-1007/approve", headers=as_user("riley"))
    assert r.status_code == 422 and "your own claim" in r.json()["detail"]


def test_employee_cannot_approve_own_claim(api):
    r = api.post("/api/claims/CLM-1003/approve", headers=as_user("alex"))
    assert r.status_code == 422 and "your own claim" in r.json()["detail"]


def test_employee_cannot_see_someone_elses_claim(api):
    assert api.post("/api/claims/CLM-1006/approve", headers=as_user("alex")).status_code == 404
    assert api.get("/api/claims/CLM-1006", headers=as_user("alex")).status_code == 404


def test_only_the_owner_submits_a_draft(api):
    assert api.post("/api/claims/CLM-1005/submit", headers=as_user("morgan")).status_code == 403


def test_approvals_list_excludes_own_claims(api):
    ids = {c["id"] for c in api.get("/api/approvals", headers=as_user("riley")).json()["claims"]}
    assert "CLM-1007" not in ids and {"CLM-1003", "CLM-1006"} <= ids
    assert api.get("/api/approvals", headers=as_user("alex")).json()["claims"] == []


# --- EXP-5 My claims list -----------------------------------------------------------------------------------------
def test_my_claims_lists_only_my_claims(api):
    body = api.get("/api/claims", headers=as_user("alex")).json()
    assert body["count"] == 5 and {c["owner"] for c in body["claims"]} == {"alex"}


@pytest.mark.parametrize("status, expected", [("approved", 2), ("submitted", 1), ("rejected", 1), ("draft", 1)])
def test_filter_by_status(api, status, expected):
    body = api.get("/api/claims", params={"status": status}, headers=as_user("alex")).json()
    assert body["count"] == expected and all(c["status"] == status for c in body["claims"])


def test_unknown_status_filter_is_refused(api):
    assert api.get("/api/claims", params={"status": "paid"}, headers=as_user("alex")).status_code == 422


def test_approved_total(api):
    assert api.get("/api/claims", headers=as_user("alex")).json()["approved_total"] == "9200.50"


def test_approved_total_ignores_the_filter(api):
    body = api.get("/api/claims", params={"status": "draft"}, headers=as_user("alex")).json()
    assert body["approved_total"] == "9200.50"


def test_approved_total_updates_after_approval(api):
    cid = create(api, amount="99.50", submit=True).json()["id"]
    api.post(f"/api/claims/{cid}/approve", headers=as_user("morgan"))
    assert api.get("/api/claims", headers=as_user("alex")).json()["approved_total"] == "9300.00"


def test_approved_total_is_zero_without_approvals(api):
    assert api.get("/api/claims", headers=as_user("morgan")).json()["approved_total"] == "0.00"
