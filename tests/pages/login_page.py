"""Page object for the demo login screen (/login)."""
from playwright.sync_api import Page


class LoginPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def open(self) -> "LoginPage":
        self.page.goto(f"{self.base_url}/login")
        return self

    def login_as(self, username: str) -> None:
        """Log in as a demo user: alex, sam (employees), morgan, riley (managers). Lands on My claims."""
        self.page.get_by_test_id(f"login-{username}").click()
        self.page.wait_for_url("**/claims")

    @property
    def current_user(self):
        return self.page.get_by_test_id("current-user")
