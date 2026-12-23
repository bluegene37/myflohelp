# Gene - Dec, 23, 2026: Tests for Dev Playbook seed security, RBAC, CRUD, sub-tasks, and audit history
import json
import os
from pathlib import Path
import re
from fastapi.testclient import TestClient

SEED_PATH = Path(__file__).resolve().parents[1] / "assets" / "dev_playbook_seed.json"
VALID_SECTIONS = {"standards", "flows", "sql", "snippets", "reusable", "testing", "lessons", "tools"}
VALID_SHAPES = {"pill", "rect", "diamond", "doc", "cylinder", "note"}
VALID_NODE_COLORS = {"emerald", "blue", "amber", "rose", "violet", "teal", "slate", "dark"}
VALID_EDGE_COLORS = {"slate", "emerald", "blue", "amber", "rose", "violet"}


def _login(client: TestClient, email: str, password: str) -> dict:
    client.cookies.clear()
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["user"]


def _login_super_admin(client: TestClient) -> dict:
    return _login(
        client,
        os.environ["MYFLO_DEFAULT_ADMIN_EMAIL"],
        os.environ["MYFLO_DEFAULT_ADMIN_PASSWORD"],
    )


def _create_user_with_level(client: TestClient, email: str, password: str, level_slug: str, name: str):
    levels = client.get("/api/v1/access-levels").json()["items"]
    lvl = next(item for item in levels if item["slug"] == level_slug)
    resp = client.post(
        "/api/v1/users",
        json={
            "email": email,
            "full_name": name,
            "password": password,
            "role": lvl["base_role"],
            "access_level_id": lvl["id"],
            "is_active": True,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_dev_playbook_seed_structure_and_zero_secrets():
    raw = SEED_PATH.read_text(encoding="utf-8")
    data = json.loads(raw)
    items = data["items"]
    # assert len(items) >= 40
    # assert data["version"] >= 2
    # assert len(items) >= 55
    # Gene - Dec, 23, 2026: Verify v4 TortoiseSVN team standard pack
    # assert data["version"] >= 4
    # assert len(items) >= 62
    # Gene - Dec 23, 2026: Verify v5 server discovery pack
    assert data["version"] >= 5
    assert len(items) >= 73

    sections_present = {i["section"] for i in items}
    assert sections_present == VALID_SECTIONS

    slugs = [i["slug"] for i in items]
    assert len(slugs) == len(set(slugs))

    wf_count = 0
    by_slug = {i["slug"]: i for i in items}
    for item in items:
        if item.get("diagram_kind") == "workflow":
            wf_count += 1
            spec = json.loads(item["diagram_code"])
            assert spec["v"] == 1
            assert isinstance(spec["nodes"], list) and len(spec["nodes"]) >= 3
            assert isinstance(spec["edges"], list) and len(spec["edges"]) >= 2
            for n in spec["nodes"]:
                assert n["shape"] in VALID_SHAPES
                assert n["color"] in VALID_NODE_COLORS
            for e in spec["edges"]:
                assert e["color"] in VALID_EDGE_COLORS

    # assert wf_count >= 8
    # assert wf_count >= 9
    # Gene - Dec 23, 2026: v5 adds 3 workflow runbooks (PDF, Gmail/O365, CI/CD)
    assert wf_count >= 12
    assert len(by_slug["new-server-and-tenant-setup-flow"]["subtasks"]) >= 8
    assert len(by_slug["windows-server-2022-web-server-setup-flow"]["subtasks"]) >= 12
    assert len(by_slug["staging-update-flow"]["subtasks"]) >= 6
    assert len(by_slug["qa-pre-release-end-to-end-checklist"]["subtasks"]) >= 10
    for required_slug in (
        "snippet-jquery-performance-and-delegation",
        "snippet-bootstrap5-migration-cheatsheet",
        "unipaas-sql-performance-and-gateway-rules",
        "unipaas-slow-program-triage-flow",
        "sql-sargable-and-execution-plan-tuning",
        "tools-sql-server-and-unipaas-backend",
        "windows-server-2022-web-server-setup-flow",
        "server-2022-pdf-com-and-tls-troubleshooting",
        "snippet-tortoisesvn-team-workflow",
        # Gene - Dec 23, 2026: v5 server-discovered Dev Playbook entries
        "htmltopdf-python-selenium-setup-and-cli",
        "gmail-and-o365-python-email-setup-flow",
        "myflohelp-cicd-deploy-and-rollback-flow",
        "chips-merge-tags-and-frontend-standards",
        "unipaas-sql-types-and-conversion-routine-5",
        "myflo-api-dotnet8-isolation-and-pr-rules",
        "flutter-offline-v2-architecture-and-flavors",
        "chips-adminscripts-utility-catalog",
        "sql-job-lifecycle-audit-tables-query",
        "windows-server-setup-gui-and-python-launcher-fixes",
        "myflo-ftp-automation-runbook",
    ):
        assert required_slug in by_slug
    assert "TortoiseSVN" in by_slug["staging-update-flow"]["code_snippet"]
    assert "git checkout" not in by_slug["staging-update-flow"]["code_snippet"]
    assert "git pull" not in by_slug["staging-update-flow"]["code_snippet"]

    # Zero secrets, internal hosts, real customer names, personal emails, or em/en dashes
    banned_patterns = [
        r"192\.168\.",
        r"sql-eq-",
        r"sql-cc-",
        r"enetsdb",
        r"enetsdfs",
        r"enetsnas",
        r"enets\.local",
        r"myflots",
        r"myflofs",
        r"myfloprod",
        r"win10-dev",
        r"vpn\.myflo",
        r"brokermonitor\.",
        r"D3v1Gene",
        r"Gr33n@pple",
        r"3d87kt",
        r"svc_webapi",
        r"MyniWPNN",
        r"270188297877-",
        r"cIMRKxSq",
        r"bluegene37@gmail",
        r"matt\.elmer24",
        r"kennethbalane27",
        r"WaterBrothers",
        r"Bettio",
        r"EllisAir",
        r"Rentokil",
        r"Somerville",
        r"Actron",
        r"Fastkil",
        r"SikaLabs",
        r"BobGunn",
        r"McCormack",
        r"SASWelding",
        r"LawLive",
        r"AllState",
        r"TagTeam",
        r"CureAll",
        # Gene - Dec, 23, 2026: Ensure scrubbed Server 2022 docx names/accounts/URLs never leak
        r"myfloweb1",
        r"MYFLOWEB17",
        r"MYFLOWEB22",
        r"\bRojan\b",
        r"demo\.myflo\.com\.au",
        r"myflostaging\.myflo\.com\.au",
        r"\bKomal\b",
        r"\bMichael\b",
        # Gene - Dec 23, 2026: Guard additional server hostnames, org IDs, and local profile paths
        r"web20",
        r"web23",
        r"web24",
        r"mail3\.enets",
        r"myserv-api\.rentokil",
        r"myflo-e7c42",
        r"1sy6uyKFBtGm4uO1cvLNxPC3ASQL0v4WKZrXxdQDOfrs",
        r"myFLODev",
        r"Users\\+developer1",
        r"\u2014",
        r"\u2013",
    ]
    for pattern in banned_patterns:
        assert re.search(pattern, raw, re.IGNORECASE) is None, f"Seed leaked forbidden pattern: {pattern}"


def test_dev_playbook_rbac_defaults_and_non_destructive_backfill(isolated_env):
    from app.database import db_session
    from app.init_db import initialize_database

    client, _ = isolated_env
    _login_super_admin(client)

    levels = {item["slug"]: item for item in client.get("/api/v1/access-levels").json()["items"]}
    for slug in ("super_admin", "admin", "developer"):
        assert levels[slug]["menus"].get("dev_playbook") is True
        assert levels[slug]["permissions"].get("dev_playbook.manage") is True
    for slug in ("editor", "support"):
        assert levels[slug]["menus"].get("dev_playbook") is False
        assert levels[slug]["permissions"].get("dev_playbook.manage") is False

    # Simulate legacy DB: remove keys from developer, set explicit False on admin
    with db_session() as conn:
        dev_row = conn.execute("SELECT id, menus_json, permissions_json FROM access_levels WHERE slug = 'developer'").fetchone()
        dev_m = json.loads(dev_row["menus_json"])
        dev_p = json.loads(dev_row["permissions_json"])
        dev_m.pop("dev_playbook", None)
        dev_p.pop("dev_playbook.manage", None)
        conn.execute(
            "UPDATE access_levels SET menus_json = ?, permissions_json = ? WHERE id = ?",
            (json.dumps(dev_m), json.dumps(dev_p), dev_row["id"]),
        )

        adm_row = conn.execute("SELECT id, menus_json, permissions_json FROM access_levels WHERE slug = 'admin'").fetchone()
        adm_m = json.loads(adm_row["menus_json"])
        adm_p = json.loads(adm_row["permissions_json"])
        adm_m["dev_playbook"] = False
        adm_p["dev_playbook.manage"] = False
        conn.execute(
            "UPDATE access_levels SET menus_json = ?, permissions_json = ? WHERE id = ?",
            (json.dumps(adm_m), json.dumps(adm_p), adm_row["id"]),
        )

    initialize_database(seed_welcome=False)

    refreshed = {item["slug"]: item for item in client.get("/api/v1/access-levels").json()["items"]}
    assert refreshed["developer"]["menus"].get("dev_playbook") is True
    assert refreshed["developer"]["permissions"].get("dev_playbook.manage") is True
    assert refreshed["admin"]["menus"].get("dev_playbook") is False
    assert refreshed["admin"]["permissions"].get("dev_playbook.manage") is False


def test_dev_playbook_access_control_crud_subtasks_reseed_and_isolation(isolated_env):
    from app.database import db_session
    from app.init_db import initialize_database

    client, _ = isolated_env

    # Unauthenticated blocked
    client.cookies.clear()
    assert client.get("/api/v1/dev-playbook").status_code == 401
    assert client.post("/api/v1/dev-playbook/reseed-missing").status_code == 401

    _login_super_admin(client)
    _create_user_with_level(client, "dev@example.com", "DevPass123!", "developer", "Dev User")
    _create_user_with_level(client, "editor@example.com", "EditPass123!", "editor", "Editor User")
    _create_user_with_level(client, "support@example.com", "SuppPass123!", "support", "Support User")

    ro_lvl = client.post(
        "/api/v1/access-levels",
        json={
            "name": "Playbook Viewer",
            "base_role": "developer",
            "menus": {"dashboard": True, "dev_playbook": True},
            "permissions": {"dev_playbook.manage": False},
            "audiences": ["public", "developer"],
        },
    )
    assert ro_lvl.status_code == 201, ro_lvl.text
    client.post(
        "/api/v1/users",
        json={
            "email": "viewer@example.com",
            "full_name": "Viewer User",
            "password": "ViewPass123!",
            "role": "developer",
            "access_level_id": ro_lvl.json()["id"],
            "is_active": True,
        },
    )

    # Editor and Support blocked
    for creds in (("editor@example.com", "EditPass123!"), ("support@example.com", "SuppPass123!")):
        _login(client, *creds)
        assert client.get("/api/v1/dev-playbook").status_code == 403
        assert client.post("/api/v1/dev-playbook", json={"title": "Blocked"}).status_code == 403
        assert client.post("/api/v1/dev-playbook/reseed-missing").status_code == 403

    # Read-only viewer can read but cannot mutate
    _login(client, "viewer@example.com", "ViewPass123!")
    ro_res = client.get("/api/v1/dev-playbook")
    assert ro_res.status_code == 200
    assert ro_res.json()["can_manage"] is False
    assert ro_res.json()["all_total"] >= 40
    assert client.post("/api/v1/dev-playbook", json={"title": "Denied"}).status_code == 403
    first_item_id = ro_res.json()["items"][0]["id"]
    assert client.post(f"/api/v1/dev-playbook/{first_item_id}/subtasks", json={"title": "Denied"}).status_code == 403

    # Developer full CRUD + subtasks + validation + filters + audit
    _login(client, "dev@example.com", "DevPass123!")

    bad_wf = client.post(
        "/api/v1/dev-playbook",
        json={"title": "Bad Diagram", "section": "flows", "diagram_kind": "workflow", "diagram_code": "{not-json"},
    )
    assert bad_wf.status_code == 400

    marker = "DEVPLAYBOOKMARKER8821"
    wf_json = json.dumps(
        {
            "v": 1,
            "title": "Sample Flow",
            "background": "grid",
            "nodes": [
                {"id": "a", "shape": "pill", "label": "Start", "subtitle": "", "x": 40, "y": 40, "w": 160, "h": 60, "color": "emerald"},
                {"id": "b", "shape": "rect", "label": "Step", "subtitle": "", "x": 260, "y": 40, "w": 160, "h": 60, "color": "blue"},
            ],
            "edges": [
                {"id": "e1", "from": "a", "to": "b", "label": "", "style": "solid", "arrow": "forward", "color": "slate", "fromPort": "right", "toPort": "left"}
            ],
        }
    )
    created = client.post(
        "/api/v1/dev-playbook",
        json={
            "title": "Custom Staging Runbook",
            "section": "flows",
            "subcategory": "Staging",
            "summary": marker,
            "code_language": "powershell",
            "code_snippet": "Write-Host 'Check staging'",
            "diagram_kind": "workflow",
            "diagram_code": wf_json,
            "is_pinned": True,
            "tags": ["staging", "custom"],
            "subtasks": [{"title": "Initial step", "details": "Verify build", "command_hint": "git status"}],
        },
    )
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    assert created.json()["subtask_total"] == 1
    assert "pre class=\"workflow\"" in created.json()["diagram_html"]

    # Filters
    f_res = client.get(f"/api/v1/dev-playbook?q={marker}&section=flows&language=powershell&pinned_only=true&has_diagram=true&has_subtasks=true")
    assert f_res.status_code == 200
    assert f_res.json()["total"] == 1
    assert f_res.json()["items"][0]["id"] == item_id

    # Sub-task lifecycle: create -> toggle done -> reset -> delete
    st_res = client.post(
        f"/api/v1/dev-playbook/{item_id}/subtasks",
        json={"title": "Smoke test", "details": "Click screens", "command_hint": ""},
    )
    assert st_res.status_code == 201
    st_id = st_res.json()["id"]

    toggled = client.patch(f"/api/v1/dev-playbook/{item_id}/subtasks/{st_id}", json={"is_done": True})
    assert toggled.status_code == 200
    assert toggled.json()["is_done"] is True
    assert client.get(f"/api/v1/dev-playbook/{item_id}").json()["subtask_done"] == 1

    reset = client.post(f"/api/v1/dev-playbook/{item_id}/subtasks/reset")
    assert reset.status_code == 200
    assert client.get(f"/api/v1/dev-playbook/{item_id}").json()["subtask_done"] == 0

    del_st = client.delete(f"/api/v1/dev-playbook/{item_id}/subtasks/{st_id}")
    assert del_st.status_code == 200
    assert client.get(f"/api/v1/dev-playbook/{item_id}").json()["subtask_total"] == 1

    # Record audit history accessible to developer
    hist = client.get(f"/api/v1/audit-logs/record/dev_playbook/{item_id}")
    assert hist.status_code == 200
    assert hist.json()["total"] >= 4

    # Delete a built-in item -> stays deleted across initialize_database -> restored via reseed-missing
    all_items = client.get("/api/v1/dev-playbook").json()["items"]
    builtin = next(i for i in all_items if i["is_builtin"] and i["slug"] == "conversion-routines-guide")
    assert client.delete(f"/api/v1/dev-playbook/{builtin['id']}").status_code == 200

    initialize_database(seed_welcome=False)
    slugs_after_init = {i["slug"] for i in client.get("/api/v1/dev-playbook").json()["items"]}
    assert "conversion-routines-guide" not in slugs_after_init

    reseed = client.post("/api/v1/dev-playbook/reseed-missing")
    assert reseed.status_code == 200
    assert reseed.json()["added"] == 1
    slugs_after_reseed = {i["slug"] for i in client.get("/api/v1/dev-playbook").json()["items"]}
    assert "conversion-routines-guide" in slugs_after_reseed

    # Public search never leaks playbook content
    client.cookies.clear()
    pub_search = client.get(f"/api/v1/search?q={marker}")
    assert pub_search.status_code == 200
    assert pub_search.json()["total"] == 0
    pub_idx = client.get("/api/v1/search/index").json()["items"]
    assert all(marker not in json.dumps(entry) for entry in pub_idx)

    with db_session() as conn:
        actions = {
            r[0]
            for r in conn.execute("SELECT action FROM audit_logs WHERE entity_type = 'dev_playbook'").fetchall()
        }
    assert {
        "dev_playbook.create",
        "dev_playbook.subtask_create",
        "dev_playbook.subtask_update",
        "dev_playbook.subtasks_reset",
        "dev_playbook.subtask_delete",
        "dev_playbook.delete",
        "dev_playbook.reseed",
    }.issubset(actions)


def test_dev_playbook_v1_to_v2_incremental_upgrade(isolated_env):
    from app.database import db_session
    from app.init_db import DEV_PLAYBOOK_SEED_FLAG_KEY, DEV_PLAYBOOK_SEED_VERSION_KEY, initialize_database, seed_default_dev_playbook

    client, _ = isolated_env
    _login_super_admin(client)

    seed_data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    v2_slugs = {i["slug"] for i in seed_data["items"] if int(i.get("seed_version") or 1) == 2}
    v3_slugs = {i["slug"] for i in seed_data["items"] if int(i.get("seed_version") or 1) == 3}
    assert len(v2_slugs) == 12
    assert len(v3_slugs) == 2

    # Simulate an existing v1 database with one deleted v1 item and no v2/v3 items yet
    with db_session() as conn:
        conn.execute("DELETE FROM app_settings WHERE key = ?", (DEV_PLAYBOOK_SEED_VERSION_KEY,))
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, '1', '2026-12-23T00:00:00Z')",
            (DEV_PLAYBOOK_SEED_FLAG_KEY,),
        )
        conn.execute("DELETE FROM dev_playbook_items WHERE slug = 'conversion-routines-guide'")
        later_slugs = v2_slugs | v3_slugs
        placeholders = ", ".join("?" for _ in later_slugs)
        conn.execute(f"DELETE FROM dev_playbook_items WHERE slug IN ({placeholders})", tuple(later_slugs))

    initialize_database(seed_welcome=False)

    after_upgrade = {i["slug"] for i in client.get("/api/v1/dev-playbook").json()["items"]}
    assert v2_slugs.issubset(after_upgrade)
    assert v3_slugs.issubset(after_upgrade)
    assert "conversion-routines-guide" not in after_upgrade

    # Also verify v2 -> v3 incremental upgrade preserves deleted v2 items
    with db_session() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, '2', '2026-12-23T00:00:00Z')",
            (DEV_PLAYBOOK_SEED_VERSION_KEY,),
        )
        conn.execute("DELETE FROM dev_playbook_items WHERE slug = 'snippet-jquery-performance-and-delegation'")
        placeholders_v3 = ", ".join("?" for _ in v3_slugs)
        conn.execute(f"DELETE FROM dev_playbook_items WHERE slug IN ({placeholders_v3})", tuple(v3_slugs))

    initialize_database(seed_welcome=False)
    after_v3 = {i["slug"] for i in client.get("/api/v1/dev-playbook").json()["items"]}
    assert v3_slugs.issubset(after_v3)
    assert "snippet-jquery-performance-and-delegation" not in after_v3

    # Calling seed again on an upgraded DB skips cleanly
    with db_session() as conn:
        second_run = seed_default_dev_playbook(conn, "2026-12-23T00:00:00Z")
    assert second_run["skipped"] is True
    assert second_run["seeded"] == 0


def test_dev_playbook_v3_to_v4_updates_untouched_builtins_only(isolated_env):
    from app.database import db_session
    from app.init_db import DEV_PLAYBOOK_SEED_VERSION_KEY, initialize_database

    client, _ = isolated_env
    _login_super_admin(client)

    with db_session() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, '3', '2026-12-23T00:00:00Z')",
            (DEV_PLAYBOOK_SEED_VERSION_KEY,),
        )
        # Untouched built-in staging-update-flow with legacy git snippet
        conn.execute(
            "UPDATE dev_playbook_items SET code_snippet = 'git pull --no-rebase', updated_by_name = 'Built-in Seed' WHERE slug = 'staging-update-flow'"
        )
        # Customized built-in snippet-git-everyday-workflows must stay untouched
        conn.execute(
            "UPDATE dev_playbook_items SET title = 'My Custom Git Notes', updated_by_name = 'Dev User' WHERE slug = 'snippet-git-everyday-workflows'"
        )
        # Remove v4 new TortoiseSVN snippet
        conn.execute("DELETE FROM dev_playbook_items WHERE slug = 'snippet-tortoisesvn-team-workflow'")

    initialize_database(seed_welcome=False)

    items_by_slug = {i["slug"]: i for i in client.get("/api/v1/dev-playbook").json()["items"]}
    assert "snippet-tortoisesvn-team-workflow" in items_by_slug
    assert "TortoiseSVN" in items_by_slug["staging-update-flow"]["code_snippet"]
    assert "git pull" not in items_by_slug["staging-update-flow"]["code_snippet"]
    assert items_by_slug["snippet-git-everyday-workflows"]["title"] == "My Custom Git Notes"


# Gene - Dec 23, 2026: Verify v4 -> v5 upgrade appends new items without resurrecting deleted v4 items
def test_dev_playbook_v4_to_v5_incremental_upgrade(isolated_env):
    from app.database import db_session
    from app.init_db import DEV_PLAYBOOK_SEED_VERSION_KEY, initialize_database, seed_default_dev_playbook

    client, _ = isolated_env
    _login_super_admin(client)

    seed_data = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    v5_slugs = {i["slug"] for i in seed_data["items"] if int(i.get("seed_version") or 1) == 5}
    assert len(v5_slugs) == 11

    with db_session() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, '4', '2026-12-23T00:00:00Z')",
            (DEV_PLAYBOOK_SEED_VERSION_KEY,),
        )
        conn.execute("DELETE FROM dev_playbook_items WHERE slug = 'snippet-tortoisesvn-team-workflow'")
        placeholders = ", ".join("?" for _ in v5_slugs)
        conn.execute(f"DELETE FROM dev_playbook_items WHERE slug IN ({placeholders})", tuple(v5_slugs))

    initialize_database(seed_welcome=False)

    after_v5 = {i["slug"] for i in client.get("/api/v1/dev-playbook").json()["items"]}
    assert v5_slugs.issubset(after_v5)
    assert "snippet-tortoisesvn-team-workflow" not in after_v5

    with db_session() as conn:
        second_run = seed_default_dev_playbook(conn, "2026-12-23T00:00:00Z")
    assert second_run["skipped"] is True
    assert second_run["seeded"] == 0
