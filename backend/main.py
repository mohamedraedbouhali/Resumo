"""Resumo (CV Maker) API (FastAPI + MongoDB) and the React frontend (frontend/dist).

Start:  python -m backend          (opens http://127.0.0.1:8000)
Dev:    python -m backend --reload  +  cd frontend && npm run dev   (http://localhost:5173)

Every /api route except status and auth needs a signed-in user; each user only sees their own data.
The administrator only manages users (/api/admin/*) and the API key: the CV routes refuse it.
"""

from __future__ import annotations

import logging
import mimetypes
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from . import admin, auth, billing, export_docx, grok, pipeline
from . import profile_store as store
from .db import DB, DatabaseError
from .jobs import JOBS, PipelineError, launch
from .paths import FRONTEND_DIST, USERS

import cv_builder  # noqa: E402  (importable thanks to paths.py)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("cvmaker")
# The Windows registry can map .js to text/plain, which browsers refuse for module scripts.
for _type, _ext in (("text/javascript", ".js"), ("text/javascript", ".mjs"), ("text/css", ".css"),
                    ("image/svg+xml", ".svg"), ("font/woff2", ".woff2"), ("image/png", ".png")):
    mimetypes.add_type(_type, _ext)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    USERS.mkdir(parents=True, exist_ok=True)
    if await DB.connect():  # never fatal: the UI shows the error and a retry button
        created = await auth.ensure_default_accounts()
        if created:
            log.info("default accounts created: %s", ", ".join(created))
        await billing.load_config()
    yield
    await DB.close()


app = FastAPI(title="Resumo", version="3.0", lifespan=lifespan)
User = Depends(auth.current_user)  # any signed-in account
Member = Depends(auth.member_user)  # a user account (the administrator has no CVs)
Admin = Depends(auth.admin_user)


def ui_lang(request: Request, user: dict | None = None) -> str:
    """The interface language: the X-Resumo-Lang header sent by the frontend, else the account's choice."""
    from .ui_text import lang_of
    return lang_of(request.headers.get("x-resumo-lang") or (user or {}).get("language") or "en")


@app.exception_handler(PipelineError)
async def pipeline_error(_, exc: PipelineError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(grok.GrokError)
async def grok_error(_, exc: grok.GrokError):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(DatabaseError)
async def db_error(_, exc: DatabaseError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


# ------------------------------------------------------------------ auth ----
class SignUp(BaseModel):
    name: str
    email: str
    password: str


class SignIn(BaseModel):
    email: str
    password: str


@app.post("/api/auth/signup")
async def signup(body: SignUp, request: Request, response: Response):
    user = await auth.sign_up(body.name, body.email, body.password)
    await auth.start_session(response, user, request)
    return {"user": auth.public(user)}


@app.post("/api/auth/signin")
async def signin(body: SignIn, request: Request, response: Response):
    user = await auth.sign_in(body.email, body.password)
    await auth.start_session(response, user, request)
    return {"user": auth.public(user)}


@app.post("/api/auth/signout")
async def signout(request: Request, response: Response):
    await auth.end_session(request, response)
    return {"ok": True}


# --------------------------------------------------------------- account ----
class AccountUpdate(BaseModel):
    name: str | None = None
    phone: str | None = None
    language: str | None = None  # interface language: en, fr or ar


class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str


class EmailUpdate(BaseModel):
    email: str
    password: str


class PasswordConfirm(BaseModel):
    password: str


@app.patch("/api/account")
async def update_account(body: AccountUpdate, user: dict = User):
    return {"user": auth.public(await auth.update_account(user, body.name, body.phone, body.language))}


@app.post("/api/account/email")
async def update_email(body: EmailUpdate, user: dict = User):
    return {"user": auth.public(await auth.change_email(user, body.email, body.password))}


@app.post("/api/account/terms")
async def accept_terms(user: dict = User):
    """The user accepts the current terms of use (asked once, before the dashboard opens)."""
    return {"user": auth.public(await auth.accept_terms(user))}


@app.post("/api/account/delete")
async def delete_account(body: PasswordConfirm, response: Response, user: dict = User):
    """Delete my account and all my data (password asked again)."""
    result = await auth.delete_own_account(user, body.password)
    response.delete_cookie(auth.COOKIE, path="/")
    return {"ok": True, **result}


# ----------------------------------------------------------------- plans ----
class PaymentRequest(BaseModel):
    plan: str
    method: str = "other"
    reference: str = ""


@app.get("/api/billing")
async def billing_status(user: dict = User):
    return await billing.status(user)


@app.post("/api/billing/request")
async def billing_request(body: PaymentRequest, user: dict = User):
    await billing.request_payment(user, body.plan, body.method, body.reference)
    return await billing.status(user)


@app.delete("/api/billing/request")
async def billing_cancel(user: dict = User):
    await billing.cancel_request(user)
    return await billing.status(user)


@app.post("/api/account/password")
async def update_password(body: PasswordUpdate, request: Request, user: dict = User):
    signed_out = await auth.change_password(user, body.current_password, body.new_password, request)
    return {"ok": True, "other_sessions_signed_out": signed_out}


@app.post("/api/account/avatar")
async def upload_avatar(file: UploadFile = File(...), user: dict = User):
    data = await file.read(auth.AVATAR_MAX + 1)
    return {"user": auth.public(await auth.set_avatar(user, data))}


@app.delete("/api/account/avatar")
async def delete_avatar(user: dict = User):
    return {"user": auth.public(await auth.remove_avatar(user))}


@app.get("/api/account/avatar")
async def get_avatar(user: dict = User):
    found = await DB.get_file(user.get("avatar_id"))
    if not found:
        raise HTTPException(404, "No profile picture.")
    return Response(found[0], media_type="image/png", headers={"Cache-Control": "private, max-age=31536000"})


@app.get("/api/auth/me")
async def me(user: dict = User):
    return {"user": auth.public(user)}


# ---------------------------------------------------------------- status ----
async def status_payload(user: dict | None) -> dict:
    p = grok.provider()
    uid = auth.uid(user) if user else None
    return {"grok": {"configured": grok.configured(), "mode": grok.mode(),
                     "has_key": bool(grok.api_key()), "key": grok.masked_key() if user else "", "model": grok.model(),
                     "base_url": grok.base_url(), "provider": p["id"], "provider_name": p["name"],
                     "provider_short": p["short"], "console": p["console"]},
            "database": DB.status(),
            "user": auth.public(user) if user else None,
            "profile": await store.status(uid),
            "jobs": [j.to_dict(brief=True) for j in JOBS.values() if j.status == "running" and uid and j.owner == uid]}


@app.get("/api/status")
async def status(request: Request):
    return await status_payload(await auth.optional_user(request))


@app.post("/api/database/reconnect")
async def reconnect(request: Request):
    if await DB.connect():
        await auth.ensure_default_accounts()
        await billing.load_config()
    return await status_payload(await auth.optional_user(request))


class Settings(BaseModel):
    api_key: str | None = None
    model: str | None = None
    mode: str | None = None  # "cloud" (API key), "local" (Ollama, no key) or "script" (rules, no model)
    local_model: str | None = None


@app.post("/api/settings")
async def save_settings(s: Settings, user: dict = Admin):
    """Navbar "API key" dialog (admin only): writes XAI_API_KEY / GROK_MODEL to .env, effective immediately."""
    grok.save_settings(s.api_key, s.model, s.mode, s.local_model)
    return await status_payload(user)


class KeyTest(BaseModel):
    api_key: str | None = None
    mode: str | None = None  # "local": check that Ollama runs and list its models


@app.post("/api/settings/test")
async def test_key(t: KeyTest, _user: dict = Admin):
    """Check a key (the typed one, or the saved one) by listing its models. Saves nothing."""
    if t.mode == "script":  # nothing to reach: the rules run inside this server
        models = [grok.PROVIDERS["script"]["default_model"]]
        p = grok.PROVIDERS["script"]
    elif t.mode == "local":
        models = await grok.local_models()
        p = grok.PROVIDERS["ollama"]
    else:
        key = (t.api_key or "").strip() or grok.api_key()
        if not key:
            raise HTTPException(400, "Paste an API key to test.")
        models = await grok.list_models(key)
        p = grok.provider(key)
    return {"ok": True, "models": models, "provider": p["id"], "provider_name": p["name"],
            "default_model": p["default_model"]}


@app.get("/api/models")
async def models(_user: dict = User):
    return {"models": await grok.list_models(), "current": grok.model()}


# ----------------------------------------------------------------- admin ----
class NewUser(BaseModel):
    name: str
    email: str
    password: str


class UserUpdate(BaseModel):
    name: str | None = None
    email: str | None = None
    password: str | None = None  # empty = keep the current one
    disabled: bool | None = None


@app.get("/api/admin/users")
async def admin_users(user: dict = Admin):
    return {"users": await admin.list_users(user)}


@app.post("/api/admin/users")
async def admin_create_user(body: NewUser, user: dict = Admin):
    return {"user": await admin.create_user(user, body.name, body.email, body.password)}


@app.patch("/api/admin/users/{user_id}")
async def admin_update_user(user_id: str, body: UserUpdate, request: Request, user: dict = Admin):
    return {"user": await admin.update_user(user, user_id, request, body.name, body.email, body.password, body.disabled)}


@app.delete("/api/admin/users/{user_id}")
async def admin_delete_user(user_id: str, user: dict = Admin):
    return {"ok": True, **await admin.delete_user(user, user_id)}


class PaymentDecision(BaseModel):
    action: str  # approve or reject
    note: str = ""


class PlanGift(BaseModel):
    plan: str | None = None  # monthly, yearly, or None to remove the plan


class BillingConfig(BaseModel):
    free_cvs: int | None = None
    price_monthly: int | None = None
    price_yearly: int | None = None
    currency: str | None = None
    payment_details: str | None = None


@app.get("/api/admin/billing-settings")
async def admin_billing_settings(_user: dict = Admin):
    return billing.config()


@app.put("/api/admin/billing-settings")
async def admin_save_billing_settings(body: BillingConfig, _user: dict = Admin):
    return await billing.save_config(body.model_dump())


@app.get("/api/admin/payments")
async def admin_payments(status: str | None = None, _user: dict = Admin):
    return {"payments": await billing.list_payments(status), "plans": list(billing.plans().values()),
            "currency": billing.currency()}


@app.post("/api/admin/payments/{payment_id}")
async def admin_decide_payment(payment_id: str, body: PaymentDecision, user: dict = Admin):
    if body.action not in ("approve", "reject"):
        raise HTTPException(422, "Unknown action.")
    return {"payment": await billing.decide(user, payment_id, body.action == "approve", body.note)}


@app.post("/api/admin/users/{user_id}/plan")
async def admin_give_plan(user_id: str, body: PlanGift, request: Request, user: dict = Admin):
    target = await billing.give_plan(user_id, body.plan)
    return {"user": await admin.update_user(user, str(target["_id"]), request)}


@app.get("/api/admin/users/{user_id}/avatar")
async def admin_user_avatar(user_id: str, _user: dict = Admin):
    return Response(await admin.avatar(user_id), media_type="image/png", headers={"Cache-Control": "private, max-age=31536000"})


# --------------------------------------------------------------- profile ----
@app.post("/api/profile/extract")
async def extract(cv_fr: UploadFile | None = File(None), cv_en: UploadFile | None = File(None),
                  cv_ar: UploadFile | None = File(None), user: dict = Member):
    uploads = {}
    for lang, f in (("fr", cv_fr), ("en", cv_en), ("ar", cv_ar)):
        if f is not None and f.filename:
            uploads[lang] = (f.filename, await f.read(), f.content_type or "")
    if not uploads.keys() & {"fr", "en"}:  # the Arabic CV is optional and comes with a French or English one
        raise HTTPException(400, "Upload your French CV, your English CV, or both.")
    uid = auth.uid(user)  # no API key needed: the CVs are read by tools/cv_extract.py (rules, no AI)
    job = launch("extract", pipeline.EXTRACT_STEPS, lambda j: pipeline.extract_profile(j, uid, uploads),
                 title="Extracting your profile", owner=uid)
    return {"job_id": job.id}


@app.get("/api/profile")
async def get_profile(user: dict = Member):
    return await pipeline.profile_payload(auth.uid(user))


class ProfileUpdate(BaseModel):
    cv_fr: dict
    cv_en: dict
    cv_ar: dict | None = None  # optional Arabic CV (null removes it)
    master_profile: str | None = None
    preferences: dict = {}


@app.put("/api/profile")
async def put_profile(p: ProfileUpdate, user: dict = Member):
    return await pipeline.update_profile(auth.uid(user), p.cv_fr, p.cv_en, p.master_profile, p.preferences, p.cv_ar)


@app.post("/api/profile/checks")
async def profile_checks(user: dict = Member):
    uid = auth.uid(user)
    if not store.is_ready(await store.load(uid)):
        raise HTTPException(404, "No profile yet.")
    return await pipeline.refresh_checks(uid)


@app.get("/api/profile/preview/{lang}")
async def preview(lang: str, user: dict = Member):
    if lang not in ("fr", "en", "ar"):
        raise HTTPException(404, "Unknown language.")
    uid = auth.uid(user)
    cv = (await store.load(uid)).get(f"cv_{lang}")
    if not cv:
        raise HTTPException(404, "No CV in this language yet.")
    out = store.previews_dir(uid) / f"base_cv_{lang}.pdf"
    try:
        cv_builder.build_report(cv, out)
    except SystemExit as exc:
        raise HTTPException(500, f"Could not build the PDF: {exc}") from exc
    return FileResponse(out, media_type="application/pdf", headers={"Cache-Control": "no-store"})


@app.get("/api/profile/uploads/{lang}")
async def uploaded_file(lang: str, user: dict = Member):
    info = ((await store.load(auth.uid(user))).get("uploads") or {}).get(lang)
    found = await DB.get_file((info or {}).get("file_id"))
    if not found:
        raise HTTPException(404, "No uploaded file for this language.")
    return Response(found[0], media_type=info.get("content_type") or "application/octet-stream",
                    headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(info['filename'])}"})


# ----------------------------------------------------------- applications ----
class ApplyRequest(BaseModel):
    offer_url: str = ""
    offer_text: str = ""
    language: str = "auto"
    stop_if_unsuitable: bool = True


@app.post("/api/applications")
async def apply(r: ApplyRequest, request: Request, user: dict = Member):  # async: jobs need the running event loop
    uid = auth.uid(user)
    prof = await store.load(uid)
    if not store.is_ready(prof):
        raise HTTPException(400, "Upload your CVs first.")
    if r.language == "ar" and not prof.get("cv_ar"):
        raise HTTPException(400, "Upload your Arabic CV first.")
    billing.require_credit(user)  # 3 free CVs, then a plan
    if not r.offer_url.strip() and len(r.offer_text.strip()) < 200:
        raise HTTPException(400, "Paste the full offer text (at least a few lines) or give a link.")
    ui = ui_lang(request, user)
    job = launch("apply", pipeline.APPLY_STEPS,
                 lambda j: pipeline.apply_offer(j, uid, r.offer_url or "", r.offer_text or "", r.language,
                                                r.stop_if_unsuitable, ui), title="New application", owner=uid)
    return {"job_id": job.id}


@app.post("/api/applications/{slug}/continue")
async def continue_application(slug: str, request: Request, user: dict = Member):
    uid = auth.uid(user)
    await pipeline.load_state(uid, slug)  # 400 if unknown
    billing.require_credit(user)
    ui = ui_lang(request, user)
    job = launch("apply", pipeline.APPLY_STEPS, lambda j: pipeline.continue_application(j, uid, slug, ui),
                 title="Writing the documents", owner=uid)
    return {"job_id": job.id}


@app.get("/api/applications")
async def applications(user: dict = Member):
    return {"applications": await pipeline.list_applications(auth.uid(user))}


@app.get("/api/applications/{slug}")
async def application(slug: str, user: dict = Member):
    return await pipeline.load_state(auth.uid(user), slug)


@app.delete("/api/applications/{slug}")
async def delete_application(slug: str, user: dict = Member):
    await pipeline.delete_application(auth.uid(user), slug)
    return {"ok": True}


@app.get("/api/applications/{slug}/{kind}.docx")
async def application_docx(slug: str, kind: str, user: dict = Member):
    """Editable Word version of the CV or the letter."""
    if kind not in ("cv", "letter"):
        raise HTTPException(404, "Unknown document.")
    data, name = await pipeline.application_docx(auth.uid(user), slug, kind)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@app.get("/api/applications/{slug}/export.zip")
async def application_zip(slug: str, user: dict = Member):
    """Everything for one application: CV and letter as PDF and Word, the letter text, the LinkedIn note."""
    uid = auth.uid(user)
    files = await pipeline.export_files(uid, slug)
    data = export_docx.bundle(files)
    name = f"{(await pipeline.load_state(uid, slug))['slug']}.zip"
    return Response(data, media_type="application/zip",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


@app.get("/api/applications/{slug}/{kind}.pdf")
async def application_pdf(slug: str, kind: str, download: bool = False, user: dict = Member):
    if kind not in ("cv", "letter"):
        raise HTTPException(404, "Unknown document.")
    data, filename = await pipeline.application_pdf(auth.uid(user), slug, kind)
    disposition = "attachment" if download else "inline"
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(filename)}",
                             "Cache-Control": "private, no-cache"})


@app.get("/api/jobs/{job_id}")
async def job_status(job_id: str, user: dict = Member):
    job = JOBS.get(job_id)
    if not job or job.owner != auth.uid(user):
        raise HTTPException(404, "Unknown job (the server may have restarted).")
    return job.to_dict()


# ----------------------------------------------------------------- frontend ----
NO_BUILD = """<!doctype html><html><head><meta charset="utf-8"><title>Resumo</title></head>
<body style="font-family:system-ui;max-width:640px;margin:4rem auto;line-height:1.6">
<h1>Resumo</h1><p>The API is running, but the React frontend is not built yet.</p>
<pre style="background:#f4f4f5;padding:1rem;border-radius:8px">cd frontend
npm install
npm run build</pre><p>Then reload this page. (Or run <code>npm run dev</code> and open http://localhost:5173.)</p>
</body></html>"""


@app.get("/{path:path}", include_in_schema=False)
async def spa(path: str):
    """The React app: real files from frontend/dist, index.html for every client-side route."""
    if path.startswith("api/"):
        raise HTTPException(404, "Not found.")
    index = FRONTEND_DIST / "index.html"
    if not index.is_file():
        return HTMLResponse(NO_BUILD)
    target = (FRONTEND_DIST / path).resolve()
    if path and target.is_file() and FRONTEND_DIST.resolve() in target.parents:
        return FileResponse(target)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})
