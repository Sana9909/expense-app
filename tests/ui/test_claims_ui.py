"""UI tests (Playwright). Run with: pytest tests/ui --browser chromium   (needs BASE_URL and RESET_TOKEN)"""
import re

import pytest
from playwright.sync_api import Page, expect

from tests.pages import ClaimDetailPage, ClaimFormPage, ClaimsListPage, LoginPage

pytestmark = pytest.mark.ui


def login(page: Page, base_url: str, user: str) -> None:
    LoginPage(page, base_url).open().login_as(user)


# --- EXP-1 Submit a claim ---------------------------------------------------------------------------------------
def test_employee_submits_claim(page: Page, base_url: str):
    login(page, base_url, "alex")
    ClaimFormPage(page, base_url).open().fill("349.995", "other", "Whiteboard markers for the team").submit()
    detail = ClaimDetailPage(page, base_url)
    expect(detail.notice).to_have_text("Claim submitted for approval.")
    expect(detail.status).to_have_text("submitted")
    expect(detail.amount).to_have_text("₹350.00")


def test_short_description_shows_error(page: Page, base_url: str):
    login(page, base_url, "alex")
    form = ClaimFormPage(page, base_url).open().fill("120", "other", "Pens")
    form.submit()
    expect(form.error).to_have_text("Description must be at least 10 characters")


# --- EXP-2 Category limits ----------------------------------------------------------------------------------------
def test_travel_over_limit_shows_error(page: Page, base_url: str):
    login(page, base_url, "alex")
    form = ClaimFormPage(page, base_url).open().fill("26000", "travel", "Flight and hotel for the summit", "RCPT-77")
    form.submit()
    expect(form.error).to_have_text("Exceeds category limit")


# --- EXP-3 Receipt rule -----------------------------------------------------------------------------------------
def test_receipt_required_above_500(page: Page, base_url: str):
    login(page, base_url, "sam")
    form = ClaimFormPage(page, base_url).open().fill("750", "meals", "Client dinner after the demo")
    form.submit()
    expect(form.error).to_have_text("Receipt required for claims above ₹500")


# --- EXP-4 Approval ---------------------------------------------------------------------------------------------
def test_manager_approves_claim(page: Page, base_url: str):
    login(page, base_url, "morgan")
    detail = ClaimDetailPage(page, base_url).open("CLM-1006")
    detail.approve()
    expect(detail.status).to_have_text("approved")


def test_manager_rejects_with_reason(page: Page, base_url: str):
    login(page, base_url, "morgan")
    detail = ClaimDetailPage(page, base_url).open("CLM-1003")
    detail.reject("Paper was bought by the office already")
    expect(detail.status).to_have_text("rejected")
    expect(detail.reject_reason).to_have_text("Paper was bought by the office already")


def test_manager_cannot_approve_own_claim(page: Page, base_url: str):
    login(page, base_url, "riley")
    detail = ClaimDetailPage(page, base_url).open("CLM-1007")
    expect(detail.status).to_have_text("submitted")
    expect(detail.approve_button).to_have_count(0)


# --- EXP-5 My claims list -----------------------------------------------------------------------------------------
def test_filter_my_claims_by_status(page: Page, base_url: str):
    login(page, base_url, "alex")
    claims = ClaimsListPage(page, base_url)
    claims.filter_by("approved")
    expect(page).to_have_url(re.compile(r"status=approved"))
    expect(claims.rows).to_have_count(2)
    for status in claims.statuses.all():
        expect(status).to_have_text("approved")


def test_approved_total_shown(page: Page, base_url: str):
    """DELIBERATELY FLAKY (see PLANTED_ISSUES.md): a fixed sleep, then an immediate read without Playwright's
    auto-wait. The page fills the total in 100-700 ms after load, so this fails on about one run in three."""
    login(page, base_url, "alex")
    claims = ClaimsListPage(page, base_url).open()
    page.wait_for_timeout(500)
    assert claims.approved_total.inner_text() == "₹9200.50"
