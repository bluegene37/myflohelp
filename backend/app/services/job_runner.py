# Gene - Dec, 25, 2026: Portable SQLite-backed background job runner using a bounded thread pool
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import logging
import sqlite3
import threading
from typing import Any, Callable
import uuid
from ..config import get_settings
from ..database import db_session, utc_now_iso

logger = logging.getLogger(__name__)

# Keep concurrency low so SQLite WAL writes stay contention-free on web20
# Gene - Dec 26, 2026: Create job executor lazily so repeated app lifespans in tests or reloads can re-initialize cleanly
_JOB_EXECUTOR: ThreadPoolExecutor | None = None
# Gene - Dec 26, 2026: Track per-job cancellation events and exclusive job-key locks cleanly
_JOB_STATE_LOCK = threading.Lock()
_CANCEL_EVENTS: dict[str, threading.Event] = {}
_EXCLUSIVE_LOCKS: dict[str, threading.Lock] = {}
_ACTIVE_EXCLUSIVE_JOBS: dict[str, str] = {}


def _get_job_executor() -> ThreadPoolExecutor:
    global _JOB_EXECUTOR
    with _JOB_STATE_LOCK:
        if _JOB_EXECUTOR is None:
            _JOB_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="myflo-job")
        return _JOB_EXECUTOR


class JobCancelledError(RuntimeError):
    """Raised when a running background job is cooperatively cancelled."""


class JobConflictError(RuntimeError):
    """Raised when an exclusive background job of the same kind is already running."""


def shutdown_job_executor() -> None:
    """Signal active jobs to stop and shut down the thread pool cleanly during app exit."""
    global _JOB_EXECUTOR
    with _JOB_STATE_LOCK:
        for ev in _CANCEL_EVENTS.values():
            ev.set()
        executor = _JOB_EXECUTOR
        _JOB_EXECUTOR = None
    if executor is not None:
        try:
            executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            executor.shutdown(wait=False)


def request_job_cancel(conn: sqlite3.Connection, job_id: str) -> dict[str, Any] | None:
    """Request cancellation of a queued or running job and update its status immediately when safe."""
    row = conn.execute("SELECT * FROM background_jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return None
    with _JOB_STATE_LOCK:
        ev = _CANCEL_EVENTS.get(job_id)
        if ev is not None:
            ev.set()
    if row["status"] in ("queued", "running"):
        now = utc_now_iso()
        conn.execute(
            """
            UPDATE background_jobs
            SET status = 'failed', stage = 'cancelled',
                message = 'Cancelled by user', error_text = 'Cancelled by user',
                finished_at = ?
            WHERE id = ? AND status IN ('queued', 'running')
            """,
            (now, job_id),
        )
    return get_job_row(conn, job_id)


def serialize_job_row(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    """Convert a background_jobs DB row into an API-ready dictionary."""
    d = dict(row)
    raw_res = d.pop("result_json", "{}")
    try:
        parsed_result = json.loads(raw_res or "{}")
    except (TypeError, json.JSONDecodeError):
        parsed_result = {}
    d["result"] = parsed_result
    return d


def fail_stale_jobs(conn: sqlite3.Connection) -> int:
    """Mark leftover queued or running jobs as failed after a server restart."""
    now = utc_now_iso()
    cur = conn.execute(
        """
        UPDATE background_jobs
        SET status = 'failed',
            stage = 'error',
            error_text = 'Interrupted by server restart',
            message = 'Interrupted by server restart',
            finished_at = ?
        WHERE status IN ('queued', 'running')
        """,
        (now,),
    )
    return int(cur.rowcount or 0)


def prune_old_jobs(conn: sqlite3.Connection, retain_days: int = 30, keep_latest: int = 200) -> int:
    """Remove old finished jobs while keeping recent history available."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retain_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cur = conn.execute(
        """
        DELETE FROM background_jobs
        WHERE status IN ('succeeded', 'failed')
          AND created_at < ?
          AND id NOT IN (
              SELECT id FROM background_jobs ORDER BY created_at DESC LIMIT ?
          )
        """,
        (cutoff, keep_latest),
    )
    return int(cur.rowcount or 0)


def get_job_row(conn: sqlite3.Connection, job_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM background_jobs WHERE id = ?", (job_id,)).fetchone()
    return serialize_job_row(row) if row else None


def list_job_rows(
    conn: sqlite3.Connection,
    *,
    user_id: int | None = None,
    status_filter: str | None = None,
    job_type: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if user_id is not None:
        where.append("created_by = ?")
        params.append(user_id)
    if status_filter:
        where.append("status = ?")
        params.append(status_filter)
    if job_type:
        where.append("job_type = ?")
        params.append(job_type)
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    rows = conn.execute(
        f"SELECT * FROM background_jobs {where_sql} ORDER BY created_at DESC LIMIT ?",
        (*params, limit),
    ).fetchall()
    return [serialize_job_row(r) for r in rows]


def _update_job_progress(
    db_path,
    job_id: str,
    progress_pct: int,
    stage: str,
    message: str,
    work_conn: sqlite3.Connection | None = None,
) -> None:
    clamped = max(0, min(99, int(progress_pct)))
    # Gene - Dec 26, 2026: Avoid SQLite self-deadlock when work_conn already holds the WAL writer lock
    try:
        if work_conn is not None and work_conn.in_transaction:
            work_conn.execute(
                """
                UPDATE background_jobs
                SET progress_pct = ?, stage = ?, message = ?
                WHERE id = ? AND status = 'running'
                """,
                (clamped, stage[:64], message[:400], job_id),
            )
            return
        with db_session(db_path) as conn:
            conn.execute(
                """
                UPDATE background_jobs
                SET progress_pct = ?, stage = ?, message = ?
                WHERE id = ? AND status = 'running'
                """,
                (clamped, stage[:64], message[:400], job_id),
            )
    except Exception:
        logger.exception("Failed updating progress for background job %s", job_id)


def submit_background_job(
    job_type: str,
    title: str,
    user_id: int | None,
    worker_fn: Callable[[sqlite3.Connection, Callable[[int, str, str], None]], dict[str, Any]],
    *,
    exclusive_key: str | None = None,
) -> dict[str, Any]:
    """Persist a queued job row and run worker_fn on the bounded thread pool."""
    settings = get_settings()
    db_path = settings.db_path
    job_id = uuid.uuid4().hex
    now = utc_now_iso()
    cancel_event = threading.Event()
    excl_lock: threading.Lock | None = None

    # Gene - Dec 26, 2026: Prevent concurrent destructive jobs (like schema scans) from colliding on the same exclusive key
    with _JOB_STATE_LOCK:
        if exclusive_key:
            active_id = _ACTIVE_EXCLUSIVE_JOBS.get(exclusive_key)
            if active_id:
                raise JobConflictError(
                    f"Another '{exclusive_key}' background job ({active_id[:8]}) is already in progress. Wait for it to finish or cancel it first."
                )
            _ACTIVE_EXCLUSIVE_JOBS[exclusive_key] = job_id
            excl_lock = _EXCLUSIVE_LOCKS.setdefault(exclusive_key, threading.Lock())
        _CANCEL_EVENTS[job_id] = cancel_event

    try:
        with db_session(db_path) as conn:
            prune_old_jobs(conn)
            conn.execute(
                """
                INSERT INTO background_jobs (
                    id, job_type, title, status, progress_pct, stage, message,
                    result_json, error_text, created_by, created_at
                ) VALUES (?, ?, ?, 'queued', 0, 'queued', 'Queued', '{}', '', ?, ?)
                """,
                (job_id, job_type, title[:200], user_id, now),
            )
            initial_job = get_job_row(conn, job_id)
    except Exception:
        with _JOB_STATE_LOCK:
            _CANCEL_EVENTS.pop(job_id, None)
            if exclusive_key and _ACTIVE_EXCLUSIVE_JOBS.get(exclusive_key) == job_id:
                _ACTIVE_EXCLUSIVE_JOBS.pop(exclusive_key, None)
        raise

    def _run_worker() -> None:
        try:
            if cancel_event.is_set():
                return
            started_at = utc_now_iso()
            try:
                with db_session(db_path) as conn:
                    cur = conn.execute(
                        """
                        UPDATE background_jobs
                        SET status = 'running', progress_pct = 5, stage = 'running',
                            message = 'Starting...', started_at = ?
                        WHERE id = ? AND status = 'queued'
                        """,
                        (started_at, job_id),
                    )
                    if int(cur.rowcount or 0) == 0:
                        return
            except Exception:
                logger.exception("Failed marking background job %s as running", job_id)
                return

            def _execute() -> dict[str, Any]:
                with db_session(db_path) as work_conn:
                    def report(pct: int, stage: str, message: str) -> None:
                        if cancel_event.is_set():
                            raise JobCancelledError("Cancelled by user")
                        _update_job_progress(db_path, job_id, pct, stage, message, work_conn=work_conn)

                    res = worker_fn(work_conn, report) or {}
                    if cancel_event.is_set():
                        raise JobCancelledError("Cancelled by user")
                    return res

            try:
                if excl_lock is not None:
                    with excl_lock:
                        result = _execute()
                else:
                    result = _execute()
                finished_at = utc_now_iso()
                with db_session(db_path) as done_conn:
                    done_conn.execute(
                        """
                        UPDATE background_jobs
                        SET status = 'succeeded', progress_pct = 100, stage = 'done',
                            message = 'Completed', result_json = ?, error_text = '', finished_at = ?
                        WHERE id = ? AND status = 'running'
                        """,
                        (json.dumps(result, default=str), finished_at, job_id),
                    )
            except JobCancelledError:
                finished_at = utc_now_iso()
                try:
                    with db_session(db_path) as cancel_conn:
                        cancel_conn.execute(
                            """
                            UPDATE background_jobs
                            SET status = 'failed', stage = 'cancelled',
                                message = 'Cancelled by user', error_text = 'Cancelled by user',
                                finished_at = ?
                            WHERE id = ? AND status IN ('queued', 'running')
                            """,
                            (finished_at, job_id),
                        )
                except Exception:
                    logger.exception("Failed recording cancel status for background job %s", job_id)
            except Exception as exc:
                logger.exception("Background job %s (%s) failed", job_id, job_type)
                finished_at = utc_now_iso()
                err_msg = str(exc).strip() or exc.__class__.__name__
                try:
                    with db_session(db_path) as err_conn:
                        err_conn.execute(
                            """
                            UPDATE background_jobs
                            SET status = 'failed', stage = 'error',
                                message = ?, error_text = ?, finished_at = ?
                            WHERE id = ?
                            """,
                            (err_msg[:400], err_msg[:1000], finished_at, job_id),
                        )
                except Exception:
                    logger.exception("Failed recording error status for background job %s", job_id)
        finally:
            with _JOB_STATE_LOCK:
                _CANCEL_EVENTS.pop(job_id, None)
                if exclusive_key and _ACTIVE_EXCLUSIVE_JOBS.get(exclusive_key) == job_id:
                    _ACTIVE_EXCLUSIVE_JOBS.pop(exclusive_key, None)

    _get_job_executor().submit(_run_worker)
    return initial_job or {"id": job_id, "job_type": job_type, "title": title, "status": "queued"}
