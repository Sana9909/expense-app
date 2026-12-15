"""Page object for My claims (/claims): status filter, rows and the approved total."""
from playwright.sync_api import Page


class ClaimsListPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def open(self, status: str = "") -> "ClaimsListPage":
        self.page.goto(f"{self.base_url}/claims" + (f"?status={status}" if status else ""))
        return self

    def filter_by(self, status: str) -> None:
        """Choose a status ('' for all) and press Apply."""
        self.page.get_by_test_id("status-filter").select_option(status)
        self.page.get_by_test_id("apply-filter").click()
        self.page.wait_for_load_state()

    @property
    def rows(self):
        return self.page.get_by_test_id("claim-row")

    @property
    def statuses(self):
        return self.page.get_by_test_id("claim-status")

    @property
    def approved_total(self):
        """The total element. It is filled in shortly after the page loads: assert with expect(...).to_have_text()."""
        return self.page.get_by_test_id("approved-total")

    @property
    def empty_state(self):
        return self.page.get_by_test_id("empty-state")
