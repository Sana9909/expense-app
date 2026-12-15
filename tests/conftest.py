"""Shared fixtures for every kind of test (unit, api, ui, generated).

* base_url      : the app under test for browser tests (BASE_URL, default http://localhost:8000)
* api           : an HTTP client for the JSON API. httpx against BASE_URL when it is set, otherwise FastAPI's TestClient
                  running the app in-process (no server needed)
* reset_data    : POST /api/reset before a test, with the RESET_TOKEN secret
* planted       : tests marked @pytest.mark.planted("...") expose a deliberately planted defect. They are reported as
                  expected failures (strict xfail) unless EXPOSE_PLANTED=1, so the suite is green until you want the
                  defects to show up as real failures. See PLANTED_ISSUES.md.
* quarantine    : tests listed in quarantine.json at the repo root (committed by QAForge after an approval) are skipped
* DOM snapshots : after each browser test the page HTML is saved to $QAFORGE_DOM_DIR/<test>.html for failure sorting
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LOCAL_RESET_TOKEN = "local-test-token"          # only used in-process (TestClient); never a deployed secret

# Without pytest-playwright installed, skip collecting the browser tests instead of failing on import.
collect_ignore_glob = [] if importlib.util.find_spec("pytest_playwright") else ["ui/*"]


def _bypass_headers() -> dict:
    secret = os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET", "")
    return {"x-vercel-protection-bypass": secret} if secret else {}


# ---------------------------------------------------------------------------------------------------------------
# Markers: planted defects and quarantine
# ---------------------------------------------------------------------------------------------------------------
def pytest_collection_modifyitems(config, items):
    expose = os.getenv("EXPOSE_PLANTED", "") in ("1", "true", "yes")
    qfile = Path(os.getenv("QAFORGE_QUARANTINE_FILE") or ROOT / "quarantine.json")
    quarantined = json.loads(qfile.read_text(encoding="utf-8")) if qfile.exists() else {}
    for item in items:
        name = item.name.split("[")[0]
        if name in quarantined:
            reason = (quarantined[name] or {}).get("reason", "") if isinstance(quarantined[name], dict) else ""
            item.add_marker(pytest.mark.skip(reason=f"quarantined by QAForge: {reason[:80]}"))
            continue
        mark = item.get_closest_marker("planted")
        if mark and not expose:
            issue = mark.args[0] if mark.args else "planted defect"
            item.add_marker(pytest.mark.xfail(reason=f"PLANTED: {issue}", strict=True))


# ---------------------------------------------------------------------------------------------------------------
# API client
# ---------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="session")
def api():
    url = os.getenv("BASE_URL", "").rstrip("/")
    if url:
        import httpx
        with httpx.Client(base_url=url, headers=_bypass_headers(), timeout=20, follow_redirects=False) as client:
            yield client
    else:
        os.environ.setdefault("RESET_TOKEN", LOCAL_RESET_TOKEN)
        from fastapi.testclient import TestClient
        from app.main import app
        with TestClient(app) as client:
            yield client


@pytest.fixture
def reset_data(api):
    token = os.getenv("RESET_TOKEN", "")
    if not token:
        pytest.skip("RESET_TOKEN is not set, so the deployed app's data cannot be reset")
    r = api.post("/api/reset", headers={"X-Reset-Token": token})
    assert r.status_code == 200, f"reset failed: {r.status_code} {r.text}"


# ---------------------------------------------------------------------------------------------------------------
# Browser tests (pytest-playwright)
# ---------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="session")
def base_url() -> str:  # session scope: pytest-playwright's browser_context_args depends on it
    return os.getenv("BASE_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    extra = _bypass_headers()
    return {**browser_context_args, **({"extra_http_headers": extra} if extra else {})}


@pytest.fixture(autouse=True)
def _fast_timeouts(request):
    if "page" in request.fixturenames:
        request.getfixturevalue("page").set_default_timeout(5000)     # broken locators fail fast
    yield


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    dom_dir = os.getenv("QAFORGE_DOM_DIR")
    if rep.when != "call" or not dom_dir:
        return
    page = item.funcargs.get("page")
    if page is None:
        return
    try:
        Path(dom_dir).mkdir(parents=True, exist_ok=True)
        (Path(dom_dir) / f"{item.name.split('[')[0]}.html").write_text(page.content(), encoding="utf-8")
    except Exception:
        pass
