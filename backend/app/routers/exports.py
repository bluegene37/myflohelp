# Gene - Dec 12, 2026: Branded Word (.docx) and PDF export endpoints
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, Response
from ..auth import can_view_article, get_current_user_optional
from ..database import get_db
from ..services.exporter_docx import export_article_to_docx_bytes
from ..services.exporter_pdf import build_branded_print_html, export_article_to_pdf_bytes
from .articles import get_article_row, serialize_article

router = APIRouter(prefix="/api/v1/articles", tags=["exports"])


def _load_authorized_article(slug_or_id: str, user, conn):
    row = get_article_row(conn, slug_or_id)
    if not row:
        raise HTTPException(status_code=404, detail="Article not found")
    if not can_view_article(user, row):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN if user else status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to export this document",
        )
    return serialize_article(conn, row, user, include_content=True)


# Gene - Dec, 25, 2026: read support contact info from app_settings for branded print/PDF footers
def _load_support_contact(conn) -> tuple[str, str]:
    rows = conn.execute(
        "SELECT key, value FROM app_settings WHERE key IN ('support_email', 'support_phone')"
    ).fetchall()
    kv = {r["key"]: (r["value"] or "").strip() for r in rows}
    return (
        kv.get("support_email") or "support@myflo.com.au",
        kv.get("support_phone") or "02 9146 6210",
    )


@router.get("/{slug_or_id}/export/docx")
def export_docx(slug_or_id: str, user=Depends(get_current_user_optional), conn=Depends(get_db)):
    article = _load_authorized_article(slug_or_id, user, conn)
    data = export_article_to_docx_bytes(article)
    filename = f"{article['slug']}.docx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{slug_or_id}/export/pdf")
def export_pdf(slug_or_id: str, user=Depends(get_current_user_optional), conn=Depends(get_db)):
    article = _load_authorized_article(slug_or_id, user, conn)
    support_email, support_phone = _load_support_contact(conn)
    try:
        # data = export_article_to_pdf_bytes(article)
        # Gene - Dec, 25, 2026: pass DB support contact info to PDF footer
        data = export_article_to_pdf_bytes(
            article,
            support_email=support_email,
            support_phone=support_phone,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=501, detail=str(exc))
    filename = f"{article['slug']}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# Gene - Dec 14, 2026: Print-ready HTML fallback for serverless environments without headless Chromium
@router.get("/{slug_or_id}/export/print")
def export_print_html(
    slug_or_id: str,
    autoprint: bool = False,
    user=Depends(get_current_user_optional),
    conn=Depends(get_db),
):
    article = _load_authorized_article(slug_or_id, user, conn)
    support_email, support_phone = _load_support_contact(conn)
    # return HTMLResponse(content=build_branded_print_html(article, autoprint=autoprint))
    # Gene - Dec, 25, 2026: pass DB support contact info to print footer
    return HTMLResponse(
        content=build_branded_print_html(
            article,
            autoprint=autoprint,
            support_email=support_email,
            support_phone=support_phone,
        )
    )
