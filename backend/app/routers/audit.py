# Gene - Dec 17, 2026: Fast keyset-paginated Audit Trail and Email Delivery Logs API with CSV exports
import csv
from datetime import datetime, timedelta, timezone
import io
import json
import time
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from ..auth import require_permission, require_super_admin
from ..database import get_db
from ..models.schemas import AuditPruneRequest
from ..services.audit_service import log_audit, sanitize_csv_cell

router = APIRouter(prefix="/api/v1", tags=["audit"])


def _build_audit_filters(
    q: str = "",
    action: str = "",
    entity_type: str = "",
    entity_id: str = "",
    status: str = "",
    actor_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []

    if before_id is not None:
        clauses.append("id < ?")
        params.append(before_id)
    if action.strip():
        clauses.append("action = ?")
        params.append(action.strip())
    if entity_type.strip():
        clauses.append("entity_type = ?")
        params.append(entity_type.strip())
    if entity_id.strip():
        clauses.append("entity_id = ?")
        params.append(entity_id.strip())
    if status.strip() in ("success", "failed"):
        clauses.append("status = ?")
        params.append(status.strip())
    if actor_id is not None:
        clauses.append("actor_id = ?")
        params.append(actor_id)
    if date_from.strip():
        clauses.append("created_at >= ?")
        params.append(f"{date_from.strip()}T00:00:00Z")
    if date_to.strip():
        clauses.append("created_at <= ?")
        params.append(f"{date_to.strip()}T23:59:59Z")
    if q.strip():
        term = f"%{q.strip()}%"
        clauses.append(
            "(actor_email LIKE ? OR actor_name LIKE ? OR action LIKE ? OR "
            "entity_type LIKE ? OR target_label LIKE ? OR summary LIKE ? OR ip_address LIKE ?)"
        )
        params.extend([term] * 7)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, params


def _build_email_filters(
    q: str = "",
    status: str = "",
    template_key: str = "",
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
) -> tuple[str, list]:
    clauses: list[str] = []
    params: list = []

    if before_id is not None:
        clauses.append("id < ?")
        params.append(before_id)
    if status.strip() in ("sent", "failed"):
        clauses.append("status = ?")
        params.append(status.strip())
    if template_key.strip():
        clauses.append("template_key = ?")
        params.append(template_key.strip())
    if date_from.strip():
        clauses.append("created_at >= ?")
        params.append(f"{date_from.strip()}T00:00:00Z")
    if date_to.strip():
        clauses.append("created_at <= ?")
        params.append(f"{date_to.strip()}T23:59:59Z")
    if q.strip():
        term = f"%{q.strip()}%"
        clauses.append(
            "(recipient_email LIKE ? OR subject LIKE ? OR error_message LIKE ? OR "
            "actor_email LIKE ? OR related_label LIKE ? OR template_key LIKE ?)"
        )
        params.extend([term] * 6)

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, params


@router.get("/audit-logs")
def list_audit_logs(
    q: str = "",
    action: str = "",
    entity_type: str = "",
    entity_id: str = "",
    status: str = "",
    actor_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_permission("audit.view")),
    conn=Depends(get_db),
):
    t0 = time.perf_counter()
    where_sql, params = _build_audit_filters(
        q=q,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
        before_id=before_id,
    )
    rows = conn.execute(
        f"""
        SELECT id, actor_id, actor_email, actor_name, actor_role,
               action, entity_type, entity_id, target_label, summary,
               status, ip_address, user_agent, details_json, created_at
        FROM audit_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
        """,
        (*params, limit + 1),
    ).fetchall()

    has_more = len(rows) > limit
    page_rows = rows[:limit]
    items = []
    for r in page_rows:
        item = dict(r)
        try:
            item["details"] = json.loads(item.pop("details_json", "{}") or "{}")
        except json.JSONDecodeError:
            item["details"] = {}
        items.append(item)

    next_cursor = items[-1]["id"] if (has_more and items) else None
    query_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "items": items,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "query_ms": query_ms,
    }


@router.get("/audit-logs/export")
def export_audit_logs_csv(
    q: str = "",
    action: str = "",
    entity_type: str = "",
    entity_id: str = "",
    status: str = "",
    actor_id: int | None = None,
    date_from: str = "",
    date_to: str = "",
    user=Depends(require_permission("audit.view")),
    conn=Depends(get_db),
):
    where_sql, params = _build_audit_filters(
        q=q,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        status=status,
        actor_id=actor_id,
        date_from=date_from,
        date_to=date_to,
    )
    rows = conn.execute(
        f"""
        SELECT id, created_at, actor_email, actor_name, actor_role,
               action, entity_type, entity_id, target_label, summary,
               status, ip_address, details_json
        FROM audit_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT 10000
        """,
        params,
    ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id",
        "created_at",
        "actor_email",
        "actor_name",
        "actor_role",
        "action",
        "entity_type",
        "entity_id",
        "target_label",
        "summary",
        "status",
        "ip_address",
        "details_json",
    ])
    for r in rows:
        writer.writerow([
            r["id"],
            sanitize_csv_cell(r["created_at"]),
            sanitize_csv_cell(r["actor_email"]),
            sanitize_csv_cell(r["actor_name"]),
            sanitize_csv_cell(r["actor_role"]),
            sanitize_csv_cell(r["action"]),
            sanitize_csv_cell(r["entity_type"]),
            sanitize_csv_cell(r["entity_id"]),
            sanitize_csv_cell(r["target_label"]),
            sanitize_csv_cell(r["summary"]),
            sanitize_csv_cell(r["status"]),
            sanitize_csv_cell(r["ip_address"]),
            sanitize_csv_cell(r["details_json"]),
        ])

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="myflo-audit-logs.csv"'},
    )


@router.post("/audit-logs/prune")
def prune_audit_logs(
    body: AuditPruneRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=body.older_than_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cur = conn.execute("DELETE FROM audit_logs WHERE created_at < ?", (cutoff_iso,))
    deleted = int(cur.rowcount or 0)
    log_audit(
        conn,
        action="audit.prune",
        entity_type="audit_log",
        target_label=f"Older than {body.older_than_days} days",
        summary=f"Pruned {deleted} audit log record(s) before {cutoff_iso}",
        user=user,
        request=request,
        details={"deleted": deleted, "older_than_days": body.older_than_days, "cutoff": cutoff_iso},
    )
    return {"ok": True, "deleted": deleted, "cutoff": cutoff_iso}


@router.get("/email-logs")
def list_email_logs(
    q: str = "",
    status: str = "",
    template_key: str = "",
    date_from: str = "",
    date_to: str = "",
    before_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_permission("email_logs.view")),
    conn=Depends(get_db),
):
    t0 = time.perf_counter()
    where_sql, params = _build_email_filters(
        q=q,
        status=status,
        template_key=template_key,
        date_from=date_from,
        date_to=date_to,
        before_id=before_id,
    )
    # rows = conn.execute(
    #     f"""
    #     SELECT id, template_key, recipient_email, subject, status, error_message,
    #            smtp_host, smtp_port, from_email, actor_id, actor_email, actor_name,
    #            related_entity_type, related_entity_id, related_label,
    #            body_preview, duration_ms, ip_address, created_at
    #     FROM email_logs
    #     {where_sql}
    #     ORDER BY id DESC
    #     LIMIT ?
    #     """,
    #     (*params, limit + 1),
    # ).fetchall()
    # Gene - Dec, 17, 2026: Include webhook delivery_event and provider_message_id in email log rows
    rows = conn.execute(
        f"""
        SELECT id, template_key, recipient_email, subject, status, error_message,
               smtp_host, smtp_port, from_email, provider_message_id, delivery_event,
               actor_id, actor_email, actor_name,
               related_entity_type, related_entity_id, related_label,
               body_preview, duration_ms, ip_address, created_at
        FROM email_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT ?
        """,
        (*params, limit + 1),
    ).fetchall()

    has_more = len(rows) > limit
    items = [dict(r) for r in rows[:limit]]
    next_cursor = items[-1]["id"] if (has_more and items) else None

    summary = None
    if before_id is None:
        now_dt = datetime.now(timezone.utc)
        cutoff_24h = (now_dt - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        cutoff_30d = (now_dt - timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        s_row = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN created_at >= ? AND status = 'sent' THEN 1 ELSE 0 END), 0) AS sent_24h,
                COALESCE(SUM(CASE WHEN created_at >= ? AND status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_24h,
                COALESCE(SUM(CASE WHEN status = 'sent' THEN 1 ELSE 0 END), 0) AS sent_30d,
                COALESCE(SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END), 0) AS failed_30d
            FROM email_logs
            WHERE created_at >= ?
            """,
            (cutoff_24h, cutoff_24h, cutoff_30d),
        ).fetchone()
        summary = {
            "sent_24h": int(s_row["sent_24h"] or 0),
            "failed_24h": int(s_row["failed_24h"] or 0),
            "sent_30d": int(s_row["sent_30d"] or 0),
            "failed_30d": int(s_row["failed_30d"] or 0),
        }

    query_ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "items": items,
        "has_more": has_more,
        "next_cursor": next_cursor,
        "query_ms": query_ms,
        "summary": summary,
    }


@router.get("/email-logs/export")
def export_email_logs_csv(
    q: str = "",
    status: str = "",
    template_key: str = "",
    date_from: str = "",
    date_to: str = "",
    user=Depends(require_permission("email_logs.view")),
    conn=Depends(get_db),
):
    where_sql, params = _build_email_filters(
        q=q,
        status=status,
        template_key=template_key,
        date_from=date_from,
        date_to=date_to,
    )
    rows = conn.execute(
        f"""
        SELECT id, created_at, status, template_key, recipient_email, subject,
               from_email, smtp_host, smtp_port, actor_email, related_entity_type,
               related_label, duration_ms, error_message, ip_address
        FROM email_logs
        {where_sql}
        ORDER BY id DESC
        LIMIT 10000
        """,
        params,
    ).fetchall()

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "id",
        "created_at",
        "status",
        "template_key",
        "recipient_email",
        "subject",
        "from_email",
        "smtp_host",
        "smtp_port",
        "actor_email",
        "related_entity_type",
        "related_label",
        "duration_ms",
        "error_message",
        "ip_address",
    ])
    for r in rows:
        writer.writerow([
            r["id"],
            sanitize_csv_cell(r["created_at"]),
            sanitize_csv_cell(r["status"]),
            sanitize_csv_cell(r["template_key"]),
            sanitize_csv_cell(r["recipient_email"]),
            sanitize_csv_cell(r["subject"]),
            sanitize_csv_cell(r["from_email"]),
            sanitize_csv_cell(r["smtp_host"]),
            r["smtp_port"],
            sanitize_csv_cell(r["actor_email"]),
            sanitize_csv_cell(r["related_entity_type"]),
            sanitize_csv_cell(r["related_label"]),
            r["duration_ms"],
            sanitize_csv_cell(r["error_message"]),
            sanitize_csv_cell(r["ip_address"]),
        ])

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="myflo-email-logs.csv"'},
    )


# Gene - Dec, 17, 2026: Super Admin pruning endpoint for old email delivery logs
@router.post("/email-logs/prune")
def prune_email_logs(
    body: AuditPruneRequest,
    request: Request,
    user=Depends(require_super_admin),
    conn=Depends(get_db),
):
    cutoff_iso = (datetime.now(timezone.utc) - timedelta(days=body.older_than_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    cur = conn.execute("DELETE FROM email_logs WHERE created_at < ?", (cutoff_iso,))
    deleted = int(cur.rowcount or 0)
    log_audit(
        conn,
        action="email_logs.prune",
        entity_type="email_log",
        target_label=f"Older than {body.older_than_days} days",
        summary=f"Pruned {deleted} email log record(s) before {cutoff_iso}",
        user=user,
        request=request,
        details={"deleted": deleted, "older_than_days": body.older_than_days, "cutoff": cutoff_iso},
    )
    return {"ok": True, "deleted": deleted, "cutoff": cutoff_iso}
