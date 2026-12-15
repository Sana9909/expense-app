"""Expense claims: a small app under test for QAForge.

* HTML pages (Jinja2) for people: demo login with a cookie named `user`.
* JSON API under /api for tests and tools: the caller names themselves in the `X-User` header.
There is no real authentication. All data is in memory and invented.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path

from fastapi import Depends, FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app import claims, rules
from app.store import USERS, store

app = FastAPI(title="Expense claims", version="1.0.0")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


# ---------------------------------------------------------------------------------------------------------------
# Errors: one JSON shape for the API ({"detail": ..., "field": ...})
# ---------------------------------------------------------------------------------------------------------------
@app.exception_handler(rules.RuleError)
async def _rule_error(request: Request, exc: rules.RuleError):
    return JSONResponse({"detail": exc.message, "field": exc.field}, status_code=422)


@app.exception_handler(claims.NotFound)
async def _not_found(request: Request, exc: claims.NotFound):
    return JSONResponse({"detail": str(exc), "field": None}, status_code=404)


@app.exception_handler(claims.Forbidden)
async def _forbidden(request: Request, exc: claims.Forbidden):
    return JSONResponse({"detail": str(exc), "field": None}, status_code=403)


# ---------------------------------------------------------------------------------------------------------------
# JSON API
# ---------------------------------------------------------------------------------------------------------------
def api_user(x_user: str | None = Header(default=None)) -> str:
    if not x_user or x_user not in USERS:
        raise HTTPException(401, "Send a known demo user in the X-User header (alex, sam, morgan or riley)")
    return x_user


class ClaimIn(BaseModel):
    amount: str | int | float
    category: str
    description: str
    receipt_ref: str = ""
    submit: bool = False


class RejectIn(BaseModel):
    reason: str | None = None


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/users")
def users():
    return {"users": [{"username": u, **info} for u, info in USERS.items()]}


@app.get("/api/me")
def me(user: str = Depends(api_user)):
    return {"username": user, **USERS[user]}


@app.post("/api/claims", status_code=201)
def api_create(body: ClaimIn, user: str = Depends(api_user)):
    return claims.create_claim(user, body.amount, body.category, body.description, body.receipt_ref, body.submit).to_dict()


@app.get("/api/claims")
def api_list(status: str = "", user: str = Depends(api_user)):
    rows = claims.my_claims(user, status)
    return {"claims": [c.to_dict() for c in rows], "count": len(rows), "approved_total": f"{claims.approved_total(user):.2f}"}


@app.get("/api/claims/{claim_id}")
def api_get(claim_id: str, user: str = Depends(api_user)):
    return claims.get_claim(claim_id, user).to_dict()


@app.post("/api/claims/{claim_id}/submit")
def api_submit(claim_id: str, user: str = Depends(api_user)):
    return claims.submit_claim(claim_id, user).to_dict()


@app.post("/api/claims/{claim_id}/approve")
def api_approve(claim_id: str, user: str = Depends(api_user)):
    return claims.approve_claim(claim_id, user).to_dict()


@app.post("/api/claims/{claim_id}/reject")
def api_reject(claim_id: str, body: RejectIn | None = None, user: str = Depends(api_user)):
    return claims.reject_claim(claim_id, user, body.reason if body else None).to_dict()


@app.get("/api/approvals")
def api_approvals(user: str = Depends(api_user)):
    return {"claims": [c.to_dict() for c in claims.awaiting_decision(user)]}


@app.post("/api/reset")
def api_reset(x_reset_token: str | None = Header(default=None)):
    """Put the in-memory data back to the seed. Disabled unless RESET_TOKEN is set; the caller must send it."""
    expected = os.getenv("RESET_TOKEN", "")
    if not expected:
        raise HTTPException(403, "Reset is disabled: RESET_TOKEN is not set on the server")
    if not x_reset_token or not hmac.compare_digest(x_reset_token, expected):
        raise HTTPException(403, "Wrong or missing X-Reset-Token header")
    store.reset()
    return {"status": "reset"}


# ---------------------------------------------------------------------------------------------------------------
# HTML pages
# ---------------------------------------------------------------------------------------------------------------
NOTICES = {
    "saved": "Claim saved as a draft.",
    "submitted": "Claim submitted for approval.",
    "approved": "Claim approved.",
    "rejected": "Claim rejected.",
}


def page_user(request: Request) -> str | None:
    user = request.cookies.get("user")
    return user if user in USERS else None


def render(request: Request, name: str, user: str | None, status_code: int = 200, **ctx):
    ctx.update(user=user, users=USERS, role=USERS[user]["role"] if user else None)
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


def to_login() -> RedirectResponse:
    return RedirectResponse("/login", status_code=303)


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return RedirectResponse("/claims" if page_user(request) else "/login", status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return render(request, "login.html", page_user(request))


@app.post("/login")
def login(username: str = Form(...)):
    if username not in USERS:
        return to_login()
    resp = RedirectResponse("/claims", status_code=303)
    resp.set_cookie("user", username, httponly=True, samesite="lax")
    return resp


@app.get("/logout")
def logout():
    resp = to_login()
    resp.delete_cookie("user")
    return resp


@app.get("/claims", response_class=HTMLResponse)
def claims_page(request: Request, status: str = "", done: str = ""):
    user = page_user(request)
    if not user:
        return to_login()
    status = status if status in rules.STATUSES else ""
    return render(request, "claims.html", user, rows=claims.my_claims(user, status), status=status,
                  statuses=rules.STATUSES, total=f"{claims.approved_total(user):.2f}", notice=NOTICES.get(done, ""))


@app.get("/claims/new", response_class=HTMLResponse)
def new_claim_page(request: Request):
    user = page_user(request)
    if not user:
        return to_login()
    return render(request, "new_claim.html", user, form={}, error=None, categories=rules.CATEGORIES)


@app.post("/claims/new", response_class=HTMLResponse)
def new_claim(request: Request, amount: str = Form(""), category: str = Form(""), description: str = Form(""),
              receipt_ref: str = Form(""), action: str = Form("draft")):
    user = page_user(request)
    if not user:
        return to_login()
    try:
        claim = claims.create_claim(user, amount, category, description, receipt_ref, submit=(action == "submit"))
    except rules.RuleError as e:
        form = {"amount": amount, "category": category, "description": description, "receipt_ref": receipt_ref}
        return render(request, "new_claim.html", user, status_code=422, form=form, error=e, categories=rules.CATEGORIES)
    return RedirectResponse(f"/claims/{claim.id}?done={'submitted' if action == 'submit' else 'saved'}", status_code=303)


@app.get("/claims/{claim_id}", response_class=HTMLResponse)
def claim_page(request: Request, claim_id: str, done: str = ""):
    user = page_user(request)
    if not user:
        return to_login()
    try:
        claim = claims.get_claim(claim_id, user)
    except claims.NotFound:
        return render(request, "not_found.html", user, status_code=404, claim_id=claim_id)
    return render(request, "claim.html", user, claim=claim, notice=NOTICES.get(done, ""), error=None)


@app.post("/claims/{claim_id}/{action}", response_class=HTMLResponse)
def claim_action(request: Request, claim_id: str, action: str, reason: str = Form("")):
    user = page_user(request)
    if not user:
        return to_login()
    actions = {"submit": lambda: claims.submit_claim(claim_id, user),
               "approve": lambda: claims.approve_claim(claim_id, user),
               "reject": lambda: claims.reject_claim(claim_id, user, reason)}
    if action not in actions:
        return render(request, "not_found.html", user, status_code=404, claim_id=claim_id)
    try:
        actions[action]()
    except claims.NotFound:
        return render(request, "not_found.html", user, status_code=404, claim_id=claim_id)
    except (rules.RuleError, claims.Forbidden) as e:
        return render(request, "claim.html", user, status_code=422, claim=claims.get_claim(claim_id, user),
                      notice="", error=str(e))
    done = {"submit": "submitted", "approve": "approved", "reject": "rejected"}[action]
    return RedirectResponse(f"/claims/{claim_id}?done={done}", status_code=303)


@app.get("/approvals", response_class=HTMLResponse)
def approvals_page(request: Request):
    user = page_user(request)
    if not user:
        return to_login()
    return render(request, "approvals.html", user, rows=claims.awaiting_decision(user))
