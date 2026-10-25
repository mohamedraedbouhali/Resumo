"""In-memory background jobs with step-by-step progress (polled by the frontend)."""

from __future__ import annotations

import asyncio
import logging
import time
import traceback
import uuid
from typing import Awaitable, Callable

from .db import DatabaseError
from .grok import GrokError

log = logging.getLogger("cvmaker.jobs")


class PipelineError(RuntimeError):
    """A clear, user-facing reason why a pipeline stopped."""


class Job:
    def __init__(self, kind: str, steps: list[tuple[str, str]], title: str = "", owner: str = ""):
        self.id = uuid.uuid4().hex[:16]
        self.owner = owner  # user id: only this user can read the job
        self.kind = kind
        self.title = title
        self.created = time.time()
        self.status = "running"
        self.steps = [{"key": k, "label": label, "state": "pending", "detail": ""} for k, label in steps]
        self.result: dict | None = None
        self.error: str | None = None
        self.meta: dict = {}  # e.g. slug / company / role once an offer is assessed

    def _step(self, key: str) -> dict:
        return next(s for s in self.steps if s["key"] == key)

    def start(self, key: str, detail: str = ""):
        self._step(key).update(state="running", detail=detail)

    def note(self, key: str, detail: str):
        self._step(key)["detail"] = detail

    def done(self, key: str, detail: str = ""):
        s = self._step(key)
        s.update(state="done", detail=detail or s["detail"])

    def skip(self, key: str, detail: str = ""):
        self._step(key).update(state="skipped", detail=detail)

    def to_dict(self, brief: bool = False) -> dict:
        done = sum(s["state"] in ("done", "skipped") for s in self.steps)
        current = next((s["label"] for s in self.steps if s["state"] == "running"), "")
        out = {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status, "meta": self.meta,
               "progress": round(100 * done / len(self.steps)) if self.steps else 0, "current": current,
               "error": self.error, "elapsed": round(time.time() - self.created)}
        if not brief:
            out.update(steps=self.steps, result=self.result)
        return out


JOBS: dict[str, Job] = {}
_TASKS: set[asyncio.Task] = set()


def launch(kind: str, steps: list[tuple[str, str]], work: Callable[[Job], Awaitable[dict]], title: str = "",
           owner: str = "") -> Job:
    job = Job(kind, steps, title, owner)
    JOBS[job.id] = job
    # forget jobs older than a day
    for jid in [j for j, v in JOBS.items() if time.time() - v.created > 86400]:
        JOBS.pop(jid, None)

    async def runner():
        try:
            job.result = await work(job)
            job.status = "done"
        except (PipelineError, GrokError) as exc:
            job.error, job.status = str(exc), "error"
        except SystemExit as exc:  # cv_builder exits on a missing font: never let it stop the server
            job.error, job.status = f"PDF builder stopped: {exc}", "error"
        except DatabaseError as exc:
            job.error, job.status = str(exc), "error"
        except Exception as exc:  # noqa: BLE001 - report anything to the UI
            log.error("job %s failed:\n%s", job.id, traceback.format_exc())
            job.error, job.status = f"Unexpected error: {type(exc).__name__}: {exc}", "error"
        finally:
            for s in job.steps:
                if s["state"] == "running":
                    s["state"] = "error" if job.status == "error" else "done"

    task = asyncio.create_task(runner())
    _TASKS.add(task)
    task.add_done_callback(_TASKS.discard)
    return job
