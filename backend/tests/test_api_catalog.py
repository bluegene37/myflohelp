# Gene - Dec 29, 2026: Backend tests for API Reference seed hygiene, RBAC, FTS5 search, CRUD, C# scanner, and snapshot import/export
import io
import json
import os
from pathlib import Path
import re
from fastapi.testclient import TestClient

SEED_PATH = Path(__file__).resolve().parents[1] / "assets" / "api_catalog_seed.json"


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


def test_api_catalog_seed_structure_and_zero_secrets():
    assert SEED_PATH.is_file()
    raw = SEED_PATH.read_text(encoding="utf-8")
    data = json.loads(raw)

    assert data["version"] >= 2
    items = data["items"]
    assert len(items) >= 350

    slugs = [i["slug"] for i in items]
    assert len(slugs) == len(set(slugs))

    # Gene - Dec 30, 2026: Verify Where Used cross-references across uniPaaS, Chips HTML/JS, and Offline/Mobile App
    assert all(isinstance(i.get("usages"), list) and len(i["usages"]) >= 1 for i in items)
    assert all(isinstance(i.get("usage_areas"), list) and len(i["usage_areas"]) >= 1 for i in items)
    verified_surfaces = {
        u["source_type"]
        for i in items
        for u in i.get("usages", [])
        if not u.get("inferred")
    }
    assert {"unipaas", "chips_html", "chips_js", "offline_app", "mobile_app"} <= verified_surfaces

    categories_present = {i["category"] for i in items}
    assert {
        "auth-users",
        "jobs-field-ops",
        "job-scheduler",
        "offline-sync",
        "systems-assets",
        "reports-forms",
        "customers-locations",
        "dashboards-menus",
        "billing-payments",
        "files-exports",
        "realtime-cdc-cache",
        "integrations",
        "system-diagnostics",
    } <= categories_present

    groups_present = {i["api_group"] for i in items}
    assert {"v1", "v2", "v2-offline", "v2-scheduler", "signalr"} <= groups_present

    # Verify offline job reschedule endpoint has route param, auth headers, expanded DTO body fields, and Offline App usage
    resched = next(
        i for i in items if i["route"] == "/api/v2/offline/jobs/{jobId:int}/reschedule" and i["http_method"] == "POST"
    )
    param_names = {(p["in"], p["name"]) for p in resched["params"]}
    assert ("header", "Authorization") in param_names
    assert ("header", "X-System-ID") in param_names
    assert ("route", "jobId") in param_names
    body_field_names = {f["name"] for f in resched["body_fields"]}
    assert {"rescheduleGuid", "customerId", "returnDate"} <= body_field_names
    assert any(u["source_type"] == "offline_app" and not u["inferred"] for u in resched["usages"])

    # Verify a Chips + uniPaaS web endpoint carries HTML template and uniPaaS program_id links
    jobs_off = next(i for i in items if i["route"].lower() == "/api/jobs/offline")
    assert any(u["source_type"] == "chips_html" and u["target"] == "viewjobdetailsLight.html" for u in jobs_off["usages"])
    assert any(u["source_type"] == "unipaas" and u.get("program_id") for u in jobs_off["usages"])

    # Zero secrets, internal IPs, customer names, or em/en dashes
    banned_patterns = [
        r"192\.168\.",
        r"enets\.local",
        r"myflots",
        r"myflofs",
        r"myfloprod",
        r"myfloweb1",
        r"WaterBrothers",
        r"ARGAERH",
        r"D3v1Gene",
        r"Gr33n@pple",
        r"svc_webapi",
        r"bluegene37@gmail",
        r"\u2014",
        r"\u2013",
        r" -- ",
    ]
    for pat in banned_patterns:
        assert not re.search(pat, raw, re.IGNORECASE), f"Seed leaked banned pattern: {pat}"


def test_api_catalog_rbac_and_search(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    _create_user_with_level(client, "dev_api@example.invalid", "DevPass123!A", "developer", "API Developer")
    _create_user_with_level(client, "sup_api@example.invalid", "SupPass123!A", "support", "Support Agent")
    _create_user_with_level(client, "ed_api@example.invalid", "EdPass123!A", "editor", "Doc Editor")

    # Anonymous user gets 401
    client.cookies.clear()
    assert client.get("/api/v1/api-catalog").status_code == 401

    # Support and Editor do not have api_catalog menu by default -> 403
    _login(client, "sup_api@example.invalid", "SupPass123!A")
    assert client.get("/api/v1/api-catalog").status_code == 403

    _login(client, "ed_api@example.invalid", "EdPass123!A")
    assert client.get("/api/v1/api-catalog").status_code == 403

    # Developer has api_catalog menu & api_catalog.manage permission
    dev_user = _login(client, "dev_api@example.invalid", "DevPass123!A")
    assert dev_user["menus"]["api_catalog"] is True
    assert dev_user["permissions"]["api_catalog.manage"] is True

    res = client.get("/api/v1/api-catalog")
    assert res.status_code == 200
    payload = res.json()
    assert payload["all_total"] >= 350
    assert payload["can_manage"] is True
    assert len(payload["categories"]) == 13
    assert payload["group_counts"].get("v2-offline", 0) >= 36

    # Filter by category & api_group
    off = client.get("/api/v1/api-catalog", params={"category": "offline-sync", "method": "POST"}).json()
    assert off["total"] > 0
    assert all(i["category"] == "offline-sync" and i["http_method"] == "POST" for i in off["items"])

    # FTS5 search by DTO field name inside request body
    fts = client.get("/api/v1/api-catalog", params={"q": "rescheduleGuid"}).json()
    assert fts["total"] >= 1
    assert any(i["route"] == "/api/v2/offline/jobs/{jobId:int}/reschedule" for i in fts["items"])

    # Fetch detail for first match
    ep_id = fts["items"][0]["id"]
    detail = client.get(f"/api/v1/api-catalog/{ep_id}").json()
    assert detail["id"] == ep_id
    assert len(detail["params"]) >= 3
    assert len(detail["body_fields"]) >= 5
    assert "curl -X POST" in detail["curl_example"]
    assert len(detail["usages"]) >= 1
    assert len(detail["usage_areas"]) >= 1

    # Gene - Dec 30, 2026: Filter by Where Used surface and search by Chips HTML / uniPaaS program via FTS5
    assert payload["usage_surface_counts"]["unipaas"] >= 30
    assert payload["usage_surface_counts"]["web"] >= 40
    assert payload["usage_surface_counts"]["offline_app"] >= 30

    up_only = client.get("/api/v1/api-catalog", params={"used_in": "unipaas"}).json()
    assert up_only["total"] >= 30
    assert all("unipaas" in i["usage_surfaces"] for i in up_only["items"])

    html_search = client.get("/api/v1/api-catalog", params={"q": "viewjobdetailsLight"}).json()
    assert html_search["total"] >= 1
    assert any(i["route"].lower() == "/api/jobs/offline" for i in html_search["items"])


def test_api_catalog_crud_optimistic_lock_audit_and_reseed(isolated_env):
    client, _ = isolated_env
    _login_super_admin(client)

    # Create a custom endpoint
    create_res = client.post(
        "/api/v1/api-catalog",
        json={
            "http_method": "POST",
            "route": "/api/v2/custom/ping",
            "title": "Custom Ping",
            "category": "system-diagnostics",
            "api_group": "custom",
            "auth_mode": "jwt",
            "summary": "Verifies custom service connectivity.",
            "usage_notes": "Requires X-System-ID header.",
            "params": [
                {"name": "X-System-ID", "in": "header", "type": "string", "required": True, "description": "Tenant ID"}
            ],
            "body_schema_name": "PingRequest",
            "body_fields": [
                {"name": "echo", "type": "string", "required": True, "description": "Message to echo back"}
            ],
            "status_codes": [200, 400],
            "tags": ["ping", "custom"],
        },
    )
    assert create_res.status_code == 201, create_res.text
    created = create_res.json()
    ep_id = created["id"]
    assert created["edit_version"] == 1
    assert created["is_custom_edited"] is True

    # Update endpoint and verify version bump
    upd = client.patch(
        f"/api/v1/api-catalog/{ep_id}",
        json={"summary": "Checks custom service health and latency.", "expected_version": 1},
    )
    assert upd.status_code == 200
    assert upd.json()["edit_version"] == 2

    # Stale expected_version returns 409 Conflict
    stale = client.patch(
        f"/api/v1/api-catalog/{ep_id}",
        json={"summary": "Stale overwrite attempt.", "expected_version": 1},
    )
    assert stale.status_code == 409

    # Record history drawer endpoint authorizes api_catalog
    hist = client.get(f"/api/v1/audit-logs/record/api_catalog/{ep_id}")
    assert hist.status_code == 200
    assert len(hist.json()["items"]) >= 2

    # Delete custom endpoint
    del_res = client.delete(f"/api/v1/api-catalog/{ep_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/api-catalog/{ep_id}").status_code == 404

    # Delete one built-in endpoint, then restore defaults
    first_builtin = client.get("/api/v1/api-catalog", params={"category": "job-scheduler"}).json()["items"][0]
    assert client.delete(f"/api/v1/api-catalog/{first_builtin['id']}").status_code == 200
    reseed = client.post("/api/v1/api-catalog/reseed")
    assert reseed.status_code == 200
    assert reseed.json()["seeded"] >= 1


def test_csharp_scanner_live_scan_and_snapshot_import_export(isolated_env, tmp_path: Path):
    client, _ = isolated_env
    _login_super_admin(client)

    # Build a synthetic C# ASP.NET Core project with base controller, DTO, commented-out controller, and route params
    api_dir = tmp_path / "SampleApi"
    (api_dir / "V2Controller").mkdir(parents=True)
    (api_dir / "V2Models").mkdir(parents=True)
    (api_dir / "Controllers").mkdir(parents=True)

    (api_dir / "V2Controller" / "V2ControllerBase.cs").write_text(
        """
        using Microsoft.AspNetCore.Mvc;
        namespace SampleApi.V2Controller {
            [Route("api/v2/[controller]")]
            [ApiController]
            public class V2ControllerBase : ControllerBase {
                protected string SystemID => Request.Headers["X-System-ID"].ToString();
            }
        }
        """,
        encoding="utf-8",
    )
    (api_dir / "V2Models" / "WidgetRequest.cs").write_text(
        """
        using System.ComponentModel.DataAnnotations;
        namespace SampleApi.V2Models {
            public class WidgetRequest {
                [Required]
                public string WidgetCode { get; set; }
                public int Quantity { get; set; } = 1;
            }
        }
        """,
        encoding="utf-8",
    )
    (api_dir / "V2Controller" / "WidgetController.cs").write_text(
        """
        using Microsoft.AspNetCore.Authorization;
        using Microsoft.AspNetCore.Mvc;
        using SampleApi.V2Models;
        namespace SampleApi.V2Controller {
            [Authorize]
            public class WidgetController : V2ControllerBase {
                /// <summary>Creates a new widget order for the active tenant system.</summary>
                [HttpPost("{siteId:int}/create")]
                public IActionResult CreateWidget([FromRoute] int siteId, [FromQuery] bool dryRun, [FromBody] WidgetRequest req) {
                    var s = SystemID;
                    return Ok(new APIResponseModel());
                }
            }
        }
        """,
        encoding="utf-8",
    )
    # Entirely commented-out controller must be ignored
    (api_dir / "Controllers" / "DeadController.cs").write_text(
        """
        // [Route("api/[controller]")]
        // public class DeadController : ControllerBase {
        //     [HttpGet("ghost")]
        //     public IActionResult Ghost() { return Ok(); }
        // }
        """,
        encoding="utf-8",
    )

    scan_res = client.post(
        "/api/v1/api-catalog/scan",
        json={"source_dir": str(api_dir), "overwrite_custom_edits": False},
    )
    assert scan_res.status_code == 200, scan_res.text
    sdata = scan_res.json()
    assert sdata["controllers_scanned"] == 1
    assert sdata["endpoints_discovered"] == 1
    assert sdata["created"] == 1

    found = client.get("/api/v1/api-catalog", params={"q": "WidgetCode"}).json()
    assert found["total"] == 1
    ep = client.get(f"/api/v1/api-catalog/{found['items'][0]['id']}").json()
    assert ep["route"] == "/api/v2/Widget/{siteId:int}/create"
    assert ep["summary"] == "Creates a new widget order for the active tenant system."
    assert {(p["in"], p["name"]) for p in ep["params"]} >= {
        ("header", "Authorization"),
        ("header", "X-System-ID"),
        ("route", "siteId"),
        ("query", "dryRun"),
    }
    assert {f["name"] for f in ep["body_fields"]} == {"WidgetCode", "Quantity"}

    # Custom edit summary is preserved across subsequent scan when overwrite_custom_edits=False
    assert (
        client.patch(
            f"/api/v1/api-catalog/{ep['id']}",
            json={"summary": "Team custom note for widget creation."},
        ).status_code
        == 200
    )
    rescan = client.post(
        "/api/v1/api-catalog/scan",
        json={"source_dir": str(api_dir), "overwrite_custom_edits": False},
    ).json()
    assert rescan["preserved_custom_edits"] == 1
    after = client.get(f"/api/v1/api-catalog/{ep['id']}").json()
    assert after["summary"] == "Team custom note for widget creation."

    # Export and re-import JSON snapshot
    exp = client.get("/api/v1/api-catalog/export")
    assert exp.status_code == 200
    exp_json = exp.json()
    assert exp_json["endpoints_count"] >= 351

    buf = io.BytesIO(json.dumps({"items": exp_json["items"][:5]}).encode("utf-8"))
    imp = client.post(
        "/api/v1/api-catalog/import",
        files={"file": ("snapshot.json", buf, "application/json")},
    )
    assert imp.status_code == 200, imp.text
    assert imp.json()["imported_total"] == 5


# Gene - Dec 30, 2026: End-to-end Where Used cross-reference scan across Chips HTML/JS, uniPaaS XML, and Flutter Dart
def test_where_used_cross_codebase_scan_and_manual_edit(isolated_env, tmp_path: Path):
    client, _ = isolated_env
    _login_super_admin(client)

    # 1. Synthetic C# API with one web endpoint and one offline mobile endpoint
    api_dir = tmp_path / "MiniApi"
    (api_dir / "V2Controller" / "Offline").mkdir(parents=True)
    (api_dir / "V2Controller" / "V2ControllerBase.cs").write_text(
        """
        using Microsoft.AspNetCore.Mvc;
        namespace MiniApi.V2Controller {
            [Route("api/v2/[controller]")]
            [ApiController]
            public class V2ControllerBase : ControllerBase {}
        }
        """,
        encoding="utf-8",
    )
    (api_dir / "V2Controller" / "OrderTrackerController.cs").write_text(
        """
        using Microsoft.AspNetCore.Authorization;
        using Microsoft.AspNetCore.Mvc;
        namespace MiniApi.V2Controller {
            [Authorize]
            public class OrderTrackerController : V2ControllerBase {
                [HttpGet("{orderId:int}/summary")]
                public IActionResult GetSummary(int orderId) { return Ok(); }
            }
        }
        """,
        encoding="utf-8",
    )
    (api_dir / "V2Controller" / "Offline" / "OfflineWidgetController.cs").write_text(
        """
        using Microsoft.AspNetCore.Authorization;
        using Microsoft.AspNetCore.Mvc;
        namespace MiniApi.V2Controller.Offline {
            [Route("api/v2/offline/widgets")]
            [Authorize]
            public class OfflineWidgetController : V2ControllerBase {
                [HttpPost("sync")]
                public IActionResult SyncWidgets() { return Ok(); }
            }
        }
        """,
        encoding="utf-8",
    )

    # 2. Synthetic Chips HTML + JS calling /v2/OrderTracker/{id}/summary
    chips_dir = tmp_path / "MiniChips"
    (chips_dir / "scripts" / "orders").mkdir(parents=True)
    (chips_dir / "scripts" / "orders" / "order-tracker.js").write_text(
        """
        async function loadOrderSummary(apiUrl, orderId) {
            return fetch(`${apiUrl}/v2/OrderTracker/${orderId}/summary`, { method: 'GET' });
        }
        """,
        encoding="utf-8",
    )
    (chips_dir / "WebOrderTracker.html").write_text(
        """
        <html><head><script src="scripts/orders/order-tracker.js"></script></head><body></body></html>
        """,
        encoding="utf-8",
    )

    # 3. Synthetic uniPaaS source rendering %CHIPSHTML%WebOrderTracker.html
    unipaas_dir = tmp_path / "MiniUniPaaS" / "source"
    unipaas_dir.mkdir(parents=True)
    (unipaas_dir / "Progs.xml").write_text(
        """
        <Application>
          <ProgramsRepositoryOutLine>
            <Programs>
              <Program id="501"/>
            </Programs>
            <Folders>
              <Folder>
                <Name val="Orders"/>
                <StartsAt val="1"/>
                <NumberOfEntries val="1"/>
              </Folder>
            </Folders>
          </ProgramsRepositoryOutLine>
        </Application>
        """,
        encoding="utf-8",
    )
    (unipaas_dir / "ProgramHeaders.xml").write_text(
        """
        <Application>
          <Program>
            <Header Description="WebOrderTrackerScreen" ISN_2="1" LastIsn="1" id="501"/>
            <Public val="WEBORDERTRACKER"/>
          </Program>
        </Application>
        """,
        encoding="utf-8",
    )
    (unipaas_dir / "Prg_501.xml").write_text(
        """
        <Application>
          <Task><FileName id="4" val="%CHIPSHTML%WebOrderTracker.html"/></Task>
        </Application>
        """,
        encoding="utf-8",
    )

    # 4. Synthetic Flutter Offline app calling resolveEndpoint(..., 'widgets/sync')
    offline_dir = tmp_path / "MiniOffline"
    (offline_dir / "lib" / "core" / "sync").mkdir(parents=True)
    (offline_dir / "lib" / "core" / "sync" / "offline_sync_client.dart").write_text(
        """
        class OfflineSyncClient {
          Future<void> syncWidgets() async {
            final url = resolveEndpoint(baseUrl, 'widgets/sync');
            await dio.post(url);
          }
        }
        """,
        encoding="utf-8",
    )

    scan_res = client.post(
        "/api/v1/api-catalog/scan",
        json={
            "source_dir": str(api_dir),
            "chips_dir": str(chips_dir),
            "unipaas_dir": str(unipaas_dir),
            "offline_app_dir": str(offline_dir),
        },
    )
    assert scan_res.status_code == 200, scan_res.text
    sdata = scan_res.json()
    assert sdata["usage_scan"]["endpoints_in_chips"] == 1
    assert sdata["usage_scan"]["endpoints_in_unipaas"] == 1
    assert sdata["usage_scan"]["endpoints_in_mobile_app"] == 1

    # Verify full chain JS -> HTML -> uniPaaS program on OrderTracker endpoint
    tracker_list = client.get("/api/v1/api-catalog", params={"q": "WebOrderTrackerScreen"}).json()
    assert tracker_list["total"] == 1
    tracker = client.get(f"/api/v1/api-catalog/{tracker_list['items'][0]['id']}").json()
    src_types = {u["source_type"] for u in tracker["usages"]}
    assert {"chips_js", "chips_html", "unipaas"} <= src_types
    up_ref = next(u for u in tracker["usages"] if u["source_type"] == "unipaas")
    assert up_ref["target"] == "WebOrderTrackerScreen"
    assert up_ref["program_id"] == 501
    assert up_ref["program_public"] == "WEBORDERTRACKER"
    assert up_ref["program_folder"] == "Orders"

    # Verify Flutter Offline app match on /api/v2/offline/widgets/sync
    widget_list = client.get("/api/v1/api-catalog", params={"q": "offline_sync_client"}).json()
    assert any(i["route"] == "/api/v2/offline/widgets/sync" for i in widget_list["items"])

    # Manual edit of Where Used locations persists and updates FTS
    patch_res = client.patch(
        f"/api/v1/api-catalog/{tracker['id']}",
        json={
            "usages": [
                {
                    "source_type": "external",
                    "area": "Partner Portal: Orders",
                    "target": "PartnerOrderSyncWorker",
                    "relation": "Polls order summary every 5 minutes",
                }
            ]
        },
    )
    assert patch_res.status_code == 200, patch_res.text
    assert patch_res.json()["usages"][0]["target"] == "PartnerOrderSyncWorker"
    assert client.get("/api/v1/api-catalog", params={"q": "PartnerOrderSyncWorker"}).json()["total"] == 1

    # Dedicated scan-usages endpoint preserves custom-edited usages unless overwrite_custom_usages=True
    u_scan = client.post(
        "/api/v1/api-catalog/scan-usages",
        json={
            "chips_dir": str(chips_dir),
            "unipaas_dir": str(unipaas_dir),
            "offline_app_dir": str(offline_dir),
            "overwrite_custom_usages": False,
        },
    )
    assert u_scan.status_code == 200, u_scan.text
    assert u_scan.json()["preserved"] >= 1
    still_custom = client.get(f"/api/v1/api-catalog/{tracker['id']}").json()
    assert still_custom["usages"][0]["target"] == "PartnerOrderSyncWorker"
