# Gene - Dec, 16, 2026: Single source of truth for Studio menus, permissions, audiences, and default access levels
from typing import Any

SUPER_ADMIN_ONLY_MENUS = frozenset({"access_levels"})
SUPER_ADMIN_ONLY_PERMISSIONS = frozenset({"users.delete", "access.manage"})

MENU_CATALOG: list[dict[str, Any]] = [
    {
        "key": "dashboard",
        "label": "Dashboard",
        "description": "Overview KPIs, charts, reader feedback, and unanswered searches.",
        "super_admin_only": False,
    },
    {
        "key": "import",
        "label": "Upload & Scan",
        "description": "Upload Word, Markdown, PDF, HTML, or ZIP bundles for import.",
        "super_admin_only": False,
    },
    {
        "key": "triage",
        "label": "Import Triage",
        "description": "Review duplicate clusters and approve imported drafts.",
        "super_admin_only": False,
    },
    {
        "key": "articles",
        "label": "All Articles",
        "description": "Browse, filter, edit, publish, and organize documentation.",
        "super_admin_only": False,
    },
    # Gene - Dec, 17, 2026: Dedicated Workflows menu for visual business flows, charts, and Mermaid diagrams
    {
        "key": "workflows",
        "label": "Workflows",
        "description": "Create and manage visual business flows, charts, and Mermaid diagrams.",
        "super_admin_only": False,
    },
    # Gene - Dec 19, 2026: Database & Schema Map menu for uniPaaS tables, Range/Locate links, and SQL indexes
    {
        "key": "schema_map",
        "label": "Database Map",
        "description": "Explore uniPaaS tables, inferred Range/Locate column links, SQL indexes, keys, and program usage.",
        "super_admin_only": False,
    },
    # Gene - Dec, 23, 2026: Developer and admin playbook menu for standards, runbooks, SQL, snippets, and tools
    {
        "key": "dev_playbook",
        "label": "Dev Playbook",
        "description": "Developer standards, runbook flows with sub-tasks, SQL/code snippets, QA checklists, and tools.",
        "super_admin_only": False,
    },
    # Gene - Dec 29, 2026: Developer and admin API Reference menu for categorized myFLO API endpoints and parameters
    {
        "key": "api_catalog",
        "label": "API Reference",
        "description": "Categorized myFLO API endpoints (V1, V2, Offline, Scheduler, SignalR) with usage notes and all parameters.",
        "super_admin_only": False,
    },
    # Gene - Dec 26, 2026: Live uniPaaS Broker Monitor menu enabled for all Studio staff access levels
    {
        "key": "broker_monitor",
        "label": "Broker Monitor",
        "description": "Live uniPaaS Broker Monitor traffic chart, active requests, failures, and server diagnostics.",
        "super_admin_only": False,
    },
    {
        "key": "templates",
        "label": "Templates",
        "description": "Manage starter guide layouts and reusable snippet blocks.",
        "super_admin_only": False,
    },
    {
        "key": "media",
        "label": "Media Library",
        "description": "Browse deduplicated screenshots, edit captions, and manage assets.",
        "super_admin_only": False,
    },
    {
        "key": "categories",
        "label": "Categories",
        "description": "View and configure Help Center modules, icons, and display order.",
        "super_admin_only": False,
    },
    {
        "key": "access_levels",
        "label": "Access & Permissions",
        "description": "Configure access levels, menu visibility, and staff permissions.",
        "super_admin_only": True,
    },
    # Gene - Dec 17, 2026: Add Email Templates and Audit & Email Logs Studio menus
    {
        "key": "email_templates",
        "label": "Email Templates",
        "description": "Customize outgoing email templates, preview branding, and send test messages.",
        "super_admin_only": False,
    },
    {
        "key": "audit_logs",
        "label": "Audit & Email Logs",
        "description": "Inspect activity audit trail, outgoing email delivery logs, and CSV exports.",
        "super_admin_only": False,
    },
    # Gene - Dec 22, 2026: Developer and admin only Release Notes & Changelog menu
    {
        "key": "release_notes",
        "label": "Release Notes",
        "description": "Internal release notes, deployment reminders, and version changelog for developers and admins.",
        "super_admin_only": False,
    },
    {
        "key": "settings",
        "label": "Settings & Backup",
        "description": "Manage staff accounts, site & email settings, and database backups.",
        "super_admin_only": False,
    },
]

PERMISSION_CATALOG: list[dict[str, Any]] = [
    {
        "key": "articles.create_edit",
        "group": "Articles & Authoring",
        "label": "Create & Edit Articles",
        "description": "Create new drafts, edit articles, duplicate guides, and roll back revisions.",
        "super_admin_only": False,
    },
    {
        "key": "articles.publish",
        "group": "Articles & Authoring",
        "label": "Publish & Archive Articles",
        "description": "Publish guides live, archive outdated docs, or bulk-publish from triage.",
        "super_admin_only": False,
    },
    {
        "key": "articles.delete",
        "group": "Articles & Authoring",
        "label": "Delete Articles",
        "description": "Permanently delete guides and triage items.",
        "super_admin_only": False,
    },
    {
        "key": "imports.upload",
        "group": "Articles & Authoring",
        "label": "Upload Documents",
        "description": "Upload Word, Markdown, PDF, HTML, or ZIP files into triage.",
        "super_admin_only": False,
    },
    {
        "key": "imports.scan_folder",
        "group": "Articles & Authoring",
        "label": "Scan Server Folders",
        "description": "Run local server folder scans for bulk document ingestion.",
        "super_admin_only": False,
    },
    {
        "key": "templates.manage",
        "group": "Templates, Media & Categories",
        "label": "Create & Edit Templates",
        "description": "Create, update, and duplicate custom article templates and snippets.",
        "super_admin_only": False,
    },
    {
        "key": "templates.delete",
        "group": "Templates, Media & Categories",
        "label": "Delete Custom Templates",
        "description": "Permanently delete custom templates and snippets.",
        "super_admin_only": False,
    },
    {
        "key": "media.upload",
        "group": "Templates, Media & Categories",
        "label": "Upload & Edit Media",
        "description": "Upload screenshots and update Figure captions in Media Library.",
        "super_admin_only": False,
    },
    {
        "key": "media.delete",
        "group": "Templates, Media & Categories",
        "label": "Delete Media Assets",
        "description": "Permanently remove screenshots from media storage.",
        "super_admin_only": False,
    },
    {
        "key": "categories.manage",
        "group": "Templates, Media & Categories",
        "label": "Create & Edit Categories",
        "description": "Add categories, rename modules, update icons, and change sort order.",
        "super_admin_only": False,
    },
    {
        "key": "categories.delete",
        "group": "Templates, Media & Categories",
        "label": "Delete Categories",
        "description": "Remove categories from the Help Center navigation.",
        "super_admin_only": False,
    },
    {
        "key": "users.view",
        "group": "Users, Settings & Security",
        "label": "View Staff Accounts",
        "description": "View staff accounts list and assigned access levels in Settings.",
        "super_admin_only": False,
    },
    {
        "key": "users.manage",
        "group": "Users, Settings & Security",
        "label": "Create & Edit Staff Users",
        "description": "Create staff users, change roles/access levels, disable accounts, and reset passwords.",
        "super_admin_only": False,
    },
    {
        "key": "users.delete",
        "group": "Users, Settings & Security",
        "label": "Delete Staff Users",
        "description": "Permanently delete staff accounts. Restricted to Super Admin.",
        "super_admin_only": True,
    },
    {
        "key": "settings.manage",
        "group": "Users, Settings & Security",
        "label": "Manage Site & Email Settings",
        "description": "Update Help Center title, contact details, and email delivery settings.",
        "super_admin_only": False,
    },
    {
        "key": "backup.download",
        "group": "Users, Settings & Security",
        "label": "Download Portable Backup",
        "description": "Export full SQLite database and media assets as a ZIP backup.",
        "super_admin_only": False,
    },
    {
        "key": "access.manage",
        "group": "Users, Settings & Security",
        "label": "Manage Access Levels",
        "description": "Create access levels and toggle menus or permissions. Restricted to Super Admin.",
        "super_admin_only": True,
    },
    # Gene - Dec 17, 2026: Granular permissions for email templates, audit trail, and email delivery logs
    {
        "key": "email_templates.manage",
        "group": "Users, Settings & Security",
        "label": "Manage Email Templates",
        "description": "Edit built-in email templates, create custom share templates, and send template tests.",
        "super_admin_only": False,
    },
    {
        "key": "audit.view",
        "group": "Users, Settings & Security",
        "label": "View Audit Trail",
        "description": "Inspect and export the staff activity and security audit log.",
        "super_admin_only": False,
    },
    {
        "key": "email_logs.view",
        "group": "Users, Settings & Security",
        "label": "View Email Logs",
        "description": "Inspect and export outgoing SMTP delivery logs and error details.",
        "super_admin_only": False,
    },
    # Gene - Dec 19, 2026: Permission to trigger uniPaaS XML scans, SQL Server metadata syncs, and snapshot imports
    {
        "key": "schema_map.scan",
        "group": "Database & Schema Map",
        "label": "Run Schema & SQL Scans",
        "description": "Run the Rust uniPaaS XML scanner, sync SQL Server metadata, and import schema snapshots.",
        "super_admin_only": False,
    },
    # Gene - Dec 22, 2026: Permission to create, edit, pin, and delete internal developer/admin release notes
    {
        "key": "release_notes.manage",
        "group": "Developer & Releases",
        "label": "Manage Release Notes & Changelog",
        "description": "Create, edit, pin, and delete internal release notes and deployment reminders.",
        "super_admin_only": False,
    },
    # Gene - Dec, 23, 2026: Permission to edit items, sub-tasks, and restore defaults in Dev Playbook
    {
        "key": "dev_playbook.manage",
        "group": "Developer & Releases",
        "label": "Manage Dev Playbook & Snippets",
        "description": "Create, edit, pin, delete, and update sub-tasks in the developer playbook.",
        "super_admin_only": False,
    },
    # Gene - Dec 29, 2026: Permission to edit, scan, and import/export endpoints in API Reference
    {
        "key": "api_catalog.manage",
        "group": "Developer & Releases",
        "label": "Manage & Scan API Reference",
        "description": "Add, edit, delete, scan C# controllers, and import/export API Reference endpoints.",
        "super_admin_only": False,
    },
]

AUDIENCE_CATALOG: list[dict[str, Any]] = [
    {
        "key": "public",
        "label": "Public",
        "description": "Customer-facing guides visible on the Help Center and search.",
        "locked": True,
    },
    {
        "key": "internal",
        "label": "Internal",
        "description": "Internal Support SOPs and staff operational guides.",
        "locked": False,
    },
    {
        "key": "developer",
        "label": "Developer",
        "description": "Technical architecture, REST API docs, and developer notes.",
        "locked": False,
    },
]

ALL_MENU_KEYS = [m["key"] for m in MENU_CATALOG]
ALL_PERMISSION_KEYS = [p["key"] for p in PERMISSION_CATALOG]
ALL_AUDIENCE_KEYS = [a["key"] for a in AUDIENCE_CATALOG]


def _dict_for(keys: list[str], enabled: set[str] | None = None) -> dict[str, bool]:
    target = set(keys) if enabled is None else enabled
    return {k: (k in target) for k in keys}


def normalize_menus(raw: dict[str, Any] | None, is_super_admin: bool = False) -> dict[str, bool]:
    if is_super_admin:
        return {k: True for k in ALL_MENU_KEYS}
    src = raw if isinstance(raw, dict) else {}
    return {
        k: (False if k in SUPER_ADMIN_ONLY_MENUS else bool(src.get(k, False)))
        for k in ALL_MENU_KEYS
    }


def normalize_permissions(raw: dict[str, Any] | None, is_super_admin: bool = False) -> dict[str, bool]:
    if is_super_admin:
        return {k: True for k in ALL_PERMISSION_KEYS}
    src = raw if isinstance(raw, dict) else {}
    return {
        k: (False if k in SUPER_ADMIN_ONLY_PERMISSIONS else bool(src.get(k, False)))
        for k in ALL_PERMISSION_KEYS
    }


def normalize_audiences(raw: list[str] | tuple[str, ...] | None, is_super_admin: bool = False) -> list[str]:
    if is_super_admin:
        return list(ALL_AUDIENCE_KEYS)
    items = set(raw or [])
    items.add("public")
    return [k for k in ALL_AUDIENCE_KEYS if k in items]


def fallback_level_slug_for_role(role: str) -> str:
    return {
        "admin": "super_admin",
        "editor": "editor",
        "developer": "developer",
        "support": "support",
    }.get(role, "support")


DEFAULT_ACCESS_LEVELS: list[dict[str, Any]] = [
    {
        "slug": "super_admin",
        "name": "Super Admin",
        "description": "Full system control including user deletion and access level configuration.",
        "base_role": "admin",
        "is_super_admin": 1,
        "is_system": 1,
        "sort_order": 10,
        "menus": _dict_for(ALL_MENU_KEYS),
        "permissions": _dict_for(ALL_PERMISSION_KEYS),
        "audiences": ["public", "internal", "developer"],
    },
    {
        "slug": "admin",
        "name": "Admin",
        "description": "Operational administrator for docs, settings, and users without user deletion or RBAC edits.",
        "base_role": "admin",
        "is_super_admin": 0,
        "is_system": 1,
        "sort_order": 20,
        "menus": _dict_for(ALL_MENU_KEYS, set(ALL_MENU_KEYS) - SUPER_ADMIN_ONLY_MENUS),
        "permissions": _dict_for(ALL_PERMISSION_KEYS, set(ALL_PERMISSION_KEYS) - SUPER_ADMIN_ONLY_PERMISSIONS),
        "audiences": ["public", "internal", "developer"],
    },
    {
        "slug": "editor",
        "name": "Editor",
        "description": "Lead documentation author across Public, Internal, and Developer content.",
        "base_role": "editor",
        "is_super_admin": 0,
        "is_system": 1,
        "sort_order": 30,
        # "menus": _dict_for(
        #     ALL_MENU_KEYS,
        #     {"dashboard", "import", "triage", "articles", "templates", "media", "categories"},
        # ),
        # Gene - Dec, 17, 2026: Include workflows menu by default for editor access level
        # Gene - Dec 26, 2026: Include broker_monitor menu by default for editor access level
        "menus": _dict_for(
            ALL_MENU_KEYS,
            {"dashboard", "import", "triage", "articles", "workflows", "broker_monitor", "templates", "media", "categories"},
        ),
        "permissions": _dict_for(
            ALL_PERMISSION_KEYS,
            {
                "articles.create_edit",
                "articles.publish",
                "articles.delete",
                "imports.upload",
                "imports.scan_folder",
                "templates.manage",
                "templates.delete",
                "media.upload",
                "media.delete",
                "categories.manage",
            },
        ),
        "audiences": ["public", "internal", "developer"],
    },
    {
        "slug": "developer",
        "name": "Developer",
        "description": "Technical contributor for API and dev docs without destructive deletes or user admin.",
        "base_role": "developer",
        "is_super_admin": 0,
        "is_system": 1,
        "sort_order": 40,
        # "menus": _dict_for(
        #     ALL_MENU_KEYS,
        #     {"dashboard", "import", "triage", "articles", "templates", "media", "categories"},
        # ),
        # Gene - Dec 19, 2026: Include schema_map menu and scan permission by default for developer access level
        # Gene - Dec 22, 2026: Include release_notes menu and manage permission by default for developer access level
        # "menus": _dict_for(
        #     ALL_MENU_KEYS,
        #     {"dashboard", "import", "triage", "articles", "workflows", "schema_map", "release_notes", "templates", "media", "categories"},
        # ),
        # "permissions": _dict_for(
        #     ALL_PERMISSION_KEYS,
        #     {
        #         "articles.create_edit",
        #         "articles.publish",
        #         "imports.upload",
        #         "templates.manage",
        #         "media.upload",
        #         "schema_map.scan",
        #         "release_notes.manage",
        #     },
        # ),
        # Gene - Dec, 23, 2026: Give developers access to dev_playbook by default
        # Gene - Dec 26, 2026: Include broker_monitor menu by default for developer access level
        # Gene - Dec 29, 2026: Include api_catalog menu and manage permission by default for developer access level
        "menus": _dict_for(
            ALL_MENU_KEYS,
            {"dashboard", "import", "triage", "articles", "workflows", "schema_map", "dev_playbook", "api_catalog", "broker_monitor", "release_notes", "templates", "media", "categories"},
        ),
        "permissions": _dict_for(
            ALL_PERMISSION_KEYS,
            {
                "articles.create_edit",
                "articles.publish",
                "imports.upload",
                "templates.manage",
                "media.upload",
                "schema_map.scan",
                "release_notes.manage",
                "dev_playbook.manage",
                "api_catalog.manage",
            },
        ),
        "audiences": ["public", "internal", "developer"],
    },
    {
        "slug": "support",
        "name": "Support",
        "description": "Frontline support staff managing Public guides and Internal SOPs.",
        "base_role": "support",
        "is_super_admin": 0,
        "is_system": 1,
        "sort_order": 50,
        # "menus": _dict_for(
        #     ALL_MENU_KEYS,
        #     {"dashboard", "import", "triage", "articles", "templates", "media", "categories"},
        # ),
        # Gene - Dec, 17, 2026: Include workflows menu by default for support access level
        # Gene - Dec 26, 2026: Include broker_monitor menu by default for support access level
        "menus": _dict_for(
            ALL_MENU_KEYS,
            {"dashboard", "import", "triage", "articles", "workflows", "broker_monitor", "templates", "media", "categories"},
        ),
        "permissions": _dict_for(
            ALL_PERMISSION_KEYS,
            {
                "articles.create_edit",
                "articles.publish",
                "imports.upload",
                "templates.manage",
                "media.upload",
            },
        ),
        "audiences": ["public", "internal"],
    },
]
