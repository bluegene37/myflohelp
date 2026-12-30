# Gene - Dec 12, 2026: Idempotent database initialization and default myFLO seed data
# Gene - Dec, 16, 2026: Seed built-in access levels and assign default levels to existing users
import argparse
import json
# Gene - Dec, 23, 2026: Load built-in Dev Playbook seed JSON from backend/assets
from pathlib import Path
from .auth import hash_password
from .config import ENV_ONLY_SECRET_KEYS, get_settings
# from .database import db_session, init_schema, save_article_content_and_sync, utc_now_iso
# Gene - Dec, 25, 2026: rebuild dev_playbook_fts after seeding built-in playbook entries
# Gene - Dec 29, 2026: rebuild api_catalog_fts after seeding built-in API Reference endpoints
from .database import db_session, init_schema, rebuild_api_catalog_fts, rebuild_dev_playbook_fts, save_article_content_and_sync, utc_now_iso
from .permissions import DEFAULT_ACCESS_LEVELS, fallback_level_slug_for_role
from .services.email_service import seed_default_email_templates
# Gene - Dec, 25, 2026: mark interrupted background jobs as failed on DB startup
from .services.job_runner import fail_stale_jobs
# Gene - Dec 21, 2026: allow deploy scripts to seed default uniPaaS source path idempotently
from .services.runtime_config import ensure_default_schema_scan_config

DEFAULT_CATEGORIES = [
    ("Getting Started", "getting-started", "Rocket", "Onboarding, login, navigation, and first-time setup for myFLO.", 10, "public"),
    ("Job Management & Scheduler", "job-management-scheduler", "Calendar", "Dispatching jobs, scheduler date ranges, technician routes, and workflows.", 20, "public"),
    ("Dashboards & Reporting", "dashboards-reporting", "BarChart3", "MyFlo Dashboard Studio, live KPI views, custom reports, and drill-downs.", 30, "public"),
    ("Mobile App & Field Operations", "mobile-app-field-operations", "Smartphone", "Field technician mobile app, offline sync, maps, photos, and Tap to Pay.", 40, "public"),
    ("Integrations & Email", "integrations-email", "Plug", "Gmail integration, FTP automation, Google SSO, and calendar sync.", 50, "public"),
    ("Billing, Invoicing & Payments", "billing-invoicing-payments", "CreditCard", "Invoices, Stripe NFC payments, credit management, and supplier billing.", 60, "public"),
    ("Release Notes & Updates", "release-notes-updates", "Sparkles", "Monthly feature highlights, enhancements, and customer release notes.", 70, "public"),
    ("Internal Support & Setup", "internal-support-setup", "Shield", "Internal onboarding SOPs, VM configuration, and support playbooks.", 80, "internal"),
    ("Developer & API Documentation", "developer-api-documentation", "Code2", "Magic xpa routes, REST API specs, SQL setup, and technical architecture notes.", 90, "developer"),
]

WELCOME_ARTICLE_MD = """# Welcome to the myFLO Help Center

Find step-by-step user guides, screen help, release notes, and quick troubleshooting answers for **myFLO**.

> [!TIP]
> Press `Ctrl + K` (or `⌘ + K` on Mac) from anywhere in the Help Center to open instant fuzzy search across every guide, section heading, and MyFlo screen key.

## How Guides Are Organized

- **Customer User Guides & How-Tos:** Step-by-step instructions for daily operations in Job Scheduler, Dashboards, Mobile Field App, Billing, and Integrations.
- **Release Notes:** Monthly feature announcements and workflow improvements.
- **Staff Authoring Studio:** Authenticated staff can sign in to import legacy `.docx`, `.md`, `.pdf`, or `.html` files, triage and deduplicate historical archives, edit in Visual or Markdown mode, and export branded PDF or Word guides.

## Getting Additional Assistance

| Channel | Details |
| :--- | :--- |
| **Support Email** | `support@myflo.com.au` |
| **Support Phone** | `02 9146 6210` |
| **Quick Search** | Use the search bar above or press `Ctrl + K` |
"""

# Gene - Dec 14, 2026: Additional starter sample guides seeded in Vercel/staging environments
STAGING_SAMPLE_ARTICLES = [
    {
        "slug": "using-instant-search-and-keyboard-shortcuts",
        "title": "Using Instant Search & Keyboard Shortcuts",
        "summary": "Find guides, screen keys, and headings in milliseconds with Ctrl+K fuzzy autocomplete and FTS5 deep search.",
        "category_slug": "getting-started",
        "audience": "public",
        "doc_type": "how_to",
        "tags": '["search","shortcuts","navigation"]',
        "screen_key": "QUICKSEARCH",
        "content_md": """# Using Instant Search & Keyboard Shortcuts

The myFLO Help Center combines instant client-side fuzzy matching with server-side SQLite FTS5 ranking so you can jump straight to any guide.

## Opening the Command Palette

1. Press `Ctrl + K` (Windows/Linux) or `⌘ + K` (macOS) from any Help Center screen.
2. Start typing a topic, screen name, or keyword such as `Scheduler` or `Invoice`.
3. Use the arrow keys to highlight a match and press `Enter` to open it.

> [!TIP]
> You can also click the top search bar at any time to open **Quick Search** from any page.

## Deep Search & Filters

- Open **Browse All** or submit the home search box to filter results by **Category**, **Document Type**, or **Source Year**.
- Matching snippets highlight the exact section headings and keywords inside each article.
""",
    },
    {
        "slug": "myflo-help-center-staging-release-notes",
        "title": "myFLO Help Center — Staging Release Notes",
        "summary": "Summary of capabilities included in this myFLO Help Center staging build.",
        "category_slug": "release-notes-updates",
        "audience": "public",
        "doc_type": "release_note",
        "tags": '["release-notes","staging","features"]',
        "screen_key": "RELEASENOTES",
        # "content_md": """# myFLO Help Center — Staging Release Notes
        #
        # This staging build lets stakeholders preview the public reader experience, Staff Authoring Studio, and context integration routes.
        #
        # ## Highlights in This Build
        #
        # - **Public Help Reader:** 3-column reading layout with collapsible category navigation, on-this-page scroll-spy TOC, image lightbox, and reader feedback.
        # - **Branded Exports:** Download guides directly as branded Word (`.docx`) documents or open the print-ready PDF view.
        # - **Staff Authoring Studio:** Sign in as staff to upload `.docx`, `.md`, `.pdf`, `.html`, or `.zip` packages, triage duplicate clusters, and edit with live Markdown/WYSIWYG sync.
        #
        # > [!NOTE]
        # > When running on Vercel serverless staging, database edits live in ephemeral `/tmp` storage and reset on cold starts or redeploys.
        # """,
        # Gene - Dec, 22, 2026: drop Vercel /tmp note from sample release notes
        "content_md": """# myFLO Help Center — Staging Release Notes

This staging build lets stakeholders preview the public reader experience, Staff Authoring Studio, and context integration routes.

## Highlights in This Build

- **Public Help Reader:** 3-column reading layout with collapsible category navigation, on-this-page scroll-spy TOC, image lightbox, and reader feedback.
- **Branded Exports:** Download guides directly as branded Word (`.docx`) documents or open the print-ready PDF view.
- **Staff Authoring Studio:** Sign in as staff to upload `.docx`, `.md`, `.pdf`, `.html`, or `.zip` packages, triage duplicate clusters, and edit with live Markdown/WYSIWYG sync.
""",
    },
    {
        "slug": "staff-authoring-and-triage-checklist",
        "title": "Staff Authoring & Document Triage Checklist",
        "summary": "Internal workflow checklist for importing legacy documents, resolving duplicates, and publishing clean guides.",
        "category_slug": "internal-support-setup",
        "audience": "internal",
        "doc_type": "internal_sop",
        "tags": '["sop","triage","authoring"]',
        "screen_key": "STUDIO_TRIAGE",
        "content_md": """# Staff Authoring & Document Triage Checklist

Use this internal SOP when preparing documentation updates in **Authoring Studio**.

## 1. Upload & Scan

1. Open **Studio → Upload & Scan** and drop `.docx`, `.md`, `.pdf`, `.html`, or `.zip` bundles.
2. Review detected year tags and suggested audience (`public`, `internal`, or `developer`).

## 2. Review Import Triage

1. Open **Studio → Import Triage** and inspect grouped duplicate clusters.
2. Promote the authoritative version to **Draft** or **Published**, and mark older copies as **Superseded** or **Archived**.

## 3. Final QA Before Publishing

- Confirm every screenshot has a descriptive caption (`Figure N:`).
- Assign relevant **Screen Keys** so contextual `/help?screen=...` links resolve automatically.
- Verify revision history and test Word/Print export formatting.
""",
    },
    {
        "slug": "chips-context-api-and-embed-guide",
        "title": "Chips Context API & Embed Integration Guide",
        "summary": "Developer reference for contextual help deep links, chromeless iframe embeds, and the JSON context endpoint.",
        "category_slug": "developer-api-documentation",
        "audience": "developer",
        "doc_type": "dev_doc",
        "tags": '["api","chips","embed","mermaid"]',
        "screen_key": "EMBEDAPI",
        "content_md": """# Chips Context API & Embed Integration Guide

Use these built-in routes to connect external myFLO / Chips screens directly to contextual documentation.

## Context Resolution Flow

```mermaid
flowchart LR
  A[Screen Key or Legacy Doc ID] --> B[/api/v1/context]
  B --> C{Match Found?}
  C -->|Yes| D[Return Primary + Related Articles]
  C -->|No| E[Show Fallback Support Message]
```

## Available Integration Endpoints

| Integration Mode | Route Pattern | Notes |
| :--- | :--- | :--- |
| **Full-Page Redirect** | `/help?screen=QUICKSEARCH` | Redirects straight to the primary matching article |
| **Legacy ID Redirect** | `/help?legacyDocId=46159` | Maps legacy numeric doc IDs without client changes |
| **Chromeless Iframe** | `/embed?screen=QUICKSEARCH` | Emits `myflo-help:resize` via `window.parent.postMessage` |
| **JSON Context API** | `/api/v1/context?screen=QUICKSEARCH` | Returns `primaryArticle` and `relatedArticles` |
""",
    },
]

# Gene - Dec, 16, 2026: Built-in article templates and reusable editor snippets
DEFAULT_TEMPLATES = [
    {
        "slug": "tpl-customer-user-guide",
        "name": "Customer User Guide",
        "description": "Standard customer-facing manual with overview, step-by-step screenshots, and FAQ.",
        "template_kind": "article",
        "doc_type": "user_guide",
        "audience": "public",
        "category_slug": "getting-started",
        "icon": "BookOpen",
        "tags_json": '["user-guide","manual"]',
        "content_md": """# Module or Feature User Guide

Short 1-2 sentence overview explaining what this screen or workflow helps the customer achieve.

> [!NOTE]
> **Before you start:** List any required user permissions, myFLO module licenses, or initial settings.

## Overview

Explain when to use this screen and how it fits into the overall myFLO workflow.

## Step-by-Step Instructions

### 1. Open the Screen

1. Navigate to **Module Menu -> Screen Name** in myFLO.
2. Check the default filters or date range before loading records.

### 2. Complete the Main Action

1. Enter or select the required fields described below.
2. Click **Save** or **Confirm** to apply changes.

| Field / Button | Purpose | Notes |
| :--- | :--- | :--- |
| **Field 1** | Describe what this input controls | Required |
| **Field 2** | Optional setting or filter | Defaults to active branch |

## Common Questions & Tips

> [!TIP]
> Add a helpful shortcut or time-saving workflow tip for everyday operators.
""",
    },
    {
        "slug": "tpl-step-by-step-howto",
        "name": "Step-by-Step How-To",
        "description": "Focused task checklist for completing one specific workflow quickly.",
        "template_kind": "article",
        "doc_type": "how_to",
        "audience": "public",
        "category_slug": "getting-started",
        "icon": "ListChecks",
        "tags_json": '["how-to","checklist"]',
        "content_md": """# How to Complete This Task

Quick instructions to accomplish this task in myFLO in just a few minutes.

## Prerequisites

- [ ] Active myFLO login with access to the target screen
- [ ] Any required customer, job, or branch record created

## Steps

1. Open the target screen from the left menu.
2. Select the item you want to update.
3. Review the confirmation prompt and click **Save**.

> [!TIP]
> Verify the updated status appears in the grid before closing the screen.

## What to Check Next

- Confirm related records or notifications updated as expected.
""",
    },
    {
        "slug": "tpl-monthly-release-notes",
        "name": "Monthly Release Notes",
        "description": "Structured announcement highlighting new features, improvements, and fixes.",
        "template_kind": "article",
        "doc_type": "release_note",
        "audience": "public",
        "category_slug": "release-notes-updates",
        "icon": "Sparkles",
        "tags_json": '["release-notes","updates"]',
        "content_md": """# myFLO Release Notes — Month Year

Summary of new capabilities, workflow speedups, and bug fixes included in this release.

## Highlights

- **Feature Name:** Describe the key new capability and how users benefit.
- **Workflow Enhancement:** Outline what changed on an existing screen.

## Improvements & Fixes

| Area | Change Summary | Impact |
| :--- | :--- | :--- |
| **Job Scheduler** | Describe improvement | Faster daily dispatch |
| **Invoicing** | Describe fix | Cleaner PDF output |

> [!IMPORTANT]
> Note any action administrators need to take after upgrading (for example, role permissions or new settings).
""",
    },
    {
        "slug": "tpl-internal-support-sop",
        "name": "Internal Support SOP",
        "description": "Internal support team runbook covering triage, diagnostics, and escalation.",
        "template_kind": "article",
        "doc_type": "internal_sop",
        "audience": "internal",
        "category_slug": "internal-support-setup",
        "icon": "Shield",
        "tags_json": '["sop","support","internal"]',
        "content_md": """# Internal Support SOP — Topic

Standard operating procedure for myFLO support staff handling this issue or setup task.

> [!WARNING]
> **Internal Only:** Do not share server paths, credentials, or internal diagnostics directly with external customers.

## When to Use This SOP

Describe the customer symptom, error message, or onboarding request that triggers this procedure.

## Diagnostic Checklist

1. Confirm customer site version and affected user role.
2. Reproduce or inspect logs on the target environment.
3. Apply the verified resolution steps below.

## Resolution Steps

1. Step one description.
2. Step two description.
3. Confirm with the customer that the workflow works normally.

## Escalation Criteria

- Escalate to Engineering if the issue persists after clearing cache or verifying permissions.
- Include screenshots, user ID, and exact timestamps in the ticket.
""",
    },
    {
        "slug": "tpl-troubleshooting-guide",
        "name": "Troubleshooting Guide",
        "description": "Symptom, root cause, and step-by-step fix format for resolving common errors.",
        "template_kind": "article",
        "doc_type": "how_to",
        "audience": "public",
        "category_slug": "getting-started",
        "icon": "Wrench",
        "tags_json": '["troubleshooting","errors"]',
        "content_md": """# Troubleshooting: Issue Title

Use this guide when users encounter this symptom or error message in myFLO.

## Symptoms

- Error message or unexpected behavior seen on screen.
- Affected screen or workflow step.

## Quick Causes & Fixes

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| Action button disabled | Missing role permission | Ask an admin to grant access |
| Record not visible | Date filter too narrow | Widen the date range filter |

## Step-by-Step Resolution

1. Check the active filters and selected branch.
2. Refresh the screen and retry the action.
3. If the problem continues, take a screenshot of the error and contact myFLO Support.
""",
    },
    {
        "slug": "tpl-developer-api-reference",
        "name": "Developer & API Reference",
        "description": "Technical specification with architecture diagram, endpoint contract, and config notes.",
        "template_kind": "article",
        "doc_type": "dev_doc",
        "audience": "developer",
        "category_slug": "developer-api-documentation",
        "icon": "Code2",
        "tags_json": '["developer","api","architecture"]',
        "content_md": """# Component or API Specification

Technical design and integration details for myFLO developers.

## Architecture Flow

```mermaid
flowchart LR
  Client[Client Screen] --> API[Backend Service]
  API --> DB[(Database)]
```

## Configuration & Endpoints

| Setting / Route | Type | Description |
| :--- | :--- | :--- |
| `GET /api/v1/example` | JSON | Describe payload and auth requirements |

## Edge Cases & Testing Notes

- Document validation rules, timeout behavior, and backward compatibility checks.
""",
    },
    {
        "slug": "snip-prerequisites-callout",
        "name": "Prerequisites Callout",
        "description": "Reusable note box listing permissions and setup prerequisites.",
        "template_kind": "snippet",
        "doc_type": "user_guide",
        "audience": "public",
        "category_slug": "",
        "icon": "Info",
        "tags_json": '["snippet","callout"]',
        "content_md": """> [!NOTE]
> **Prerequisites:** Confirm your user account has permission to open this screen and that the required module is enabled.
""",
    },
    {
        "slug": "snip-screenshot-step-block",
        "name": "Screenshot Step Block",
        "description": "Consistent numbered step heading with placeholder screenshot caption.",
        "template_kind": "snippet",
        "doc_type": "user_guide",
        "audience": "public",
        "category_slug": "",
        "icon": "Image",
        "tags_json": '["snippet","screenshot"]',
        "content_md": """### Step Title

1. Describe the button or field the user interacts with.
2. Verify the confirmation message appears.

*Replace this line with your pasted screenshot and caption (`Figure 1: Screen description`).*
""",
    },
    {
        "slug": "snip-support-contact-table",
        "name": "myFLO Support Contact Block",
        "description": "Standard myFLO support email and phone table for article footers.",
        "template_kind": "snippet",
        "doc_type": "user_guide",
        "audience": "public",
        "category_slug": "",
        "icon": "LifeBuoy",
        "tags_json": '["snippet","support"]',
        "content_md": """## Need More Help?

| Channel | Details |
| :--- | :--- |
| **Support Email** | `support@myflo.com.au` |
| **Support Phone** | `02 9146 6210` |
""",
    },
]


def initialize_database(seed_welcome: bool = True) -> None:
    """Create schema and seed default admin user, categories, settings, and welcome article."""
    settings = get_settings()
    now = utc_now_iso()

    with db_session() as conn:
        init_schema(conn)

        # Gene - Dec, 16, 2026: Seed system access levels before initial admin user creation
        for lvl in DEFAULT_ACCESS_LEVELS:
            conn.execute(
                """
                INSERT OR IGNORE INTO access_levels (
                    slug, name, description, base_role, is_super_admin, is_system,
                    menus_json, permissions_json, audiences_json, sort_order,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    lvl["slug"],
                    lvl["name"],
                    lvl["description"],
                    lvl["base_role"],
                    lvl["is_super_admin"],
                    lvl["is_system"],
                    json.dumps(lvl["menus"]),
                    json.dumps(lvl["permissions"]),
                    json.dumps(lvl["audiences"]),
                    lvl["sort_order"],
                    now,
                    now,
                ),
            )
        level_rows = conn.execute("SELECT id, slug FROM access_levels").fetchall()
        level_id_by_slug = {r["slug"]: r["id"] for r in level_rows}
        super_admin_level_id = level_id_by_slug.get("super_admin")

        # Gene - Dec 17, 2026: Non-destructively backfill new audit/email-template keys onto existing admin level
        admin_lvl = conn.execute(
            "SELECT id, menus_json, permissions_json FROM access_levels WHERE slug = 'admin'"
        ).fetchone()
        if admin_lvl:
            try:
                stored_menus = json.loads(admin_lvl["menus_json"] or "{}")
            except json.JSONDecodeError:
                stored_menus = {}
            try:
                stored_perms = json.loads(admin_lvl["permissions_json"] or "{}")
            except json.JSONDecodeError:
                stored_perms = {}
            changed = False
            for m_key in ("email_templates", "audit_logs"):
                if m_key not in stored_menus:
                    stored_menus[m_key] = True
                    changed = True
            for p_key in ("email_templates.manage", "audit.view", "email_logs.view"):
                if p_key not in stored_perms:
                    stored_perms[p_key] = True
                    changed = True
            if changed:
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, permissions_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(stored_menus), json.dumps(stored_perms), now, admin_lvl["id"]),
                )

        # Gene - Dec, 17, 2026: Enable workflows menu on existing default roles only when key is absent
        for lvl_row in conn.execute(
            "SELECT id, menus_json FROM access_levels WHERE slug IN ('admin', 'editor', 'developer', 'support')"
        ).fetchall():
            try:
                lvl_menus = json.loads(lvl_row["menus_json"] or "{}")
            except json.JSONDecodeError:
                lvl_menus = {}
            if "workflows" not in lvl_menus:
                lvl_menus["workflows"] = True
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_menus), now, lvl_row["id"]),
                )

        # Gene - Dec 19, 2026: Non-destructively backfill schema_map menu and scan permission onto existing admin and developer levels
        for lvl_row in conn.execute(
            "SELECT id, menus_json, permissions_json FROM access_levels WHERE slug IN ('admin', 'developer')"
        ).fetchall():
            try:
                lvl_menus = json.loads(lvl_row["menus_json"] or "{}")
            except json.JSONDecodeError:
                lvl_menus = {}
            try:
                lvl_perms = json.loads(lvl_row["permissions_json"] or "{}")
            except json.JSONDecodeError:
                lvl_perms = {}
            changed = False
            if "schema_map" not in lvl_menus:
                lvl_menus["schema_map"] = True
                changed = True
            if "schema_map.scan" not in lvl_perms:
                lvl_perms["schema_map.scan"] = True
                changed = True
            if changed:
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, permissions_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_menus), json.dumps(lvl_perms), now, lvl_row["id"]),
                )

        # Gene - Dec 22, 2026: Non-destructively backfill release_notes menu and manage permission onto existing admin and developer levels
        for lvl_row in conn.execute(
            "SELECT id, menus_json, permissions_json FROM access_levels WHERE slug IN ('admin', 'developer')"
        ).fetchall():
            try:
                lvl_menus = json.loads(lvl_row["menus_json"] or "{}")
            except json.JSONDecodeError:
                lvl_menus = {}
            try:
                lvl_perms = json.loads(lvl_row["permissions_json"] or "{}")
            except json.JSONDecodeError:
                lvl_perms = {}
            changed = False
            if "release_notes" not in lvl_menus:
                lvl_menus["release_notes"] = True
                changed = True
            if "release_notes.manage" not in lvl_perms:
                lvl_perms["release_notes.manage"] = True
                changed = True
            if changed:
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, permissions_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_menus), json.dumps(lvl_perms), now, lvl_row["id"]),
                )

        # Gene - Dec, 23, 2026: Add dev_playbook keys onto existing admin and developer levels only when absent
        for lvl_row in conn.execute(
            "SELECT id, menus_json, permissions_json FROM access_levels WHERE slug IN ('admin', 'developer')"
        ).fetchall():
            try:
                lvl_menus = json.loads(lvl_row["menus_json"] or "{}")
            except json.JSONDecodeError:
                lvl_menus = {}
            try:
                lvl_perms = json.loads(lvl_row["permissions_json"] or "{}")
            except json.JSONDecodeError:
                lvl_perms = {}
            changed = False
            if "dev_playbook" not in lvl_menus:
                lvl_menus["dev_playbook"] = True
                changed = True
            if "dev_playbook.manage" not in lvl_perms:
                lvl_perms["dev_playbook.manage"] = True
                changed = True
            if changed:
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, permissions_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_menus), json.dumps(lvl_perms), now, lvl_row["id"]),
                )

        # Gene - Dec 26, 2026: Non-destructively backfill broker_monitor menu onto existing staff levels when absent
        for lvl_row in conn.execute(
            "SELECT id, menus_json FROM access_levels WHERE slug IN ('admin', 'editor', 'developer', 'support')"
        ).fetchall():
            try:
                lvl_menus = json.loads(lvl_row["menus_json"] or "{}")
            except json.JSONDecodeError:
                lvl_menus = {}
            if "broker_monitor" not in lvl_menus:
                lvl_menus["broker_monitor"] = True
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_menus), now, lvl_row["id"]),
                )

        # Gene - Dec 29, 2026: Non-destructively backfill api_catalog menu and manage permission onto existing admin and developer levels
        for lvl_row in conn.execute(
            "SELECT id, menus_json, permissions_json FROM access_levels WHERE slug IN ('admin', 'developer')"
        ).fetchall():
            try:
                lvl_menus = json.loads(lvl_row["menus_json"] or "{}")
            except json.JSONDecodeError:
                lvl_menus = {}
            try:
                lvl_perms = json.loads(lvl_row["permissions_json"] or "{}")
            except json.JSONDecodeError:
                lvl_perms = {}
            changed = False
            if "api_catalog" not in lvl_menus:
                lvl_menus["api_catalog"] = True
                changed = True
            if "api_catalog.manage" not in lvl_perms:
                lvl_perms["api_catalog.manage"] = True
                changed = True
            if changed:
                conn.execute(
                    "UPDATE access_levels SET menus_json = ?, permissions_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_menus), json.dumps(lvl_perms), now, lvl_row["id"]),
                )

        # Gene - Dec 12, 2026: Seed default admin user if no users exist yet
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        admin_id = None
        if user_count == 0:
            admin_email = settings.myflo_default_admin_email.lower().strip()
            admin_password = settings.myflo_default_admin_password.strip()
            if admin_email and admin_password:
                # Gene - Dec 14, 2026: Seed initial admin only when explicitly configured via env/.env
                # cur = conn.execute(
                #     """
                #     INSERT INTO users (email, full_name, password_hash, role, is_active, created_at)
                #     VALUES (?, ?, ?, 'admin', 1, ?)
                #     """,
                #     (admin_email, "myFLO Administrator", hash_password(admin_password), now),
                # )
                cur = conn.execute(
                    """
                    INSERT INTO users (email, full_name, password_hash, role, access_level_id, is_active, created_at)
                    VALUES (?, ?, ?, 'admin', ?, 1, ?)
                    """,
                    (
                        admin_email,
                        "myFLO Administrator",
                        hash_password(admin_password),
                        super_admin_level_id,
                        now,
                    ),
                )
                admin_id = cur.lastrowid
        else:
            row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
            admin_id = row["id"] if row else None

        # Backfill access_level_id for existing users missing one
        missing_rows = conn.execute("SELECT id, role FROM users WHERE access_level_id IS NULL").fetchall()
        for urow in missing_rows:
            target_slug = fallback_level_slug_for_role(urow["role"])
            target_id = level_id_by_slug.get(target_slug)
            if target_id is not None:
                conn.execute("UPDATE users SET access_level_id = ? WHERE id = ?", (target_id, urow["id"]))

        # Gene - Dec 12, 2026: Seed default categories idempotently
        for name, slug, icon, desc, sort_order, default_aud in DEFAULT_CATEGORIES:
            conn.execute(
                """
                INSERT OR IGNORE INTO categories
                    (name, slug, icon, description, sort_order, default_audience, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (name, slug, icon, desc, sort_order, default_aud, now),
            )

        # Gene - Dec 12, 2026: Seed default site settings idempotently
        default_settings = {
            "site_name": "myFLO Help Center",
            "support_email": "support@myflo.com.au",
            "support_phone": "02 9146 6210",
        }
        for k, v in default_settings.items():
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (k, v, now),
            )

        # Gene - Dec 18, 2026: Purge legacy integration credentials from SQLite app_settings (.env-only)
        placeholders = ", ".join("?" for _ in ENV_ONLY_SECRET_KEYS)
        legacy_rows = conn.execute(
            f"SELECT key, value FROM app_settings WHERE key IN ({placeholders})",
            ENV_ONLY_SECRET_KEYS,
        ).fetchall()
        env_map = {
            "resend_api_key": (settings.resend_api_key or "").strip(),
            "smtp_username": (settings.myflo_smtp_username or "").strip(),
            "smtp_password": (settings.myflo_smtp_password or "").strip(),
        }
        missing_in_env = [
            r["key"] for r in legacy_rows if (r["value"] or "").strip() and not env_map.get(r["key"])
        ]
        if legacy_rows:
            conn.execute(
                f"DELETE FROM app_settings WHERE key IN ({placeholders})",
                ENV_ONLY_SECRET_KEYS,
            )
        if missing_in_env:
            print(
                "WARNING: Removed legacy SQLite app_settings credentials not yet set in .env: "
                + ", ".join(sorted(missing_in_env))
            )

        # Gene - Dec 22, 2026: Quietly remove retired Gemini settings and ai.standardize permission from upgraded DBs
        conn.execute("DELETE FROM app_settings WHERE key IN ('gemini_api_key', 'gemini_model')")
        for lvl_row in conn.execute("SELECT id, permissions_json FROM access_levels").fetchall():
            try:
                lvl_perms = json.loads(lvl_row["permissions_json"] or "{}")
            except json.JSONDecodeError:
                continue
            if isinstance(lvl_perms, dict) and "ai.standardize" in lvl_perms:
                lvl_perms.pop("ai.standardize", None)
                conn.execute(
                    "UPDATE access_levels SET permissions_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(lvl_perms), now, lvl_row["id"]),
                )

        # Gene - Dec, 16, 2026: Seed built-in article templates and snippets idempotently
        for tpl in DEFAULT_TEMPLATES:
            conn.execute(
                """
                INSERT OR IGNORE INTO article_templates (
                    slug, name, description, template_kind, doc_type, audience,
                    category_slug, icon, tags_json, content_md, is_builtin,
                    created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """,
                (
                    tpl["slug"],
                    tpl["name"],
                    tpl["description"],
                    tpl["template_kind"],
                    tpl["doc_type"],
                    tpl["audience"],
                    tpl["category_slug"],
                    tpl["icon"],
                    tpl["tags_json"],
                    tpl["content_md"],
                    admin_id,
                    now,
                    now,
                ),
            )

        # Gene - Dec 17, 2026: Seed editable built-in email templates idempotently
        seed_default_email_templates(conn, now, admin_id)

        # Gene - Dec, 23, 2026: Seed built-in Dev Playbook items once on fresh installs
        seed_default_dev_playbook(conn, now, admin_id)

        # Gene - Dec 29, 2026: Seed built-in myFLO API Reference catalog from versioned JSON asset
        seed_default_api_catalog(conn, now, admin_id)

        # Gene - Dec, 25, 2026: fail any queued/running background jobs left over from a prior process
        fail_stale_jobs(conn)

        # Gene - Dec 12, 2026: Seed a starter Getting Started article if empty
        if seed_welcome:
            article_count = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
            if article_count == 0:
                cat_row = conn.execute(
                    "SELECT id FROM categories WHERE slug = 'getting-started'"
                ).fetchone()
                cat_id = cat_row["id"] if cat_row else None
                cur = conn.execute(
                    """
                    INSERT INTO articles (
                        slug, title, summary, category_id, audience, doc_type, status,
                        content_md, tags_json, version_label, source_year,
                        author_id, updated_by_id, published_at, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, 'public', 'user_guide', 'published', ?, ?, '1.0', 2026, ?, ?, ?, ?, ?)
                    """,
                    (
                        "welcome-to-myflo-help-center",
                        "Welcome to the myFLO Help Center",
                        "Overview of how to search, browse, and get help in myFLO.",
                        cat_id,
                        WELCOME_ARTICLE_MD,
                        '["getting-started","help","search"]',
                        admin_id,
                        admin_id,
                        now,
                        now,
                        now,
                    ),
                )
                art_id = cur.lastrowid
                save_article_content_and_sync(conn, art_id, WELCOME_ARTICLE_MD)
                conn.execute(
                    """
                    INSERT INTO article_revisions
                        (article_id, revision_number, title, content_md, change_note, change_source, created_by, created_at)
                    VALUES (?, 1, ?, ?, 'Initial starter guide', 'manual', ?, ?)
                    """,
                    (art_id, "Welcome to the myFLO Help Center", WELCOME_ARTICLE_MD, admin_id, now),
                )
                conn.execute(
                    "INSERT INTO article_screen_keys (article_id, screen_key, legacy_doc_id, is_primary) VALUES (?, 'HOME', '', 1)",
                    (art_id,),
                )
                # Gene - Dec, 16, 2026: save_article_content_and_sync already updates FTS5
                # from .database import sync_article_fts
                # sync_article_fts(conn, art_id)

                # Gene - Dec 14, 2026: Seed additional staging sample articles when enabled (e.g., Vercel preview)
                if settings.seed_demo_data_enabled:
                    for sample in STAGING_SAMPLE_ARTICLES:
                        s_cat = conn.execute(
                            "SELECT id FROM categories WHERE slug = ?",
                            (sample["category_slug"],),
                        ).fetchone()
                        s_cat_id = s_cat["id"] if s_cat else None
                        s_cur = conn.execute(
                            """
                            INSERT INTO articles (
                                slug, title, summary, category_id, audience, doc_type, status,
                                content_md, tags_json, version_label, source_year,
                                author_id, updated_by_id, published_at, created_at, updated_at
                            ) VALUES (?, ?, ?, ?, ?, ?, 'published', ?, ?, '1.0', 2026, ?, ?, ?, ?, ?)
                            """,
                            (
                                sample["slug"],
                                sample["title"],
                                sample["summary"],
                                s_cat_id,
                                sample["audience"],
                                sample["doc_type"],
                                sample["content_md"],
                                sample["tags"],
                                admin_id,
                                admin_id,
                                now,
                                now,
                                now,
                            ),
                        )
                        s_art_id = s_cur.lastrowid
                        save_article_content_and_sync(conn, s_art_id, sample["content_md"])
                        conn.execute(
                            """
                            INSERT INTO article_revisions
                                (article_id, revision_number, title, content_md, change_note, change_source, created_by, created_at)
                            VALUES (?, 1, ?, ?, 'Initial staging sample guide', 'manual', ?, ?)
                            """,
                            (s_art_id, sample["title"], sample["content_md"], admin_id, now),
                        )
                        conn.execute(
                            "INSERT INTO article_screen_keys (article_id, screen_key, legacy_doc_id, is_primary) VALUES (?, ?, '', 1)",
                            (s_art_id, sample["screen_key"]),
                        )
                        # Gene - Dec, 16, 2026: save_article_content_and_sync already updates FTS5
                        # sync_article_fts(conn, s_art_id)


# Gene - Dec, 23, 2026: Load and seed built-in Dev Playbook items from JSON asset
DEV_PLAYBOOK_SEED_FILE = Path(__file__).resolve().parents[1] / "assets" / "dev_playbook_seed.json"
DEV_PLAYBOOK_SEED_FLAG_KEY = "dev_playbook_seeded_v1"
# Gene - Dec, 23, 2026: Track seed version so new built-in packs append without restoring deleted items
DEV_PLAYBOOK_SEED_VERSION_KEY = "dev_playbook_seed_version"


def seed_default_dev_playbook(
    conn,
    now: str,
    admin_id: int | None = None,
    only_missing: bool = False,
) -> dict[str, int | bool]:
    """Insert built-in Dev Playbook gems and sub-tasks by seed version, or restore missing defaults."""
    if not DEV_PLAYBOOK_SEED_FILE.is_file():
        return {"seeded": 0, "existing": 0, "skipped": True}

    raw = json.loads(DEV_PLAYBOOK_SEED_FILE.read_text(encoding="utf-8"))
    seed_version = int(raw.get("version") or 1) if isinstance(raw, dict) else 1
    stored_version = 0

    if not only_missing:
        # Gene - Dec, 23, 2026: Support incremental v1 -> v2 seed upgrades
        # flag = conn.execute(
        #     "SELECT value FROM app_settings WHERE key = ?",
        #     (DEV_PLAYBOOK_SEED_FLAG_KEY,),
        # ).fetchone()
        # if flag and str(flag["value"] or "").strip() == "1":
        #     return {"seeded": 0, "existing": 0, "skipped": True}
        ver_row = conn.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (DEV_PLAYBOOK_SEED_VERSION_KEY,),
        ).fetchone()
        if ver_row and str(ver_row["value"] or "").strip().isdigit():
            stored_version = int(str(ver_row["value"]).strip())
        else:
            flag = conn.execute(
                "SELECT value FROM app_settings WHERE key = ?",
                (DEV_PLAYBOOK_SEED_FLAG_KEY,),
            ).fetchone()
            if flag and str(flag["value"] or "").strip() == "1":
                stored_version = 1
        if stored_version >= seed_version:
            return {"seeded": 0, "existing": 0, "skipped": True}

    # raw = json.loads(DEV_PLAYBOOK_SEED_FILE.read_text(encoding="utf-8"))
    items = raw.get("items") if isinstance(raw, dict) else []
    if not isinstance(items, list):
        items = []

    seeded = 0
    updated = 0
    existing_count = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        item_version = int(item.get("seed_version") or 1)
        updated_in_version = int(item.get("updated_in_version") or 0)
        # Gene - Dec, 23, 2026: Allow updated_in_version to refresh untouched built-in rows without resurrecting deleted ones
        # if not only_missing and item_version <= stored_version:
        #     continue
        is_new_for_version = item_version > stored_version
        is_update_for_version = updated_in_version > stored_version
        if not only_missing and not is_new_for_version and not is_update_for_version:
            continue
        slug = str(item.get("slug") or "").strip()
        title = str(item.get("title") or "").strip()
        if not slug or not title:
            continue
        found = conn.execute(
            "SELECT id, is_builtin, updated_by_name FROM dev_playbook_items WHERE slug = ?",
            (slug,),
        ).fetchone()
        tags = item.get("tags") if isinstance(item.get("tags"), list) else []
        subtasks = item.get("subtasks") if isinstance(item.get("subtasks"), list) else []
        if found:
            if (
                not only_missing
                and is_update_for_version
                and bool(found["is_builtin"])
                and str(found["updated_by_name"] or "") == "Built-in Seed"
            ):
                found_id = int(found["id"])
                conn.execute(
                    """
                    UPDATE dev_playbook_items
                    SET title = ?, section = ?, subcategory = ?, summary = ?, content_md = ?,
                        code_snippet = ?, code_language = ?, diagram_kind = ?, diagram_code = ?,
                        tags_json = ?, is_pinned = ?, sort_order = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        title,
                        str(item.get("section") or "snippets"),
                        str(item.get("subcategory") or ""),
                        str(item.get("summary") or ""),
                        str(item.get("content_md") or ""),
                        str(item.get("code_snippet") or ""),
                        str(item.get("code_language") or ""),
                        str(item.get("diagram_kind") or ""),
                        str(item.get("diagram_code") or ""),
                        json.dumps(tags),
                        1 if item.get("is_pinned") else 0,
                        int(item.get("sort_order") or 100),
                        now,
                        found_id,
                    ),
                )
                if subtasks:
                    done_row = conn.execute(
                        "SELECT COUNT(*) FROM dev_playbook_subtasks WHERE item_id = ? AND is_done = 1",
                        (found_id,),
                    ).fetchone()
                    if int(done_row[0] or 0) == 0:
                        conn.execute("DELETE FROM dev_playbook_subtasks WHERE item_id = ?", (found_id,))
                        for idx, st in enumerate(subtasks):
                            if not isinstance(st, dict):
                                continue
                            st_title = str(st.get("title") or "").strip()
                            if not st_title:
                                continue
                            conn.execute(
                                """
                                INSERT INTO dev_playbook_subtasks (
                                    item_id, title, details, command_hint, is_done, sort_order, created_at, updated_at
                                ) VALUES (?, ?, ?, ?, 0, ?, ?, ?)
                                """,
                                (
                                    found_id,
                                    st_title,
                                    str(st.get("details") or ""),
                                    str(st.get("command_hint") or ""),
                                    (idx + 1) * 10,
                                    now,
                                    now,
                                ),
                            )
                updated += 1
            else:
                existing_count += 1
            continue

        if not only_missing and not is_new_for_version:
            continue

        cur = conn.execute(
            """
            INSERT INTO dev_playbook_items (
                slug, title, section, subcategory, summary, content_md,
                code_snippet, code_language, diagram_kind, diagram_code,
                tags_json, is_pinned, is_builtin, sort_order,
                created_by, created_by_name, updated_by, updated_by_name,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                slug,
                title,
                str(item.get("section") or "snippets"),
                str(item.get("subcategory") or ""),
                str(item.get("summary") or ""),
                str(item.get("content_md") or ""),
                str(item.get("code_snippet") or ""),
                str(item.get("code_language") or ""),
                str(item.get("diagram_kind") or ""),
                str(item.get("diagram_code") or ""),
                json.dumps(tags),
                1 if item.get("is_pinned") else 0,
                int(item.get("sort_order") or 100),
                admin_id,
                "Built-in Seed",
                admin_id,
                "Built-in Seed",
                now,
                now,
            ),
        )
        item_id = int(cur.lastrowid)
        for idx, st in enumerate(subtasks):
            if not isinstance(st, dict):
                continue
            st_title = str(st.get("title") or "").strip()
            if not st_title:
                continue
            conn.execute(
                """
                INSERT INTO dev_playbook_subtasks (
                    item_id, title, details, command_hint, is_done, sort_order, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    item_id,
                    st_title,
                    str(st.get("details") or ""),
                    str(st.get("command_hint") or ""),
                    (idx + 1) * 10,
                    now,
                    now,
                ),
            )
        seeded += 1

    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, '1', ?)",
        (DEV_PLAYBOOK_SEED_FLAG_KEY, now),
    )
    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
        (DEV_PLAYBOOK_SEED_VERSION_KEY, str(seed_version), now),
    )
    # Gene - Dec, 25, 2026: keep dev_playbook_fts populated after seeding/updating built-in playbook entries
    rebuild_dev_playbook_fts(conn)
    return {"seeded": seeded, "updated": updated, "existing": existing_count, "skipped": False}


# Gene - Dec 29, 2026: Load and seed built-in myFLO API Reference endpoints from JSON asset
API_CATALOG_SEED_FILE = Path(__file__).resolve().parents[1] / "assets" / "api_catalog_seed.json"
API_CATALOG_SEED_VERSION_KEY = "api_catalog_seed_version"


def seed_default_api_catalog(
    conn,
    now: str,
    admin_id: int | None = None,
    only_missing: bool = False,
) -> dict[str, int | bool]:
    """Insert built-in API Reference endpoints by seed version, or restore missing defaults."""
    if not API_CATALOG_SEED_FILE.is_file():
        return {"seeded": 0, "updated": 0, "existing": 0, "skipped": True}

    raw = json.loads(API_CATALOG_SEED_FILE.read_text(encoding="utf-8"))
    seed_version = int(raw.get("version") or 1) if isinstance(raw, dict) else 1
    stored_version = 0

    if not only_missing:
        ver_row = conn.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (API_CATALOG_SEED_VERSION_KEY,),
        ).fetchone()
        if ver_row and str(ver_row["value"] or "").strip().isdigit():
            stored_version = int(str(ver_row["value"]).strip())
        if stored_version >= seed_version:
            return {"seeded": 0, "updated": 0, "existing": 0, "skipped": True}

    items = raw.get("items") if isinstance(raw, dict) else []
    if not isinstance(items, list):
        items = []

    seeded = 0
    updated = 0
    existing_count = 0

    for item in items:
        if not isinstance(item, dict):
            continue
        slug = str(item.get("slug") or "").strip()
        route = str(item.get("route") or "").strip()
        title = str(item.get("title") or "").strip()
        if not slug or not route or not title:
            continue

        found = conn.execute(
            "SELECT id, is_builtin, is_custom_edited, usages_json FROM api_catalog_endpoints WHERE slug = ?",
            (slug,),
        ).fetchone()

        params_json = json.dumps(item.get("params") if isinstance(item.get("params"), list) else [])
        body_fields_json = json.dumps(item.get("body_fields") if isinstance(item.get("body_fields"), list) else [])
        status_codes_json = json.dumps(item.get("status_codes") if isinstance(item.get("status_codes"), list) else [200])
        tags_json = json.dumps(item.get("tags") if isinstance(item.get("tags"), list) else [])
        # Gene - Dec 30, 2026: Seed Where Used areas and references alongside API catalog endpoints
        usage_areas_json = json.dumps(item.get("usage_areas") if isinstance(item.get("usage_areas"), list) else [])
        usages_json = json.dumps(item.get("usages") if isinstance(item.get("usages"), list) else [])

        if found:
            if not only_missing and bool(found["is_builtin"]) and not bool(found["is_custom_edited"]):
                conn.execute(
                    """
                    UPDATE api_catalog_endpoints
                    SET http_method = ?, route = ?, title = ?, category = ?, api_group = ?,
                        controller_name = ?, action_name = ?, source_file = ?, auth_mode = ?,
                        summary = ?, usage_notes = ?, params_json = ?, body_schema_name = ?,
                        body_fields_json = ?, sample_request = ?, response_shape = ?,
                        status_codes_json = ?, curl_example = ?, tags_json = ?,
                        usage_areas_json = ?, usages_json = ?,
                        is_deprecated = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        str(item.get("http_method") or "GET").upper(),
                        route,
                        title,
                        str(item.get("category") or "system-diagnostics"),
                        str(item.get("api_group") or "v2"),
                        str(item.get("controller_name") or ""),
                        str(item.get("action_name") or ""),
                        str(item.get("source_file") or ""),
                        str(item.get("auth_mode") or "jwt"),
                        str(item.get("summary") or ""),
                        str(item.get("usage_notes") or ""),
                        params_json,
                        str(item.get("body_schema_name") or ""),
                        body_fields_json,
                        str(item.get("sample_request") or ""),
                        str(item.get("response_shape") or ""),
                        status_codes_json,
                        str(item.get("curl_example") or ""),
                        tags_json,
                        usage_areas_json,
                        usages_json,
                        1 if item.get("is_deprecated") else 0,
                        now,
                        int(found["id"]),
                    ),
                )
                updated += 1
            elif not only_missing and (found["usages_json"] or "[]").strip() in ("", "[]") and usages_json != "[]":
                # Gene - Dec 30, 2026: Backfill Where Used references onto custom-edited built-in rows without overwriting custom prose
                conn.execute(
                    """
                    UPDATE api_catalog_endpoints
                    SET usage_areas_json = ?, usages_json = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (usage_areas_json, usages_json, now, int(found["id"])),
                )
                updated += 1
            else:
                existing_count += 1
            continue

        conn.execute(
            """
            INSERT INTO api_catalog_endpoints (
                slug, http_method, route, title, category, api_group,
                controller_name, action_name, source_file, auth_mode,
                summary, usage_notes, params_json, body_schema_name,
                body_fields_json, sample_request, response_shape,
                status_codes_json, curl_example, tags_json,
                usage_areas_json, usages_json,
                is_deprecated, is_builtin, is_custom_edited,
                created_by, created_by_name, updated_by, updated_by_name,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?, ?, ?)
            """,
            (
                slug,
                str(item.get("http_method") or "GET").upper(),
                route,
                title,
                str(item.get("category") or "system-diagnostics"),
                str(item.get("api_group") or "v2"),
                str(item.get("controller_name") or ""),
                str(item.get("action_name") or ""),
                str(item.get("source_file") or ""),
                str(item.get("auth_mode") or "jwt"),
                str(item.get("summary") or ""),
                str(item.get("usage_notes") or ""),
                params_json,
                str(item.get("body_schema_name") or ""),
                body_fields_json,
                str(item.get("sample_request") or ""),
                str(item.get("response_shape") or ""),
                status_codes_json,
                str(item.get("curl_example") or ""),
                tags_json,
                usage_areas_json,
                usages_json,
                1 if item.get("is_deprecated") else 0,
                admin_id,
                "Built-in Seed",
                admin_id,
                "Built-in Seed",
                now,
                now,
            ),
        )
        seeded += 1

    conn.execute(
        "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
        (API_CATALOG_SEED_VERSION_KEY, str(seed_version), now),
    )
    rebuild_api_catalog_fts(conn)
    return {"seeded": seeded, "updated": updated, "existing": existing_count, "skipped": False}


if __name__ == "__main__":
    # Gene - Dec 21, 2026: support optional default schema source directory seeding during deployment
    parser = argparse.ArgumentParser(description="Initialize myFLO Help Center database.")
    parser.add_argument(
        "--default-schema-source-dir",
        default="",
        help="Optional uniPaaS source folder path to seed when unset.",
    )
    cli_args = parser.parse_args()
    initialize_database()
    if cli_args.default_schema_source_dir.strip():
        with db_session() as conn:
            seed_result = ensure_default_schema_scan_config(
                conn,
                cli_args.default_schema_source_dir.strip(),
            )
        print(f"Schema scan default check: {seed_result}")
    print("Database initialized successfully.")
