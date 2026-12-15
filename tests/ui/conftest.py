"""Browser tests need a running app: BASE_URL (default http://localhost:8000) and RESET_TOKEN to reset its data."""
import os

import httpx
import pytest

from tests.conftest import _bypass_headers


@pytest.fixture(autouse=True)
def reset_app(base_url):
    token = os.getenv("RESET_TOKEN", "")
    if not token:
        pytest.skip("Set RESET_TOKEN (the same value as on the server) to run browser tests")
    r = httpx.post(f"{base_url}/api/reset", headers={"X-Reset-Token": token, **_bypass_headers()}, timeout=20)
    assert r.status_code == 200, f"reset failed: {r.status_code} {r.text[:200]}"
