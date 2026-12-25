# Gene - Dec, 25, 2026: Phase 2 backend tests for search pagination/facets/fuzzy fallback and article reader context
import os


def _login_admin(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
            "password": os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
        },
    )
    assert resp.status_code == 200, resp.text
    return resp


def _create_article(client, **overrides):
    cats = client.get("/api/v1/categories").json()["items"]
    default_cat_id = cats[0]["id"]
    payload = {
        "title": "Sample Guide",
        "summary": "Sample summary",
        "category_id": default_cat_id,
        "audience": "public",
        "doc_type": "user_guide",
        "status": "published",
        "content_md": "# Sample Guide\n\n## Overview\n\n" + ("word " * 220),
        "tags": ["dispatch", "scheduler"],
        "source_year": 2026,
        "screen_keys": [],
    }
    payload.update(overrides)
    resp = client.post("/api/v1/articles", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_search_pagination_facets_sort_and_fuzzy_fallback(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    cats = client.get("/api/v1/categories").json()["items"]
    cat_a = cats[0]["id"]
    cat_b = cats[1]["id"]

    _create_article(
        client,
        title="Dispatch Board Basics",
        summary="Dispatch scheduling overview",
        category_id=cat_a,
        doc_type="user_guide",
        source_year=2025,
        tags=["dispatch", "board"],
        content_md="# Dispatch Board Basics\n\nDispatch jobs cleanly across crews.",
    )
    _create_article(
        client,
        title="Dispatch Route Optimizer",
        summary="Optimize dispatch technician routes",
        category_id=cat_b,
        doc_type="how_to",
        source_year=2026,
        tags=["dispatch", "routes"],
        content_md="# Dispatch Route Optimizer\n\nDispatch routing for field technicians.",
    )
    _create_article(
        client,
        title="Dispatch Escalation SOP",
        summary="Internal dispatch support guide",
        category_id=cat_a,
        audience="internal",
        doc_type="internal_sop",
        source_year=2026,
        tags=["dispatch", "support"],
        content_md="# Dispatch Escalation SOP\n\nInternal dispatch troubleshooting.",
    )

    # Search as public user: only 2 public dispatch articles should match, with pagination & facets
    client.cookies.clear()
    page1 = client.get("/api/v1/search?q=dispatch&page=1&limit=1")
    assert page1.status_code == 200, page1.text
    d1 = page1.json()
    assert d1["total"] == 2
    assert d1["page"] == 1
    assert d1["limit"] == 1
    assert len(d1["items"]) == 1
    assert d1["fuzzy_fallback"] is False
    # Facets reflect all 2 matching documents, not just the 1 item on page 1
    assert sum(d1["facets"]["doc_types"].values()) == 2
    assert "years" in d1["facets"]

    page2 = client.get("/api/v1/search?q=dispatch&page=2&limit=1")
    assert page2.status_code == 200
    d2 = page2.json()
    assert d2["total"] == 2
    assert len(d2["items"]) == 1
    assert d2["items"][0]["slug"] != d1["items"][0]["slug"]

    # Sort parameter accepted (updated & popular)
    sorted_res = client.get("/api/v1/search?q=dispatch&sort=updated&limit=10")
    assert sorted_res.status_code == 200
    assert len(sorted_res.json()["items"]) == 2

    # Single-word typo fallback ("disptch" -> matches Dispatch articles via fuzzy fallback)
    typo = client.get("/api/v1/search?q=disptch&limit=10")
    assert typo.status_code == 200, typo.text
    td = typo.json()
    assert td["fuzzy_fallback"] is True
    assert td["total"] >= 1
    assert any("dispatch" in item["title"].lower() for item in td["items"])
    # Must never leak internal articles to public visitor even in fuzzy fallback
    assert all(item["audience"] == "public" for item in td["items"])


def test_article_reading_time_prev_next_related_and_audience_isolation(isolated_env):
    client, _ = isolated_env
    _login_admin(client)

    cats = client.get("/api/v1/categories").json()["items"]
    cat_id = cats[1]["id"]

    a1 = _create_article(
        client,
        title="Alpha Invoice Guide",
        category_id=cat_id,
        tags=["invoicing", "billing"],
        content_md="# Alpha\n\n" + ("invoice " * 450),
    )
    a2 = _create_article(
        client,
        title="Beta Invoice Guide",
        category_id=cat_id,
        tags=["invoicing", "payments"],
        content_md="# Beta\n\n" + ("billing " * 250),
    )
    a3 = _create_article(
        client,
        title="Gamma Invoice Guide",
        category_id=cat_id,
        tags=["invoicing"],
        content_md="# Gamma\n\nShort guide.",
    )
    _create_article(
        client,
        title="Secret Dev Invoice Notes",
        category_id=cat_id,
        audience="developer",
        tags=["invoicing", "billing"],
        content_md="# Dev Only\n\nInternal SQL schema details.",
    )

    # Title sort on list endpoint
    listed = client.get(f"/api/v1/articles?category={cats[1]['slug']}&sort=title&limit=20")
    assert listed.status_code == 200
    titles = [it["title"] for it in listed.json()["items"]]
    assert titles == sorted(titles, key=str.lower)

    # Fetch middle article as public visitor
    client.cookies.clear()
    detail = client.get(f"/api/v1/articles/{a2['slug']}?track_view=false")
    assert detail.status_code == 200, detail.text
    data = detail.json()

    assert data["reading_time_minutes"] >= 1
    assert data["prev_article"] is not None
    assert data["next_article"] is not None
    assert data["prev_article"]["slug"] in (a1["slug"], a3["slug"])
    assert data["next_article"]["slug"] in (a1["slug"], a3["slug"])
    assert data["prev_article"]["slug"] != data["next_article"]["slug"]

    # Related articles present and strictly exclude developer-only guide for public visitors
    related_slugs = [r["slug"] for r in data["related_articles"]]
    assert len(related_slugs) >= 2
    assert a2["slug"] not in related_slugs
    assert all(r["audience"] == "public" for r in data["related_articles"])
