# Gene - Dec, 25, 2026: Weak ETag generator and RFC 9110 If-None-Match 304 helper
import hashlib
import json
from typing import Any
from fastapi import Request, Response


def build_weak_etag(*parts: Any) -> str:
    """Build a weak ETag token from one or more deterministic values or JSON-serializable objects."""
    hasher = hashlib.sha256()
    for part in parts:
        if isinstance(part, (dict, list, tuple)):
            raw = json.dumps(part, sort_keys=True, separators=(",", ":"), default=str)
        else:
            raw = str(part)
        hasher.update(raw.encode("utf-8"))
        hasher.update(b"\x1f")
    return f'W/"{hasher.hexdigest()[:20]}"'


def _strip_weak_prefix(tag: str) -> str:
    cleaned = tag.strip()
    if cleaned.startswith(("W/", "w/")):
        return cleaned[2:].strip()
    return cleaned


def if_none_match_matches(header_value: str | None, etag: str) -> bool:
    """Check whether an If-None-Match header matches etag using weak comparison."""
    if not header_value:
        return False
    target = _strip_weak_prefix(etag)
    for token in header_value.split(","):
        cleaned = token.strip()
        if not cleaned:
            continue
        if cleaned == "*" or _strip_weak_prefix(cleaned) == target:
            return True
    return False


def check_not_modified(
    request: Request,
    response: Response,
    etag: str,
    *,
    vary: str = "Cookie, Authorization",
    cache_control: str = "private, no-cache",
) -> Response | None:
    """Attach ETag/Vary/Cache-Control headers and return 304 Not Modified when If-None-Match matches."""
    response.headers["ETag"] = etag
    response.headers["Vary"] = vary
    response.headers["Cache-Control"] = cache_control
    if if_none_match_matches(request.headers.get("if-none-match"), etag):
        return Response(
            status_code=304,
            headers={
                "ETag": etag,
                "Vary": vary,
                "Cache-Control": cache_control,
            },
        )
    return None
