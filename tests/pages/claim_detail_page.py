"""Page object for one claim (/claims/<id>): status and the submit / approve / reject actions."""
from playwright.sync_api import Page


class ClaimDetailPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def open(self, claim_id: str) -> "ClaimDetailPage":
        self.page.goto(f"{self.base_url}/claims/{claim_id}")
        return self

    @property
    def claim_id(self) -> str:
        return self.page.get_by_test_id("claim-id").inner_text()

    @property
    def status(self):
        return self.page.get_by_test_id("claim-status")

    @property
    def amount(self):
        return self.page.get_by_test_id("claim-amount")

    @property
    def notice(self):
        return self.page.get_by_test_id("notice")

    @property
    def error(self):
        return self.page.get_by_test_id("action-error")

    @property
    def approve_button(self):
        return self.page.get_by_test_id("approve-btn")

    @property
    def reject_reason(self):
        return self.page.get_by_test_id("reject-reason")

    def submit_draft(self) -> None:
        self.page.get_by_test_id("submit-draft-btn").click()

    def approve(self) -> None:
        self.approve_button.click()

    def reject(self, reason: str) -> None:
        self.page.get_by_test_id("reject-reason-input").fill(reason)
        self.page.get_by_test_id("reject-btn").click()
