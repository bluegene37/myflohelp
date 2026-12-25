# Gene - Dec, 25, 2026: Portable SQLite-backed background job runner using a bounded thread pool
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import logging
import sqlite3
from typing import Any, Callable
import uuid
from ..config import get_settings
from ..database import db_session, utc_now_iso

logger = logging.getLogger(__name__)

# Keep concurrency low so SQLite WAL writes stay contention-free on web20
_JOB_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="myflo-job")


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


def _update_job_progress(db_path, job_id: str, progress_pct: int, stage: str, message: str) -> None:
    clamped = max(0, min(99, int(progress_pct)))
    try:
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
) -> dict[str, Any]:
    """Persist a queued job row and run worker_fn on the bounded thread pool."""
    settings = get_settings()
    db_path = settings.db_path
    job_id = uuid.uuid4().hex
    now = utc_now_iso()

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

    def _run_worker() -> None:
        started_at = utc_now_iso()
        try:
            with db_session(db_path) as conn:
                conn.execute(
                    """
                    UPDATE background_jobs
                    SET status = 'running', progress_pct = 5, stage = 'running',
                        message = 'Starting...', started_at = ?
                    WHERE id = ?
                    """,
                    (started_at, job_id),
                )
        except Exception:
            logger.exception("Failed marking background job %s as running", job_id)
            return

        def report(pct: int, stage: str, message: str) -> None:
            _update_job_progress(db_path, job_id, pct, stage, message)

        try:
            with db_session(db_path) as work_conn:
                result = worker_fn(work_conn, report) or {}
            finished_at = utc_now_iso()
            with db_session(db_path) as done_conn:
                done_conn.execute(
                    """
                    UPDATE background_jobs
                    SET status = 'succeeded', progress_pct = 100, stage = 'done',
                        message = 'Completed', result_json = ?, error_text = '', finished_at = ?
                    WHERE id = ?
                    """,
                    (json.dumps(result, default=str), finished_at, job_id),
                )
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

    _JOB_EXECUTOR.submit(_run_worker)
    return initial_job or {"id": job_id, "job_type": job_type, "title": title, "status": "queued"}
