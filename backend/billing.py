"""Plans: 3 free CVs, then 15 DT for a month or 140 DT for a year.

- Every generated CV (one application with documents) counts once (users.cv_count).
- With no active plan and the free CVs used, a new application answers HTTP 402: the app shows the plans.
- Paying: the user picks a plan, pays the administrator (D17, bank transfer, cash...) and sends the
  payment reference from the app. The request waits in the admin page until the administrator approves
  it; the plan then starts (or is extended) for 30 or 365 days. The administrator can also give or
  remove a plan directly.
- The administrator account never pays and never generates CVs.

Settings: the administrator sets them on the users page (stored in MongoDB, app_settings "billing");
otherwise .env: FREE_CVS (3), PRICE_MONTHLY (15), PRICE_YEARLY (140), CURRENCY (DT), PAYMENT_DETAILS
(where to pay, shown in the payment window, e.g. "D17: 12 345 678 · RIB: ...").
"""

from __future__ import annotations

import datetime as dt
import re

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException

from . import settings
from .db import DB

METHODS = ("d17", "bank", "cash", "other")


_SAVED: dict = {}  # the administrator's settings (MongoDB), loaded at start and after each change
FIELDS = {"free_cvs": ("FREE_CVS", 3), "price_monthly": ("PRICE_MONTHLY", 15), "price_yearly": ("PRICE_YEARLY", 140),
          "currency": ("CURRENCY", "DT"), "payment_details": ("PAYMENT_DETAILS", "")}


def _setting(key: str):
    """The administrator's value, else .env, else the default."""
    env, default = FIELDS[key]
    v = _SAVED.get(key)
    if v is None or v == "":
        v = settings.get(env, str(default))
    if isinstance(default, int):
        try:
            return max(0, int(float(v)))
        except (TypeError, ValueError):
            return default
    return str(v)


def free_limit() -> int:
    return _setting("free_cvs")


def plans() -> dict:
    return {"monthly": {"id": "monthly", "price": _setting("price_monthly"), "days": 30},
            "yearly": {"id": "yearly", "price": _setting("price_yearly"), "days": 365}}


def currency() -> str:
    return _setting("currency") or "DT"


def payment_details() -> str:
    return _setting("payment_details")


def config() -> dict:
    """What the administrator's settings form shows."""
    return {k: _setting(k) for k in FIELDS}


async def load_config() -> None:
    """Read the administrator's settings from MongoDB (at start and after a reconnection)."""
    doc = await DB.require()["app_settings"].find_one({"_id": "billing"}) or {}
    _SAVED.clear()
    _SAVED.update({k: doc[k] for k in FIELDS if k in doc})


async def save_config(values: dict) -> dict:
    """Administrator: change the free CVs, the prices, the currency or where to pay."""
    clean = {}
    for key in ("free_cvs", "price_monthly", "price_yearly"):
        if values.get(key) is None:
            continue
        try:
            n = int(values[key])
        except (TypeError, ValueError) as exc:
            raise HTTPException(422, "Enter whole numbers for the free CVs and the prices.") from exc
        if not 0 <= n <= (100 if key == "free_cvs" else 100000):
            raise HTTPException(422, "Free CVs: 0 to 100. Prices: 0 to 100000.")
        clean[key] = n
    if values.get("currency") is not None:
        cur = re.sub(r"\s+", " ", str(values["currency"])).strip()
        if not 1 <= len(cur) <= 8:
            raise HTTPException(422, "Enter a currency (1 to 8 characters, for example DT).")
        clean["currency"] = cur
    if values.get("payment_details") is not None:
        details = str(values["payment_details"]).strip()
        if len(details) > 600:
            raise HTTPException(422, "Keep the payment details under 600 characters.")
        clean["payment_details"] = details
    await DB.require()["app_settings"].update_one({"_id": "billing"}, {"$set": clean}, upsert=True)
    await load_config()
    return config()


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _until(user: dict) -> dt.datetime | None:
    raw = (user.get("plan") or {}).get("until")
    if not raw:
        return None
    try:
        d = dt.datetime.fromisoformat(raw)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def active(user: dict) -> bool:
    until = _until(user)
    return bool(until and until > now())


def plan_view(user: dict) -> dict | None:
    p = user.get("plan") or {}
    if not p.get("kind"):
        return None
    return {"kind": p["kind"], "since": p.get("since"), "until": p.get("until"), "active": active(user)}


def usage(user: dict) -> dict:
    used = int(user.get("cv_count") or 0)
    limit = free_limit()
    return {"used": used, "free_limit": limit, "free_left": max(0, limit - used), "active": active(user),
            "plan": plan_view(user), "admin": user.get("role") == "admin"}


async def status(user: dict) -> dict:
    """Everything the plans window shows."""
    pending = await DB.require().payments.find_one({"user_id": str(user["_id"]), "status": "pending"})
    return {**usage(user), "plans": list(plans().values()), "currency": currency(),
            "payment_details": payment_details(), "methods": list(METHODS),
            "pending": _payment(pending) if pending else None}


def can_generate(user: dict) -> bool:
    u = usage(user)
    return u["admin"] or u["active"] or u["used"] < u["free_limit"]


def require_credit(user: dict) -> None:
    """Before a new application: 402 when the free CVs are used and no plan is active."""
    if not can_generate(user):
        raise HTTPException(402, f"You have used your {free_limit()} free CVs. Choose a plan to continue.")


async def count_cv(uid: str) -> None:
    """One CV generated (called by the pipeline when the documents are saved)."""
    try:
        await DB.require().users.update_one({"_id": ObjectId(uid)}, {"$inc": {"cv_count": 1}})
    except InvalidId:
        pass


def _payment(doc: dict) -> dict:
    return {"id": str(doc["_id"]), "user_id": doc["user_id"], "email": doc.get("email", ""), "name": doc.get("name", ""),
            "plan": doc["plan"], "amount": doc["amount"], "currency": doc.get("currency", currency()),
            "method": doc.get("method", "other"), "reference": doc.get("reference", ""), "status": doc["status"],
            "created_at": doc.get("created_at"), "decided_at": doc.get("decided_at"), "note": doc.get("note", "")}


async def request_payment(user: dict, plan: str, method: str, reference: str) -> dict:
    """The user says they paid: one pending request at a time (a new one replaces the previous)."""
    if user.get("role") == "admin":
        raise HTTPException(409, "The administrator account does not need a plan.")
    p = plans().get(plan)
    if not p:
        raise HTTPException(422, "Unknown plan.")
    method = method if method in METHODS else "other"
    reference = re.sub(r"\s+", " ", (reference or "").strip())[:120]
    if len(reference) < 3:
        raise HTTPException(422, "Enter the payment reference (transaction number, receipt or the name used).")
    db = DB.require()
    doc = {"user_id": str(user["_id"]), "email": user["email"], "name": user.get("name", ""), "plan": plan,
           "amount": p["price"], "currency": currency(), "method": method, "reference": reference,
           "status": "pending", "created_at": now().isoformat(timespec="seconds")}
    await db.payments.delete_many({"user_id": doc["user_id"], "status": "pending"})
    doc["_id"] = ObjectId()
    await db.payments.insert_one(doc)
    return _payment(doc)


async def cancel_request(user: dict) -> None:
    await DB.require().payments.delete_many({"user_id": str(user["_id"]), "status": "pending"})


async def list_payments(state: str | None = None) -> list[dict]:
    query = {"status": state} if state in ("pending", "approved", "rejected") else {}
    return [_payment(d) async for d in DB.require().payments.find(query).sort("created_at", -1).limit(200)]


async def _set_plan(user_id: str, kind: str | None, extend: bool = True) -> dict:
    db = DB.require()
    try:
        oid = ObjectId(user_id)
    except InvalidId as exc:
        raise HTTPException(404, "This account does not exist.") from exc
    user = await db.users.find_one({"_id": oid})
    if not user:
        raise HTTPException(404, "This account does not exist.")
    if user.get("role") == "admin":
        raise HTTPException(409, "The administrator account does not need a plan.")
    if kind is None:
        await db.users.update_one({"_id": oid}, {"$unset": {"plan": ""}})
        user.pop("plan", None)
        return user
    p = plans().get(kind)
    if not p:
        raise HTTPException(422, "Unknown plan.")
    start = max(now(), _until(user) or now()) if extend else now()
    plan = {"kind": kind, "since": now().isoformat(timespec="seconds"),
            "until": (start + dt.timedelta(days=p["days"])).isoformat(timespec="seconds")}
    await db.users.update_one({"_id": oid}, {"$set": {"plan": plan}})
    user["plan"] = plan
    return user


async def decide(admin: dict, payment_id: str, approve: bool, note: str = "") -> dict:
    db = DB.require()
    try:
        doc = await db.payments.find_one({"_id": ObjectId(payment_id)})
    except InvalidId:
        doc = None
    if not doc:
        raise HTTPException(404, "This payment request does not exist.")
    if doc["status"] != "pending":
        raise HTTPException(409, "This request was already handled.")
    if approve:
        await _set_plan(doc["user_id"], doc["plan"])
    changes = {"status": "approved" if approve else "rejected", "decided_at": now().isoformat(timespec="seconds"),
               "decided_by": str(admin["_id"]), "note": (note or "").strip()[:300]}
    await db.payments.update_one({"_id": doc["_id"]}, {"$set": changes})
    return _payment({**doc, **changes})


async def give_plan(user_id: str, kind: str | None) -> dict:
    """Admin: start or extend a plan without a request (paid in cash...), or remove it (kind None)."""
    return await _set_plan(user_id, kind)
