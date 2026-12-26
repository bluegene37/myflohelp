# Gene - Dec 12, 2026: Branded Word (.docx) and PDF export endpoints
from collections import OrderedDict
import threading
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, Response
from ..auth import can_view_article, get_current_user_optional
from ..database import get_db, promote_due_scheduled_articles
from ..rate_limit import pdf_export_limiter
from ..services.exporter_docx import export_article_to_docx_bytes
from ..services.exporter_pdf import build_branded_print_html, export_article_to_pdf_bytes
from .articles import resolve_article_with_redirect, serialize_article

router = APIRouter(prefix="/api/v1/articles", tags=["exports"])

# Gene - Dec 26, 2026: Cap concurrent headless Chromium spawns and cache rendered exports by article edit_version
_PDF_SEMAPHORE = threading.BoundedSemaphore(2)
_EXPORT_CACHE_LOCK = threading.Lock()
_EXPORT_CACHE: OrderedDict[tuple, bytes] = OrderedDict()
_EXPORT_CACHE_MAX = 24


def _cache_get(key: tuple) -> bytes | None:
    with _EXPORT_CACHE_LOCK:
        val = _EXPORT_CACHE.get(key)
        if val is not None:
            _EXPORT_CACHE.move_to_end(key)
        return val


def _cache_put(key: tuple, data: bytes) -> None:
    if len(data) > 15 * 1024 * 1024:
        return
    with _EXPORT_CACHE_LOCK:
        _EXPORT_CACHE[key] = data
        _EXPORT_CACHE.move_to_end(key)
        while len(_EXPORT_CACHE) > _EXPORT_CACHE_MAX:
            _EXPORT_CACHE.popitem(last=False)


def _load_authorized_article(slug_or_id: str, user, conn):
    promote_due_scheduled_articles(conn)
    row, _ = resolve_article_with_redirect(conn, slug_or_id)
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
    cache_key = ("docx", article["id"], article.get("edit_version", 1), article.get("updated_at", ""))
    data = _cache_get(cache_key)
    if data is None:
        data = export_article_to_docx_bytes(article)
        _cache_put(cache_key, data)
    filename = f"{article['slug']}.docx"
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{slug_or_id}/export/pdf")
def export_pdf(slug_or_id: str, request: Request, user=Depends(get_current_user_optional), conn=Depends(get_db)):
    # Gene - Dec 26, 2026: Rate-limit and bound headless browser PDF renders with version-keyed caching
    pdf_export_limiter.check(request)
    article = _load_authorized_article(slug_or_id, user, conn)
    support_email, support_phone = _load_support_contact(conn)
    cache_key = (
        "pdf",
        article["id"],
        article.get("edit_version", 1),
        article.get("updated_at", ""),
        support_email,
        support_phone,
    )
    data = _cache_get(cache_key)
    if data is None:
        acquired = _PDF_SEMAPHORE.acquire(timeout=15)
        if not acquired:
            raise HTTPException(status_code=503, detail="PDF export is busy. Please retry in a few seconds.")
        try:
            data = export_article_to_pdf_bytes(
                article,
                support_email=support_email,
                support_phone=support_phone,
            )
            _cache_put(cache_key, data)
        except RuntimeError as exc:
            raise HTTPException(status_code=501, detail=str(exc))
        finally:
            _PDF_SEMAPHORE.release()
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
