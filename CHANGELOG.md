# Changelog

Internal developer and admin release history for myFLO Help Center.

## v1.2.48 (2026-12-30) `9a78fc5`
**feat: add federated search, API OpenAPI/audit/Try-It, SQL index advisor, and broker telemetry**

- [feature] feat: add federated search, API OpenAPI/audit/Try-It, SQL index advisor, and broker telemetry

## v1.2.47 (2026-12-30) `55422bf`
**feat(api-catalog): add Where Used tracing across uniPaaS, Chips HTML/JS, and Mobile/Offline App**

- [infra] feat(api-catalog): add Where Used tracing across uniPaaS, Chips HTML/JS, and Mobile/Offline App

## v1.2.46 (2026-12-29) `f7438ae`
**fix: prevent fallback card flash during /help screen redirects**

- [fix] fix: prevent fallback card flash during /help screen redirects

## v1.2.45 (2026-12-29) `741cad1`
**fix: eliminate SQLite write-lock timeouts during Database Map scans**

- [fix] fix: eliminate SQLite write-lock timeouts during Database Map scans

## v1.2.44 (2026-12-29) `eebe064`
**fix: auto-collapse Studio sidebar only on Database Map**

- [fix] fix: auto-collapse Studio sidebar only on Database Map

## v1.2.43 (2026-12-29) `0e7be21`
**feat: add categorized developer API Reference with C# controller scanner and full params**

- [feature] feat: add categorized developer API Reference with C# controller scanner and full params

## v1.2.42 (2026-12-26) `7337bca`
**feat: add browser sound, Chrome notifications, top-bar Alert Pill, and Cause Drawer**

- [feature] feat: add browser sound, Chrome notifications, top-bar Alert Pill, and Cause Drawer

## v1.2.41 (2026-12-26) `5d9650d`
**feat: add configurable Broker Monitor alert and warning rules engine**

- [feature] feat: add configurable Broker Monitor alert and warning rules engine

## v1.2.40 (2026-12-26) `3274adb`
**feat: show all 4 scrollable expandable request tables in Broker Monitor**

- [feature] feat: show all 4 scrollable expandable request tables in Broker Monitor

## v1.2.39 (2026-12-26) `721fc17`
**feat: group Studio sidebar into collapsible parent menus with Logs submenu**

- [feature] feat: group Studio sidebar into collapsible parent menus with Logs submenu

## v1.2.38 (2026-12-26) `60dc232`
**feat: default Broker Monitor traffic chart to gradient lines**

- [feature] feat: default Broker Monitor traffic chart to gradient lines

## v1.2.37 (2026-12-26) `19a410d`
**feat: add 12 hr / 24 hr time option at bottom of Broker Monitor chart**

- [feature] feat: add 12 hr / 24 hr time option at bottom of Broker Monitor chart

## v1.2.36 (2026-12-26) `9e917c1`
**feat: add selectable Up/Down Diff, Server Uptime, Load Share, and dual charts to Broker Monitor**

- [feature] feat: add selectable Up/Down Diff, Server Uptime, Load Share, and dual charts to Broker Monitor

## v1.2.35 (2026-12-26) `80aec77`
**feat: add live Broker Monitor proxy and modern Studio dashboard**

- [feature] feat: add live Broker Monitor proxy and modern Studio dashboard

## v1.2.34 (2026-12-26) `766315b`
**feat: full-stack security, SQLite concurrency, Studio UX, Schema Map, Rust scanner, and web20 CI/CD overhaul**

- [security] feat: full-stack security, SQLite concurrency, Studio UX, Schema Map, Rust scanner, and web20 CI/CD overhaul

## v1.2.33 (2026-12-25) `9ff6eb7`
**Fix backup.ps1 PowerShell 5.1 quoting and run staged backup on web20 deploy**

- [fix] Fix backup.ps1 PowerShell 5.1 quoting and run staged backup on web20 deploy

## v1.2.32 (2026-12-25) `eaccf89`
**Upgrade public reader/search, Studio editorial safety, Schema Map diff & impact reports, and Dev Playbook FTS5**

- [feature] Upgrade public reader/search, Studio editorial safety, Schema Map diff & impact reports, and Dev Playbook FTS5

## v1.2.31 (2026-12-25) `62d15e2`
**Harden CSRF, upload validation, ETag caching, background jobs, system health, and Vitest CI**

- [infra] Harden CSRF, upload validation, ETag caching, background jobs, system health, and Vitest CI

## v1.2.30 (2026-12-25) `8fd58f6`
**Harden security, RBAC scoping, mobile layout, and deploy scripts for production QA**

- [security] Harden security, RBAC scoping, mobile layout, and deploy scripts for production QA

## v1.2.29 (2026-12-23) `8da36cc`
**Add v5 server-discovered runbooks, standards, and tool catalogs to Dev Playbook**

- [feature] Add v5 server-discovered runbooks, standards, and tool catalogs to Dev Playbook

## v1.2.28 (2026-12-23) `f0ec485`
**Update Dev Playbook team workflows to TortoiseSVN and mark Git as personal**

- [infra] Update Dev Playbook team workflows to TortoiseSVN and mark Git as personal

## v1.2.27 (2026-12-23) `6a3f302`
**Expand Dev Playbook with jQuery 3, Bootstrap 5, uniPaaS, and SQL Server tips and tools**

- [feature] Expand Dev Playbook with jQuery 3, Bootstrap 5, uniPaaS, and SQL Server tips and tools

## v1.2.26 (2026-12-23) `cb54d47`
**Add developer-only Dev Playbook menu with scrubbed sheet gems, sub-tasks, and flow diagrams**

- [feature] Add developer-only Dev Playbook menu with scrubbed sheet gems, sub-tasks, and flow diagrams

## v1.2.25 (2026-12-22) `d41b209`
**Remove AI features and Markdown copy/export actions**

- [feature] Remove AI features and Markdown copy/export actions

## v1.2.24 (2026-12-22) `3824e95`
**Split Studio dashboard toggles into 9 colored charts**

- [feature] Split Studio dashboard toggles into 9 colored charts

## v1.2.23 (2026-12-22) `f90ac39`
**Make Studio Settings cards collapsible with env collapsed by default**

- [feature] Make Studio Settings cards collapsible with env collapsed by default

## v1.2.22 (2026-12-22) `3ae4cfb`
**Replace text-only Studio action buttons with Lucide icons and tooltips**

- [infra] Replace text-only Studio action buttons with Lucide icons and tooltips

## v1.2.21 (2026-12-22) `4cd813f`
**Column callers, query speedups, bundle split, and internal release notes**

Tracks every program using a column even without table links, cuts slow Database Map queries by 10x to 800x, trims the initial JS bundle from 307 KB to 66 KB, and adds this developer and admin changelog.

> Deploy note: Run Scan Now in Database Map after deploying if the server has not yet rescanned with the updated unipaas-scanner.exe.

- [feature] Added form, call_arg, and sql_where column usage tracking in unipaas-scanner.exe, plus Called By caller chains and a pre-rescan SQL fallback for unlinked columns (0cf6b4b).
- [performance] Optimized schema_map SQLite queries on the 215 MB snapshot: links?program= dropped from ~16.3s to 232ms, tables?q=iodLmInstructions dropped from 3.93s to 9.6ms, default Split List tables dropped from 129ms to 1.6ms, and default Split List programs dropped from 705ms to 0.9ms.
- [performance] Added GZipMiddleware (>= 1 KB), SQLite cache_size=-16000 and temp_store=MEMORY, batched article list queries, and include_previews=false for Split List and SQL Converter pickers.
- [performance] Lazy-loaded non-home routes, CommandPalette, ProgramSqlPanel, ColumnGraphCanvas, and ProgramGraphCanvas. Initial entry chunk dropped from 307.4 KB to 65.8 KB (20.2 KB gzip), and StudioSchemaMapView dropped from 302.6 KB to 244.1 KB.
- [ux] Added 1-click matched column chips on Database Map table search results, shareable URL query deep links, Copy Name and Copy Link buttons, clear buttons on search boxes, / and Esc shortcuts, and Home loading skeletons.
- [feature] Added developer and admin only Release Notes and Changelog inside Studio with version overrides, Markdown export, and automatic release-version workflow sync.

## v1.2.19 (2026-12-22) `54bcd61`
**Expandable table child columns and column impact mapping**

Added inline column tree expansion inside Database Map table lists along with a dedicated Column Focus inspector and impact graph.

- [feature] Added expandable child column trees per table with cached outgoing link, incoming link, and program usage counts.
- [feature] Added ColumnGraphCanvas and Column Focus tabs showing connected columns, indexes, and programs touching a selected column.

## v1.2.18 (2026-12-22) `aecaf99`
**Remove Vercel support and add collapsible Studio sidebar**

Simplified the repo to target self-hosted web20 exclusively and freed up horizontal space in Studio.

- [infra] Removed Vercel serverless config, env detection, and compatibility branches so builds and runtime only target web20.
- [ux] Added a collapsible desktop Studio sidebar that auto-collapses on Database Map and expands on other views.

## v1.2.17 (2026-12-22) `f6c01cb`
**Scroll lazy loading in Database Map lists**

Replaced Prev and Next pagination buttons in Database Map split lists with scroll-triggered batch loading.

- [ux] Loaded 60-item batches on scroll across Tables, Programs, and SQL Converter pickers with duplicate guards and stable tie-breaker ordering.

## v1.2.16 (2026-12-21) `3d8897f`
**SQL Converter filter and task jump polish**

Fixed task selection edge cases when filtering logic-only tasks or jumping straight to SQL.

- [fix] Reset hidden logic-only task selection when toggling SQL Only, and expanded child tasks automatically on direct SQL jumps.

## v1.2.15 (2026-12-21) `48b5b30`
**Default uniPaaS source path seeding and README docs**

Seeded the default uniPaaS source path during web20 deploys and documented Database Map workflows in README.

- [infra] Updated deploy-web20.ps1 and init_db.py to seed the default uniPaaS source path idempotently when unset.
- [ux] Added Database Map and uniPaaS SQL Converter setup notes to README.md.

## v1.2.14 (2026-12-21) `66deac6`
**SQL Converter compact tree and Program ID sorting**

Merged child tasks into the first picker column and changed the default sort order to ascending Program ID.

- [ux] Displayed subtask trees inline inside the left SQL Converter program list to give the SQL pane more width.
- [ux] Defaulted Database Map program sorting to ascending Program ID and supported #ID lookups.

## v1.2.13 (2026-12-21) `c99281f`
**Initial inline SQL Converter child task tree**

Added ProgramTaskTree so subtask selection lives inside the left picker column.

- [ux] Moved SQL Converter subtask browsing into the collapsible left column.

## v1.2.12 (2026-12-21) `d30e936`
**Snapshot upload progress and Super Admin env config**

Added live upload progress tracking for large JSON snapshots and a Super Admin environment configuration table.

- [feature] Added XHR upload progress bar, processing spinner, elapsed timer, and completion counts for schema snapshot imports.
- [security] Added a masked Super Admin environment configuration table with read-only secret guards.

## v1.2.11 (2026-12-21) `178e3c6`
**SQL Converter workbench redesign and scanner fix**

Redesigned the SQL Converter workbench with Parameterized and Executable modes and fixed a Rust parser condition leak.

- [feature] Added fullscreen mode, Parameterized vs Executable SQL toggle, caller preview chips, and parameter inspector in ProgramSqlPanel.
- [fix] Fixed a LogicLines condition leak in tools/unipaas-scanner/src/programs.rs.

## v1.2.10 (2026-12-19) `903d733`
**Automated scanner builds and GitHub Releases**

Compiled Windows unipaas-scanner.exe in CI and published tagged GitHub Releases automatically.

- [infra] Added build-scanner-windows job to ci-cd-web20.yml and synced unipaas-scanner.exe on deploy.
- [infra] Added automatic GitHub Release creation in release-version.yml.

## v1.2.9 (2026-12-19) `dbf8761`
**uniPaaS SQL conversion and caller argument bindings**

Added per-task T-SQL conversion output and caller-to-parameter bindings inside Database Map.

- [feature] Stored converted T-SQL statements in schema_program_tasks and caller argument bindings on schema_program_calls.

## v1.2.8 (2026-12-19) `f57f510`
**Program links and saved folder 1-click scanning**

Added program-to-program call navigation and saved scan folders with 1-click refresh.

- [feature] Added saved scan folder CRUD, safe server folder browser, and ProgramGraphCanvas.

## v1.2.7 (2026-12-19) `97e90cb`
**Database Map Card Grid, Full Map, and trail**

Added Card Grid and Full Map views alongside connected table previews and breadcrumb history.

- [ux] Added Split List, Card Grid, and Full Map toggles plus clickable peer table chips and a cross-entity navigation trail.

## v1.2.6 (2026-12-19) `d5f0e46`
**Database Map Studio module and Rust XML scanner**

Introduced Database Map backed by a native Rust uniPaaS XML scanner and optional SQL Server metadata sync.

- [feature] Added schema_map router, StudioSchemaMapView, RBAC schema_map menu and scan permission, and tools/unipaas-scanner.

## v1.2.5 (2026-12-19) `5ada964`
**Media Library categories**

Added category assignment and filtering for uploaded Media Library screenshots.

- [feature] Added category_id migration on media_assets and category upload/filter controls in Studio.

## v1.2.4 (2026-12-18) `2bfddbb`
**Gmail SMTP preset and .env-only secrets**

Added a Gmail SMTP preset and moved integration API keys and passwords strictly out of SQLite into .env.

- [security] Purged legacy integration secrets from app_settings and enforced .env-only storage for Gemini, Resend, and SMTP credentials.
- [feature] Added Gmail SMTP preset with App Password whitespace normalization.

## v1.2.3 (2026-12-17) `6b97ec3`
**myFLO workflow starter templates**

Added ready-to-use myFLO business and operational workflow starter templates.

- [feature] Seeded operational starter workflow diagrams inside the Workflows gallery.

## v1.2.2 (2026-12-17) `b750425`
**Dedicated Workflows menus and thumbnails**

Added dedicated public and Studio Workflows pages with live SVG thumbnails.

- [feature] Added is_workflow filtering, WorkflowsView, StudioWorkflowsView, and WorkflowThumbnail.

## v1.2.1 (2026-12-17) `3be8a3d`
**No-cache index.html and stale chunk recovery**

Stopped browsers and IIS ARR from serving stale SPA index files across deploys.

- [fix] Added no-cache headers on index.html, 1-year immutable headers on hashed /assets files, and one-shot auto-reload on chunk load errors.

## v1.2.0 (2026-12-17) `32a71c5`
**Auth recovery hardening and diagram builder**

Hardened password reset and session revocation alongside an interactive Workflow, Chart.js, and Mermaid diagram builder.

- [security] Added token_version JWT revocation on password changes/resets and signed Resend webhook verification.
- [feature] Added WorkflowBuilderModal with SVG/PNG export and strict Mermaid security level.

## v1.1.9 (2026-12-17) `e836e8a`
**Active email provider status and sandbox warnings**

Surfaced active email provider status, Resend sandbox warnings, and unsaved-change guards in Settings.

- [ux] Displayed active provider metadata in /api/v1/runtime and warned staff when Resend uses its sandbox sender.

## v1.1.8 (2026-12-17) `cac1d8a`
**Exclusive 1-of-4 active email provider selector**

Clarified Settings UI so only one email provider is shown as active at a time.

- [ux] Showed exclusive active provider state across SMTP, Gmail, Mandrill, and Resend.

## v1.1.7 (2026-12-17) `b426700`
**Resend REST API email provider**

Added Resend REST API delivery alongside SMTP and Mandrill.

- [feature] Supported Resend single and batch sending with provider-specific sender isolation.

## v1.1.6 (2026-12-17) `4d9cc45`
**Audit trail, email logs, email templates, and Mandrill**

Added keyset-paginated audit logs, email delivery logs, editable email templates, and Mandrill support.

- [feature] Added StudioAuditLogsView, StudioEmailTemplatesView, CSV exports, and secret redaction in logs.
- [feature] Added Mandrill provider configuration and a live global email enable toggle.

## v1.1.5 (2026-12-17) `077d99e`
**SMTP email sending for resets and document sharing**

Added outgoing SMTP email support for user password reset links and sharing articles.

- [feature] Added email router, password reset screen, and document share modal.

## v1.1.3 (2026-12-16) `3508dc4`
**Super Admin Access Levels and granular permissions**

Added customizable access levels with per-menu visibility, granular permissions, and audience scoping.

- [security] Added StudioAccessLevelsView, backend RBAC dependencies, and non-destructive role backfills.

## v1.1.2 (2026-12-16) `08fa344`
**Interactive Studio dashboard analytics**

Added Chart.js analytics charts inside the Studio dashboard.

- [feature] Added lazy-loaded charts-vendor chunk and analytics endpoints scoped by staff role.

## v1.1.1 (2026-12-16) `a775328`
**web20 CI/CD pipeline and rollback support**

Connected GitHub Actions CI/CD to self-hosted Windows web20 with automated backups and rollback snapshots.

- [infra] Added ci-cd-web20.yml, deploy-web20.ps1, rollback-web20.ps1, and version.json integration.

## v1.1.0 (2026-12-16) `326ee00`
**Full-width reader, Template Studio, and auto versioning**

Upgraded the reading experience, added reusable article templates, sped up auth hashing, and enabled automatic version bumps.

- [feature] Added full-width Help Reader layout, Template Studio, and Media Library improvements.
- [infra] Added Auto Release Version GitHub workflow updating version.json and frontend/package.json.
