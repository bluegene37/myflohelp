# Gene - Dec 12, 2026: SQLite WAL + FTS5 database connection, schema, and search index sync
from contextlib import contextmanager
from datetime import datetime, timezone
import json
# Gene - Dec, 16, 2026: Track initialized DB path so schema migrations run cleanly on existing DBs
from pathlib import Path
import sqlite3
import threading
from typing import Any, Callable, Iterator
from .config import get_settings
from .markdown_utils import (
    extract_headings_text,
    render_markdown_to_html_and_toc,
    toc_to_json,
)


def utc_now_iso() -> str:
    """Return current UTC ISO-8601 timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_db_init_lock = threading.Lock()
# Gene - Dec, 16, 2026: Track last initialized DB path so upgrades apply tables to existing DBs
_db_initialized_path: Path | None = None


def ensure_database_ready() -> None:
    """Lazily initialize schema and seed data once per active SQLite path."""
    global _db_initialized_path
    settings = get_settings()
    settings.ensure_directories()
    # Gene - Dec, 16, 2026: Run idempotent init_db when switching DB path or upgrading an existing file
    # if settings.db_path.exists():
    #     return
    target_path = settings.db_path.resolve()
    if _db_initialized_path == target_path and target_path.exists():
        return
    with _db_init_lock:
        if _db_initialized_path == target_path and target_path.exists():
            return
        # Gene - Dec 14, 2026: Lazy import avoids circular dependency with init_db during cold starts
        from .init_db import initialize_database

        initialize_database(seed_welcome=True)
        _db_initialized_path = target_path


def open_connection(db_path=None) -> sqlite3.Connection:
    """Open a configured SQLite connection with foreign keys and busy timeout enabled."""
    settings = get_settings()
    path = db_path or settings.db_path
    conn = sqlite3.connect(str(path), check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    # Gene - Dec, 16, 2026: Moved PRAGMA journal_mode=WAL to init_schema so reads don't take a write lock
    # try:
    #     conn.execute("PRAGMA journal_mode=WAL")
    # except sqlite3.OperationalError:
    #     # Gene - Dec 14, 2026: Fallback cleanly if ephemeral/container filesystem disallows WAL
    #     pass
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=NORMAL")
    # Gene - Dec 26, 2026: Align busy_timeout (15000ms) with sqlite3.connect(timeout=15.0) to prevent premature lock errors
    conn.execute("PRAGMA busy_timeout=15000")
    # Gene - Dec 22, 2026: Larger page cache and in-memory temp tables for faster schema_map sorts and joins
    conn.execute("PRAGMA cache_size=-16000")
    conn.execute("PRAGMA temp_store=MEMORY")
    return conn


@contextmanager
def db_session(db_path=None) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a SQLite connection that commits on success or rolls back."""
    conn = open_connection(db_path)
    try:
        yield conn
        if conn.in_transaction:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency providing a per-request SQLite connection."""
    ensure_database_ready()
    conn = open_connection()
    try:
        yield conn
        # Gene - Dec, 16, 2026: Only commit when a write transaction was opened
        if conn.in_transaction:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# Gene - Dec 30, 2026: Run non-critical analytics/housekeeping writes with a short busy timeout so public GET endpoints never time out during scans
def try_best_effort_write(
    conn: sqlite3.Connection,
    write_fn: Callable[[sqlite3.Connection], Any],
    timeout_ms: int = 250,
) -> bool:
    """Attempt a non-critical SQLite write with a short busy timeout; return False if another writer holds the WAL lock."""
    clamped_ms = max(10, int(timeout_ms))
    try:
        prev_row = conn.execute("PRAGMA busy_timeout").fetchone()
        prev_timeout = int(prev_row[0]) if prev_row is not None else 15000
    except sqlite3.OperationalError:
        prev_timeout = 15000

    already_in_tx = bool(conn.in_transaction)
    savepoint_name = "_myflo_best_effort"
    try:
        conn.execute(f"PRAGMA busy_timeout={clamped_ms}")
        if already_in_tx:
            conn.execute(f"SAVEPOINT {savepoint_name}")
            write_fn(conn)
            conn.execute(f"RELEASE SAVEPOINT {savepoint_name}")
        else:
            write_fn(conn)
            if conn.in_transaction:
                conn.commit()
        return True
    except sqlite3.OperationalError as exc:
        msg = str(exc).lower()
        if "locked" in msg or "busy" in msg:
            if already_in_tx:
                try:
                    conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint_name}")
                    conn.execute(f"RELEASE SAVEPOINT {savepoint_name}")
                except sqlite3.OperationalError:
                    pass
            elif conn.in_transaction:
                try:
                    conn.rollback()
                except sqlite3.OperationalError:
                    pass
            return False
        raise
    finally:
        try:
            conn.execute(f"PRAGMA busy_timeout={prev_timeout}")
        except sqlite3.OperationalError:
            pass


SCHEMA_SQL = """
-- Gene - Dec 12, 2026: Core schema for myFLO Help Center (SQLite WAL + FTS5)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'editor' CHECK(role IN ('admin','editor','developer','support')),
    access_level_id INTEGER,
    -- Gene - Dec, 17, 2026: Bump on password change/reset or disable to revoke existing JWTs
    token_version INTEGER NOT NULL DEFAULT 1,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

-- Gene - Dec, 16, 2026: Store customizable access levels, menu visibility, and granular permissions
CREATE TABLE IF NOT EXISTS access_levels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    base_role TEXT NOT NULL DEFAULT 'support' CHECK(base_role IN ('admin','editor','developer','support')),
    is_super_admin INTEGER NOT NULL DEFAULT 0,
    is_system INTEGER NOT NULL DEFAULT 0,
    menus_json TEXT NOT NULL DEFAULT '{}',
    permissions_json TEXT NOT NULL DEFAULT '{}',
    audiences_json TEXT NOT NULL DEFAULT '["public","internal"]',
    sort_order INTEGER NOT NULL DEFAULT 100,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    icon TEXT NOT NULL DEFAULT 'BookOpen',
    description TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    default_audience TEXT NOT NULL DEFAULT 'public' CHECK(default_audience IN ('public','internal','developer')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    audience TEXT NOT NULL DEFAULT 'public' CHECK(audience IN ('public','internal','developer')),
    doc_type TEXT NOT NULL DEFAULT 'user_guide' CHECK(doc_type IN ('user_guide','release_note','how_to','dev_doc','internal_sop')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('triage','draft','in_review','published','archived')),
    -- Gene - Dec, 17, 2026: Flag articles shown in the dedicated Workflows menu
    is_workflow INTEGER NOT NULL DEFAULT 0,
    superseded_by_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    companion_article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    content_md TEXT NOT NULL DEFAULT '',
    content_html TEXT NOT NULL DEFAULT '',
    toc_json TEXT NOT NULL DEFAULT '[]',
    tags_json TEXT NOT NULL DEFAULT '[]',
    version_label TEXT NOT NULL DEFAULT '1.0',
    source_year INTEGER,
    source_path TEXT NOT NULL DEFAULT '',
    author_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    published_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    view_count INTEGER NOT NULL DEFAULT 0,
    -- Gene - Dec, 25, 2026: optimistic edit version, review cycle due date, and scheduled auto-publish timestamp
    edit_version INTEGER NOT NULL DEFAULT 1,
    review_due_at TEXT,
    scheduled_publish_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_articles_status_audience ON articles(status, audience);
CREATE INDEX IF NOT EXISTS idx_articles_category ON articles(category_id);
CREATE INDEX IF NOT EXISTS idx_articles_updated ON articles(updated_at DESC);

CREATE TABLE IF NOT EXISTS article_revisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    revision_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    content_md TEXT NOT NULL,
    change_note TEXT NOT NULL DEFAULT '',
    change_source TEXT NOT NULL DEFAULT 'manual' CHECK(change_source IN ('import','manual','rollback')),
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_revisions_article ON article_revisions(article_id, revision_number DESC);

CREATE TABLE IF NOT EXISTS article_screen_keys (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    screen_key TEXT NOT NULL,
    legacy_doc_id TEXT NOT NULL DEFAULT '',
    is_primary INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_screen_keys_key ON article_screen_keys(screen_key);
CREATE INDEX IF NOT EXISTS idx_screen_keys_legacy ON article_screen_keys(legacy_doc_id);
CREATE INDEX IF NOT EXISTS idx_screen_keys_article ON article_screen_keys(article_id);

CREATE TABLE IF NOT EXISTS media_assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sha256 TEXT NOT NULL UNIQUE,
    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    width INTEGER NOT NULL DEFAULT 0,
    height INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    storage_path TEXT NOT NULL,
    alt_text TEXT NOT NULL DEFAULT '',
    -- Gene - Dec, 19, 2026: link media asset to an existing Help Center category
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS import_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'upload',
    total_files INTEGER NOT NULL DEFAULT 0,
    processed_files INTEGER NOT NULL DEFAULT 0,
    failed_files INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS import_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batch_id INTEGER NOT NULL REFERENCES import_batches(id) ON DELETE CASCADE,
    original_filename TEXT NOT NULL,
    relative_path TEXT NOT NULL DEFAULT '',
    source_year INTEGER,
    is_sent_copy INTEGER NOT NULL DEFAULT 0,
    suggested_audience TEXT NOT NULL DEFAULT 'public',
    suggested_category_slug TEXT NOT NULL DEFAULT '',
    suggested_doc_type TEXT NOT NULL DEFAULT 'user_guide',
    cluster_key TEXT NOT NULL DEFAULT '',
    similarity_score REAL NOT NULL DEFAULT 0.0,
    similar_article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'imported' CHECK(status IN ('imported','failed','triaged')),
    error_message TEXT NOT NULL DEFAULT '',
    article_id INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    image_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_import_items_batch ON import_items(batch_id);
CREATE INDEX IF NOT EXISTS idx_import_items_cluster ON import_items(cluster_key);
CREATE INDEX IF NOT EXISTS idx_import_items_article ON import_items(article_id);

CREATE TABLE IF NOT EXISTS article_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    helpful INTEGER NOT NULL DEFAULT 1,
    comment TEXT NOT NULL DEFAULT '',
    screen_key TEXT NOT NULL DEFAULT '',
    -- Gene - Dec 26, 2026: Editorial triage status and resolution notes on reader feedback
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','resolved','dismissed')),
    resolution_note TEXT NOT NULL DEFAULT '',
    resolved_at TEXT,
    resolved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_feedback_article ON article_feedback(article_id);

-- Gene - Dec 26, 2026: Automatic slug redirect history so renaming an article never breaks Chips links or bookmarks
CREATE TABLE IF NOT EXISTS article_slug_redirects (
    old_slug TEXT PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_slug_redirects_article ON article_slug_redirects(article_id);

CREATE TABLE IF NOT EXISTS search_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    result_count INTEGER NOT NULL DEFAULT 0,
    audience_scope TEXT NOT NULL DEFAULT 'public',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_search_logs_created ON search_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_search_logs_zero ON search_logs(result_count, id DESC);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

-- Gene - Dec, 16, 2026: Store reusable article and snippet templates for Authoring Studio
CREATE TABLE IF NOT EXISTS article_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    template_kind TEXT NOT NULL DEFAULT 'article' CHECK(template_kind IN ('article','snippet')),
    doc_type TEXT NOT NULL DEFAULT 'user_guide' CHECK(doc_type IN ('user_guide','release_note','how_to','dev_doc','internal_sop')),
    audience TEXT NOT NULL DEFAULT 'public' CHECK(audience IN ('public','internal','developer')),
    category_slug TEXT NOT NULL DEFAULT '',
    icon TEXT NOT NULL DEFAULT 'FileText',
    tags_json TEXT NOT NULL DEFAULT '[]',
    content_md TEXT NOT NULL DEFAULT '',
    is_builtin INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_templates_kind ON article_templates(template_kind, is_builtin DESC, name ASC);

-- Gene - Dec, 17, 2026: One-time hashed tokens for staff password reset and login links
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_pw_reset_user ON password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_pw_reset_expires ON password_reset_tokens(expires_at);

-- Gene - Dec 17, 2026: Indexed append-only audit trail with denormalized actor/target fields for join-free reads
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_email TEXT NOT NULL DEFAULT '',
    actor_name TEXT NOT NULL DEFAULT '',
    actor_role TEXT NOT NULL DEFAULT '',
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL DEFAULT '',
    target_label TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'success' CHECK(status IN ('success','failed')),
    ip_address TEXT NOT NULL DEFAULT '',
    user_agent TEXT NOT NULL DEFAULT '',
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_logs(entity_type, entity_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_actor ON audit_logs(actor_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_status ON audit_logs(status, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at DESC, id DESC);

-- Gene - Dec 17, 2026: Per-recipient outgoing SMTP delivery log with redacted previews and latency
CREATE TABLE IF NOT EXISTS email_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_key TEXT NOT NULL DEFAULT '',
    recipient_email TEXT NOT NULL,
    subject TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('sent','failed')),
    error_message TEXT NOT NULL DEFAULT '',
    smtp_host TEXT NOT NULL DEFAULT '',
    smtp_port INTEGER NOT NULL DEFAULT 0,
    from_email TEXT NOT NULL DEFAULT '',
    -- Gene - Dec, 17, 2026: Store provider message ID and delivery webhook status (delivered/bounced/complained)
    provider_message_id TEXT NOT NULL DEFAULT '',
    delivery_event TEXT NOT NULL DEFAULT '',
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    actor_email TEXT NOT NULL DEFAULT '',
    actor_name TEXT NOT NULL DEFAULT '',
    related_entity_type TEXT NOT NULL DEFAULT '',
    related_entity_id TEXT NOT NULL DEFAULT '',
    related_label TEXT NOT NULL DEFAULT '',
    body_preview TEXT NOT NULL DEFAULT '',
    duration_ms INTEGER NOT NULL DEFAULT 0,
    ip_address TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_email_logs_status ON email_logs(status, id DESC);
CREATE INDEX IF NOT EXISTS idx_email_logs_template ON email_logs(template_key, id DESC);
CREATE INDEX IF NOT EXISTS idx_email_logs_recipient ON email_logs(recipient_email, id DESC);
CREATE INDEX IF NOT EXISTS idx_email_logs_created ON email_logs(created_at DESC, id DESC);

-- Gene - Dec 17, 2026: Editable built-in and custom email templates with safe placeholder variables
CREATE TABLE IF NOT EXISTS email_templates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_key TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL DEFAULT 'document_share' CHECK(category IN ('user_reset','document_share','test_email')),
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    subject_template TEXT NOT NULL,
    heading_template TEXT NOT NULL DEFAULT '',
    body_text TEXT NOT NULL,
    cta_label TEXT NOT NULL DEFAULT '',
    accent_color TEXT NOT NULL DEFAULT '#0A8F5C',
    footer_text TEXT NOT NULL DEFAULT '',
    is_builtin INTEGER NOT NULL DEFAULT 0,
    is_default INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_email_templates_cat ON email_templates(category, is_active, is_default DESC, name ASC);

CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
    article_id UNINDEXED,
    title,
    headings,
    summary,
    tags,
    screen_keys,
    body,
    tokenize='porter unicode61'
);

-- Gene - Dec 19, 2026: Normalized uniPaaS XML schema map, inferred Range/Locate links, SQL indexes/PKs/FKs, and program usages
CREATE TABLE IF NOT EXISTS schema_scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_dir TEXT NOT NULL DEFAULT '',
    scanner_version TEXT NOT NULL DEFAULT '',
    include_unused INTEGER NOT NULL DEFAULT 0,
    include_orphans INTEGER NOT NULL DEFAULT 0,
    sql_server TEXT NOT NULL DEFAULT '',
    sql_database TEXT NOT NULL DEFAULT '',
    sql_synced_at TEXT NOT NULL DEFAULT '',
    tables_count INTEGER NOT NULL DEFAULT 0,
    columns_count INTEGER NOT NULL DEFAULT 0,
    indexes_count INTEGER NOT NULL DEFAULT 0,
    sql_indexes_count INTEGER NOT NULL DEFAULT 0,
    pk_tables_count INTEGER NOT NULL DEFAULT 0,
    sql_fk_count INTEGER NOT NULL DEFAULT 0,
    links_count INTEGER NOT NULL DEFAULT 0,
    link_usages_count INTEGER NOT NULL DEFAULT 0,
    table_usages_count INTEGER NOT NULL DEFAULT 0,
    programs_listed INTEGER NOT NULL DEFAULT 0,
    programs_scanned INTEGER NOT NULL DEFAULT 0,
    programs_skipped_unused INTEGER NOT NULL DEFAULT 0,
    subtasks_skipped_unused INTEGER NOT NULL DEFAULT 0,
    program_calls_count INTEGER NOT NULL DEFAULT 0,
    -- Gene - Dec, 19, 2026: count tasks carrying SQL or non-logic data sources
    sql_tasks_count INTEGER NOT NULL DEFAULT 0,
    -- Gene - Dec 22, 2026: count aggregated per-program column usage rows
    column_usages_count INTEGER NOT NULL DEFAULT 0,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    warnings_json TEXT NOT NULL DEFAULT '[]',
    scanned_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS schema_tables (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    xml_id INTEGER,
    name TEXT NOT NULL,
    physical_name TEXT NOT NULL DEFAULT '',
    data_source TEXT NOT NULL DEFAULT '',
    folder_name TEXT NOT NULL DEFAULT '',
    object_type TEXT NOT NULL DEFAULT 'T',
    comment TEXT NOT NULL DEFAULT '',
    position_index INTEGER,
    sql_schema TEXT NOT NULL DEFAULT '',
    in_xml INTEGER NOT NULL DEFAULT 1,
    in_sql INTEGER NOT NULL DEFAULT 0,
    sql_row_count INTEGER,
    column_count INTEGER NOT NULL DEFAULT 0,
    index_count INTEGER NOT NULL DEFAULT 0,
    sql_index_count INTEGER NOT NULL DEFAULT 0,
    pk_columns_json TEXT NOT NULL DEFAULT '[]',
    outgoing_link_count INTEGER NOT NULL DEFAULT 0,
    incoming_link_count INTEGER NOT NULL DEFAULT 0,
    program_usage_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_tables_scan_name ON schema_tables(scan_id, name);
CREATE INDEX IF NOT EXISTS idx_schema_tables_scan_phys ON schema_tables(scan_id, physical_name);
CREATE INDEX IF NOT EXISTS idx_schema_tables_scan_ds ON schema_tables(scan_id, data_source);
CREATE INDEX IF NOT EXISTS idx_schema_tables_scan_folder ON schema_tables(scan_id, folder_name);

CREATE TABLE IF NOT EXISTS schema_columns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    table_id INTEGER NOT NULL REFERENCES schema_tables(id) ON DELETE CASCADE,
    xml_col_id INTEGER,
    ordinal INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL,
    db_column_name TEXT NOT NULL DEFAULT '',
    data_type TEXT NOT NULL DEFAULT '',
    sql_data_type TEXT NOT NULL DEFAULT '',
    picture TEXT NOT NULL DEFAULT '',
    size_len INTEGER,
    decimals INTEGER,
    nullable INTEGER NOT NULL DEFAULT 0,
    default_value TEXT NOT NULL DEFAULT '',
    is_pk_xml INTEGER NOT NULL DEFAULT 0,
    is_pk_sql INTEGER NOT NULL DEFAULT 0,
    is_fk_sql INTEGER NOT NULL DEFAULT 0,
    -- Gene - Dec 22, 2026: cached link and program usage counts per column for fast tree expansion
    outgoing_link_count INTEGER NOT NULL DEFAULT 0,
    incoming_link_count INTEGER NOT NULL DEFAULT 0,
    program_usage_count INTEGER NOT NULL DEFAULT 0,
    write_program_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_cols_table ON schema_columns(scan_id, table_id, ordinal);
CREATE INDEX IF NOT EXISTS idx_schema_cols_name ON schema_columns(scan_id, name);
-- Gene - Dec 30, 2026: Index child FK column so ON DELETE CASCADE never full-scans during scan cleanup
CREATE INDEX IF NOT EXISTS idx_schema_cols_table_id ON schema_columns(table_id);

CREATE TABLE IF NOT EXISTS schema_indexes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    table_id INTEGER NOT NULL REFERENCES schema_tables(id) ON DELETE CASCADE,
    xml_index_id INTEGER,
    name TEXT NOT NULL,
    physical_name TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'xml_only' CHECK(source IN ('xml_only','sql_only','both')),
    index_type TEXT NOT NULL DEFAULT '',
    is_primary INTEGER NOT NULL DEFAULT 0,
    is_position_index INTEGER NOT NULL DEFAULT 0,
    is_unique INTEGER NOT NULL DEFAULT 0,
    is_unique_constraint INTEGER NOT NULL DEFAULT 0,
    is_clustered INTEGER NOT NULL DEFAULT 0,
    columns_json TEXT NOT NULL DEFAULT '[]',
    included_columns_json TEXT NOT NULL DEFAULT '[]',
    filter_definition TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_schema_indexes_table ON schema_indexes(scan_id, table_id);
CREATE INDEX IF NOT EXISTS idx_schema_indexes_table_id ON schema_indexes(table_id);

CREATE TABLE IF NOT EXISTS schema_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    from_table_id INTEGER NOT NULL REFERENCES schema_tables(id) ON DELETE CASCADE,
    from_col_name TEXT NOT NULL,
    from_col_xml_id INTEGER,
    to_table_id INTEGER NOT NULL REFERENCES schema_tables(id) ON DELETE CASCADE,
    to_col_name TEXT NOT NULL,
    to_col_xml_id INTEGER,
    link_origin TEXT NOT NULL DEFAULT 'unipaas' CHECK(link_origin IN ('unipaas','sql_fk','both')),
    fk_name TEXT NOT NULL DEFAULT '',
    via_kinds_json TEXT NOT NULL DEFAULT '[]',
    link_modes_json TEXT NOT NULL DEFAULT '[]',
    exact_count INTEGER NOT NULL DEFAULT 0,
    range_count INTEGER NOT NULL DEFAULT 0,
    program_count INTEGER NOT NULL DEFAULT 0,
    occurrence_count INTEGER NOT NULL DEFAULT 0,
    is_target_pk INTEGER NOT NULL DEFAULT 0,
    confidence TEXT NOT NULL DEFAULT 'low' CHECK(confidence IN ('high','medium','low'))
);

CREATE INDEX IF NOT EXISTS idx_schema_links_from ON schema_links(scan_id, from_table_id);
CREATE INDEX IF NOT EXISTS idx_schema_links_to ON schema_links(scan_id, to_table_id);
CREATE INDEX IF NOT EXISTS idx_schema_links_from_table_id ON schema_links(from_table_id);
CREATE INDEX IF NOT EXISTS idx_schema_links_to_table_id ON schema_links(to_table_id);
CREATE INDEX IF NOT EXISTS idx_schema_links_conf ON schema_links(scan_id, confidence);
CREATE INDEX IF NOT EXISTS idx_schema_links_origin ON schema_links(scan_id, link_origin);

CREATE TABLE IF NOT EXISTS schema_link_usages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    link_id INTEGER NOT NULL REFERENCES schema_links(id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL,
    program_name TEXT NOT NULL,
    program_file TEXT NOT NULL DEFAULT '',
    program_folder TEXT NOT NULL DEFAULT '',
    task_path TEXT NOT NULL DEFAULT '',
    via TEXT NOT NULL DEFAULT '',
    link_mode TEXT NOT NULL DEFAULT '',
    match_kind TEXT NOT NULL DEFAULT '',
    resolution TEXT NOT NULL DEFAULT 'direct',
    expression_snippet TEXT NOT NULL DEFAULT '',
    is_unused INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_link_usages_link ON schema_link_usages(scan_id, link_id);
CREATE INDEX IF NOT EXISTS idx_schema_link_usages_link_id ON schema_link_usages(link_id);
CREATE INDEX IF NOT EXISTS idx_schema_link_usages_prog ON schema_link_usages(scan_id, program_id);

CREATE TABLE IF NOT EXISTS schema_table_usages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    table_id INTEGER NOT NULL REFERENCES schema_tables(id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL,
    program_name TEXT NOT NULL,
    program_file TEXT NOT NULL DEFAULT '',
    program_folder TEXT NOT NULL DEFAULT '',
    task_path TEXT NOT NULL DEFAULT '',
    usage_kind TEXT NOT NULL DEFAULT '',
    access_mode TEXT NOT NULL DEFAULT 'R',
    initial_mode TEXT NOT NULL DEFAULT '',
    is_unused INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_table_usages_table ON schema_table_usages(scan_id, table_id, usage_kind);
CREATE INDEX IF NOT EXISTS idx_schema_table_usages_table_id ON schema_table_usages(table_id);
CREATE INDEX IF NOT EXISTS idx_schema_table_usages_prog ON schema_table_usages(scan_id, program_id);

-- Gene - Dec 22, 2026: Per-program aggregated column usages for column impact mapping
CREATE TABLE IF NOT EXISTS schema_column_usages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    table_id INTEGER NOT NULL REFERENCES schema_tables(id) ON DELETE CASCADE,
    column_id INTEGER REFERENCES schema_columns(id) ON DELETE CASCADE,
    col_xml_id INTEGER,
    col_name TEXT NOT NULL,
    program_id INTEGER NOT NULL,
    usage_kinds TEXT NOT NULL DEFAULT '',
    access_mode TEXT NOT NULL DEFAULT 'R',
    task_count INTEGER NOT NULL DEFAULT 1,
    sample_tasks_json TEXT NOT NULL DEFAULT '[]',
    is_unused INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_col_usages_col ON schema_column_usages(scan_id, table_id, column_id);
CREATE INDEX IF NOT EXISTS idx_schema_col_usages_table_id ON schema_column_usages(table_id);
CREATE INDEX IF NOT EXISTS idx_schema_col_usages_col_id ON schema_column_usages(column_id);
CREATE INDEX IF NOT EXISTS idx_schema_col_usages_name ON schema_column_usages(scan_id, table_id, col_name);
CREATE INDEX IF NOT EXISTS idx_schema_col_usages_prog ON schema_column_usages(scan_id, program_id);

CREATE TABLE IF NOT EXISTS schema_programs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    public_name TEXT NOT NULL DEFAULT '',
    folder_name TEXT NOT NULL DEFAULT '',
    filename TEXT NOT NULL DEFAULT '',
    task_type TEXT NOT NULL DEFAULT '',
    last_modified TEXT NOT NULL DEFAULT '',
    is_unused INTEGER NOT NULL DEFAULT 0,
    is_orphan INTEGER NOT NULL DEFAULT 0,
    table_count INTEGER NOT NULL DEFAULT 0,
    link_count INTEGER NOT NULL DEFAULT 0,
    outgoing_call_count INTEGER NOT NULL DEFAULT 0,
    incoming_call_count INTEGER NOT NULL DEFAULT 0,
    -- Gene - Dec, 19, 2026: cached SQL task count per program
    sql_task_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_programs_scan ON schema_programs(scan_id, program_id);
CREATE INDEX IF NOT EXISTS idx_schema_programs_name ON schema_programs(scan_id, name);

-- Gene - Dec 19, 2026: Program-to-program call links and saved scan folders for 1-click refresh
CREATE TABLE IF NOT EXISTS schema_program_calls (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    from_program_id INTEGER NOT NULL,
    from_program_name TEXT NOT NULL,
    from_program_file TEXT NOT NULL DEFAULT '',
    from_program_folder TEXT NOT NULL DEFAULT '',
    to_program_id INTEGER NOT NULL,
    to_program_name TEXT NOT NULL,
    to_program_file TEXT NOT NULL DEFAULT '',
    to_program_folder TEXT NOT NULL DEFAULT '',
    task_path TEXT NOT NULL DEFAULT '',
    call_kind TEXT NOT NULL DEFAULT 'call_prog',
    arg_count INTEGER NOT NULL DEFAULT 0,
    -- Gene - Dec, 19, 2026: JSON array of caller arg-to-param bindings
    arg_bindings_json TEXT NOT NULL DEFAULT '[]',
    is_unused INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_schema_prog_calls_from ON schema_program_calls(scan_id, from_program_id);
CREATE INDEX IF NOT EXISTS idx_schema_prog_calls_to ON schema_program_calls(scan_id, to_program_id);

-- Gene - Dec, 19, 2026: per-program and per-subtask T-SQL conversion rows
CREATE TABLE IF NOT EXISTS schema_program_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER NOT NULL REFERENCES schema_scans(id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL,
    task_isn INTEGER NOT NULL DEFAULT 0,
    level INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    hierarchy_path TEXT NOT NULL DEFAULT '',
    task_path TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    main_table TEXT NOT NULL DEFAULT '',
    data_source TEXT NOT NULL DEFAULT '',
    initial_mode TEXT NOT NULL DEFAULT '',
    task_kind TEXT NOT NULL DEFAULT 'logic_only',
    has_data_source INTEGER NOT NULL DEFAULT 0,
    is_direct_sql INTEGER NOT NULL DEFAULT 0,
    is_unused INTEGER NOT NULL DEFAULT 0,
    sql_text TEXT NOT NULL DEFAULT '',
    params_json TEXT NOT NULL DEFAULT '[]',
    direct_sql_args_json TEXT NOT NULL DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_schema_prog_tasks_prog ON schema_program_tasks(scan_id, program_id, sort_order);

CREATE TABLE IF NOT EXISTS schema_scan_folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    source_dir TEXT NOT NULL,
    include_unused INTEGER NOT NULL DEFAULT 0,
    include_orphans INTEGER NOT NULL DEFAULT 0,
    sync_sql INTEGER NOT NULL DEFAULT 1,
    sql_server TEXT NOT NULL DEFAULT 'localhost',
    sql_database TEXT NOT NULL DEFAULT 'myFLODemo',
    sql_auth_mode TEXT NOT NULL DEFAULT 'windows' CHECK(sql_auth_mode IN ('windows','sql')),
    sql_user TEXT NOT NULL DEFAULT '',
    is_default INTEGER NOT NULL DEFAULT 0,
    last_scanned_at TEXT NOT NULL DEFAULT '',
    last_tables_count INTEGER NOT NULL DEFAULT 0,
    last_programs_count INTEGER NOT NULL DEFAULT 0,
    last_links_count INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_schema_scan_folders_default ON schema_scan_folders(is_default DESC, name ASC);

-- Gene - Dec 22, 2026: Developer/admin internal release notes and changelog overrides
CREATE TABLE IF NOT EXISTS dev_release_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version TEXT NOT NULL,
    title TEXT NOT NULL,
    release_date TEXT NOT NULL,
    commit_sha TEXT NOT NULL DEFAULT '',
    entry_type TEXT NOT NULL DEFAULT 'release' CHECK(entry_type IN ('release','hotfix','improvement','security','infra','note')),
    summary TEXT NOT NULL DEFAULT '',
    changes_json TEXT NOT NULL DEFAULT '[]',
    deploy_notes TEXT NOT NULL DEFAULT '',
    is_pinned INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_by_name TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_dev_release_notes_ver ON dev_release_notes(version, release_date DESC);
CREATE INDEX IF NOT EXISTS idx_dev_release_notes_pinned ON dev_release_notes(is_pinned DESC, release_date DESC, id DESC);

-- Gene - Dec, 23, 2026: Store developer playbook gems, runbook flows, and checklist sub-tasks
CREATE TABLE IF NOT EXISTS dev_playbook_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    section TEXT NOT NULL DEFAULT 'snippets' CHECK(section IN ('standards','flows','sql','snippets','reusable','testing','lessons','tools')),
    subcategory TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    content_md TEXT NOT NULL DEFAULT '',
    code_snippet TEXT NOT NULL DEFAULT '',
    code_language TEXT NOT NULL DEFAULT '',
    diagram_kind TEXT NOT NULL DEFAULT '' CHECK(diagram_kind IN ('','workflow','mermaid')),
    diagram_code TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    is_pinned INTEGER NOT NULL DEFAULT 0,
    is_builtin INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 100,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_by_name TEXT NOT NULL DEFAULT '',
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by_name TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    -- Gene - Dec, 25, 2026: optimistic edit lock version for Dev Playbook items
    edit_version INTEGER NOT NULL DEFAULT 1
);

-- Gene - Dec, 25, 2026: FTS5 index for ranked full-text search across Dev Playbook items and subtasks
CREATE VIRTUAL TABLE IF NOT EXISTS dev_playbook_fts USING fts5(
    item_id UNINDEXED,
    title,
    subcategory,
    summary,
    content_md,
    code_snippet,
    tags,
    subtasks,
    tokenize='porter unicode61'
);

-- Gene - Dec, 25, 2026: compact zlib-compressed scan digests for side-by-side schema diffing without bloating SQLite
CREATE TABLE IF NOT EXISTS schema_scan_digests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scan_id INTEGER,
    label TEXT NOT NULL DEFAULT '',
    source_dir TEXT NOT NULL DEFAULT '',
    sql_server TEXT NOT NULL DEFAULT '',
    sql_database TEXT NOT NULL DEFAULT '',
    tables_count INTEGER NOT NULL DEFAULT 0,
    programs_count INTEGER NOT NULL DEFAULT 0,
    links_count INTEGER NOT NULL DEFAULT 0,
    digest_zlib BLOB NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_schema_scan_digests_created ON schema_scan_digests(id DESC);

CREATE TABLE IF NOT EXISTS dev_playbook_subtasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES dev_playbook_items(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '',
    command_hint TEXT NOT NULL DEFAULT '',
    is_done INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_dev_playbook_section ON dev_playbook_items(section, is_pinned DESC, sort_order ASC, id ASC);
CREATE INDEX IF NOT EXISTS idx_dev_playbook_pinned ON dev_playbook_items(is_pinned DESC, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_dev_playbook_subtasks_item ON dev_playbook_subtasks(item_id, sort_order ASC, id ASC);

-- Gene - Dec, 25, 2026: Track long-running background imports, uniPaaS scans, and SQL syncs in SQLite
CREATE TABLE IF NOT EXISTS background_jobs (
    id TEXT PRIMARY KEY,
    job_type TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','succeeded','failed')),
    progress_pct INTEGER NOT NULL DEFAULT 0,
    stage TEXT NOT NULL DEFAULT 'queued',
    message TEXT NOT NULL DEFAULT '',
    result_json TEXT NOT NULL DEFAULT '{}',
    error_text TEXT NOT NULL DEFAULT '',
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_background_jobs_created ON background_jobs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_background_jobs_status ON background_jobs(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_background_jobs_user ON background_jobs(created_by, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_media_assets_storage_path ON media_assets(storage_path);
CREATE INDEX IF NOT EXISTS idx_revisions_created ON article_revisions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_schema_table_usages_prog_mode ON schema_table_usages(scan_id, program_id, access_mode);

-- Gene - Dec 29, 2026: Categorized developer API Reference endpoints and FTS5 search index
CREATE TABLE IF NOT EXISTS api_catalog_endpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    http_method TEXT NOT NULL DEFAULT 'GET',
    route TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'system-diagnostics',
    api_group TEXT NOT NULL DEFAULT 'v2',
    controller_name TEXT NOT NULL DEFAULT '',
    action_name TEXT NOT NULL DEFAULT '',
    source_file TEXT NOT NULL DEFAULT '',
    auth_mode TEXT NOT NULL DEFAULT 'jwt',
    summary TEXT NOT NULL DEFAULT '',
    usage_notes TEXT NOT NULL DEFAULT '',
    params_json TEXT NOT NULL DEFAULT '[]',
    body_schema_name TEXT NOT NULL DEFAULT '',
    body_fields_json TEXT NOT NULL DEFAULT '[]',
    sample_request TEXT NOT NULL DEFAULT '',
    response_shape TEXT NOT NULL DEFAULT '',
    status_codes_json TEXT NOT NULL DEFAULT '[200]',
    curl_example TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    usage_areas_json TEXT NOT NULL DEFAULT '[]',
    usages_json TEXT NOT NULL DEFAULT '[]',
    is_deprecated INTEGER NOT NULL DEFAULT 0,
    is_builtin INTEGER NOT NULL DEFAULT 0,
    is_custom_edited INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_by_name TEXT NOT NULL DEFAULT '',
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    updated_by_name TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    edit_version INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_api_catalog_category ON api_catalog_endpoints(category, api_group, route);
CREATE INDEX IF NOT EXISTS idx_api_catalog_group ON api_catalog_endpoints(api_group, http_method, route);
CREATE INDEX IF NOT EXISTS idx_api_catalog_controller ON api_catalog_endpoints(controller_name);
CREATE INDEX IF NOT EXISTS idx_api_catalog_route ON api_catalog_endpoints(route, http_method);

CREATE VIRTUAL TABLE IF NOT EXISTS api_catalog_fts USING fts5(
    endpoint_id UNINDEXED,
    title,
    http_method,
    route,
    category,
    api_group,
    controller_name,
    summary,
    usage_notes,
    params_text,
    body_fields_text,
    tags,
    usages_text,
    tokenize='porter unicode61'
);

-- Gene - Dec 30, 2026: Minute-bucketed persistent Broker Monitor telemetry rollups (auto-pruned to 14 days)
CREATE TABLE IF NOT EXISTS broker_telemetry_points (
    minute_utc TEXT PRIMARY KEY,
    captured_at TEXT NOT NULL,
    current_rpm INTEGER NOT NULL DEFAULT 0,
    avg_rpm REAL NOT NULL DEFAULT 0.0,
    peak_rpm INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    in_use_count INTEGER NOT NULL DEFAULT 0,
    in_progress_count INTEGER NOT NULL DEFAULT 0,
    long_count INTEGER NOT NULL DEFAULT 0,
    auto_batch_count INTEGER NOT NULL DEFAULT 0,
    longest_elapsed_sec REAL NOT NULL DEFAULT 0.0,
    server_count INTEGER NOT NULL DEFAULT 0,
    health_state TEXT NOT NULL DEFAULT 'healthy',
    anomaly_flags_json TEXT NOT NULL DEFAULT '[]',
    servers_json TEXT NOT NULL DEFAULT '[]'
);

CREATE INDEX IF NOT EXISTS idx_broker_telemetry_captured ON broker_telemetry_points(captured_at DESC);

-- Gene - Dec 30, 2026: Durable Broker Monitor alert and traffic anomaly incidents with acknowledgment tracking
CREATE TABLE IF NOT EXISTS broker_alert_incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_key TEXT NOT NULL,
    rule_id TEXT NOT NULL DEFAULT '',
    rule_name TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning' CHECK(severity IN ('critical','warning','info')),
    app_name TEXT NOT NULL DEFAULT '',
    primary_table TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','acknowledged','resolved')),
    message TEXT NOT NULL DEFAULT '',
    sample_programs_json TEXT NOT NULL DEFAULT '[]',
    sample_servers_json TEXT NOT NULL DEFAULT '[]',
    hit_count INTEGER NOT NULL DEFAULT 1,
    peak_app_count INTEGER NOT NULL DEFAULT 1,
    max_elapsed_sec REAL NOT NULL DEFAULT 0.0,
    last_notified_at TEXT,
    ack_by_name TEXT NOT NULL DEFAULT '',
    ack_note TEXT NOT NULL DEFAULT '',
    acked_at TEXT,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_broker_incidents_status ON broker_alert_incidents(status, last_seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_broker_incidents_key ON broker_alert_incidents(incident_key, status);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    """Enable WAL once during schema setup and create tables, indexes, and FTS5 table."""
    # Gene - Dec, 16, 2026: Enable WAL mode once during DB init instead of every connection
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        # Gene - Dec 26, 2026: Enable incremental auto-vacuum on new databases so old schema scans reclaim disk space
        page_cnt = conn.execute("PRAGMA page_count").fetchone()[0]
        if int(page_cnt or 0) <= 2:
            conn.execute("PRAGMA auto_vacuum=INCREMENTAL")
    except sqlite3.OperationalError:
        pass
    conn.executescript(SCHEMA_SQL)
    # Gene - Dec, 16, 2026: Safely add access_level_id column when upgrading an existing SQLite DB
    user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "access_level_id" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN access_level_id INTEGER REFERENCES access_levels(id) ON DELETE SET NULL")
    # Gene - Dec, 17, 2026: Add token_version and email delivery tracking columns on existing DBs
    if "token_version" not in user_cols:
        conn.execute("ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 1")
    email_log_cols = {r["name"] for r in conn.execute("PRAGMA table_info(email_logs)").fetchall()}
    if "provider_message_id" not in email_log_cols:
        conn.execute("ALTER TABLE email_logs ADD COLUMN provider_message_id TEXT NOT NULL DEFAULT ''")
    if "delivery_event" not in email_log_cols:
        conn.execute("ALTER TABLE email_logs ADD COLUMN delivery_event TEXT NOT NULL DEFAULT ''")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_email_logs_provider_msg ON email_logs(provider_message_id)")
    # Gene - Dec, 17, 2026: Add is_workflow flag and index on existing SQLite databases
    article_cols = {r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()}
    if "is_workflow" not in article_cols:
        conn.execute("ALTER TABLE articles ADD COLUMN is_workflow INTEGER NOT NULL DEFAULT 0")
    # Gene - Dec, 25, 2026: add edit_version, review_due_at, and scheduled_publish_at on existing DBs
    if "edit_version" not in article_cols:
        conn.execute("ALTER TABLE articles ADD COLUMN edit_version INTEGER NOT NULL DEFAULT 1")
    if "review_due_at" not in article_cols:
        conn.execute("ALTER TABLE articles ADD COLUMN review_due_at TEXT")
    if "scheduled_publish_at" not in article_cols:
        conn.execute("ALTER TABLE articles ADD COLUMN scheduled_publish_at TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_articles_workflow ON articles(is_workflow, status, updated_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_articles_scheduled ON articles(scheduled_publish_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_articles_review_due ON articles(review_due_at)")
    # Gene - Dec, 19, 2026: add category_id column and index on existing databases
    media_cols = {r["name"] for r in conn.execute("PRAGMA table_info(media_assets)").fetchall()}
    if "category_id" not in media_cols:
        conn.execute("ALTER TABLE media_assets ADD COLUMN category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_media_assets_category ON media_assets(category_id)")
    # Gene - Dec 19, 2026: Safely add program_calls_count and cached schema_programs counters on existing DBs
    scan_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_scans)").fetchall()}
    if "program_calls_count" not in scan_cols:
        conn.execute("ALTER TABLE schema_scans ADD COLUMN program_calls_count INTEGER NOT NULL DEFAULT 0")
    prog_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_programs)").fetchall()}
    added_table_count = False
    if "table_count" not in prog_cols:
        conn.execute("ALTER TABLE schema_programs ADD COLUMN table_count INTEGER NOT NULL DEFAULT 0")
        added_table_count = True
    if "link_count" not in prog_cols:
        conn.execute("ALTER TABLE schema_programs ADD COLUMN link_count INTEGER NOT NULL DEFAULT 0")
    if "outgoing_call_count" not in prog_cols:
        conn.execute("ALTER TABLE schema_programs ADD COLUMN outgoing_call_count INTEGER NOT NULL DEFAULT 0")
    if "incoming_call_count" not in prog_cols:
        conn.execute("ALTER TABLE schema_programs ADD COLUMN incoming_call_count INTEGER NOT NULL DEFAULT 0")
    # Gene - Dec, 19, 2026: add SQL conversion columns on existing DBs
    if "sql_tasks_count" not in scan_cols:
        conn.execute("ALTER TABLE schema_scans ADD COLUMN sql_tasks_count INTEGER NOT NULL DEFAULT 0")
    if "sql_task_count" not in prog_cols:
        conn.execute("ALTER TABLE schema_programs ADD COLUMN sql_task_count INTEGER NOT NULL DEFAULT 0")
    call_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_program_calls)").fetchall()}
    if "arg_bindings_json" not in call_cols:
        conn.execute("ALTER TABLE schema_program_calls ADD COLUMN arg_bindings_json TEXT NOT NULL DEFAULT '[]'")
    # Gene - Dec 22, 2026: Add column_usages_count and cached per-column counters on existing DBs
    if "column_usages_count" not in scan_cols:
        conn.execute("ALTER TABLE schema_scans ADD COLUMN column_usages_count INTEGER NOT NULL DEFAULT 0")
    schema_col_cols = {r["name"] for r in conn.execute("PRAGMA table_info(schema_columns)").fetchall()}
    added_col_counters = False
    if "outgoing_link_count" not in schema_col_cols:
        conn.execute("ALTER TABLE schema_columns ADD COLUMN outgoing_link_count INTEGER NOT NULL DEFAULT 0")
        added_col_counters = True
    if "incoming_link_count" not in schema_col_cols:
        conn.execute("ALTER TABLE schema_columns ADD COLUMN incoming_link_count INTEGER NOT NULL DEFAULT 0")
    if "program_usage_count" not in schema_col_cols:
        conn.execute("ALTER TABLE schema_columns ADD COLUMN program_usage_count INTEGER NOT NULL DEFAULT 0")
    if "write_program_count" not in schema_col_cols:
        conn.execute("ALTER TABLE schema_columns ADD COLUMN write_program_count INTEGER NOT NULL DEFAULT 0")
    if added_col_counters:
        from .services.schema_sql_sync import recompute_column_counters

        existing_scan_ids = [
            int(r["id"]) for r in conn.execute("SELECT id FROM schema_scans").fetchall()
        ]
        for sid in existing_scan_ids:
            recompute_column_counters(conn, sid)
    if added_table_count:
        conn.execute(
            """
            UPDATE schema_programs
            SET table_count = (
                SELECT COUNT(DISTINCT u.table_id)
                FROM schema_table_usages u
                WHERE u.scan_id = schema_programs.scan_id AND u.program_id = schema_programs.program_id
            ),
            link_count = (
                SELECT COUNT(DISTINCT lu.link_id)
                FROM schema_link_usages lu
                WHERE lu.scan_id = schema_programs.scan_id AND lu.program_id = schema_programs.program_id
            )
            """
        )


    # Gene - Dec, 25, 2026: add edit_version on existing dev_playbook_items DBs and backfill FTS5 if empty
    pb_cols = {r["name"] for r in conn.execute("PRAGMA table_info(dev_playbook_items)").fetchall()}
    if "edit_version" not in pb_cols:
        conn.execute("ALTER TABLE dev_playbook_items ADD COLUMN edit_version INTEGER NOT NULL DEFAULT 1")
    # Gene - Dec 26, 2026: Add feedback triage columns and missing hot-path indexes on existing SQLite DBs
    fb_cols = {r["name"] for r in conn.execute("PRAGMA table_info(article_feedback)").fetchall()}
    if "status" not in fb_cols:
        conn.execute("ALTER TABLE article_feedback ADD COLUMN status TEXT NOT NULL DEFAULT 'open'")
    if "resolution_note" not in fb_cols:
        conn.execute("ALTER TABLE article_feedback ADD COLUMN resolution_note TEXT NOT NULL DEFAULT ''")
    if "resolved_at" not in fb_cols:
        conn.execute("ALTER TABLE article_feedback ADD COLUMN resolved_at TEXT")
    if "resolved_by" not in fb_cols:
        conn.execute("ALTER TABLE article_feedback ADD COLUMN resolved_by INTEGER REFERENCES users(id) ON DELETE SET NULL")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_status ON article_feedback(status, id DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_search_logs_created ON search_logs(created_at DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_search_logs_zero ON search_logs(result_count, id DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_media_assets_storage_path ON media_assets(storage_path)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_background_jobs_user ON background_jobs(created_by, created_at DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_revisions_created ON article_revisions(created_at DESC)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_users_access_level ON users(access_level_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_table_usages_prog_mode ON schema_table_usages(scan_id, program_id, access_mode)")
    # Gene - Dec 30, 2026: Ensure child FK indexes exist on upgraded DBs so schema_scans cleanup never triggers O(N^2) cascade scans
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_cols_table_id ON schema_columns(table_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_indexes_table_id ON schema_indexes(table_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_links_from_table_id ON schema_links(from_table_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_links_to_table_id ON schema_links(to_table_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_link_usages_link_id ON schema_link_usages(link_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_table_usages_table_id ON schema_table_usages(table_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_col_usages_table_id ON schema_column_usages(table_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_schema_col_usages_col_id ON schema_column_usages(column_id)")
    pb_count = conn.execute("SELECT COUNT(*) FROM dev_playbook_items").fetchone()[0]
    pb_fts_count = conn.execute("SELECT COUNT(*) FROM dev_playbook_fts").fetchone()[0]
    if pb_count > 0 and pb_fts_count == 0:
        rebuild_dev_playbook_fts(conn)
    # Gene - Dec 29, 2026: Backfill api_catalog_fts if endpoints exist without FTS rows
    # Gene - Dec 30, 2026: Add Where Used columns and upgrade api_catalog_fts with usages_text on existing DBs
    api_cols = {r["name"] for r in conn.execute("PRAGMA table_info(api_catalog_endpoints)").fetchall()}
    if "usage_areas_json" not in api_cols:
        conn.execute("ALTER TABLE api_catalog_endpoints ADD COLUMN usage_areas_json TEXT NOT NULL DEFAULT '[]'")
    if "usages_json" not in api_cols:
        conn.execute("ALTER TABLE api_catalog_endpoints ADD COLUMN usages_json TEXT NOT NULL DEFAULT '[]'")
    api_fts_cols = {r["name"] for r in conn.execute("PRAGMA table_info(api_catalog_fts)").fetchall()}
    if "usages_text" not in api_fts_cols:
        conn.execute("DROP TABLE IF EXISTS api_catalog_fts")
        conn.execute(
            """
            CREATE VIRTUAL TABLE api_catalog_fts USING fts5(
                endpoint_id UNINDEXED,
                title,
                http_method,
                route,
                category,
                api_group,
                controller_name,
                summary,
                usage_notes,
                params_text,
                body_fields_text,
                tags,
                usages_text,
                tokenize='porter unicode61'
            )
            """
        )
        rebuild_api_catalog_fts(conn)
    else:
        api_count = conn.execute("SELECT COUNT(*) FROM api_catalog_endpoints").fetchone()[0]
        api_fts_count = conn.execute("SELECT COUNT(*) FROM api_catalog_fts").fetchone()[0]
        if api_count > 0 and api_fts_count == 0:
            rebuild_api_catalog_fts(conn)


def _flatten_api_fields_text(fields: list) -> str:
    """Flatten nested API body fields into searchable plain text."""
    parts: list[str] = []
    for f in fields:
        if not isinstance(f, dict):
            continue
        parts.append(str(f.get("name") or ""))
        parts.append(str(f.get("type") or ""))
        parts.append(str(f.get("description") or ""))
        nested = f.get("fields")
        if isinstance(nested, list) and nested:
            parts.append(_flatten_api_fields_text(nested))
    return " ".join(p for p in parts if p)


def _flatten_api_usages_text(areas: list, usages: list) -> str:
    """Flatten Where Used areas, uniPaaS programs, Chips files, and app modules into FTS text."""
    parts: list[str] = [str(a) for a in areas if a]
    for u in usages:
        if not isinstance(u, dict):
            continue
        for k in ("source_type", "area", "target", "file", "symbol", "program_public", "program_folder", "via", "relation"):
            v = u.get(k)
            if v:
                parts.append(str(v))
    return " ".join(parts)


def sync_api_catalog_fts(conn: sqlite3.Connection, endpoint_id: int) -> None:
    """Refresh FTS5 search entry for a single API Reference endpoint."""
    conn.execute("DELETE FROM api_catalog_fts WHERE endpoint_id = ?", (str(endpoint_id),))
    row = conn.execute(
        """
        SELECT id, title, http_method, route, category, api_group, controller_name,
               action_name, summary, usage_notes, params_json, body_schema_name,
               body_fields_json, tags_json, usage_areas_json, usages_json
        FROM api_catalog_endpoints WHERE id = ?
        """,
        (endpoint_id,),
    ).fetchone()
    if not row:
        return
    try:
        params = json.loads(row["params_json"] or "[]")
    except json.JSONDecodeError:
        params = []
    try:
        body_fields = json.loads(row["body_fields_json"] or "[]")
    except json.JSONDecodeError:
        body_fields = []
    try:
        tags = json.loads(row["tags_json"] or "[]")
    except json.JSONDecodeError:
        tags = []
    try:
        usage_areas = json.loads(row["usage_areas_json"] or "[]")
    except json.JSONDecodeError:
        usage_areas = []
    try:
        usages = json.loads(row["usages_json"] or "[]")
    except json.JSONDecodeError:
        usages = []

    params_text = " ".join(
        f"{p.get('name', '')} {p.get('in', '')} {p.get('type', '')} {p.get('description', '')}"
        for p in params
        if isinstance(p, dict)
    )
    body_text = f"{row['body_schema_name'] or ''} {_flatten_api_fields_text(body_fields if isinstance(body_fields, list) else [])}".strip()
    controller_text = f"{row['controller_name'] or ''} {row['action_name'] or ''}".strip()
    usages_text = _flatten_api_usages_text(
        usage_areas if isinstance(usage_areas, list) else [],
        usages if isinstance(usages, list) else [],
    )

    conn.execute(
        """
        INSERT INTO api_catalog_fts (
            endpoint_id, title, http_method, route, category, api_group,
            controller_name, summary, usage_notes, params_text, body_fields_text, tags, usages_text
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(endpoint_id),
            row["title"] or "",
            row["http_method"] or "",
            row["route"] or "",
            row["category"] or "",
            row["api_group"] or "",
            controller_text,
            row["summary"] or "",
            row["usage_notes"] or "",
            params_text,
            body_text,
            " ".join(str(t) for t in tags),
            usages_text,
        ),
    )


def rebuild_api_catalog_fts(conn: sqlite3.Connection) -> None:
    """Rebuild api_catalog_fts for all API Reference endpoints."""
    conn.execute("DELETE FROM api_catalog_fts")
    for r in conn.execute("SELECT id FROM api_catalog_endpoints").fetchall():
        sync_api_catalog_fts(conn, int(r["id"]))


def sync_dev_playbook_fts(conn: sqlite3.Connection, item_id: int) -> None:
    """Refresh FTS5 search entry for a single Dev Playbook item including its subtask text."""
    conn.execute("DELETE FROM dev_playbook_fts WHERE item_id = ?", (str(item_id),))
    row = conn.execute(
        """
        SELECT id, title, subcategory, summary, content_md, code_snippet, tags_json
        FROM dev_playbook_items WHERE id = ?
        """,
        (item_id,),
    ).fetchone()
    if not row:
        return
    try:
        tags = json.loads(row["tags_json"] or "[]")
    except json.JSONDecodeError:
        tags = []
    sub_rows = conn.execute(
        "SELECT title, details, command_hint FROM dev_playbook_subtasks WHERE item_id = ?",
        (item_id,),
    ).fetchall()
    subtasks_text = " ".join(
        f"{sr['title']} {sr['details']} {sr['command_hint']}" for sr in sub_rows
    )
    conn.execute(
        """
        INSERT INTO dev_playbook_fts (item_id, title, subcategory, summary, content_md, code_snippet, tags, subtasks)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(item_id),
            row["title"] or "",
            row["subcategory"] or "",
            row["summary"] or "",
            row["content_md"] or "",
            row["code_snippet"] or "",
            " ".join(str(t) for t in tags),
            subtasks_text,
        ),
    )


def rebuild_dev_playbook_fts(conn: sqlite3.Connection) -> None:
    """Rebuild dev_playbook_fts for all existing playbook items."""
    conn.execute("DELETE FROM dev_playbook_fts")
    for r in conn.execute("SELECT id FROM dev_playbook_items").fetchall():
        sync_dev_playbook_fts(conn, int(r["id"]))


def sync_article_fts(
    conn: sqlite3.Connection,
    article_id: int,
    *,
    precomputed_toc: list[dict] | None = None,
    precomputed_plain_body: str | None = None,
) -> None:
    """Refresh FTS5 search entry for an article from its current content, tags, and screen keys."""
    row = conn.execute(
        """
        SELECT id, title, summary, content_md, toc_json, tags_json
        FROM articles WHERE id = ?
        """,
        (article_id,),
    ).fetchone()

    conn.execute("DELETE FROM articles_fts WHERE article_id = ?", (str(article_id),))
    if not row:
        return

    try:
        toc = precomputed_toc if precomputed_toc is not None else json.loads(row["toc_json"] or "[]")
    except json.JSONDecodeError:
        toc = []
    try:
        tags = json.loads(row["tags_json"] or "[]")
    except json.JSONDecodeError:
        tags = []

    # Gene - Dec 26, 2026: Reuse already-rendered plain body and TOC when called from save_article_content_and_sync
    if precomputed_plain_body is not None:
        plain_body = precomputed_plain_body
        headings = extract_headings_text(toc)
    else:
        _, computed_toc, plain_body = render_markdown_to_html_and_toc(row["content_md"] or "")
        headings = extract_headings_text(toc or computed_toc)

    sk_rows = conn.execute(
        "SELECT screen_key, legacy_doc_id FROM article_screen_keys WHERE article_id = ?",
        (article_id,),
    ).fetchall()
    screen_keys_text = " ".join(
        filter(None, [*(r["screen_key"] for r in sk_rows), *(r["legacy_doc_id"] for r in sk_rows)])
    )
    tags_text = " ".join(str(t) for t in tags)

    conn.execute(
        """
        INSERT INTO articles_fts (article_id, title, headings, summary, tags, screen_keys, body)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            str(article_id),
            row["title"] or "",
            headings,
            row["summary"] or "",
            tags_text,
            screen_keys_text,
            plain_body,
        ),
    )


def save_article_content_and_sync(
    conn: sqlite3.Connection,
    article_id: int,
    content_md: str,
) -> tuple[str, list[dict]]:
    """Render Markdown to HTML & TOC, persist on article row, and sync FTS5."""
    html, toc, plain_body = render_markdown_to_html_and_toc(content_md)
    toc_str = toc_to_json(toc)
    conn.execute(
        "UPDATE articles SET content_md = ?, content_html = ?, toc_json = ? WHERE id = ?",
        (content_md, html, toc_str, article_id),
    )
    sync_article_fts(conn, article_id, precomputed_toc=toc, precomputed_plain_body=plain_body)
    return html, toc


# Gene - Dec, 25, 2026: auto-publish draft/in_review guides whose scheduled_publish_at timestamp has passed
def promote_due_scheduled_articles(conn: sqlite3.Connection) -> int:
    """Publish any draft or in_review articles whose scheduled_publish_at <= current UTC time."""
    now = utc_now_iso()
    due_rows = conn.execute(
        """
        SELECT id FROM articles
        WHERE status IN ('draft', 'in_review')
          AND scheduled_publish_at IS NOT NULL
          AND scheduled_publish_at != ''
          AND scheduled_publish_at <= ?
        """,
        (now,),
    ).fetchall()
    if not due_rows:
        return 0
    # Gene - Dec 30, 2026: Use best-effort short write timeout so scheduled promotion never stalls public GET lookups during background scans
    due_ids = [int(r["id"]) for r in due_rows]

    def _promote_due(c: sqlite3.Connection) -> None:
        for aid in due_ids:
            # Gene - Dec 26, 2026: Also increment edit_version when scheduled auto-publish promotes a guide
            c.execute(
                """
                UPDATE articles
                SET status = 'published',
                    published_at = COALESCE(published_at, ?),
                    scheduled_publish_at = NULL,
                    edit_version = COALESCE(edit_version, 1) + 1,
                    updated_at = ?
                WHERE id = ?
                """,
                (now, now, aid),
            )
            sync_article_fts(c, aid)

    return len(due_ids) if try_best_effort_write(conn, _promote_due) else 0
