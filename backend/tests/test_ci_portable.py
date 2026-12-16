# Gene - Dec 16, 2026: CI-portable backend integration tests using in-memory synthetic .docx/.md/PNG fixtures
import io
import os
import zipfile
from docx import Document
from PIL import Image


def _login_admin(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _make_png_bytes(rgb: tuple[int, int, int]) -> bytes:
    """Create a small in-memory PNG image for synthetic document conversion tests."""
    buf = io.BytesIO()
    Image.new("RGB", (48, 32), color=rgb).save(buf, format="PNG")
    return buf.getvalue()


def _make_docx_bytes(title: str, sections: list[tuple[str, str]], images: list[bytes]) -> bytes:
    """Build a valid in-memory .docx document with headings, body text, pictures, and Figure N captions."""
    doc = Document()
    doc.add_heading(title, level=1)
    for heading, body in sections:
        doc.add_heading(heading, level=2)
        doc.add_paragraph(body)
    for idx, img_bytes in enumerate(images, start=1):
        doc.add_picture(io.BytesIO(img_bytes))
        doc.add_paragraph(f"Figure {idx}: Synthetic screen capture {idx}")
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def test_ci_docx_conversion_headings_and_sha256_image_dedup(isolated_env):
    client, data_dir = isolated_env
    _login_admin(client)

    shared_img = _make_png_bytes((10, 143, 92))
    unique_img_a = _make_png_bytes((37, 99, 235))
    unique_img_b = _make_png_bytes((217, 119, 6))

    user_docx = _make_docx_bytes(
        "Job Scheduler Date Range User Guide",
        [
            ("Overview", "Configure start and end dates in the Job Scheduler toolbar."),
            ("Step 1: Select Date Range", "Choose a date preset or enter custom dates."),
            ("Troubleshooting", "Refresh the grid if bookings do not appear immediately."),
        ],
        [shared_img, unique_img_a],
    )
    dev_docx = _make_docx_bytes(
        "Developer Docs - Scheduler DateFr and To Auto-Adjustment",
        [
            ("Architecture", "Internal date normalization for Magic xpa scheduler filters."),
            ("SQL Filter Rules", "Applies inclusive date boundaries on dispatch queries."),
        ],
        [shared_img, unique_img_b],
    )

    resp = client.post(
        "/api/v1/imports/upload",
        files=[
            (
                "files",
                (
                    "Job Scheduler Date Range User Guide.docx",
                    user_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ),
            (
                "files",
                (
                    "Developer Docs - Scheduler DateFr and To Auto-Adjustment.docx",
                    dev_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ),
        ],
        data={"batch_name": "CI Synthetic Pair", "fallback_year": "2026"},
    )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["processed_files"] == 2
    assert payload["failed_files"] == 0

    items = payload["items"]
    assert items[0]["image_count"] >= 1
    assert items[1]["image_count"] >= 1

    art_id = items[0]["article_id"]
    art = client.get(f"/api/v1/articles/{art_id}?track_view=false").json()
    assert len(art["toc"]) >= 3, f"Expected headings in TOC, got: {art['toc']}"
    assert "/media/" in art["content_md"]
    assert "Figure 1:" in art["content_md"]

    # Gene - Dec 16, 2026: Shared PNG across both docs must deduplicate to fewer stored files than total refs
    total_refs = items[0]["image_count"] + items[1]["image_count"]
    media_files = list((data_dir / "media").glob("*"))
    assert 1 <= len(media_files) < total_refs


def test_ci_markdown_mermaid_and_duplicate_cluster_detection(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    md_bytes = (
        "# MyFlo Dashboard Studio User Manual\n\n"
        "## Overview\n\n"
        "Interactive KPI dashboards and custom reports.\n\n"
        "## Data Flow\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        "  A[Source] --> B[Dashboard]\n"
        "```\n\n"
        "## Filtering\n\n"
        "Use column filters to narrow results.\n"
    ).encode("utf-8")

    v1_docx = _make_docx_bytes(
        "myFLO FTP Automation Setup Guide",
        [
            ("Prerequisites", "Verify static IP allowlist and FTP credentials."),
            ("Scheduled Task", "Configure automated nightly batch upload."),
        ],
        [],
    )
    orig_docx = _make_docx_bytes(
        "myFLO FTP Automation Setup Guide",
        [
            ("Prerequisites", "Verify static IP allowlist and FTP credentials."),
            ("Scheduled Task", "Configure automated nightly batch upload with retry."),
        ],
        [],
    )

    resp = client.post(
        "/api/v1/imports/upload",
        files=[
            ("files", ("MyFlo_Dashboard_Studio_User_Manual.md", md_bytes, "text/markdown")),
            (
                "files",
                (
                    "myFLO_FTP_Automation_Setup_GuideV1.docx",
                    v1_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ),
            (
                "files",
                (
                    "myFLO_FTP_Automation_Setup_Guide_Orig.docx",
                    orig_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            ),
        ],
        data={"batch_name": "CI MD + Variants"},
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) == 3

    md_art = client.get(f"/api/v1/articles/{items[0]['article_id']}").json()
    assert 'class="mermaid"' in md_art["content_html"]
    assert len(md_art["toc"]) >= 2

    # Gene - Dec 16, 2026: Verify V1 and Orig variants group into the same cluster with high similarity
    assert items[1]["cluster_key"] == items[2]["cluster_key"]
    assert items[2]["similarity_score"] >= 0.7


def test_ci_triage_publish_revision_rollback_docx_export_and_feedback(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    sample_docx = _make_docx_bytes(
        "Customer Dispatch Quick Guide",
        [
            ("Overview", "Create and assign field jobs quickly."),
            ("Step 1: Open Dispatch", "Select a technician row on the board."),
        ],
        [_make_png_bytes((22, 163, 74))],
    )

    up_resp = client.post(
        "/api/v1/imports/upload",
        files=[
            (
                "files",
                (
                    "Customer Dispatch Quick Guide.docx",
                    sample_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            )
        ],
    )
    assert up_resp.status_code == 200, up_resp.text
    aid = up_resp.json()["items"][0]["article_id"]

    pub = client.post(
        "/api/v1/imports/triage/bulk-action",
        json={"article_ids": [aid], "action": "publish"},
    )
    assert pub.status_code == 200

    orig_md = client.get(f"/api/v1/articles/{aid}").json()["content_md"]
    upd = client.patch(
        f"/api/v1/articles/{aid}",
        json={"content_md": orig_md + "\n\n## Added FAQ\n\nNew section.", "change_note": "Added FAQ"},
    )
    assert upd.status_code == 200
    assert "Added FAQ" in upd.json()["content_md"]

    revs = client.get(f"/api/v1/articles/{aid}/revisions").json()["items"]
    assert len(revs) >= 2
    rev1_id = next(r["id"] for r in revs if r["revision_number"] == 1)

    rb = client.post(f"/api/v1/articles/{aid}/revisions/{rev1_id}/rollback")
    assert rb.status_code == 200
    assert "Added FAQ" not in rb.json()["content_md"]

    docx_resp = client.get(f"/api/v1/articles/{aid}/export/docx")
    assert docx_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(docx_resp.content)) as zf:
        assert "word/document.xml" in zf.namelist()
        assert any(n.startswith("word/header") for n in zf.namelist())
        assert any(n.startswith("word/media/") for n in zf.namelist())

    print_resp = client.get(f"/api/v1/articles/{aid}/export/print?autoprint=1")
    assert print_resp.status_code == 200
    assert "text/html" in print_resp.headers.get("content-type", "")
    assert "window.print()" in print_resp.text

    fb = client.post(
        f"/api/v1/articles/{aid}/feedback",
        json={"rating": 5, "helpful": True, "comment": "Very clear!", "screen_key": "JOBSCHEDULER"},
    )
    assert fb.status_code == 201
    analytics = client.get("/api/v1/studio/analytics").json()
    assert analytics["feedback"]["total"] >= 1
    assert analytics["feedback"]["avg_rating"] == 5.0
