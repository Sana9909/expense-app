# Planted issues (for the QAForge demo)

This file is deliberately **not linked from the README**. It lists the problems built into the app on purpose, so that
QAForge has something real to find: a story-versus-code mismatch, a product bug, a flaky test and (later) a broken
locator. Don't fix them unless you are resetting the demo.

| # | Kind | Where | What QAForge should do |
|---|---|---|---|
| 1 | Story vs code mismatch | `app/rules.py`, `CATEGORY_LIMITS["meals"]` | Spot that the code allows meals up to ₹2,500 while EXP-2 says ₹2,000 |
| 2 | Product bug | `app/rules.py`, `check_reject_reason()` | Classify the failing test as a **product bug** and draft a Jira bug |
| 3 | Flaky test | `tests/ui/test_claims_ui.py::test_approved_total_shown` | Classify as **flaky** and offer quarantine |
| 4 | Broken locator (to create later) | `app/templates/new_claim.html`, button `submit-claim-btn` | Classify as **broken test script** and propose a fix to the page object |

## 1. Meals limit is ₹2,500 in the code, ₹2,000 in the story

`CATEGORY_LIMITS = {"meals": Decimal("2500"), ...}`. Story EXP-2 (AC-1) says meals may be at most ₹2,000. A meals claim of
₹2,100 is accepted when it should get "Exceeds category limit".

Tests that reveal it: `tests/unit/test_rules.py::test_meals_limit_is_2000`,
`tests/unit/test_rules.py::test_meals_over_2000_exceeds_limit`, `tests/api/test_claims_api.py::test_meals_over_2000_is_refused`.
Test cases QAForge writes from EXP-2 (boundary ₹2,000.01) should fail the same way.

Fix (to reset the demo): change `2500` to `2000`.

## 2. Rejecting without a reason is allowed

Story EXP-4 (AC-4) says a manager must give a reason to reject. `check_reject_reason()` only trims the text and never refuses an
empty one, so `POST /api/claims/{id}/reject` with `{"reason": ""}` (or no body) rejects the claim, and the page shows
"Reason: (none given)".

Tests that reveal it: `tests/unit/test_rules.py::test_reject_needs_a_reason` (3 cases),
`tests/api/test_claims_api.py::test_reject_without_reason_is_refused`.

Fix: raise `RuleError("A reason is required to reject a claim", "reason")` when the trimmed reason is empty.

## 3. A flaky browser test

`test_approved_total_shown` sleeps a fixed 500 ms (`page.wait_for_timeout(500)`) and then reads the total with
`inner_text()`, which does not wait. The page fills the total in 100–700 ms after it loads (`app/templates/claims.html`), so
the test fails on about one run in three (3 of 10 locally) and passes when retried. The app is fine; the test is wrong.
The proper test is `expect(claims.approved_total).to_have_text("₹9200.50")`, which waits.

It is not marked in any way, so it fails for real in CI. Quarantine (through QAForge, with approval) adds it to
`quarantine.json`; `tests/conftest.py` skips what that file lists.

## 4. A locator to break later (for self-healing)

Every test that creates a claim through the form clicks the **Submit claim** button through the page object
`tests/pages/claim_form_page.py`:

```python
self.page.click('[data-testid="submit-claim-btn"]')
```

When you want a broken-locator failure, rename the button in `app/templates/new_claim.html`:

```html
<!-- before -->
<button type="submit" name="action" value="submit" id="submit-claim-btn" data-testid="submit-claim-btn">Submit claim</button>
<!-- after -->
<button type="submit" name="action" value="submit" id="send-claim-btn" data-testid="send-claim-btn">Submit claim</button>
```

Commit and push it, let Vercel deploy, and run the workflow. `test_employee_submits_claim`, `test_short_description_shows_error`,
`test_travel_over_limit_shows_error` and `test_receipt_required_above_500` (UI) then time out after 5 s on the old locator.
The DOM snapshot of the failing page (`reports/dom/*.html` in the `reports-ui` artifact) shows the button with its new
test id, so QAForge can propose `[data-testid="send-claim-btn"]` in the page object. A lead approves the fix.

## How the tests for planted defects are marked

Tests that reveal defects 1 and 2 carry `@pytest.mark.planted("<what>")`. `tests/conftest.py` turns that marker into a
**strict expected failure** (`xfail(strict=True)`):

- by default the suite is green: they show as `xfailed` (`pytest -rx` lists them with the reason);
- set `EXPOSE_PLANTED=1` (locally, or tick **Let tests for planted defects fail for real** when running the `tests` workflow by
  hand) and they fail as normal tests, so QAForge's failure sorting sees them;
- once a defect is fixed, its tests pass, and "strict" turns that into a failure (`XPASS(strict)`) as a reminder to remove the
  marker.

Run locally (2026-12-15): `pytest tests/unit tests/api` → 88 passed, 7 xfailed. With `EXPOSE_PLANTED=1`: 7 failed, 88 passed.
With both defects fixed and `EXPOSE_PLANTED=1`: 95 passed. (`pytest tests`, which adds the 4 smoke tests: 92 passed, 7 xfailed.)

Tests QAForge adds in `tests/generated/` are never marked, so they fail for real on the planted defects. That's what you want for
the triage demo.
