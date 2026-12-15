"""Smoke tests: the app starts, pages render with their test ids, the demo login works.

Kept at the top of tests/ on purpose: QAForge puts the tests it generates in a `generated` folder next to the shallowest
existing test file, so this file makes that folder tests/generated/.
"""
import pytest

pytestmark = pytest.mark.usefixtures("reset_data", "no_cookies")


@pytest.fixture
def no_cookies(api):
    api.cookies.clear()          # the API client is shared: start and end each test logged out
    yield
    api.cookies.clear()


def test_login_page_lists_demo_users(api):
    html = api.get("/login").text
    for user in ("alex", "sam", "morgan", "riley"):
        assert f'data-testid="login-{user}"' in html


def test_demo_login_sets_cookie_and_opens_my_claims(api):
    r = api.post("/login", data={"username": "alex"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/claims"
    assert "user=alex" in r.headers.get("set-cookie", "")


def test_pages_render_for_a_logged_in_user(api):
    as_morgan = {"Cookie": "user=morgan"}
    for path, testid in [("/claims", "approved-total"), ("/claims/new", "submit-claim-btn"),
                         ("/claims/CLM-1006", "approve-btn"), ("/approvals", "approvals-table")]:
        r = api.get(path, headers=as_morgan)
        assert r.status_code == 200 and f'data-testid="{testid}"' in r.text, path


def test_pages_need_a_login(api):
    r = api.get("/claims", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
