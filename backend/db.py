"""MongoDB: the app's database.

Collections
    users          accounts (email unique, bcrypt password hash, role admin/user)
    sessions       sign-in sessions (_id = SHA-256 of the cookie token, TTL on expires_at)
    profile        one document per user (_id = user id): both CVs as data, the fact sheet,
                   preferences, uploaded-file references, last extraction info, checks
    applications   one document per analysed offer (_id = "<user id>:<slug>", user_id + slug):
                   assessment, CV content, letter, test reports, recruiter feedback, file references
GridFS bucket "files"
    the uploaded CVs and every generated PDF (metadata: user_id, kind, lang/slug)

Each user also gets a working folder data/users/<user id>/ (profile/ + output/ file mirrors) that
the PDF tools read and write.

Settings (.env or environment): MONGODB_URI (default mongodb://localhost:27017), MONGODB_DB (cv_maker).
"""

from __future__ import annotations

import logging
import re

from bson import ObjectId
from bson.errors import InvalidId
from gridfs import AsyncGridFSBucket
from gridfs.errors import NoFile
from pymongo import AsyncMongoClient, DESCENDING
from pymongo.errors import PyMongoError

from . import settings

log = logging.getLogger("cvmaker.db")
DEFAULT_URI = "mongodb://localhost:27017"
DEFAULT_DB = "cv_maker"


class DatabaseError(RuntimeError):
    """MongoDB is not reachable: shown to the user with what to do."""


def uri() -> str:
    return settings.get("MONGODB_URI", DEFAULT_URI)


def name() -> str:
    return settings.get("MONGODB_DB", DEFAULT_DB)


def safe_uri(u: str) -> str:
    return re.sub(r"//([^:/@]+):([^@]+)@", r"//\1:***@", u)  # hide a password


class Database:
    def __init__(self):
        self.client: AsyncMongoClient | None = None
        self.db = None
        self.files: AsyncGridFSBucket | None = None
        self.error: str | None = None

    async def connect(self) -> bool:
        await self.close()
        try:
            self.client = AsyncMongoClient(uri(), serverSelectionTimeoutMS=3000, connectTimeoutMS=3000)
            self.db = self.client[name()]
            await self.client.admin.command("ping")
            self.files = AsyncGridFSBucket(self.db, bucket_name="files")
            await self.db.users.create_index("email", unique=True)
            await self.db.sessions.create_index("expires_at", expireAfterSeconds=0)  # TTL: expired sessions vanish
            await self.db.applications.create_index([("user_id", 1), ("slug", 1)], unique=True)
            await self.db.applications.create_index([("user_id", 1), ("created", DESCENDING)])
            await self.db.payments.create_index([("user_id", 1), ("status", 1)])
            await self.db.payments.create_index([("status", 1), ("created_at", DESCENDING)])
            self.error = None
            log.info("MongoDB connected: %s / %s", safe_uri(uri()), name())
            return True
        except PyMongoError as exc:
            self.error = f"MongoDB is not reachable at {safe_uri(uri())} ({type(exc).__name__}). " \
                         "Start the MongoDB service, or set MONGODB_URI in .env."
            log.warning(self.error)
            self.db = self.files = None
            return False

    async def close(self):
        if self.client is not None:
            await self.client.close()
        self.client = None

    @property
    def connected(self) -> bool:
        return self.db is not None

    def require(self):
        if self.db is None:
            raise DatabaseError(self.error or "MongoDB is not connected.")
        return self.db

    @property
    def profile(self):
        return self.require().profile

    @property
    def applications(self):
        return self.require().applications

    # ------------------------------------------------------------ files ----
    async def put_file(self, filename: str, data: bytes, **metadata) -> str:
        self.require()
        return str(await self.files.upload_from_stream(filename, data, metadata=metadata))

    async def get_file(self, file_id: str | None) -> tuple[bytes, dict] | None:
        if not file_id:
            return None
        self.require()
        try:
            stream = await self.files.open_download_stream(ObjectId(file_id))
        except (InvalidId, NoFile):
            return None
        return await stream.read(), {"filename": stream.filename, **(stream.metadata or {})}

    async def delete_file(self, file_id: str | None) -> None:
        if not file_id or self.files is None:
            return
        try:
            await self.files.delete(ObjectId(file_id))
        except (InvalidId, NoFile):
            pass

    async def delete_files(self, **metadata) -> int:
        self.require()
        query = {f"metadata.{k}": v for k, v in metadata.items()}
        ids = [f._id async for f in self.files.find(query)]
        for fid in ids:
            await self.files.delete(fid)
        return len(ids)

    def status(self) -> dict:
        return {"connected": self.connected, "uri": safe_uri(uri()), "name": name(), "error": self.error}


DB = Database()


def clean(doc: dict | None) -> dict | None:
    """A Mongo document as API JSON (no _id)."""
    if doc is None:
        return None
    return {k: v for k, v in doc.items() if k != "_id"}
