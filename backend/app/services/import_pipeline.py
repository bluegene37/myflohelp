# Gene - Dec 12, 2026: Shared single/bulk document ingestion pipeline into Triage Queue
import io
import json
import os
import re
import sqlite3
import zipfile
from typing import Any, Callable
from ..config import get_settings
from ..database import save_article_content_and_sync, utc_now_iso
from ..markdown_utils import slugify
from .converter_docx import convert_docx_bytes
from .converter_other import (
    convert_html_bytes,
    convert_markdown_bytes,
    convert_pdf_bytes,
)
from .dedup_analyzer import (
    classify_document,
    extract_source_year,
    find_most_similar_article,
    is_sent_copy,
    normalize_cluster_key,
)

SUPPORTED_EXTENSIONS = {".docx", ".md", ".markdown", ".pdf", ".html", ".htm", ".txt"}
# Gene - Dec, 17, 2026: Limits against ZIP bombs during bulk archive uploads
MAX_ZIP_FILES = 500
MAX_ZIP_ENTRY_BYTES = 50 * 1024 * 1024
MAX_ZIP_TOTAL_BYTES = 200 * 1024 * 1024
# Gene - Dec, 25, 2026: verify binary and text file signatures before parser libraries touch uploads
_ZIP_MAGIC_PREFIXES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
_TEXT_EXTENSIONS = {".md", ".markdown", ".txt", ".html", ".htm"}


def validate_document_magic(filename: str, raw_bytes: bytes) -> None:
    """Check that raw file bytes match the expected signature for the declared extension."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in (".zip", ".docx"):
        if not raw_bytes or raw_bytes[:4] not in _ZIP_MAGIC_PREFIXES:
            raise ValueError(f"Invalid file signature for '{os.path.basename(filename)}': expected a valid {ext} archive.")
    elif ext == ".pdf":
        head = raw_bytes[:1024].lstrip(b"\xef\xbb\xbf \t\r\n")
        if not head.startswith(b"%PDF-"):
            raise ValueError(f"Invalid file signature for '{os.path.basename(filename)}': expected a valid PDF header.")
    elif ext in _TEXT_EXTENSIONS:
        if b"\x00" in raw_bytes[:4096]:
            raise ValueError(f"Invalid text document '{os.path.basename(filename)}': binary content detected.")


def _unique_slug(conn: sqlite3.Connection, base_title: str) -> str:
    base = slugify(base_title)[:80]
    candidate = base
    idx = 2
    while conn.execute("SELECT 1 FROM articles WHERE slug = ?", (candidate,)).fetchone():
        candidate = f"{base}-{idx}"
        idx += 1
    return candidate


def _store_original_archive_file(raw_bytes: bytes, batch_id: int, rel_path: str) -> str:
    """Copy source upload into data/originals/<batch_id>/ safely (relative path stored)."""
    settings = get_settings()
    safe_name = re.sub(r"[^a-zA-Z0-9._\-/]", "_", rel_path.replace("\\", "/")).lstrip("/")
    if not safe_name:
        safe_name = "upload.bin"
    dest = (settings.originals_dir / f"batch_{batch_id}" / safe_name).resolve()
    # Gene - Dec 12, 2026: Prevent path traversal outside data/originals
    # Gene - Dec, 17, 2026: Use is_relative_to instead of string prefix check
    # if not str(dest).startswith(str(settings.originals_dir.resolve())):
    if not dest.is_relative_to(settings.originals_dir.resolve()):
        dest = settings.originals_dir / f"batch_{batch_id}" / os.path.basename(safe_name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw_bytes)
    return os.path.relpath(dest, settings.data_dir).replace("\\", "/")


def expand_uploaded_files(
    files_payload: list[tuple[str, bytes]],
    *,
    collect_zip_errors: list[tuple[str, str]] | None = None,
) -> list[tuple[str, bytes]]:
    """Expand any .zip files into supported individual documents with relative paths."""
    expanded: list[tuple[str, bytes]] = []
    for rel_name, raw_bytes in files_payload:
        low = rel_name.lower()
        if low.endswith(".zip"):
            # Gene - Dec, 25, 2026: verify ZIP signature before opening archive
            validate_document_magic(rel_name, raw_bytes)
            # Gene - Dec, 17, 2026: Cap ZIP entry count, entry bytes, and total uncompressed bytes
            try:
                with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                    zip_count = 0
                    zip_total = 0
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        inner_name = info.filename
                        if os.path.basename(inner_name).startswith("~$"):
                            continue
                        ext = os.path.splitext(inner_name)[1].lower()
                        if ext not in SUPPORTED_EXTENSIONS:
                            continue
                        zip_count += 1
                        if zip_count > MAX_ZIP_FILES:
                            raise ValueError("ZIP archive exceeds maximum file count limit.")
                        if info.file_size > MAX_ZIP_ENTRY_BYTES:
                            raise ValueError("A file inside the ZIP exceeds the size limit.")
                        with zf.open(info) as zfh:
                            chunk = zfh.read(MAX_ZIP_ENTRY_BYTES + 1)
                        if len(chunk) > MAX_ZIP_ENTRY_BYTES:
                            raise ValueError("A file inside the ZIP exceeds the size limit.")
                        zip_total += len(chunk)
                        if zip_total > MAX_ZIP_TOTAL_BYTES:
                            raise ValueError("ZIP archive uncompressed contents exceed the size limit.")
                        # Gene - Dec, 25, 2026: check magic bytes for extracted documents inside ZIPs
                        # Gene - Dec 26, 2026: Record individual bad ZIP entries as failed items instead of aborting the whole archive when collect_zip_errors is provided
                        try:
                            validate_document_magic(inner_name, chunk)
                        except ValueError as exc:
                            if collect_zip_errors is not None:
                                collect_zip_errors.append((inner_name, str(exc)))
                                continue
                            raise
                        expanded.append((inner_name, chunk))
            except zipfile.BadZipFile:
                raise ValueError(f"Invalid ZIP archive '{os.path.basename(rel_name)}'.")
        else:
            if os.path.basename(rel_name).startswith("~$"):
                continue
            ext = os.path.splitext(rel_name)[1].lower()
            if ext in SUPPORTED_EXTENSIONS:
                validate_document_magic(rel_name, raw_bytes)
                expanded.append((rel_name, raw_bytes))
    return expanded


def ingest_files_into_triage(
    conn: sqlite3.Connection,
    files_payload: list[tuple[str, bytes]],
    batch_name: str,
    source_type: str,
    user_id: int | None,
    fallback_year: int | None = None,
    skip_image_hashes: set[str] | None = None,
    allowed_audiences: list[str] | None = None,
    progress_callback: Callable[[int, str, str], None] | None = None,
) -> dict[str, Any]:
    """
    Convert a list of (relative_path, raw_bytes) files into Triage Queue articles,
    detecting duplicate clusters and storing deduplicated screenshots.
    """
    now = utc_now_iso()
    zip_entry_errors: list[tuple[str, str]] = []
    expanded = expand_uploaded_files(files_payload, collect_zip_errors=zip_entry_errors)
    total_entries = len(expanded) + len(zip_entry_errors)

    cur = conn.execute(
        """
        INSERT INTO import_batches (name, source_type, total_files, processed_files, failed_files, created_by, created_at)
        VALUES (?, ?, ?, 0, 0, ?, ?)
        """,
        (batch_name, source_type, total_entries, user_id, now),
    )
    batch_id = cur.lastrowid

    processed = 0
    failed = 0
    created_items: list[dict[str, Any]] = []

    for err_rel, err_msg in zip_entry_errors:
        failed += 1
        fname = os.path.basename(err_rel)
        conn.execute(
            """
            INSERT INTO import_items (
                batch_id, original_filename, relative_path, source_year, is_sent_copy,
                cluster_key, status, error_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'failed', ?, ?)
            """,
            (
                batch_id,
                fname,
                err_rel.replace("\\", "/"),
                extract_source_year(err_rel, fallback_year=fallback_year),
                1 if is_sent_copy(err_rel) else 0,
                normalize_cluster_key(err_rel),
                err_msg[:500],
                now,
            ),
        )

    # Cache category slug -> id map
    cat_rows = conn.execute("SELECT id, slug FROM categories").fetchall()
    cat_map = {r["slug"]: r["id"] for r in cat_rows}
    allowed_set = set(allowed_audiences) if allowed_audiences else None

    for idx, (rel_path, raw_bytes) in enumerate(expanded, start=1):
        fname = os.path.basename(rel_path)
        ext = os.path.splitext(fname)[1].lower()
        src_year = extract_source_year(rel_path, fallback_year=fallback_year)
        sent_flag = 1 if is_sent_copy(rel_path) else 0
        cluster_key = normalize_cluster_key(rel_path)
        if progress_callback is not None:
            pct = min(95, 10 + int((idx / max(1, len(expanded))) * 85))
            progress_callback(pct, "importing", f"Importing {idx}/{len(expanded)}: {fname}")

        try:
            if ext == ".docx":
                parsed = convert_docx_bytes(conn, raw_bytes, fname)
            elif ext in (".md", ".markdown", ".txt"):
                parsed = convert_markdown_bytes(raw_bytes, fname)
            elif ext == ".pdf":
                parsed = convert_pdf_bytes(conn, raw_bytes, fname, skip_image_hashes=skip_image_hashes)
            elif ext in (".html", ".htm"):
                parsed = convert_html_bytes(raw_bytes, fname)
            else:
                raise ValueError(f"Unsupported extension: {ext}")

            # Gene - Dec 15, 2026: Fall back to parsed PDF Page 1 year when folder path has no year
            if not src_year and parsed.get("source_year"):
                src_year = parsed["source_year"]

            title = parsed["title"]
            summary = parsed["summary"]
            content_md = parsed["content_md"]
            image_count = parsed["image_count"]

            clf = classify_document(fname, rel_path, content_md)
            sug_aud = clf["suggested_audience"]
            # Gene - Dec 26, 2026: Clamp suggested audience to caller's allowed audiences so support uploads stay visible in their Triage queue
            if allowed_set is not None and sug_aud not in allowed_set:
                sug_aud = "internal" if "internal" in allowed_set else "public"
            sug_type = clf["suggested_doc_type"]
            sug_cat_slug = clf["suggested_category_slug"]
            cat_id = cat_map.get(sug_cat_slug) or cat_map.get("getting-started")

            similar_id, sim_score = find_most_similar_article(
                conn, title, cluster_key, content_md
            )
            stored_orig = _store_original_archive_file(raw_bytes, batch_id, rel_path)
            slug = _unique_slug(conn, title)

            tags = list({sug_cat_slug.split("-")[0], *( [str(src_year)] if src_year else [] )})
            art_cur = conn.execute(
                """
                INSERT INTO articles (
                    slug, title, summary, category_id, audience, doc_type, status,
                    content_md, tags_json, version_label, source_year, source_path,
                    author_id, updated_by_id, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'triage', ?, ?, '1.0', ?, ?, ?, ?, ?, ?)
                """,
                (
                    slug,
                    title,
                    summary,
                    cat_id,
                    sug_aud,
                    sug_type,
                    content_md,
                    json.dumps(tags),
                    src_year,
                    stored_orig,
                    user_id,
                    user_id,
                    now,
                    now,
                ),
            )
            article_id = art_cur.lastrowid
            save_article_content_and_sync(conn, article_id, content_md)

            conn.execute(
                """
                INSERT INTO article_revisions (
                    article_id, revision_number, title, content_md,
                    change_note, change_source, created_by, created_at
                ) VALUES (?, 1, ?, ?, ?, 'import', ?, ?)
                """,
                (article_id, title, content_md, f"Imported from {rel_path}", user_id, now),
            )

            item_cur = conn.execute(
                """
                INSERT INTO import_items (
                    batch_id, original_filename, relative_path, source_year, is_sent_copy,
                    suggested_audience, suggested_category_slug, suggested_doc_type,
                    cluster_key, similarity_score, similar_article_id, status,
                    error_message, article_id, image_count, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'imported', '', ?, ?, ?)
                """,
                (
                    batch_id,
                    fname,
                    rel_path.replace("\\", "/"),
                    src_year,
                    sent_flag,
                    sug_aud,
                    sug_cat_slug,
                    sug_type,
                    cluster_key,
                    sim_score,
                    similar_id,
                    article_id,
                    image_count,
                    now,
                ),
            )
            processed += 1
            created_items.append(
                {
                    "import_item_id": item_cur.lastrowid,
                    "article_id": article_id,
                    "slug": slug,
                    "title": title,
                    "cluster_key": cluster_key,
                    "similarity_score": sim_score,
                    "similar_article_id": similar_id,
                    "image_count": image_count,
                    "source_year": src_year,
                    "suggested_audience": sug_aud,
                }
            )
        except Exception as exc:
            failed += 1
            conn.execute(
                """
                INSERT INTO import_items (
                    batch_id, original_filename, relative_path, source_year, is_sent_copy,
                    cluster_key, status, error_message, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'failed', ?, ?)
                """,
                (batch_id, fname, rel_path.replace("\\", "/"), src_year, sent_flag, cluster_key, str(exc)[:500], now),
            )

    conn.execute(
        "UPDATE import_batches SET processed_files = ?, failed_files = ? WHERE id = ?",
        (processed, failed, batch_id),
    )
    return {
        "batch_id": batch_id,
        "name": batch_name,
        "total_files": total_entries,
        "processed_files": processed,
        "failed_files": failed,
        "items": created_items,
    }
