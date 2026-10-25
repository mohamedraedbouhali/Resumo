"""Administration: the admin page lists, creates, edits, suspends and deletes user accounts.

Only the administrator calls these (FastAPI dependency auth.admin_user). The administrator cannot
suspend or delete its own account, and administrator accounts cannot be deleted from here.
Deleting a user removes everything it owns: profile, applications, GridFS files (CVs, letters,
uploads, avatar), sessions and its working folder data/users/<id>/.
"""

from __future__ import annotations

import re
import shutil

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, Request
from pymongo.errors import DuplicateKeyError

from . import auth
from . import profile_store as store
from .db import DB
from .jobs import JOBS


def _check_name(name: str) -> str:
    name = re.sub(r"\s+", " ", (name or "").strip())
    if not 2 <= len(name) <= 80:
        raise HTTPException(422, "Enter a name (2 to 80 characters).")
    return name


def _check_password(password: str) -> None:
    """The administrator chooses: 4 characters minimum (sign-up asks users for 8)."""
    if len(password or "") < 4:
        raise HTTPException(422, "The password needs at least 4 characters.")
    if len(password) > 200:
        raise HTTPException(422, "The password is too long (200 characters max).")


async def _target(user_id: str) -> dict:
    try:
        user = await DB.require().users.find_one({"_id": ObjectId(user_id)})
    except InvalidId:
        user = None
    if not user:
        raise HTTPException(404, "This account does not exist (it may have been deleted).")
    return user


def _running_job(uid: str) -> bool:
    return any(j.owner == uid and j.status == "running" for j in JOBS.values())


def view(user: dict, stats: dict | None = None, me: dict | None = None) -> dict:
    s = stats or {}
    uid = str(user["_id"])
    avatar = f"/api/admin/users/{uid}/avatar?v={user['avatar_version']}" if user.get("avatar_id") else None
    return {**auth.public(user), "avatar_url": avatar, "last_login": user.get("last_login"), "disabled": bool(user.get("disabled")),
            "is_self": bool(me and me["_id"] == user["_id"]), "applications": s.get("applications", 0),
            "has_profile": s.get("has_profile", False), "sessions": s.get("sessions", 0),
            "busy": _running_job(uid)}


async def _stats(user: dict) -> dict:
    """The counts shown in the users table, for one account (same rules as list_users)."""
    db = DB.require()
    uid = str(user["_id"])
    has_profile = await db.profile.count_documents(
        {"_id": uid, "$or": [{"cv_fr.name": {"$exists": True}}, {"cv_en.name": {"$exists": True}}]}, limit=1)
    return {"applications": await db.applications.count_documents({"user_id": uid}),
            "sessions": await db.sessions.count_documents({"user_id": user["_id"], "expires_at": {"$gt": auth.now()}}),
            "has_profile": has_profile > 0}


async def avatar(user_id: str) -> bytes:
    found = await DB.get_file((await _target(user_id)).get("avatar_id"))
    if not found:
        raise HTTPException(404, "No profile picture.")
    return found[0]


async def list_users(me: dict) -> list[dict]:
    db = DB.require()
    apps = {d["_id"]: d["n"] async for d in await db.applications.aggregate(
        [{"$group": {"_id": "$user_id", "n": {"$sum": 1}}}])}
    sessions = {d["_id"]: d["n"] async for d in await db.sessions.aggregate(
        [{"$match": {"expires_at": {"$gt": auth.now()}}}, {"$group": {"_id": "$user_id", "n": {"$sum": 1}}}])}
    profiles = {d["_id"] async for d in db.profile.find(
        {"$or": [{"cv_fr.name": {"$exists": True}}, {"cv_en.name": {"$exists": True}}]}, {"_id": 1})}
    out = []
    async for u in db.users.find({}, {"password_hash": 0}).sort("created_at", 1):
        uid = str(u["_id"])
        out.append(view(u, {"applications": apps.get(uid, 0), "sessions": sessions.get(u["_id"], 0),
                            "has_profile": uid in profiles}, me))
    return out


async def create_user(me: dict, name: str, email: str, password: str) -> dict:
    name, email = _check_name(name), auth._clean_email(email)
    _check_password(password)
    user = {"_id": ObjectId(), "email": email, "name": name, "password_hash": auth.hash_password(password),
            "role": "user", "created_at": auth.now().isoformat(timespec="seconds"), "created_by": me["_id"]}
    try:
        await DB.require().users.insert_one(user)
    except DuplicateKeyError as exc:
        raise HTTPException(409, "An account with this email already exists.") from exc
    return view(user, me=me)


async def update_user(me: dict, user_id: str, request: Request, name: str | None = None,
                      email: str | None = None, password: str | None = None, disabled: bool | None = None) -> dict:
    """Change the name, email, password or suspension of an account. A new password or a suspension
    signs the account out everywhere (except the administrator's own current session)."""
    db = DB.require()
    target = await _target(user_id)
    is_self = target["_id"] == me["_id"]
    changes: dict = {}
    if name is not None:
        changes["name"] = _check_name(name)
    if email is not None:
        e = auth._clean_email(email)
        if e != target["email"]:
            changes["email"] = e
    if password:
        _check_password(password)
        changes["password_hash"] = auth.hash_password(password)
        changes["password_changed_at"] = auth.now().isoformat(timespec="seconds")
    if disabled is not None and bool(disabled) != bool(target.get("disabled")):
        if is_self or target.get("role") == "admin":
            raise HTTPException(409, "The administrator account cannot be suspended.")
        changes["disabled"] = bool(disabled)
    if changes:
        update: dict = {"$set": changes}
        if "password_hash" in changes:
            update["$unset"] = {"default_account": ""}
        try:
            await db.users.update_one({"_id": target["_id"]}, update)
        except DuplicateKeyError as exc:
            raise HTTPException(409, "Another account already uses this email.") from exc
        if "password_hash" in changes or changes.get("disabled"):
            keep = auth._token_id(request.cookies.get(auth.COOKIE, "")) if is_self else None
            await db.sessions.delete_many({"user_id": target["_id"], "_id": {"$ne": keep}})
    # with its counts: the table replaces the row with this answer
    updated = await _target(user_id)
    return view(updated, await _stats(updated), me=me)


async def delete_user(me: dict, user_id: str) -> dict:
    target = await _target(user_id)
    if target["_id"] == me["_id"] or target.get("role") == "admin":
        raise HTTPException(409, "The administrator account cannot be deleted.")
    return await purge(target)


async def purge(target: dict) -> dict:
    """Delete an account and everything it owns (used by the admin page and by "Delete my account")."""
    db = DB.require()
    uid = str(target["_id"])
    if _running_job(uid):
        raise HTTPException(409, f"{target.get('name') or target['email']} is generating documents right now. "
                                 "Try again in a minute, when it is done.")
    # the data first, the account last: if something fails, the delete can simply be run again
    apps = await db.applications.delete_many({"user_id": uid})
    files = await DB.delete_files(user_id=uid)
    await db.profile.delete_one({"_id": uid})
    await db.sessions.delete_many({"user_id": target["_id"]})
    await db.payments.delete_many({"user_id": uid, "status": "pending"})
    await db.users.delete_one({"_id": target["_id"]})
    for jid in [k for k, j in JOBS.items() if j.owner == uid]:
        JOBS.pop(jid, None)
    shutil.rmtree(store.work_dir(uid), ignore_errors=True)
    return {"email": target["email"], "applications": apps.deleted_count, "files": files}
