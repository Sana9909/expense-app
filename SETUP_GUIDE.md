# Setup guide: expense claims app + QAForge, from zero

This guide is for someone doing this for the first time, on Windows with PowerShell. It takes you from this folder to a
working demo: the app on GitHub and Vercel, five stories in Jira, and QAForge generating, automating and sorting tests for
them.

| Part | You end with |
|---|---|
| [A. GitHub](#a-create-the-github-repository-and-push-the-code) | The code in your own GitHub repository |
| [B. Vercel](#b-deploy-on-vercel) | The app live at `https://<something>.vercel.app`, tests pointed at it |
| [C. Jira and Confluence](#c-jira-cloud-and-confluence) | Project `EXP` with five stories, an API token, an optional policy page |
| [D. QAForge](#d-set-up-qaforge) | Workspace `EXP` connected to Jira, GitHub and the deployed app |
| [E. The end-to-end flow](#e-the-end-to-end-flow-to-try) | Story → questions → cases → review → library → automation PR → CI failure → sorting → evidence |

Use sample data only. The app's users (Alex, Sam, Morgan, Riley) and claims are invented.

**About secrets.** You'll create three secrets: a Jira API token, a GitHub token and a `RESET_TOKEN` for the app. Paste
each one only into the screen named in the step (Vercel, GitHub or QAForge). Don't paste them into chat, commit them, or
put them in a file inside this folder.

**Office network.** If your office uses a proxy, set it before you use `git` or `pip`:

```powershell
$env:HTTPS_PROXY = "http://<proxy-host>:<port>"
```

```powershell
git config --global http.proxy http://<proxy-host>:<port>
```

If HTTPS errors mention certificates, your proxy inspects traffic. Point the tools at the Windows certificate store (it
already trusts your company's certificate). **Never turn off certificate verification.**

```powershell
git config --global http.sslBackend schannel
```

```powershell
pip install --use-feature=truststore -r requirements-dev.txt
```

---

## A. Create the GitHub repository and push the code

1. Sign in at https://github.com. Top right **+** → **New repository**.
2. **Repository name:** `expense-app`. Choose **Private** or **Public**. Leave **Add a README**, **.gitignore** and
   **license** unticked: the code already has them. Press **Create repository**.
3. Copy the repository address shown on the next page, for example `https://github.com/<you>/expense-app.git`.
4. In PowerShell, from this folder (`C:\Sneha\expense-app`), run these one at a time:

```powershell
git init -b main
```

```powershell
git add .
```

```powershell
git commit -m "Expense claims app under test"
```

```powershell
git remote add origin https://github.com/<you>/expense-app.git
```

```powershell
git push -u origin main
```

   The first push opens a GitHub sign-in window. Sign in there, not in the terminal.
5. Open the repository on GitHub and check that you see `app/`, `tests/`, `vercel.json` and `.github/workflows/tests.yml`.
6. Open the **Actions** tab. The `tests` workflow has started. The **unit and API tests** job should go green. The
   **browser tests** job is skipped until you set `BASE_URL` in step B6.

---

## B. Deploy on Vercel

### B1. Create the Vercel project
1. Go to https://vercel.com/signup and choose **Continue with GitHub**. The free **Hobby** plan is enough.
2. On the dashboard: **Add New…** → **Project**.
3. Under **Import Git Repository**, find `expense-app` and press **Import**. If it isn't listed, choose
   **Adjust GitHub App Permissions** and give Vercel access to that one repository.
4. On the **Configure Project** screen:
   - **Framework Preset:** **FastAPI**. Vercel normally detects it from `requirements.txt` and `app/main.py`. If it shows
     **Other**, pick **FastAPI** from the list.
   - **Root Directory:** leave `./`.
   - **Build and Output Settings:** leave the defaults. Vercel installs `requirements.txt` and serves the `app` object from
     `app/main.py`. `vercel.json` only keeps the tests out of the deployed function.

### B2. Add the environment variable
Still on **Configure Project**, open **Environment Variables** and add one:

| Key | Value | Why |
|---|---|---|
| `RESET_TOKEN` | a long random value you generate | Allows `POST /api/reset`, which tests call to put the sample data back. Without it, reset is disabled |

To generate a value, run this in PowerShell and copy what it prints. Keep it somewhere safe, such as a password manager;
you'll paste it into GitHub in B6.

```powershell
[guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
```

Press **Deploy**. The first build takes about a minute.

If you add or change a variable later (**Settings → Environment Variables**), it only applies to new deployments. Open
**Deployments**, choose **⋯** on the latest one, then **Redeploy**.

### B3. Find the deployment URL
- After the build, press **Continue to Dashboard**. Under **Domains** you'll see the **production** address, for example
  `https://expense-app-<you>.vercel.app`. This is the address you'll use everywhere below.
- Check it: open `https://<your-domain>/api/health`. You should see `{"status":"ok"}`. Open `https://<your-domain>/` and log
  in as **Alex (employee)**.

### B4. Preview and production deployments
| | Made when | Address | Protected? |
|---|---|---|---|
| **Production** | You push to `main` | The fixed domain under **Domains** | No, it's public by default |
| **Preview** | You push any other branch or open a pull request, including QAForge's `qaforge/*` branches | A new address for each deployment. Vercel posts it as a comment on the pull request and lists it under **Deployments** | Yes. **Vercel Authentication** asks for a Vercel sign-in |

Use the **production** address for tests. QAForge's pull requests add tests, not app code, so testing them against
production is correct.

To test a preview deployment instead:
1. Open **Settings → Deployment Protection → Protection Bypass for Automation** and create a secret.
2. Save it as a GitHub secret named `VERCEL_AUTOMATION_BYPASS_SECRET` (see B6). The tests send it in the
   `x-vercel-protection-bypass` header.
3. Set `BASE_URL` to the preview address.

**Good to know: the data lives in memory.** Each Vercel instance keeps its own copy and starts from the sample data. A cold
start (after some idle minutes) or a new deployment resets it. Tests reset it themselves before each test. A quiet demo
project is served by one instance. If a test ever gets "Claim CLM-10xx not found" right after creating that claim, two
instances answered. That's an environment failure, not a product bug. Rerun the job.

### B5. Point the API tests at the deployed app (from your laptop)

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements-dev.txt
```

```powershell
$env:BASE_URL = "https://<your-domain>"
```

```powershell
$env:RESET_TOKEN = Read-Host "RESET_TOKEN"
```

```powershell
pytest tests/api -rx
```

Expected result: all passed, plus 2 `xfailed`. Those are the tests for planted defects. Without `BASE_URL`, the API
tests run the app in-process and need no server or token.

Browser tests from your laptop, once:

```powershell
python -m playwright install chromium
```

```powershell
pytest tests/ui --browser chromium
```

### B6. Tell GitHub Actions where the app is
In the GitHub repository: **Settings → Secrets and variables → Actions**.

| Tab | Name | Value |
|---|---|---|
| **Variables** → **New repository variable** | `BASE_URL` | `https://<your-domain>` with no slash at the end |
| **Secrets** → **New repository secret** | `RESET_TOKEN` | the same value you set in Vercel |
| **Secrets** (only for preview deployments) | `VERCEL_AUTOMATION_BYPASS_SECRET` | the bypass secret from B4 |

Then open **Actions → tests → Run workflow**. Both jobs run, and each uploads a `reports-*` artifact with JUnit XML. The
browser tests job fails now and then, because one browser test is flaky on purpose. That's part of the demo.

---

## C. Jira Cloud and Confluence

### C1. A Jira site
If you already have a Jira Cloud site you may use for demos, skip this step.
1. Go to https://www.atlassian.com/software/jira/free and press **Get it free**.
2. Sign up with your email and choose a site name. Your site is `https://<site-name>.atlassian.net`.
3. When asked, add **Confluence** too (also free). You need it only for the optional policy page in C4.

### C2. The `EXP` project
1. In Jira: **Projects → Create project**.
2. Template: **Scrum** → **Use template**. Type: **Team-managed**.
3. **Name:** `Expense claims`. Press the **Key** field and set it to `EXP`. The key must be exactly `EXP`: it becomes
   the QAForge workspace key and the prefix of every story (`EXP-1` … `EXP-5`).
4. Press **Create project**.
5. Check that the **Story** issue type has a **Labels** field: **Project settings → Issue types → Story**. If **Labels**
   isn't in the field list, drag it in from the right and press **Save changes**.

### C3. The five stories
Create each story with **+ Create** (or `c`). **Issue type:** Story. Paste the **Summary** into the summary field and the
**Description** block into the description. Then set the two **Labels**.

How QAForge reads a story:
- **Acceptance criteria** are the lines that start with `AC-1:`, `AC-2:` …, one per line. Bullets are fine. Everything
  before the line `Acceptance criteria` becomes the story description.
- **Module** is the label with a dot in it (`claims.submit`, …). It links the story to code and tests through
  `qaforge_map.yaml`.
- The label **`ready-for-qa`** makes QAForge show a story that's still To Do or In Progress as **Ready for QA**.

Paste as plain text (**Ctrl+Shift+V**) so Jira doesn't add formatting. After pasting, check that each `AC-` line is on its
own line. Create them in this order, so the keys come out as `EXP-1` … `EXP-5`.

---

**EXP-1 · Summary:** `Submit an expense claim`
**Labels:** `claims.submit`, `ready-for-qa`

```text
As an employee, I want to submit an expense claim so that I am paid back for money I spent on work.
A claim has an amount in rupees, a category and a description. I can save it as a draft or submit it straight away for approval.

Acceptance criteria
AC-1: The amount must be between ₹1 and ₹50,000 inclusive; otherwise the claim is refused with "Amount must be between ₹1 and ₹50,000".
AC-2: The amount is rounded half-up to 2 decimals before any rule is checked (99.995 becomes 100.00 and 10.004 becomes 10.00).
AC-3: The category must be travel, meals or other; otherwise the claim is refused with "Category must be travel, meals or other".
AC-4: The description must have at least 10 characters, not counting leading or trailing spaces; otherwise the claim is refused with "Description must be at least 10 characters".
AC-5: "Save draft" stores the claim with status Draft; "Submit claim" stores it with status Submitted.
```

---

**EXP-2 · Summary:** `Category limits for meals and travel`
**Labels:** `claims.limits`, `ready-for-qa`

```text
As the finance team, we want a maximum amount per category so that large meals or travel claims are not filed by mistake.

Acceptance criteria
AC-1: A meals claim may be at most ₹2,000.
AC-2: A travel claim may be at most ₹25,000.
AC-3: A claim above its category limit is refused with the error "Exceeds category limit".
AC-4: An amount exactly at the limit is accepted (₹2,000.00 for meals, ₹25,000.00 for travel).
AC-5: The category other has no limit of its own; only the ₹50,000 maximum from EXP-1 applies.
```

---

**EXP-3 · Summary:** `Receipt required above ₹500`
**Labels:** `claims.receipts`, `ready-for-qa`

```text
As the finance team, we want a receipt for larger claims so that we can check them during an audit.
A receipt is recorded as a reference string (for example RCPT-2041). No file is uploaded.

Acceptance criteria
AC-1: A claim above ₹500 (after rounding) needs a receipt reference.
AC-2: A claim of ₹500.00 or less does not need a receipt reference.
AC-3: A claim above ₹500 without a receipt reference is refused with "Receipt required for claims above ₹500".
AC-4: A receipt reference made only of spaces counts as missing.
AC-5: The receipt reference is shown on the claim's page.
```

---

**EXP-4 · Summary:** `Approve or reject a submitted claim`
**Labels:** `claims.approval`, `ready-for-qa`

```text
As a manager, I want to approve or reject submitted claims so that only valid expenses are paid.
Statuses: Draft, Submitted, Approved, Rejected.

Acceptance criteria
AC-1: A claim moves only Draft → Submitted → Approved or Rejected. Any other change is refused (for example a Draft cannot be approved and an Approved claim cannot be rejected).
AC-2: Only a manager can approve or reject a claim.
AC-3: Nobody can approve or reject their own claim, managers included.
AC-4: Rejecting needs a reason. A rejection with an empty reason is refused and the claim stays Submitted.
AC-5: The rejection reason is shown on the claim's page.
AC-6: Only the employee who created a draft can submit it.
```

---

**EXP-5 · Summary:** `My claims list with status filter and approved total`
**Labels:** `claims.list`, `ready-for-qa`

```text
As an employee, I want to see my claims and how much has been approved so that I know what I will be paid back.

Acceptance criteria
AC-1: My claims shows only the claims I created.
AC-2: I can filter the list by status: all, draft, submitted, approved or rejected.
AC-3: The page shows the total of my approved claims in rupees with 2 decimals (for example ₹9200.50).
AC-4: The approved total does not change when I filter the list.
AC-5: When no claim matches the filter, the page says "No claims with status <status>."
```

---

### C4. Optional: the expense policy page in Confluence
QAForge reads the workspace's Confluence space when it writes questions and test cases ("asks only what your documents
cannot answer"). One policy page gives it something to cite.

1. In Confluence: **Create → Space → Blank space**. **Name:** `Expense claims`. **Space key:** `EXP`, or any key, as long as
   you choose the same one in D3.
2. In the space: **+ Create → Page**. Title: `Expense policy`. Paste as plain text and **Publish**:

```text
Expense policy (sample)

Who can claim: every employee. Managers can also claim; another manager approves their claims.

Amounts: claims are in Indian rupees, from ₹1 to ₹50,000 per claim, rounded half-up to 2 decimals.

Categories and limits:
- Meals: at most ₹2,000 per claim. Covers working meals and client meals. Alcohol is not reimbursed.
- Travel: at most ₹25,000 per claim. Covers train, flight, taxi and hotel for work trips.
- Other: no category limit; the ₹50,000 maximum applies.

Receipts: a receipt reference is needed for any claim above ₹500. Keep the paper or e-receipt for 8 years.

Approval: a manager approves or rejects each submitted claim. Nobody approves their own claim. A rejection always states the reason, so the employee can correct and file a new claim.

Payment: approved claims are paid with the next salary.
```

### C5. A Jira API token
1. Go to https://id.atlassian.com/manage-profile/security/api-tokens (signed in as the account that will read and write the
   project).
2. Press **Create API token** (the plain one, not **Create API token with scopes**: QAForge signs in with your email and
   the token against your site address). Name it `qaforge-demo`, choose an expiry date, and press **Create**.
3. Press **Copy** and paste it straight into QAForge in D2. Atlassian shows it only once.

---

## D. Set up QAForge

This follows QAForge's own admin setup guide (`docs/ADMIN_SETUP.md` in the QAForge repository) and its **Setup** page, which has four
steps: **Connect and test**, **Create a workspace**, **Assign members**, **Describe the app (optional)**. It assumes
QAForge is running and you're signed in as its admin (ADMIN_SETUP sections 1–3).

### D1. Two people for second-person approval
Code changes (the automation pull request and test fixes) need a lead or admin who did not start them.
**Users → Add user**:
1. `tina`, role **tester**. Use the same email as her Jira account, if she has one, so Jira assignees match.
2. `leo`, role **lead**.

Each gets a temporary password, shown once. Tina starts the work; Leo approves it.

### D2. Setup → 1. Connect and test
**Jira and Confluence** card:

| Field | Value |
|---|---|
| **Site URL** | `https://<site-name>.atlassian.net` |
| **Account email** | the email of the Atlassian account that made the token |
| **API token** | the token from C5 |

Press **Test connection**, then **Save**.

**GitHub (code and CI)** card: first create the token on GitHub. Open **Settings → Developer settings → Personal access
tokens → Fine-grained tokens → Generate new token**. Name it `qaforge-expense-app`. Under **Repository access**, choose
**Only select repositories** → `expense-app`. Set these permissions:

| Permission | Access |
|---|---|
| Contents | Read and write |
| Actions | Read and write |
| Pull requests | Read and write |
| Metadata | Read (added automatically) |

Press **Generate token**, then copy it into the **GitHub token** field in QAForge. Press **Test connection**, then
**Save**.

The page stores these values for you. If you prefer the QAForge server's `.env`, the keys are `ATLASSIAN_SITE_URL`,
`ATLASSIAN_EMAIL`, `ATLASSIAN_API_TOKEN` and `GITHUB_ACTIONS_TOKEN`. Only the default workspace falls back to `.env`.

### D3. Setup → 2. Create a workspace
| Field | Value |
|---|---|
| **Jira project** | `Expense claims (EXP)` |
| **Workspace name** | `Expense claims` |
| **Confluence space** | the space from C4, or leave empty |
| **GitHub repository** | `<you>/expense-app` |
| **Branch** | `main` |

Press **Create workspace** (on a brand-new QAForge: **Create and open workspace**). QAForge says the workspace is saved and
that its data is being fetched. It clones the repository itself and finds the `tests` workflow. The health checklist at the
top of Setup should show **GitHub Actions workflows: 1 detected**.

Below it, the **Workspace settings** card (for the current workspace, so switch to `EXP` at the top first):
- **Critical modules (comma-separated):** `claims.approval, claims.limits`
- **Live work sampled for online evaluation (%)** (admins only): for example `20`. A share of Ask answers, story runs (up to
  5 test case drafts each) and bug report drafts is judged by the internal judge on redacted text. The results show under
  **AI oversight → Evals → Online evals**. `0` turns sampling off.
- Press **Save settings**.

### D4. Setup → 3. Assign members
Choose workspace **EXP**, tick **tina** and **leo** (admins always have access), and press **Save members**.

### D5. Setup → 4. Describe the app (optional, recommended)
This is the app onboarding. QAForge reads the code (file names, manifests and routes, never `.env` files or keys) and
drafts a profile that its agents use when they write tests.
1. Choose workspace **EXP** and press **Read the code and draft it**.
2. Correct the draft:

| Field | Value |
|---|---|
| **Name** | `Expense claims` |
| **Base URL of the running app** | `https://<your-domain>` (the Vercel production address) |
| **Health path** | `/api/health` |
| **Install command** | `pip install -r requirements-dev.txt` |
| **Build command** | leave empty |
| **Start command** | `uvicorn app.main:app --port 8000` |
| **Test command** | `pytest tests/unit tests/api tests/test_smoke.py` |

3. In the modules table, check or add one row each for `claims.submit`, `claims.limits`, `claims.receipts`,
   `claims.approval` and `claims.list` (use **Add module** if needed). Set the risk to **high** for `claims.approval` and
   `claims.limits`, and **medium** for the others.
4. Press **Save draft**, then **Verify**. It also checks that the base URL answers. Fix anything it lists, then press
   **Confirm profile**.

### D6. The first sync
QAForge syncs by itself every few minutes, and creating the workspace already starts one. To run it now, open
**AI oversight → Operations → Sync** and press **Sync now**. When it finishes, the panel lists what it fetched. Then check:
- **Stories** shows `EXP-1` … `EXP-5` as **Ready for QA**, each with its acceptance criteria `AC-1` …
- **Ask**: "What is the meals limit?" answers from the Confluence page (if you made one), with a source.

If a story shows no acceptance criteria, open it in Jira and check that each `AC-n:` line is on its own line.

---

## E. The end-to-end flow to try

Sign in as **tina** (tester) unless a step says **leo**. Each step names the page in QAForge's menu.

1. **Pick a story.** **Stories → EXP-2 Category limits for meals and travel.** It's the most interesting one, because the
   code doesn't match the story. The story page shows one path: Questions → Cases → Review → Automate → Results.
2. **Generate.** Press **Generate test cases**. QAForge reads the story, the policy page and the code. It asks only what
   those can't answer, for example whether "at most ₹2,000" applies before or after rounding.
3. **Answer the questions** on the story page, or send them to the product owner. Sending them posts a Jira comment, so it
   waits for an approval. If the product owner replies in Jira, confirm the reply QAForge picked up before it's used.
4. **Cases.** QAForge writes functional and non-functional test cases with test data, and a critic reviews them before
   you see them. Expect boundary cases such as meals ₹2,000.00 (accepted) and ₹2,000.01 (refused).
5. **Review.** Approve, edit or reject **each** case. Check every expected result against the story: meals means ₹2,000,
   not ₹2,500. A case you don't decide stays pending. Approved cases join the library (**Test cases**, grouped by story).
   The summary comment on the Jira story is posted only after it's approved.
6. **Automate.** On the story, press **Automate test cases**. In **Which cases should be automated?**, keep the suggested
   cases ticked. For **Test type and framework**, choose **API · pytest** (or **browser · pytest + Playwright**) with
   folder `tests/generated`. Press **Automate N**. As a tester you'll see **Send approval request to lead**: send it.
7. **Approve the code (leo).** Sign in as **leo**. **My work** lists the approval. Read the generated test files: they
   should reuse `api`, `reset_data` and `tests/support.py` for API tests, or the page objects in `tests/pages/` for browser
   tests. Approve. QAForge pushes a `qaforge/*` branch and opens a pull request on GitHub. Opening the pull request is a
   separate approval, also by someone other than Tina.
8. **Let CI fail.** The pull request starts the `tests` workflow. **Unit and API tests** stay green. **Browser tests**
   runs the new tests in `tests/generated/` against your Vercel app, and the meals ₹2,000.01 test fails: the app accepts
   it. On some runs, the flaky `test_approved_total_shown` fails too. Run the workflow again if you want to see both.
   To see more failures:
   - **Actions → tests → Run workflow** and tick **Let tests for planted defects fail for real**. The marked unit and API
     tests for the meals limit and the rejection reason now fail.
   - Break a locator on purpose, as described in `PLANTED_ISSUES.md`, section 4.
9. **Sort the failures.** **Failures** lists each failed test with its likely cause:

| What failed | Expected cause | What you do |
|---|---|---|
| meals ₹2,000.01 accepted; rejecting without a reason | **Product bug** | Review the bug draft. It's filed in Jira only after approval |
| `test_approved_total_shown` | **Flaky** | Ask to quarantine it. This commits `quarantine.json`, so someone other than you must approve it; `tests/conftest.py` then skips it |
| renamed Submit claim button | **Broken test script** | QAForge compares the last passing and the current DOM snapshots (`reports/dom/` in the artifact) and proposes a new locator in `tests/pages/claim_form_page.py`. A lead approves it |
| "Claim … not found" right after creating it | **Environment or test data** | A notice in **My work**; the job may be rerun automatically |

10. **Merge.** A person merges the pull request on GitHub. A case counts as **automated** only after its pull request is
    merged and its test passes in CI.
11. **Read the test evidence.** **Test evidence** shows two things separately: **what has been tested** for a change, and
    **code-risk advice**. It warns; it never blocks a merge. **Reports** has coverage, traceability, failures and the
    sign-off summary. Coverage comes from CI only. The workflow here uploads JUnit results; it doesn't upload a
    coverage file.
12. **For the admin:** **AI oversight → Evals → Online evals** shows the sampled judgments from D3. **AI oversight →
    Governance & security** shows the audit log of every approval you gave.

### Resetting the demo
- **App data:** it resets itself on a cold start. Or call reset:
  `Invoke-RestMethod -Method Post -Uri "$env:BASE_URL/api/reset" -Headers @{ "X-Reset-Token" = $env:RESET_TOKEN }`
- **Planted defects:** see `PLANTED_ISSUES.md`. Don't fix them in `main` until the demo is over.
- **Quarantine:** delete `quarantine.json` from the repository to bring the flaky test back.
