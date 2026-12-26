# Gene - Dec 17, 2026: Email templates CRUD, live preview, default reset, and test-send endpoints
from email.message import EmailMessage
from email.utils import formataddr
import time
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from ..auth import has_permission, require_permission, require_staff
from ..database import get_db, utc_now_iso
from ..markdown_utils import slugify
from ..models.schemas import (
    EmailTemplateCreateRequest,
    EmailTemplatePreviewRequest,
    EmailTemplateUpdateRequest,
    TestEmailRequest,
)
from ..rate_limit import email_send_limiter
from ..services.audit_service import compute_field_changes, format_changes_summary, log_audit, log_email_delivery
from ..services.email_service import (
    EMAIL_TEMPLATE_VARIABLES,
    HEX_COLOR_RE,
    EmailDeliveryError,
    extract_plain_preview,
    get_default_email_template_def,
    get_email_unavailable_reason,
    get_smtp_config,
    is_valid_email,
    render_email_template_preview,
    # Gene - Dec, 17, 2026: Resolve preview base URL and sanitize template test-send headers
    resolve_public_base_url,
    sanitize_email_header_value,
    # send_smtp_messages,
    # Gene - Dec, 17, 2026: Dispatch template test sends through active provider (Resend or SMTP)
    send_email_messages,
)

router = APIRouter(prefix="/api/v1/email-templates", tags=["email-templates"])


def _serialize_email_template(row) -> dict:
    d = dict(row)
    d["is_builtin"] = bool(d.get("is_builtin"))
    d["is_default"] = bool(d.get("is_default"))
    d["is_active"] = bool(d.get("is_active"))
    return d


def _unique_template_key(conn, raw_seed: str) -> str:
    base = slugify(raw_seed).replace("-", "_") or "custom_share"
    candidate = base[:64]
    idx = 2
    while conn.execute("SELECT 1 FROM email_templates WHERE template_key = ?", (candidate,)).fetchone():
        suffix = f"_{idx}"
        candidate = f"{base[:64 - len(suffix)]}{suffix}"
        idx += 1
    return candidate


def _validate_accent_or_400(raw: str | None) -> str:
    val = (raw or "").strip()
    if not HEX_COLOR_RE.match(val):
        raise HTTPException(status_code=400, detail="Accent color must be a valid 6-digit hex color (e.g. #0A8F5C).")
    return val.upper()


@router.get("/variables")
def get_email_template_variables(user=Depends(require_staff)):
    return {"variables": EMAIL_TEMPLATE_VARIABLES}


# Gene - Dec, 17, 2026: Pass request-resolved base URL to preview links
# @router.post("/preview")
# def preview_email_template(
#     body: EmailTemplatePreviewRequest,
#     user=Depends(require_permission("email_templates.manage")),
#     conn=Depends(get_db),
# ):
#     accent = _validate_accent_or_400(body.accent_color or "#0A8F5C")
#     cfg = get_smtp_config(conn)
#     payload = body.model_dump()
#     payload["accent_color"] = accent
#     return render_email_template_preview(cfg, payload)
@router.post("/preview")
def preview_email_template(
    body: EmailTemplatePreviewRequest,
    request: Request,
    user=Depends(require_permission("email_templates.manage")),
    conn=Depends(get_db),
):
    accent = _validate_accent_or_400(body.accent_color or "#0A8F5C")
    cfg = get_smtp_config(conn)
    payload = body.model_dump()
    payload["accent_color"] = accent
    base_url = resolve_public_base_url(request, cfg)
    return render_email_template_preview(cfg, payload, base_url=base_url)


@router.get("")
def list_email_templates(
    category: str = "",
    active_only: bool = Query(default=False),
    user=Depends(require_staff),
    conn=Depends(get_db),
):
    # Gene - Dec 17, 2026: Staff sharing guides can read active document_share templates without template-admin permission
    if not has_permission(user, "email_templates.manage"):
        if not (category == "document_share" and active_only):
            raise HTTPException(status_code=403, detail="Missing required permission: email_templates.manage")

    clauses: list[str] = []
    params: list = []
    if category.strip():
        clauses.append("category = ?")
        params.append(category.strip())
    if active_only:
        clauses.append("is_active = 1")

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    rows = conn.execute(
        f"""
        SELECT * FROM email_templates
        {where_sql}
        ORDER BY is_builtin DESC, is_default DESC, name ASC, id ASC
        """,
        params,
    ).fetchall()
    return {"items": [_serialize_email_template(r) for r in rows]}


@router.post("", status_code=201)
def create_email_template(
    body: EmailTemplateCreateRequest,
    request: Request,
    user=Depends(require_permission("email_templates.manage")),
    conn=Depends(get_db),
):
    accent = _validate_accent_or_400(body.accent_color)
    name = body.name.strip()
    subject_tpl = body.subject_template.strip()
    body_text = body.body_text.strip()
    if not name or not subject_tpl or not body_text:
        raise HTTPException(status_code=400, detail="Name, subject, and body text are required.")
    # Gene - Dec 26, 2026: Disallow setting an inactive email template as the category default
    if body.is_default and not body.is_active:
        raise HTTPException(status_code=400, detail="An inactive email template cannot be set as default.")

    now = utc_now_iso()
    tpl_key = _unique_template_key(conn, body.template_key or name)
    if body.is_default:
        conn.execute("UPDATE email_templates SET is_default = 0 WHERE category = ?", (body.category,))

    cur = conn.execute(
        """
        INSERT INTO email_templates (
            template_key, category, name, description,
            subject_template, heading_template, body_text,
            cta_label, accent_color, footer_text,
            is_builtin, is_default, is_active, updated_by, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
        """,
        (
            tpl_key,
            body.category,
            name,
            body.description.strip(),
            subject_tpl,
            body.heading_template.strip(),
            body_text,
            body.cta_label.strip(),
            accent,
            body.footer_text.strip(),
            1 if body.is_default else 0,
            1 if body.is_active else 0,
            user["id"],
            now,
            now,
        ),
    )
    new_id = cur.lastrowid
    row = conn.execute("SELECT * FROM email_templates WHERE id = ?", (new_id,)).fetchone()
    # Gene - Dec 22, 2026: Record initial email template snapshot in audit trail
    create_changes = compute_field_changes(
        None,
        {
            "name": name,
            "description": body.description.strip(),
            "subject_template": subject_tpl,
            "heading_template": body.heading_template.strip(),
            "body_text": body_text,
            "cta_label": body.cta_label.strip(),
            "accent_color": accent,
            "footer_text": body.footer_text.strip(),
            "is_active": bool(body.is_active),
            "is_default": bool(body.is_default),
        },
        fields=(
            "name",
            "description",
            "subject_template",
            "heading_template",
            "body_text",
            "cta_label",
            "accent_color",
            "footer_text",
            "is_active",
            "is_default",
        ),
        labels={
            "subject_template": "Subject",
            "heading_template": "Heading",
            "body_text": "Body",
            "cta_label": "CTA Label",
            "accent_color": "Accent Color",
            "footer_text": "Footer",
            "is_active": "Active",
            "is_default": "Default",
        },
        long_text_fields={"body_text"},
    )
    log_audit(
        conn,
        action="email_template.create",
        entity_type="email_template",
        entity_id=new_id,
        target_label=name,
        summary=f"Created email template '{name}' ({tpl_key})",
        user=user,
        request=request,
        details={"template_key": tpl_key, "category": body.category, "changes": create_changes},
    )
    return _serialize_email_template(row)


@router.patch("/{template_id}")
def update_email_template(
    template_id: int,
    body: EmailTemplateUpdateRequest,
    request: Request,
    user=Depends(require_permission("email_templates.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Email template not found")

    accent = _validate_accent_or_400(body.accent_color) if body.accent_color is not None else existing["accent_color"]
    name = body.name.strip() if body.name is not None else existing["name"]
    description = body.description.strip() if body.description is not None else existing["description"]
    subject_tpl = body.subject_template.strip() if body.subject_template is not None else existing["subject_template"]
    heading_tpl = body.heading_template.strip() if body.heading_template is not None else existing["heading_template"]
    body_text = body.body_text.strip() if body.body_text is not None else existing["body_text"]
    cta_label = body.cta_label.strip() if body.cta_label is not None else existing["cta_label"]
    footer_text = body.footer_text.strip() if body.footer_text is not None else existing["footer_text"]
    is_active = (1 if body.is_active else 0) if body.is_active is not None else existing["is_active"]
    is_default = (1 if body.is_default else 0) if body.is_default is not None else existing["is_default"]

    if not name or not subject_tpl or not body_text:
        raise HTTPException(status_code=400, detail="Name, subject, and body text cannot be empty.")
    # Gene - Dec 26, 2026: Disallow saving an inactive email template as the category default
    if is_default and not is_active:
        raise HTTPException(status_code=400, detail="An inactive email template cannot be set as default.")

    if body.is_default is True:
        conn.execute(
            "UPDATE email_templates SET is_default = 0 WHERE category = ? AND id != ?",
            (existing["category"], template_id),
        )

    now = utc_now_iso()
    conn.execute(
        """
        UPDATE email_templates
        SET name = ?, description = ?, subject_template = ?, heading_template = ?,
            body_text = ?, cta_label = ?, accent_color = ?, footer_text = ?,
            is_default = ?, is_active = ?, updated_by = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            name,
            description,
            subject_tpl,
            heading_tpl,
            body_text,
            cta_label,
            accent,
            footer_text,
            is_default,
            is_active,
            user["id"],
            now,
            template_id,
        ),
    )
    row = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    # Gene - Dec 22, 2026: Capture structured Before/After field diffs on email template update
    field_changes = compute_field_changes(
        {
            "name": existing["name"],
            "description": existing["description"],
            "subject_template": existing["subject_template"],
            "heading_template": existing["heading_template"],
            "body_text": existing["body_text"],
            "cta_label": existing["cta_label"],
            "accent_color": existing["accent_color"],
            "footer_text": existing["footer_text"],
            "is_active": bool(existing["is_active"]),
            "is_default": bool(existing["is_default"]),
        },
        {
            "name": name,
            "description": description,
            "subject_template": subject_tpl,
            "heading_template": heading_tpl,
            "body_text": body_text,
            "cta_label": cta_label,
            "accent_color": accent,
            "footer_text": footer_text,
            "is_active": bool(is_active),
            "is_default": bool(is_default),
        },
        fields=(
            "name",
            "description",
            "subject_template",
            "heading_template",
            "body_text",
            "cta_label",
            "accent_color",
            "footer_text",
            "is_active",
            "is_default",
        ),
        labels={
            "subject_template": "Subject",
            "heading_template": "Heading",
            "body_text": "Body",
            "cta_label": "CTA Label",
            "accent_color": "Accent Color",
            "footer_text": "Footer",
            "is_active": "Active",
            "is_default": "Default",
        },
        long_text_fields={"body_text"},
    )
    log_audit(
        conn,
        action="email_template.update",
        entity_type="email_template",
        entity_id=template_id,
        target_label=name,
        summary=format_changes_summary(f"Updated email template '{name}' ({existing['template_key']})", field_changes),
        user=user,
        request=request,
        details={"template_key": existing["template_key"], "category": existing["category"], "changes": field_changes},
    )
    return _serialize_email_template(row)


@router.post("/{template_id}/reset")
def reset_email_template(
    template_id: int,
    request: Request,
    user=Depends(require_permission("email_templates.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Email template not found")
    if not existing["is_builtin"]:
        raise HTTPException(status_code=400, detail="Only built-in email templates can be reset to default")

    default_def = get_default_email_template_def(existing["template_key"])
    if not default_def:
        raise HTTPException(status_code=400, detail="Built-in default definition not found")

    now = utc_now_iso()
    conn.execute(
        """
        UPDATE email_templates
        SET name = ?, description = ?, subject_template = ?, heading_template = ?,
            body_text = ?, cta_label = ?, accent_color = ?, footer_text = ?,
            is_active = 1, updated_by = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            default_def["name"],
            default_def["description"],
            default_def["subject_template"],
            default_def["heading_template"],
            default_def["body_text"],
            default_def["cta_label"],
            default_def["accent_color"],
            default_def["footer_text"],
            user["id"],
            now,
            template_id,
        ),
    )
    row = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    log_audit(
        conn,
        action="email_template.reset",
        entity_type="email_template",
        entity_id=template_id,
        target_label=default_def["name"],
        summary=f"Reset built-in email template '{existing['template_key']}' to default",
        user=user,
        request=request,
        details={"template_key": existing["template_key"]},
    )
    return _serialize_email_template(row)


@router.post("/{template_id}/test-send")
def test_send_email_template(
    template_id: int,
    body: TestEmailRequest,
    request: Request,
    user=Depends(require_permission("email_templates.manage")),
    conn=Depends(get_db),
):
    email_send_limiter.check(request)
    to_email = (body.to_email or "").strip().lower()
    if not is_valid_email(to_email):
        raise HTTPException(status_code=400, detail="Enter a valid recipient email address.")

    row = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Email template not found")

    cfg = get_smtp_config(conn)
    if not cfg["ready"]:
        raise HTTPException(
            status_code=503,
            detail=get_email_unavailable_reason(cfg, "Save Email Settings first."),
        )

    # Gene - Dec, 17, 2026: Resolve preview base URL, sanitize headers, and report active provider/sender
    # rendered = render_email_template_preview(cfg, dict(row))
    # msg = EmailMessage()
    # msg["Subject"] = f"[Preview] {rendered['subject']}"[:200]
    # msg["From"] = formataddr((cfg["from_name"], cfg["from_email"]))
    # msg["To"] = to_email
    # if is_valid_email(cfg["support_email"]):
    #     msg["Reply-To"] = cfg["support_email"]
    rendered = render_email_template_preview(cfg, dict(row), base_url=resolve_public_base_url(request, cfg))
    msg = EmailMessage()
    msg["Subject"] = sanitize_email_header_value(f"[Preview] {rendered['subject']}", 200)
    msg["From"] = formataddr((sanitize_email_header_value(cfg["from_name"], 200), cfg["from_email"]))
    msg["To"] = to_email
    if is_valid_email(cfg["support_email"]):
        msg["Reply-To"] = sanitize_email_header_value(cfg["support_email"], 254)
    msg.set_content(rendered["plain"])
    msg.add_alternative(rendered["html"], subtype="html")
    preview_text = extract_plain_preview(msg, redact_tokens=True)
    sender_desc = f"{cfg['provider_label']} ({cfg['from_email']})" if cfg.get("from_email") else cfg["provider_label"]

    t0 = time.perf_counter()
    try:
        # result = send_smtp_messages(cfg, [msg], template_category=str(row["category"] or "test_email"))
        result = send_email_messages(cfg, [msg], template_category=str(row["category"] or "test_email"))
    except EmailDeliveryError as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        log_email_delivery(
            conn,
            template_key=row["template_key"],
            recipient_email=to_email,
            subject=msg["Subject"],
            status="failed",
            error_message=str(exc),
            # smtp_host=cfg["host"],
            # smtp_port=cfg["port"],
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=user,
            related_entity_type="email_template",
            related_entity_id=template_id,
            related_label=row["name"],
            body_preview=preview_text,
            duration_ms=duration_ms,
            request=request,
        )
        log_audit(
            conn,
            action="email_template.test_send",
            entity_type="email_template",
            entity_id=template_id,
            target_label=to_email,
            summary=f"Template test send failed for '{row['template_key']}' to {to_email}",
            user=user,
            status="failed",
            request=request,
            details={"template_key": row["template_key"], "error": str(exc)},
            commit=True,
        )
        # raise HTTPException(status_code=502, detail=f"Failed to send test email: {exc}")
        raise HTTPException(status_code=502, detail=f"Failed to send test email via {sender_desc}: {exc}")

    duration_ms = int((time.perf_counter() - t0) * 1000)
    if not result["sent_to"]:
        # err_msg = result["failed"][0]["error"] if result["failed"] else "SMTP server rejected recipient"
        err_msg = result["failed"][0]["error"] if result["failed"] else f"{cfg['provider_label']} rejected recipient"
        log_email_delivery(
            conn,
            template_key=row["template_key"],
            recipient_email=to_email,
            subject=msg["Subject"],
            status="failed",
            error_message=err_msg,
            # smtp_host=cfg["host"],
            # smtp_port=cfg["port"],
            smtp_host=cfg["delivery_host"],
            smtp_port=cfg["delivery_port"],
            from_email=cfg["from_email"],
            user=user,
            related_entity_type="email_template",
            related_entity_id=template_id,
            related_label=row["name"],
            body_preview=preview_text,
            duration_ms=duration_ms,
            request=request,
        )
        log_audit(
            conn,
            action="email_template.test_send",
            entity_type="email_template",
            entity_id=template_id,
            target_label=to_email,
            summary=f"Template test send rejected for '{row['template_key']}' to {to_email}",
            user=user,
            status="failed",
            request=request,
            details={"template_key": row["template_key"], "error": err_msg},
            commit=True,
        )
        # raise HTTPException(status_code=502, detail=f"Failed to send test email: {err_msg}")
        raise HTTPException(status_code=502, detail=f"Failed to send test email via {sender_desc}: {err_msg}")

    # Gene - Dec, 17, 2026: Store provider message ID on template test send logs
    tpl_msg_ids = result.get("message_ids") or {}
    log_email_delivery(
        conn,
        template_key=row["template_key"],
        recipient_email=to_email,
        subject=msg["Subject"],
        status="sent",
        # smtp_host=cfg["host"],
        # smtp_port=cfg["port"],
        smtp_host=cfg["delivery_host"],
        smtp_port=cfg["delivery_port"],
        from_email=cfg["from_email"],
        provider_message_id=tpl_msg_ids.get(to_email, ""),
        user=user,
        related_entity_type="email_template",
        related_entity_id=template_id,
        related_label=row["name"],
        body_preview=preview_text,
        duration_ms=duration_ms,
        request=request,
    )
    log_audit(
        conn,
        action="email_template.test_send",
        entity_type="email_template",
        entity_id=template_id,
        target_label=to_email,
        summary=f"Sent test preview of '{row['template_key']}' to {to_email}",
        user=user,
        request=request,
        details={"template_key": row["template_key"]},
    )
    # return {"ok": True, "sent_to": to_email}
    return {"ok": True, "sent_to": to_email, "provider": cfg["provider"], "from_email": cfg["from_email"]}


@router.delete("/{template_id}")
def delete_email_template(
    template_id: int,
    request: Request,
    user=Depends(require_permission("email_templates.manage")),
    conn=Depends(get_db),
):
    existing = conn.execute("SELECT * FROM email_templates WHERE id = ?", (template_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Email template not found")
    if existing["is_builtin"]:
        raise HTTPException(status_code=400, detail="Built-in email templates cannot be deleted; edit or reset them instead")

    conn.execute("DELETE FROM email_templates WHERE id = ?", (template_id,))
    log_audit(
        conn,
        action="email_template.delete",
        entity_type="email_template",
        entity_id=template_id,
        target_label=existing["name"],
        summary=f"Deleted custom email template '{existing['name']}' ({existing['template_key']})",
        user=user,
        request=request,
        details={"template_key": existing["template_key"]},
    )
    return {"ok": True}
