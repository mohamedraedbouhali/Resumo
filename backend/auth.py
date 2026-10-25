"""Accounts: sign up, sign in, sign out.

- Passwords: bcrypt (on a SHA-256 digest, so long passwords are not cut at 72 bytes).
- Sessions: a random token in an HttpOnly, SameSite=Lax cookie. MongoDB stores only its SHA-256
  hash (collection "sessions", removed by a TTL index when it expires).
- Two default accounts exist from the first start: admin@gmail.com / admin (the administrator: it
  only manages users and the API key, and has no CVs of its own) and user@gmail.com / user. They are
  created once, so a password changed in the app is never reset and a deleted user does not come
  back. Override them in .env (DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD, DEFAULT_USER_EMAIL,
  DEFAULT_USER_PASSWORD) or turn them off with SEED_DEFAULT_ACCOUNTS=0.
- A suspended account (disabled: true, set from the admin page) cannot sign in, and its sessions end.
- Every profile, application and file is owned by one user (user_id).
- Account page: change name, password (other sessions are signed out) and profile picture
  (re-encoded by Pillow to a 256 px PNG, so no uploaded file is ever served as is).
"""

from __future__ import annotations

import asyncio
import base64
import datetime as dt
import hashlib
import re
import secrets
import time
from collections import defaultdict

import bcrypt
from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, Request, Response
from pymongo.errors import DuplicateKeyError

from .db import DB

COOKIE = "resumo_session"
SESSION_DAYS = 30
EMAIL_RX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_FAILS: dict[str, list[float]] = defaultdict(list)  # email -> failed sign-in times (rate limit)


def _digest(password: str) -> bytes:
    return base64.b64encode(hashlib.sha256(password.encode("utf-8")).digest())


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_digest(password), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(_digest(password), hashed.encode())
    except ValueError:
        return False


_DUMMY: list[str] = []


def _dummy_hash() -> str:
    if not _DUMMY:
        _DUMMY.append(hash_password(secrets.token_urlsafe(12)))
    return _DUMMY[0]


def _token_id(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


TERMS_VERSION = "2026-10"  # change it when the terms change: every user accepts the new version once
LANGUAGES = ("en", "fr", "ar")


def terms_accepted(user: dict) -> bool:
    return user.get("role") == "admin" or user.get("terms_version") == TERMS_VERSION


def public(user: dict) -> dict:
    from . import billing
    avatar = f"/api/account/avatar?v={user['avatar_version']}" if user.get("avatar_id") else None
    return {"id": str(user["_id"]), "name": user.get("name", ""), "email": user["email"],
            "role": user.get("role", "user"), "created_at": user.get("created_at"), "avatar_url": avatar,
            "default_password": bool(user.get("default_account")), "phone": user.get("phone", ""),
            "language": user.get("language") if user.get("language") in LANGUAGES else None,
            "terms_accepted": terms_accepted(user), "terms_version": TERMS_VERSION,
            "billing": billing.usage(user)}


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


# ------------------------------------------------------------- sessions ----
async def start_session(response: Response, user: dict, request: Request) -> None:
    token = secrets.token_urlsafe(32)
    expires = now() + dt.timedelta(days=SESSION_DAYS)
    await DB.require().sessions.insert_one({
        "_id": _token_id(token), "user_id": user["_id"], "created_at": now(), "expires_at": expires,
        "user_agent": (request.headers.get("user-agent") or "")[:200],
    })
    response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/")


async def end_session(request: Request, response: Response) -> None:
    token = request.cookies.get(COOKIE)
    if token and DB.connected:
        await DB.require().sessions.delete_one({"_id": _token_id(token)})
    response.delete_cookie(COOKIE, path="/")


async def optional_user(request: Request) -> dict | None:
    token = request.cookies.get(COOKIE)
    if not token or not DB.connected:
        return None
    db = DB.require()
    session = await db.sessions.find_one({"_id": _token_id(token)})
    if not session:
        return None
    expires = session["expires_at"]
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=dt.timezone.utc)
    if expires < now():
        await db.sessions.delete_one({"_id": session["_id"]})
        return None
    user = await db.users.find_one({"_id": session["user_id"]})
    return None if user is None or user.get("disabled") else user


async def current_user(request: Request) -> dict:
    """FastAPI dependency: the signed-in user, or 401."""
    DB.require()
    user = await optional_user(request)
    if not user:
        raise HTTPException(401, "Please sign in.")
    return user


async def admin_user(request: Request) -> dict:
    user = await current_user(request)
    if user.get("role") != "admin":
        raise HTTPException(403, "Only the administrator can do this.")
    return user


async def member_user(request: Request) -> dict:
    """A signed-in user account that accepted the terms: the administrator only manages users."""
    user = await current_user(request)
    if user.get("role") == "admin":
        raise HTTPException(403, "The administrator account only manages users. Sign in with a user account to make CVs.")
    if not terms_accepted(user):
        raise HTTPException(403, "Accept the terms of use first.")
    return user


def uid(user: dict) -> str:
    return str(user["_id"])


# ---------------------------------------------------------------- flows ----
def _clean_email(email: str) -> str:
    e = (email or "").strip().lower()
    if not EMAIL_RX.match(e) or len(e) > 254:
        raise HTTPException(422, "Enter a valid email address.")
    return e


def _check_password(password: str) -> None:
    if len(password or "") < 8:
        raise HTTPException(422, "The password needs at least 8 characters.")
    if len(password) > 200:
        raise HTTPException(422, "The password is too long (200 characters max).")
    if password.isdigit() or password.isalpha():
        raise HTTPException(422, "Use letters and at least one number or symbol in the password.")


async def sign_up(name: str, email: str, password: str) -> dict:
    db = DB.require()
    name = re.sub(r"\s+", " ", (name or "").strip())
    if not 2 <= len(name) <= 80:
        raise HTTPException(422, "Enter your name (2 to 80 characters).")
    email = _clean_email(email)
    _check_password(password)
    first = await db.users.count_documents({}) == 0
    user = {"_id": ObjectId(), "email": email, "name": name, "password_hash": hash_password(password),
            "role": "admin" if first else "user", "created_at": now().isoformat(timespec="seconds"),
            "last_login": now().isoformat(timespec="seconds")}
    try:
        await db.users.insert_one(user)
    except DuplicateKeyError as exc:
        raise HTTPException(409, "An account with this email already exists. Sign in instead.") from exc
    return user


async def sign_in(email: str, password: str) -> dict:
    db = DB.require()
    e = (email or "").strip().lower()
    recent = [t for t in _FAILS[e] if time.time() - t < 900]
    _FAILS[e] = recent
    if len(recent) >= 5:
        raise HTTPException(429, "Too many attempts. Wait 15 minutes and try again.")
    user = await db.users.find_one({"email": e})
    # same answer (and the same bcrypt cost) whether the email exists or not
    ok = verify_password(password or "", user["password_hash"] if user else _dummy_hash())
    if not user or not ok:
        _FAILS[e].append(time.time())
        raise HTTPException(401, "Email or password is incorrect.")
    _FAILS.pop(e, None)
    if user.get("disabled"):  # said only after a correct password, so it reveals nothing to others
        raise HTTPException(403, "This account is suspended. Contact the administrator.")
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"last_login": now().isoformat(timespec="seconds")}})
    return user


async def get_user(user_id: str) -> dict | None:
    try:
        return await DB.require().users.find_one({"_id": ObjectId(user_id)})
    except InvalidId:
        return None


# --------------------------------------------------------- default accounts ----
async def ensure_default_accounts() -> list[str]:
    """Create admin@gmail.com / admin and user@gmail.com / user, once.

    The administrator is created only when no administrator exists. The default user is created only
    the first time (recorded in the "meta" collection), so an account the administrator deleted does
    not come back at the next start.
    """
    from . import settings
    if settings.get("SEED_DEFAULT_ACCOUNTS", "1") in ("0", "false", "no"):
        return []
    db = DB.require()
    seeded = set((await db.meta.find_one({"_id": "default_accounts"}) or {}).get("emails", []))
    created = []
    for role, email, password, name in (
        ("admin", settings.get("DEFAULT_ADMIN_EMAIL", "admin@gmail.com"), settings.get("DEFAULT_ADMIN_PASSWORD", "admin"), "Administrator"),
        ("user", settings.get("DEFAULT_USER_EMAIL", "user@gmail.com"), settings.get("DEFAULT_USER_PASSWORD", "user"), "User"),
    ):
        email = email.strip().lower()
        if role == "admin":
            if await db.users.find_one({"role": "admin"}):
                continue
            existing = await db.users.find_one({"email": email})
            if existing:
                await db.users.update_one({"_id": existing["_id"]}, {"$set": {"role": "admin"}, "$unset": {"disabled": ""}})
                continue
        elif email in seeded or await db.users.find_one({"email": email}):
            continue
        try:
            await db.users.insert_one({"_id": ObjectId(), "email": email, "name": name, "password_hash": hash_password(password),
                                       "role": role, "created_at": now().isoformat(timespec="seconds"), "default_account": True})
            created.append(email)
        except DuplicateKeyError:
            pass  # created at the same moment by another worker
    # accounts made before the flag existed: the account page warns while they keep the default password
    for email, password in ((settings.get("DEFAULT_ADMIN_EMAIL", "admin@gmail.com"), settings.get("DEFAULT_ADMIN_PASSWORD", "admin")),
                            (settings.get("DEFAULT_USER_EMAIL", "user@gmail.com"), settings.get("DEFAULT_USER_PASSWORD", "user"))):
        old = await db.users.find_one({"email": email.strip().lower(), "default_account": {"$exists": False}})
        if old and await asyncio.to_thread(verify_password, password, old["password_hash"]):
            await db.users.update_one({"_id": old["_id"]}, {"$set": {"default_account": True}})
    defaults = {settings.get(k, v).strip().lower() for k, v in (("DEFAULT_ADMIN_EMAIL", "admin@gmail.com"),
                                                                ("DEFAULT_USER_EMAIL", "user@gmail.com"))}
    present = [e for e in defaults if await db.users.find_one({"email": e}, {"_id": 1})]
    if present:
        await db.meta.update_one({"_id": "default_accounts"}, {"$addToSet": {"emails": {"$each": present}}}, upsert=True)
    return created


# ------------------------------------------------------------------ account ----
async def update_name(user: dict, name: str) -> dict:
    return await update_account(user, name=name)


PHONE_RX = re.compile(r"^\+?[\d\s().-]{6,20}$")


async def update_account(user: dict, name: str | None = None, phone: str | None = None,
                         language: str | None = None) -> dict:
    """Name, phone and interface language (only the fields that are given)."""
    changes: dict = {}
    if name is not None:
        name = re.sub(r"\s+", " ", (name or "").strip())
        if not 2 <= len(name) <= 80:
            raise HTTPException(422, "Enter your name (2 to 80 characters).")
        changes["name"] = name
    if phone is not None:
        phone = re.sub(r"\s+", " ", phone.strip())
        if phone and not PHONE_RX.match(phone):
            raise HTTPException(422, "Enter a valid phone number (digits, spaces and + only).")
        changes["phone"] = phone
    if language is not None:
        if language not in LANGUAGES:
            raise HTTPException(422, "Unknown language.")
        changes["language"] = language
    if changes:
        await DB.require().users.update_one({"_id": user["_id"]}, {"$set": changes})
    return {**user, **changes}


async def change_email(user: dict, email: str, password: str) -> dict:
    if not verify_password(password or "", user["password_hash"]):
        raise HTTPException(400, "The password is not correct.")
    email = _clean_email(email)
    if email == user["email"]:
        return user
    try:
        await DB.require().users.update_one({"_id": user["_id"]}, {"$set": {"email": email}})
    except DuplicateKeyError as exc:
        raise HTTPException(409, "Another account already uses this email.") from exc
    return {**user, "email": email}


async def accept_terms(user: dict) -> dict:
    accepted = {"terms_version": TERMS_VERSION, "terms_accepted_at": now().isoformat(timespec="seconds")}
    await DB.require().users.update_one({"_id": user["_id"]}, {"$set": accepted})
    return {**user, **accepted}


async def delete_own_account(user: dict, password: str) -> dict:
    """The user deletes their account and all their data (the administrator account cannot)."""
    from . import admin
    if user.get("role") == "admin":
        raise HTTPException(409, "The administrator account cannot be deleted.")
    if not verify_password(password or "", user["password_hash"]):
        raise HTTPException(400, "The password is not correct.")
    return await admin.purge(user)


async def change_password(user: dict, current: str, new: str, request: Request) -> int:
    """Check the current password, store the new one, sign out every other session. Returns how many."""
    if not verify_password(current or "", user["password_hash"]):
        raise HTTPException(400, "The current password is not correct.")
    _check_password(new)
    if verify_password(new, user["password_hash"]):
        raise HTTPException(422, "The new password must be different from the current one.")
    db = DB.require()
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"password_hash": hash_password(new),
                                                             "password_changed_at": now().isoformat(timespec="seconds")},
                                                    "$unset": {"default_account": ""}})
    keep = _token_id(request.cookies.get(COOKIE, ""))
    gone = await db.sessions.delete_many({"user_id": user["_id"], "_id": {"$ne": keep}})
    return gone.deleted_count


AVATAR_MAX = 5 * 1024 * 1024


def make_avatar(data: bytes) -> bytes:
    """Any common image -> a centred 256x256 PNG (strips metadata, refuses non-images)."""
    from io import BytesIO
    from PIL import Image, ImageOps, UnidentifiedImageError
    if len(data) > AVATAR_MAX:
        raise HTTPException(413, "The picture is larger than 5 MB.")
    try:
        img = Image.open(BytesIO(data))
        img.verify()  # checks the file is a real image
        img = Image.open(BytesIO(data))
        img = ImageOps.exif_transpose(img).convert("RGBA")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "This file is not a picture (use JPG, PNG, WebP or GIF).") from exc
    img = ImageOps.fit(img, (256, 256), method=Image.LANCZOS)
    out = BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()


async def set_avatar(user: dict, data: bytes) -> dict:
    png = make_avatar(data)
    await DB.delete_file(user.get("avatar_id"))
    file_id = await DB.put_file("avatar.png", png, kind="avatar", user_id=str(user["_id"]))
    version = int(time.time())
    await DB.require().users.update_one({"_id": user["_id"]}, {"$set": {"avatar_id": file_id, "avatar_version": version}})
    return {**user, "avatar_id": file_id, "avatar_version": version}


async def remove_avatar(user: dict) -> dict:
    await DB.delete_file(user.get("avatar_id"))
    await DB.require().users.update_one({"_id": user["_id"]}, {"$unset": {"avatar_id": "", "avatar_version": ""}})
    return {k: v for k, v in user.items() if k not in ("avatar_id", "avatar_version")}
