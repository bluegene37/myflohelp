# Gene - Dec 12, 2026: Idempotent database initialization and default myFLO seed data
from .auth import hash_password
from .config import get_settings
from .database import db_session, init_schema, save_article_content_and_sync, utc_now_iso

DEFAULT_CATEGORIES = [
    ("Getting Started", "getting-started", "Rocket", "Onboarding, login, navigation, and first-time setup for myFLO.", 10, "public"),
    ("Job Management & Scheduler", "job-management-scheduler", "Calendar", "Dispatching jobs, scheduler date ranges, technician routes, and workflows.", 20, "public"),
    ("Dashboards & Reporting", "dashboards-reporting", "BarChart3", "MyFlo Dashboard Studio, live KPI views, custom reports, and drill-downs.", 30, "public"),
    ("Mobile App & Field Operations", "mobile-app-field-operations", "Smartphone", "Field technician mobile app, offline sync, maps, photos, and Tap to Pay.", 40, "public"),
    ("Integrations & Email", "integrations-email", "Plug", "Gmail integration, FTP automation, Google SSO, Gemini AI, and calendar sync.", 50, "public"),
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
> You can also click the top search bar at any time to switch between **Instant Search** and **Ask AI** when Gemini AI is configured.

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
        "content_md": """# myFLO Help Center — Staging Release Notes

This staging build lets stakeholders preview the public reader experience, Staff Authoring Studio, and context integration routes.

## Highlights in This Build

- **Public Help Reader:** 3-column reading layout with collapsible category navigation, on-this-page scroll-spy TOC, image lightbox, and reader feedback.
- **Branded Exports:** Download guides directly as branded Word (`.docx`) documents or open the print-ready PDF view.
- **Staff Authoring Studio:** Sign in as staff to upload `.docx`, `.md`, `.pdf`, `.html`, or `.zip` packages, triage duplicate clusters, and edit with live Markdown/WYSIWYG sync.

> [!NOTE]
> When running on Vercel serverless staging, database edits live in ephemeral `/tmp` storage and reset on cold starts or redeploys.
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


def initialize_database(seed_welcome: bool = True) -> None:
    """Create schema and seed default admin user, categories, settings, and welcome article."""
    settings = get_settings()
    now = utc_now_iso()

    with db_session() as conn:
        init_schema(conn)

        # Gene - Dec 12, 2026: Seed default admin user if no users exist yet
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        admin_id = None
        if user_count == 0:
            admin_email = settings.myflo_default_admin_email.lower().strip()
            admin_password = settings.myflo_default_admin_password.strip()
            if admin_email and admin_password:
                # Gene - Dec 14, 2026: Seed initial admin only when explicitly configured via env/.env
                cur = conn.execute(
                    """
                    INSERT INTO users (email, full_name, password_hash, role, is_active, created_at)
                    VALUES (?, ?, ?, 'admin', 1, ?)
                    """,
                    (
                        admin_email,
                        "myFLO Administrator",
                        hash_password(admin_password),
                        now,
                    ),
                )
                admin_id = cur.lastrowid
        else:
            row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
            admin_id = row["id"] if row else None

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
            "gemini_model": settings.gemini_model,
            "gemini_api_key": settings.gemini_api_key or "",
        }
        for k, v in default_settings.items():
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (k, v, now),
            )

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
                from .database import sync_article_fts
                sync_article_fts(conn, art_id)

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
                        sync_article_fts(conn, s_art_id)


if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully.")
