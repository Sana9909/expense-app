"""Page objects for the UI tests (used by hand-written and QAForge-generated tests).

Locators live here only, so a renamed element is fixed in one place.
"""
from tests.pages.claim_detail_page import ClaimDetailPage
from tests.pages.claim_form_page import ClaimFormPage
from tests.pages.claims_list_page import ClaimsListPage
from tests.pages.login_page import LoginPage

__all__ = ["LoginPage", "ClaimFormPage", "ClaimsListPage", "ClaimDetailPage"]
