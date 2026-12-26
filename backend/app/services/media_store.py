# Gene - Dec 12, 2026: SHA-256 deduplicated image storage and Pillow optimization
import hashlib
import io
import logging
import sqlite3
from PIL import Image, ImageOps
from ..config import get_settings
from ..database import utc_now_iso

MAX_IMAGE_WIDTH = 1600
# Gene - Dec 26, 2026: Bound Pillow pixel count to prevent decompression bombs on uploaded or embedded images
Image.MAX_IMAGE_PIXELS = 40_000_000
_logger = logging.getLogger(__name__)


def save_image_bytes(
    conn: sqlite3.Connection,
    raw_bytes: bytes,
    original_name: str = "image.png",
    # alt_text: str = "",
    # ) -> str:
    # Gene - Dec, 19, 2026: save optional category and backfill uncategorized duplicates
    alt_text: str = "",
    category_id: int | None = None,
) -> str:
    """
    Deduplicate image by raw SHA-256, resize/optimize via Pillow, store under data/media/,
    and return portable relative URL (/media/<sha256>.<ext>).
    """
    if not raw_bytes:
        return ""

    digest = hashlib.sha256(raw_bytes).hexdigest()
    # existing = conn.execute(
    #     "SELECT storage_path FROM media_assets WHERE sha256 = ?",
    #     (digest,),
    # ).fetchone()
    # if existing:
    #     return f"/media/{existing['storage_path']}"
    existing = conn.execute(
        "SELECT id, storage_path, category_id FROM media_assets WHERE sha256 = ?",
        (digest,),
    ).fetchone()
    if existing:
        if category_id is not None and existing["category_id"] is None:
            conn.execute(
                "UPDATE media_assets SET category_id = ? WHERE id = ?",
                (category_id, existing["id"]),
            )
        return f"/media/{existing['storage_path']}"

    settings = get_settings()
    settings.ensure_directories()

    ext = "webp"
    mime_type = "image/webp"
    width = 0
    height = 0
    out_bytes = raw_bytes

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img = ImageOps.exif_transpose(img)
            width, height = img.size
            if width > MAX_IMAGE_WIDTH:
                ratio = MAX_IMAGE_WIDTH / float(width)
                new_h = max(1, int(round(height * ratio)))
                img = img.resize((MAX_IMAGE_WIDTH, new_h), Image.Resampling.LANCZOS)
                width, height = img.size

            has_alpha = img.mode in ("RGBA", "LA") or (
                img.mode == "P" and "transparency" in img.info
            )
            buf = io.BytesIO()
            # Gene - Dec 12, 2026: Keep tiny/transparent UI icons as lossless PNG; save screenshots as WebP
            if has_alpha and width <= 256 and height <= 256:
                img.convert("RGBA").save(buf, format="PNG", optimize=True)
                ext = "png"
                mime_type = "image/png"
            else:
                target = img.convert("RGBA") if has_alpha else img.convert("RGB")
                # Gene - Dec 12, 2026: Use method=0 for fast bulk import WebP encoding with crisp UI legibility
                target.save(buf, format="WEBP", quality=82, method=0)
                ext = "webp"
                mime_type = "image/webp"
            out_bytes = buf.getvalue()
    except Exception as exc:
        # Gene - Dec 26, 2026: Log Pillow decode failures and refuse unsafe SVG/HTML payloads in fallback path
        _logger.warning("Pillow failed decoding image '%s': %s", original_name, exc)
        head_low = raw_bytes[:512].lstrip().lower()
        if head_low.startswith((b"<svg", b"<!doctype", b"<html", b"<script")) or b"<svg" in head_low:
            raise ValueError("Unsafe SVG or HTML payload rejected by media store")
        # Gene - Dec 12, 2026: Fall back to original extension if Pillow cannot decode image format (e.g., EMF)
        low_name = (original_name or "").lower()
        for candidate, m in (
            (".png", "image/png"),
            (".jpg", "image/jpeg"),
            (".jpeg", "image/jpeg"),
            (".gif", "image/gif"),
            (".webp", "image/webp"),
        ):
            if low_name.endswith(candidate):
                ext = candidate.lstrip(".")
                mime_type = m
                break
        else:
            ext = "bin"
            mime_type = "application/octet-stream"

    rel_filename = f"{digest}.{ext}"
    dest_path = settings.media_dir / rel_filename
    if not dest_path.exists():
        dest_path.write_bytes(out_bytes)

    # conn.execute(
    #     """
    #     INSERT OR IGNORE INTO media_assets
    #         (sha256, filename, mime_type, width, height, size_bytes, storage_path, alt_text, created_at)
    #     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    #     """,
    #     (
    #         digest,
    #         original_name or rel_filename,
    #         mime_type,
    #         width,
    #         height,
    #         len(out_bytes),
    #         rel_filename,
    #         alt_text or "",
    #         utc_now_iso(),
    #     ),
    # )
    conn.execute(
        """
        INSERT OR IGNORE INTO media_assets
            (sha256, filename, mime_type, width, height, size_bytes, storage_path, alt_text, category_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            digest,
            original_name or rel_filename,
            mime_type,
            width,
            height,
            len(out_bytes),
            rel_filename,
            alt_text or "",
            category_id,
            utc_now_iso(),
        ),
    )
    return f"/media/{rel_filename}"
