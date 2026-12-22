# Gene - Dec 12, 2026: Comprehensive backend tests covering auth/RBAC, real .docx/.md conversion, deduplication, FTS5 search, exports, and Chips context API
import io
import os
from pathlib import Path
import zipfile
import pytest

DOC_HELPS_ROOT = Path(r"C:\Users\developer1\Documents\Documentation\DocumentHelps")
MD_MANUAL_PATH = Path(r"C:\Users\developer1\Documents\Documentation\MyFlo_Dashboard_Studio_User_Manual.md")

# Gene - Dec 16, 2026: Skip local workstation document fixture tests when running in CI without developer docs
_HAS_LOCAL_DOC_FIXTURES = (
    (DOC_HELPS_ROOT / "2026" / "11 Nov" / "Job Scheduler Date Range User Guide.docx").exists()
    and (DOC_HELPS_ROOT / "2026" / "11 Nov" / "Developer Docs - Scheduler DateFr and To Auto-Adjustment.docx").exists()
    and (DOC_HELPS_ROOT / "2026" / "3 Mar" / "myFLO_FTP_Automation_Setup_GuideV1.docx").exists()
    and (DOC_HELPS_ROOT / "2026" / "3 Mar" / "myFLO_FTP_Automation_Setup_Guide_Orig.docx").exists()
    and MD_MANUAL_PATH.exists()
)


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


# Gene - Dec 22, 2026: Verify health endpoint and confirm AI endpoints were removed
def test_health_and_removed_ai_endpoints(isolated_env):
    client, _ = isolated_env
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    ai = client.get("/api/v1/ai/status")
    assert ai.status_code == 404


def test_auth_rbac_and_strict_audience_isolation(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Create a public guide and a developer-only guide
    r_pub = client.post(
        "/api/v1/articles",
        json={
            "title": "Customer Scheduler Guide",
            "summary": "Public customer steps",
            "audience": "public",
            "doc_type": "user_guide",
            "status": "published",
            "content_md": "## Overview\n\nPublic scheduler guide for customers.",
            "screen_keys": [{"screen_key": "JOBSCHEDULER", "legacy_doc_id": "46159", "is_primary": True}],
        },
    )
    assert r_pub.status_code == 201
    pub_slug = r_pub.json()["slug"]

    r_dev = client.post(
        "/api/v1/articles",
        json={
            "title": "Internal Magic xpa SQL Setup",
            "summary": "Developer only secret schema notes",
            "audience": "developer",
            "doc_type": "dev_doc",
            "status": "published",
            "content_md": "## Secret Endpoint\n\nInternal SQL query details.",
            "screen_keys": [{"screen_key": "DEVSECRET", "legacy_doc_id": "", "is_primary": True}],
        },
    )
    assert r_dev.status_code == 201
    dev_slug = r_dev.json()["slug"]

    # Logout to test anonymous visitor isolation
    client.post("/api/v1/auth/logout")

    # Public article accessible; developer article blocked (401/403)
    assert client.get(f"/api/v1/articles/{pub_slug}").status_code == 200
    assert client.get(f"/api/v1/articles/{dev_slug}").status_code in (401, 403)
    assert client.get(f"/api/v1/articles/{dev_slug}/export/docx").status_code in (401, 403)

    # FTS5 search & MiniSearch index exclude developer doc for anonymous callers
    sr = client.get("/api/v1/search?q=Secret")
    assert sr.status_code == 200
    assert all(i["slug"] != dev_slug for i in sr.json()["items"])

    idx = client.get("/api/v1/search/index")
    assert all(i["slug"] != dev_slug for i in idx.json()["items"])

    # Context API honors screen key for public, hides developer
    ctx_pub = client.get("/api/v1/context?screen=JOBSCHEDULER")
    assert ctx_pub.status_code == 200
    assert ctx_pub.json()["primaryArticle"]["slug"] == pub_slug

    ctx_legacy = client.get("/api/v1/context?legacyDocId=46159")
    assert ctx_legacy.status_code == 200
    assert ctx_legacy.json()["primaryArticle"]["slug"] == pub_slug

    ctx_dev = client.get("/api/v1/context?screen=DEVSECRET")
    assert ctx_dev.status_code == 200
    assert ctx_dev.json()["primaryArticle"] is None


@pytest.mark.skipif(not _HAS_LOCAL_DOC_FIXTURES, reason="Local workstation documentation fixtures not available")
def test_real_docx_conversion_heading_promotion_and_image_dedup(isolated_env):
    client, data_dir = isolated_env
    _login_admin(client)

    user_guide = DOC_HELPS_ROOT / "2026" / "11 Nov" / "Job Scheduler Date Range User Guide.docx"
    dev_guide = DOC_HELPS_ROOT / "2026" / "11 Nov" / "Developer Docs - Scheduler DateFr and To Auto-Adjustment.docx"
    assert user_guide.exists() and dev_guide.exists()

    with open(user_guide, "rb") as f1, open(dev_guide, "rb") as f2:
        resp = client.post(
            "/api/v1/imports/upload",
            files=[
                ("files", (user_guide.name, f1.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                ("files", (dev_guide.name, f2.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ],
            data={"batch_name": "Real 2026 Pair", "fallback_year": "2026"},
        )
    assert resp.status_code == 200, resp.text
    payload = resp.json()
    assert payload["processed_files"] == 2
    assert payload["failed_files"] == 0

    items = payload["items"]
    assert items[0]["image_count"] == 4
    assert items[1]["image_count"] >= 4

    # Inspect converted user guide content: TOC headings promoted + Figure captions preserved
    art_id = items[0]["article_id"]
    art = client.get(f"/api/v1/articles/{art_id}?track_view=false").json()
    assert len(art["toc"]) >= 3, f"Expected visual headings in TOC, got: {art['toc']}"
    assert "/media/" in art["content_md"]
    assert "Figure 1:" in art["content_md"]

    # Both docs share screenshots -> SHA-256 deduplication stores fewer files than total extracted refs!
    total_refs = items[0]["image_count"] + items[1]["image_count"]
    media_files = list((data_dir / "media").glob("*"))
    assert 1 <= len(media_files) < total_refs


@pytest.mark.skipif(not _HAS_LOCAL_DOC_FIXTURES, reason="Local workstation documentation fixtures not available")
def test_real_markdown_manual_and_duplicate_cluster_detection(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    v1_doc = DOC_HELPS_ROOT / "2026" / "3 Mar" / "myFLO_FTP_Automation_Setup_GuideV1.docx"
    orig_doc = DOC_HELPS_ROOT / "2026" / "3 Mar" / "myFLO_FTP_Automation_Setup_Guide_Orig.docx"
    assert MD_MANUAL_PATH.exists() and v1_doc.exists() and orig_doc.exists()

    with open(MD_MANUAL_PATH, "rb") as fm, open(v1_doc, "rb") as fv1, open(orig_doc, "rb") as forig:
        resp = client.post(
            "/api/v1/imports/upload",
            files=[
                ("files", (MD_MANUAL_PATH.name, fm.read(), "text/markdown")),
                ("files", (v1_doc.name, fv1.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
                ("files", (orig_doc.name, forig.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ],
            data={"batch_name": "MD + Variants"},
        )
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) == 3

    # Verify Markdown Mermaid preservation
    md_art = client.get(f"/api/v1/articles/{items[0]['article_id']}").json()
    assert 'class="mermaid"' in md_art["content_html"]
    assert len(md_art["toc"]) >= 5

    # Verify V1 vs Orig grouped under exact same cluster_key and high similarity detected
    assert items[1]["cluster_key"] == items[2]["cluster_key"]
    assert items[2]["similarity_score"] >= 0.7


@pytest.mark.skipif(not _HAS_LOCAL_DOC_FIXTURES, reason="Local workstation documentation fixtures not available")
def test_workflow_revisions_rollback_feedback_and_exports(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    # Upload one real .docx with screenshots, publish it, edit, rollback, export DOCX & PDF
    user_guide = DOC_HELPS_ROOT / "2026" / "11 Nov" / "Job Scheduler Date Range User Guide.docx"
    with open(user_guide, "rb") as f:
        up = client.post(
            "/api/v1/imports/upload",
            files=[("files", (user_guide.name, f.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"))],
        ).json()
    aid = up["items"][0]["article_id"]

    # Triage -> Publish
    pub = client.post(
        "/api/v1/imports/triage/bulk-action",
        json={"article_ids": [aid], "action": "publish"},
    )
    assert pub.status_code == 200

    # Edit & create revision #2
    orig_md = client.get(f"/api/v1/articles/{aid}").json()["content_md"]
    upd = client.patch(
        f"/api/v1/articles/{aid}",
        json={"content_md": orig_md + "\n\n## Added FAQ\n\nNew section.", "change_note": "Added FAQ"},
    )
    assert upd.status_code == 200
    assert "Added FAQ" in upd.json()["content_md"]

    revs = client.get(f"/api/v1/articles/{aid}/revisions").json()["items"]
    assert len(revs) >= 2
    rev1_id = revs[-1]["id"]

    # Rollback to rev #1
    rb = client.post(f"/api/v1/articles/{aid}/revisions/{rev1_id}/rollback")
    assert rb.status_code == 200
    assert "Added FAQ" not in rb.json()["content_md"]

    # Branded DOCX export
    docx_resp = client.get(f"/api/v1/articles/{aid}/export/docx")
    assert docx_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(docx_resp.content)) as zf:
        assert "word/document.xml" in zf.namelist()
        assert any(n.startswith("word/header") for n in zf.namelist())
        assert any(n.startswith("word/media/") for n in zf.namelist())

    # Branded PDF export via headless Edge
    pdf_resp = client.get(f"/api/v1/articles/{aid}/export/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")

    # Feedback & Analytics
    fb = client.post(f"/api/v1/articles/{aid}/feedback", json={"rating": 5, "helpful": True, "comment": "Very clear!", "screen_key": "JOBSCHEDULER"})
    assert fb.status_code == 201
    analytics = client.get("/api/v1/studio/analytics").json()
    assert analytics["feedback"]["total"] >= 1
    assert analytics["feedback"]["avg_rating"] == 5.0
