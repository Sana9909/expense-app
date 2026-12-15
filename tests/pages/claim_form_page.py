"""Page object for the new-claim form (/claims/new)."""
from playwright.sync_api import Page


class ClaimFormPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def open(self) -> "ClaimFormPage":
        self.page.goto(f"{self.base_url}/claims/new")
        return self

    def fill(self, amount: str, category: str, description: str, receipt_ref: str = "") -> "ClaimFormPage":
        self.page.get_by_test_id("amount-input").fill(str(amount))
        self.page.get_by_test_id("category-select").select_option(category)
        self.page.get_by_test_id("description-input").fill(description)
        self.page.get_by_test_id("receipt-input").fill(receipt_ref)
        return self

    def submit(self) -> None:
        """Click 'Submit claim' (creates the claim and sends it for approval)."""
        self.page.click('[data-testid="submit-claim-btn"]')

    def save_draft(self) -> None:
        self.page.get_by_test_id("save-draft-btn").click()

    @property
    def error(self):
        return self.page.get_by_test_id("form-error")
