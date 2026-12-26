// Gene - Dec 19, 2026: Parallel parser for uniPaaS Progs.xml, ProgramHeaders.xml, and Prg_*.xml
use crate::datasources::DataSourcesCatalog;
// use crate::output::{OutLink, OutLinkUsage, OutProgram, OutProgramCall, OutTableUsage};
// Gene - Dec, 19, 2026: integrate sql_gen output types and caller argument bindings
use crate::models::ModelDef;
use crate::output::{
    OutCallArgBinding, OutColumnUsage, OutLink, OutLinkUsage, OutProgram, OutProgramCall,
    OutProgramTask, OutTableUsage,
};
use crate::sql_gen::{self, GlobalVarInfo, ResolvedProgCallArgs};
use crate::unused::is_unused_name;
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
use rayon::prelude::*;
use regex::Regex;
use std::collections::{BTreeSet, HashMap, HashSet};
use std::fs;
use std::path::Path;
use std::sync::OnceLock;

fn field_ref_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"\{(\d+)\s*,\s*(\d+)\}").unwrap())
}

fn direct_sql_table_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?i)\b(?:FROM|JOIN|UPDATE|INTO)\s+(?:\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\.)?\[?([a-zA-Z_][a-zA-Z0-9_]*)\]?").unwrap()
    })
}

// Gene - Dec 19, 2026: Match CallProg('{prog_id,-1}'PROG, ...) expressions
fn call_prog_expr_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?i)\bCallProg\s*\(\s*'\{(\d+)\s*,\s*-1\}'PROG").unwrap()
    })
}

// Gene - Dec 22, 2026: SQL identifier and SET-assignment matchers for Direct SQL column usage extraction
fn sql_ident_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[a-zA-Z_][a-zA-Z0-9_]*").unwrap())
}

fn sql_set_assign_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?i)(?:\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\.)?\[?([a-zA-Z_][a-zA-Z0-9_]*)\]?\s*=").unwrap()
    })
}

fn sql_set_clause_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?is)\bUPDATE\b.*?\bSET\b(.*?)(?:\bWHERE\b|\bFROM\b|;|$)").unwrap())
}

fn sql_insert_cols_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?is)\bINSERT\s+(?:INTO\s+)?(?:\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\.)?\[?[a-zA-Z_][a-zA-Z0-9_]*\]?\s*\(([^)]*)\)\s*(?:VALUES|SELECT)\b").unwrap()
    })
}

// Gene - Dec 26, 2026: Word-boundary Direct SQL DML keyword matcher (after stripping comments/strings)
fn direct_sql_dml_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)\b(?:INSERT|UPDATE|DELETE|MERGE)\b").unwrap())
}

fn strip_sql_comments_and_strings(stmt: &str) -> String {
    let bytes = stmt.as_bytes();
    let mut out = String::with_capacity(stmt.len());
    let mut i = 0usize;
    while i < bytes.len() {
        if bytes[i] == b'\'' {
            out.push(' ');
            i += 1;
            while i < bytes.len() {
                if bytes[i] == b'\'' {
                    if i + 1 < bytes.len() && bytes[i + 1] == b'\'' {
                        i += 2;
                        out.push(' ');
                    } else {
                        i += 1;
                        out.push(' ');
                        break;
                    }
                } else {
                    i += 1;
                    out.push(' ');
                }
            }
            continue;
        }
        if i + 1 < bytes.len() && bytes[i] == b'-' && bytes[i + 1] == b'-' {
            i += 2;
            while i < bytes.len() && bytes[i] != b'\n' {
                i += 1;
            }
            out.push(' ');
            continue;
        }
        if i + 1 < bytes.len() && bytes[i] == b'/' && bytes[i + 1] == b'*' {
            i += 2;
            while i + 1 < bytes.len() && !(bytes[i] == b'*' && bytes[i + 1] == b'/') {
                i += 1;
            }
            if i + 1 < bytes.len() {
                i += 2;
            }
            out.push(' ');
            continue;
        }
        let ch = stmt[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

fn strip_sql_single_quoted(stmt: &str) -> String {
    strip_sql_comments_and_strings(stmt)
}

fn extract_direct_sql_write_cols(cleaned: &str) -> HashSet<String> {
    let mut cols = HashSet::new();
    for caps in sql_set_clause_re().captures_iter(cleaned) {
        if let Some(m) = caps.get(1) {
            for assign in sql_set_assign_re().captures_iter(m.as_str()) {
                cols.insert(assign[1].to_ascii_lowercase());
            }
        }
    }
    for caps in sql_insert_cols_re().captures_iter(cleaned) {
        if let Some(m) = caps.get(1) {
            for ident in sql_ident_re().find_iter(m.as_str()) {
                cols.insert(ident.as_str().to_ascii_lowercase());
            }
        }
    }
    cols
}

fn record_col_usage(
    map: &mut HashMap<(i64, i64), (BTreeSet<&'static str>, bool)>,
    ds: &DataSourcesCatalog,
    tid: i64,
    cid: i64,
    kind: &'static str,
    is_write: bool,
) {
    if !ds.col_by_isn.contains_key(&(tid, cid)) {
        return;
    }
    let entry = map
        .entry((tid, cid))
        .or_insert_with(|| (BTreeSet::new(), false));
    entry.0.insert(kind);
    if is_write {
        entry.1 = true;
    }
}

fn single_quoted_literal(expr: &str) -> Option<String> {
    let trimmed = expr.trim();
    if trimmed.len() < 2 || !trimmed.starts_with('\'') || !trimmed.ends_with('\'') {
        return None;
    }
    let inner = &trimmed[1..trimmed.len() - 1];
    let mut chars = inner.chars().peekable();
    let mut out = String::new();
    while let Some(ch) = chars.next() {
        if ch == '\'' {
            if chars.peek() == Some(&'\'') {
                chars.next();
                out.push('\'');
            } else {
                return None;
            }
        } else {
            out.push(ch);
        }
    }
    let cleaned = out.trim().to_string();
    if cleaned.is_empty() {
        None
    } else {
        Some(cleaned)
    }
}

fn single_field_ref(expr: &str) -> Option<(usize, i64)> {
    let trimmed = expr.trim();
    let caps = field_ref_re().captures(trimmed)?;
    let full = caps.get(0)?;
    if full.start() == 0 && full.end() == trimmed.len() {
        let depth: usize = caps[1].parse().ok()?;
        let fid: i64 = caps[2].parse().ok()?;
        return Some((depth, fid));
    }
    None
}

fn attr_val(e: &BytesStart<'_>, key: &[u8]) -> Option<String> {
    for a in e.attributes().flatten() {
        if a.key.as_ref() == key {
            return a.unescape_value().ok().map(|v| v.into_owned());
        }
    }
    None
}

fn truncate_snippet(s: &str, max_chars: usize) -> String {
    let compact: String = s.split_whitespace().collect::<Vec<_>>().join(" ");
    let mut chars = compact.chars();
    let collected: String = chars.by_ref().take(max_chars).collect();
    if chars.next().is_some() {
        format!("{collected}...")
    } else {
        collected
    }
}

#[derive(Debug, Clone)]
pub struct ProgramMeta {
    pub program_id: i64,
    pub name: String,
    pub public_name: String,
    pub folder_name: String,
    pub filename: String,
    pub task_type: String,
    pub last_modified: String,
    pub is_unused: bool,
    pub is_orphan: bool,
}

#[derive(Default)]
struct FolderDef {
    name: String,
    starts_at: usize,
    count: usize,
}

pub fn load_program_catalog(source_dir: &Path, include_orphans: bool) -> (Vec<ProgramMeta>, usize, Vec<String>) {
    let mut warnings = Vec::new();
    let mut header_map: HashMap<i64, (String, String, String, String)> = HashMap::new();

    // Parse ProgramHeaders.xml
    let hdr_path = source_dir.join("ProgramHeaders.xml");
    if let Ok(bytes) = fs::read(&hdr_path) {
        let text = String::from_utf8_lossy(&bytes);
        let mut reader = Reader::from_str(&text);
        reader.config_mut().trim_text(true);
        let mut buf = Vec::new();
        let mut cur_id: Option<i64> = None;
        let mut cur_desc = String::new();
        let mut cur_public = String::new();
        let mut cur_type = String::new();
        let mut cur_mod = String::new();
        let mut in_prog_header = false;

        loop {
            match reader.read_event_into(&mut buf) {
                Ok(Event::Start(ref e)) => match e.name().as_ref() {
                    b"Header" if cur_id.is_none() => {
                        if let Some(id_str) = attr_val(e, b"id") {
                            if let Ok(pid) = id_str.parse::<i64>() {
                                cur_id = Some(pid);
                                cur_desc = attr_val(e, b"Description").unwrap_or_default();
                                cur_public.clear();
                                cur_type.clear();
                                cur_mod.clear();
                                in_prog_header = true;
                            }
                        }
                    }
                    b"Public" if in_prog_header => {
                        cur_public = attr_val(e, b"val").unwrap_or_default();
                    }
                    b"TaskType" if in_prog_header => {
                        cur_type = attr_val(e, b"val").unwrap_or_default();
                    }
                    b"LastModified" if in_prog_header => {
                        let d = attr_val(e, b"date").unwrap_or_default();
                        let t = attr_val(e, b"time").unwrap_or_default();
                        cur_mod = if t.is_empty() { d } else { format!("{d} {t}") };
                    }
                    _ => {}
                },
                Ok(Event::Empty(ref e)) if in_prog_header => match e.name().as_ref() {
                    b"Public" => {
                        cur_public = attr_val(e, b"val").unwrap_or_default();
                    }
                    b"TaskType" => {
                        cur_type = attr_val(e, b"val").unwrap_or_default();
                    }
                    b"LastModified" => {
                        let d = attr_val(e, b"date").unwrap_or_default();
                        let t = attr_val(e, b"time").unwrap_or_default();
                        cur_mod = if t.is_empty() { d } else { format!("{d} {t}") };
                    }
                    _ => {}
                },
                Ok(Event::End(ref e)) if e.name().as_ref() == b"Header" && in_prog_header => {
                    if let Some(pid) = cur_id.take() {
                        header_map.insert(pid, (cur_desc.clone(), cur_public.clone(), cur_type.clone(), cur_mod.clone()));
                    }
                    in_prog_header = false;
                }
                Ok(Event::Eof) => break,
                Err(e) => {
                    warnings.push(format!("ProgramHeaders.xml parse error: {e}"));
                    break;
                }
                _ => {}
            }
            buf.clear();
        }
    } else {
        warnings.push("ProgramHeaders.xml not found".to_string());
    }

    // Parse Progs.xml
    let mut folders: Vec<FolderDef> = Vec::new();
    let mut listed_ids: Vec<i64> = Vec::new();
    let progs_path = source_dir.join("Progs.xml");
    if let Ok(bytes) = fs::read(&progs_path) {
        let text = String::from_utf8_lossy(&bytes);
        let mut reader = Reader::from_str(&text);
        reader.config_mut().trim_text(true);
        let mut buf = Vec::new();
        let mut cur_folder: Option<FolderDef> = None;
        let mut in_outline = false;

        loop {
            match reader.read_event_into(&mut buf) {
                Ok(Event::Start(ref e)) => match e.name().as_ref() {
                    b"Folder" => cur_folder = Some(FolderDef::default()),
                    b"ProgramsRepositoryOutLine" => in_outline = true,
                    b"Name" if cur_folder.is_some() => {
                        if let Some(ref mut f) = cur_folder {
                            f.name = attr_val(e, b"val").unwrap_or_default();
                        }
                    }
                    b"StartsAt" if cur_folder.is_some() => {
                        if let Some(ref mut f) = cur_folder {
                            f.starts_at = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    b"NumberOfEntries" if cur_folder.is_some() => {
                        if let Some(ref mut f) = cur_folder {
                            f.count = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    _ => {}
                },
                Ok(Event::Empty(ref e)) => match e.name().as_ref() {
                    b"Name" if cur_folder.is_some() => {
                        if let Some(ref mut f) = cur_folder {
                            f.name = attr_val(e, b"val").unwrap_or_default();
                        }
                    }
                    b"StartsAt" if cur_folder.is_some() => {
                        if let Some(ref mut f) = cur_folder {
                            f.starts_at = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    b"NumberOfEntries" if cur_folder.is_some() => {
                        if let Some(ref mut f) = cur_folder {
                            f.count = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    b"Program" if in_outline => {
                        if let Some(id_str) = attr_val(e, b"id") {
                            if let Ok(pid) = id_str.parse::<i64>() {
                                listed_ids.push(pid);
                            }
                        }
                    }
                    _ => {}
                },
                Ok(Event::End(ref e)) => match e.name().as_ref() {
                    b"Folder" => {
                        if let Some(f) = cur_folder.take() {
                            if !f.name.is_empty() && f.starts_at > 0 && f.count > 0 {
                                folders.push(f);
                            }
                        }
                    }
                    b"ProgramsRepositoryOutLine" => in_outline = false,
                    _ => {}
                },
                Ok(Event::Eof) => break,
                Err(e) => {
                    warnings.push(format!("Progs.xml parse error: {e}"));
                    break;
                }
                _ => {}
            }
            buf.clear();
        }
    } else {
        warnings.push("Progs.xml not found".to_string());
    }

    let mut folder_by_pos: HashMap<usize, String> = HashMap::new();
    for f in folders {
        for pos in f.starts_at..(f.starts_at + f.count) {
            folder_by_pos.insert(pos, f.name.clone());
        }
    }

    let mut seen_ids = HashSet::new();
    let mut programs = Vec::new();
    for (idx, pid) in listed_ids.iter().enumerate() {
        if !seen_ids.insert(*pid) {
            continue;
        }
        let folder_name = folder_by_pos.get(&(idx + 1)).cloned().unwrap_or_default();
        let (name, public_name, task_type, last_modified) = header_map
            .get(pid)
            .cloned()
            .unwrap_or_else(|| (String::new(), String::new(), String::new(), String::new()));
        let display_name = if name.is_empty() {
            format!("Program {pid}")
        } else {
            name.clone()
        };
        let is_unused = is_unused_name(&name);
        programs.push(ProgramMeta {
            program_id: *pid,
            name: display_name,
            public_name,
            folder_name,
            filename: format!("Prg_{pid}.xml"),
            task_type,
            last_modified,
            is_unused,
            is_orphan: false,
        });
    }

    let listed_count = programs.len();

    if include_orphans {
        if let Ok(entries) = fs::read_dir(source_dir) {
            let mut orphan_ids: Vec<i64> = Vec::new();
            for entry in entries.flatten() {
                let fname = entry.file_name().to_string_lossy().to_string();
                if let Some(rest) = fname.strip_prefix("Prg_").and_then(|s| s.strip_suffix(".xml")) {
                    if let Ok(pid) = rest.parse::<i64>() {
                        if seen_ids.insert(pid) {
                            orphan_ids.push(pid);
                        }
                    }
                }
            }
            orphan_ids.sort_unstable();
            for pid in orphan_ids {
                let (name, public_name, task_type, last_modified) = header_map
                    .get(&pid)
                    .cloned()
                    .unwrap_or_else(|| (String::new(), String::new(), String::new(), String::new()));
                let display_name = if name.is_empty() {
                    format!("Orphan Program {pid}")
                } else {
                    name.clone()
                };
                programs.push(ProgramMeta {
                    program_id: pid,
                    name: display_name,
                    public_name,
                    folder_name: "(Orphan)".to_string(),
                    filename: format!("Prg_{pid}.xml"),
                    task_type,
                    last_modified,
                    is_unused: is_unused_name(&name),
                    is_orphan: true,
                });
            }
        }
    }

    (programs, listed_count, warnings)
}

#[derive(Default, Clone)]
struct RawDbDecl {
    table_id: i64,
    access: String,
}

#[derive(Default, Clone)]
struct RawLink {
    table_id: i64,
    mode: String,
    disabled: bool,
}

#[derive(Default, Clone)]
struct RawSelect {
    field_id: i64,
    col_val: i64,
    sel_type: String,
    is_parameter: bool,
    table_id: Option<i64>,
    link_mode: String,
    in_link: bool,
    locate_min: Option<usize>,
    locate_max: Option<usize>,
    range_min: Option<usize>,
    range_max: Option<usize>,
    ass_exp: Option<usize>,
}

#[derive(Default, Clone)]
struct RawUpdate {
    field_id: i64,
    with_exp: usize,
    // Gene - Dec 22, 2026: Retain Parent depth so parent-targeted updates count as column writes
    parent_depth: usize,
}

#[derive(Default, Clone)]
struct RawCallArg {
    variable_fid: Option<i64>,
    exp_pos: Option<usize>,
    // Gene - Dec 22, 2026: Track Parent depth on call arguments so parent-scoped real columns are attributed as call_arg
    parent_depth: usize,
}

#[derive(Default, Clone)]
struct RawSubtaskCall {
    target_isn2: i64,
    args: Vec<RawCallArg>,
}

// Gene - Dec 19, 2026: Raw external program call from CallTask(P) or Invoke(B)
#[derive(Default, Clone)]
struct RawProgCall {
    target_program_id: Option<i64>,
    public_name_literal: Option<String>,
    public_name_exp: Option<usize>,
    call_kind: String,
    arg_count: usize,
}

#[derive(Default)]
struct RawTask {
    isn2: i64,
    name: String,
    task_type: String,
    main_table_id: Option<i64>,
    initial_mode: String,
    db_decls: Vec<RawDbDecl>,
    sql_stmts: Vec<String>,
    selects: Vec<RawSelect>,
    links: Vec<RawLink>,
    updates: Vec<RawUpdate>,
    subtask_calls: Vec<RawSubtaskCall>,
    prog_calls: Vec<RawProgCall>,
    // Gene - Dec 22, 2026: Track call arguments (with Parent depth), form controls, SQL_WHERE tokens, and FORM_MERGE refs
    call_var_refs: Vec<(usize, i64)>,
    form_refs: Vec<(usize, i64)>,
    sql_where_refs: Vec<(usize, i64)>,
    sql_where_strs: Vec<String>,
    merge_refs: Vec<(usize, i64)>,
    expressions: Vec<String>,
    subtasks: Vec<RawTask>,
}

struct PendingLinkUsage {
    from_table_id: i64,
    from_col_id: i64,
    to_table_id: i64,
    to_col_id: i64,
    via: String,
    link_mode: String,
    match_kind: String,
    resolution: String,
    expression_snippet: String,
    task_path: String,
    is_unused: bool,
}

struct PendingTableUsage {
    table_id: i64,
    task_path: String,
    usage_kind: String,
    access_mode: String,
    initial_mode: String,
    is_unused: bool,
}

// Gene - Dec 19, 2026: Pending external program call resolved across catalog after parallel scan
struct PendingProgCall {
    target_program_id: Option<i64>,
    public_name_lower: Option<String>,
    task_path: String,
    call_kind: String,
    arg_count: usize,
    is_unused: bool,
}

// Gene - Dec 22, 2026: Pending per-task column usage record aggregated by program after parallel walk
struct PendingColumnUsage {
    table_id: i64,
    col_id: i64,
    task_path: String,
    usage_kinds: Vec<String>,
    has_write: bool,
    is_unused: bool,
}

#[derive(Default)]
struct FileScanResult {
    links: Vec<PendingLinkUsage>,
    table_usages: Vec<PendingTableUsage>,
    prog_calls: Vec<PendingProgCall>,
    column_usages: Vec<PendingColumnUsage>,
    subtasks_skipped_unused: usize,
    warning: Option<String>,
    // Gene - Dec, 19, 2026: store SQL generation results from parallel pass
    sql_result: Option<sql_gen::ProgramSqlResult>,
    parsed_program_name: Option<String>,
}

struct ResolvedCol {
    table_id: i64,
    col_id: i64,
    resolution: &'static str,
}

struct TaskBinding {
    real_cols: HashMap<i64, (i64, i64)>,
    virtual_sources: HashMap<i64, (i64, i64, &'static str)>,
}

fn parse_prg_xml(xml: &str) -> Result<Vec<RawTask>, String> {
    let mut reader = Reader::from_str(xml);
    reader.config_mut().trim_text(true);

    let mut roots: Vec<RawTask> = Vec::new();
    let mut stack: Vec<RawTask> = Vec::new();

    // Context flags tracked on the top task of `stack`
    let mut in_header = false;
    let mut in_info = false;
    let mut in_resource = false;
    let mut in_res_db = false;
    let mut cur_db_decl = RawDbDecl::default();
    let mut in_sql_form = false;
    // Gene - Dec 22, 2026: Track TaskForms and SQL_WHERE_U blocks for form and sql_where column roles
    let mut in_task_forms = false;
    let mut in_sql_where = false;
    let mut in_sql_token = false;
    let mut cur_sql_tok_var: Option<i64> = None;
    let mut cur_sql_tok_parent: usize = 0;
    let mut cur_sql_tok_str = String::new();
    let mut in_expressions = false;
    let mut cur_exp_syntax = String::new();
    let mut in_exp = false;
    let mut in_logic_unit = false;
    // Gene - Dec 21, 2026: track <LogicLines> so child Condition/Disabled tags never disable the whole LogicUnit
    let mut in_logic_lines = false;
    let mut lu_level = String::new();
    let mut lu_type = String::new();
    // Gene - Dec, 19, 2026: skip disabled/false LogicUnits, BLOCKs, and parent-targeted Updates
    let mut lu_disabled = false;
    let mut lu_always_false = false;
    let mut skipped_block_depth: usize = 0;
    // Gene - Dec 26, 2026: Stack of active block skip states so <BLOCK Type="E"> (Else) switches sibling branch cleanly
    let mut block_skip_stack: Vec<bool> = Vec::new();
    let mut cur_block: Option<(bool, bool)> = None;
    let mut cur_sel_disabled = false;
    // Gene - Dec 22, 2026: Track numeric Parent depth instead of boolean discard
    let mut cur_upd_parent_depth: usize = 0;

    // Inside Record Main (Level=R, Type=M)
    let mut link_stack: Vec<RawLink> = Vec::new();
    let mut pending_link: Option<RawLink> = None;
    let mut in_pending_link = false;
    let mut cur_select: Option<RawSelect> = None;

    // Inside non-Record-Main LogicUnit
    let mut cur_update: Option<(Option<i64>, Option<usize>, bool)> = None; // (field_id, with_val, disabled)
    let mut cur_call: Option<(String, Option<i64>, Vec<RawCallArg>, bool)> = None; // (op_type, task_id, args, disabled)
    // Gene - Dec 19, 2026: Track Invoke Call By Name operations (op_type, static_name, exp_pos, arg_count, disabled)
    let mut cur_invoke: Option<(String, Option<String>, Option<usize>, usize, bool)> = None;
    // Gene - Dec 22, 2026: Collect variable refs on Invoke arguments separately until Invoke closes
    let mut cur_invoke_var_refs: Vec<(usize, i64)> = Vec::new();
    let mut cur_arg: Option<RawCallArg> = None;

    let mut buf = Vec::new();

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(ref e)) => {
                let tag = e.name();
                match tag.as_ref() {
                    b"Task" => {
                        let mut t = RawTask::default();
                        let is_main = attr_val(e, b"MainProgram").as_deref() == Some("Y");
                        if is_main {
                            t.name = "Main Program".to_string();
                        }
                        stack.push(t);
                        in_header = false;
                        in_info = false;
                        in_resource = false;
                        in_res_db = false;
                        in_sql_form = false;
                        in_task_forms = false;
                        in_sql_where = false;
                        in_sql_token = false;
                        cur_sql_tok_var = None;
                        cur_sql_tok_parent = 0;
                        cur_sql_tok_str.clear();
                        in_expressions = false;
                        in_logic_unit = false;
                        in_logic_lines = false;
                        in_pending_link = false;
                        cur_select = None;
                        cur_update = None;
                        cur_call = None;
                        cur_invoke = None;
                        cur_invoke_var_refs.clear();
                        cur_arg = None;
                    }
                    b"Header" if !stack.is_empty() && !in_info && !in_resource && !in_logic_unit => {
                        in_header = true;
                        // let t = stack.last_mut().unwrap();
                        // Gene - Dec, 25, 2026: guard task stack lookup without panicking
                        if let Some(t) = stack.last_mut() {
                            if let Some(d) = attr_val(e, b"Description") {
                                if !d.is_empty() {
                                    t.name = d;
                                }
                            }
                            t.isn2 = attr_val(e, b"ISN_2").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    b"Information" if !stack.is_empty() => in_info = true,
                    b"Resource" if !stack.is_empty() => in_resource = true,
                    b"DB" if in_resource && !in_info => {
                        in_res_db = true;
                        cur_db_decl = RawDbDecl::default();
                    }
                    b"SQL_FORM" if !stack.is_empty() && !in_task_forms => in_sql_form = true,
                    b"TaskForms" if !stack.is_empty() => in_task_forms = true,
                    b"SQL_WHERE_U" if !stack.is_empty() && !in_task_forms => {
                        in_sql_where = true;
                        in_sql_token = false;
                        cur_sql_tok_var = None;
                        cur_sql_tok_parent = 0;
                        cur_sql_tok_str.clear();
                    }
                    b"TOKEN" if in_sql_where => {
                        in_sql_token = true;
                        cur_sql_tok_var = None;
                        cur_sql_tok_parent = 0;
                        cur_sql_tok_str.clear();
                    }
                    b"Expressions" if !stack.is_empty() && !in_task_forms => in_expressions = true,
                    b"Expression" if in_expressions => {
                        in_exp = true;
                        cur_exp_syntax.clear();
                    }
                    b"LogicUnit" if !stack.is_empty() => {
                        in_logic_unit = true;
                        in_logic_lines = false;
                        lu_level.clear();
                        lu_type.clear();
                        lu_disabled = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        lu_always_false = false;
                        skipped_block_depth = 0;
                        block_skip_stack.clear();
                        cur_block = None;
                        link_stack.clear();
                    }
                    b"LogicLines" if in_logic_unit => {
                        in_logic_lines = true;
                    }
                    b"LNK" if in_logic_unit && lu_level == "R" && lu_type == "M" => {
                        pending_link = Some(RawLink {
                            table_id: 0,
                            mode: attr_val(e, b"Mode").unwrap_or_else(|| "R".to_string()),
                            disabled: false,
                        });
                        in_pending_link = true;
                    }
                    b"Select" if in_logic_unit && lu_level == "R" && lu_type == "M" => {
                        let fid = attr_val(e, b"FieldID").and_then(|s| s.parse().ok()).unwrap_or(0);
                        cur_sel_disabled = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        let active_link = link_stack.last();
                        let t_main = stack.last().and_then(|t| t.main_table_id);
                        let (table_id, link_mode, in_link) = match active_link {
                            Some(lnk) if !lnk.disabled && lnk.table_id > 0 => {
                                (Some(lnk.table_id), lnk.mode.clone(), true)
                            }
                            Some(_) => (None, String::new(), true),
                            None => (t_main, String::new(), false),
                        };
                        cur_select = Some(RawSelect {
                            field_id: fid,
                            table_id,
                            link_mode,
                            in_link,
                            ..Default::default()
                        });
                    }
                    b"BLOCK" if in_logic_unit => {
                        let is_else = attr_val(e, b"Type").as_deref() == Some("E");
                        let d = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        cur_block = Some((d, is_else));
                    }
                    b"Update" if in_logic_unit => {
                        cur_upd_parent_depth = 0;
                        let d = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        cur_update = Some((None, None, d));
                    }
                    b"CallTask" if in_logic_unit => {
                        let d = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        cur_call = Some((String::new(), None, Vec::new(), d));
                    }
                    b"Invoke" if in_logic_unit => {
                        let d = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        cur_invoke = Some((String::new(), None, None, 0, d));
                        cur_invoke_var_refs.clear();
                    }
                    b"Argument" if cur_call.is_some() => {
                        cur_arg = Some(RawCallArg::default());
                    }
                    b"Argument" if cur_call.is_none() && cur_invoke.is_some() => {
                        if let Some(ref mut inv) = cur_invoke {
                            inv.3 += 1;
                        }
                        cur_arg = Some(RawCallArg::default());
                    }
                    // Gene - Dec 22, 2026: Capture MERGE_PARM FieldID/Parent references for column usage tracking
                    b"MERGE_PARM" if !stack.is_empty() && !lu_disabled && !lu_always_false && skipped_block_depth == 0 => {
                        if let Some(fid) = attr_val(e, b"FieldID").and_then(|s| s.parse::<i64>().ok()) {
                            let parent_depth = attr_val(e, b"Parent").and_then(|s| s.parse::<usize>().ok()).unwrap_or(0);
                            if let Some(t) = stack.last_mut() {
                                t.merge_refs.push((parent_depth, fid));
                            }
                        }
                    }
                    _ => handle_inner_tag(
                        e,
                        &mut stack,
                        in_header,
                        in_info,
                        in_res_db,
                        &mut cur_db_decl,
                        in_sql_form,
                        in_task_forms,
                        in_sql_where,
                        in_sql_token,
                        &mut cur_sql_tok_var,
                        &mut cur_sql_tok_parent,
                        &mut cur_sql_tok_str,
                        in_exp,
                        &mut cur_exp_syntax,
                        in_logic_unit,
                        in_logic_lines,
                        &mut lu_level,
                        &mut lu_type,
                        &mut lu_disabled,
                        &mut lu_always_false,
                        &mut cur_block,
                        &mut cur_sel_disabled,
                        &mut cur_upd_parent_depth,
                        in_pending_link,
                        &mut pending_link,
                        &mut cur_select,
                        &mut cur_update,
                        &mut cur_call,
                        &mut cur_invoke,
                        &mut cur_arg,
                    ),
                }
            }
            Ok(Event::Empty(ref e)) => {
                let tag = e.name();
                match tag.as_ref() {
                    // Gene - Dec 19, 2026: Handle self-closing <Header Description="..." ISN_2="..."/> elements on tasks
                    b"Header" if !stack.is_empty() && !in_info && !in_resource && !in_logic_unit => {
                        // let t = stack.last_mut().unwrap();
                        // Gene - Dec, 25, 2026: guard empty Header task stack lookup without panicking
                        if let Some(t) = stack.last_mut() {
                            if let Some(d) = attr_val(e, b"Description") {
                                if !d.is_empty() {
                                    t.name = d;
                                }
                            }
                            t.isn2 = attr_val(e, b"ISN_2").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    b"Expression" if in_expressions => {
                        // Gene - Dec 26, 2026: Push placeholder for empty <Expression/> so 1-based expression positions never shift
                        if let Some(t) = stack.last_mut() {
                            t.expressions.push(String::new());
                        }
                    }
                    b"END_LINK" if in_logic_unit && lu_level == "R" && lu_type == "M" => {
                        link_stack.pop();
                    }
                    b"BLOCK" if in_logic_unit => {
                        let is_else = attr_val(e, b"Type").as_deref() == Some("E");
                        let d = attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"));
                        if is_else {
                            // Gene - Dec 26, 2026: Block Else switches sibling branch instead of pushing a second nesting level
                            if let Some(top) = block_skip_stack.last_mut() {
                                *top = d;
                            }
                            skipped_block_depth = block_skip_stack.iter().filter(|&&s| s).count();
                        } else {
                            block_skip_stack.push(d);
                            skipped_block_depth = block_skip_stack.iter().filter(|&&s| s).count();
                        }
                    }
                    b"END_BLK" if in_logic_unit => {
                        block_skip_stack.pop();
                        skipped_block_depth = block_skip_stack.iter().filter(|&&s| s).count();
                    }
                    b"Argument" if cur_call.is_none() && cur_invoke.is_some() => {
                        if let Some(ref mut inv) = cur_invoke {
                            inv.3 += 1;
                        }
                    }
                    // Gene - Dec 22, 2026: Capture MERGE_PARM FieldID/Parent references for column usage tracking
                    b"MERGE_PARM" if !stack.is_empty() && !lu_disabled && !lu_always_false && skipped_block_depth == 0 => {
                        if let Some(fid) = attr_val(e, b"FieldID").and_then(|s| s.parse::<i64>().ok()) {
                            let parent_depth = attr_val(e, b"Parent").and_then(|s| s.parse::<usize>().ok()).unwrap_or(0);
                            if let Some(t) = stack.last_mut() {
                                t.merge_refs.push((parent_depth, fid));
                            }
                        }
                    }
                    _ => handle_inner_tag(
                        e,
                        &mut stack,
                        in_header,
                        in_info,
                        in_res_db,
                        &mut cur_db_decl,
                        in_sql_form,
                        in_task_forms,
                        in_sql_where,
                        in_sql_token,
                        &mut cur_sql_tok_var,
                        &mut cur_sql_tok_parent,
                        &mut cur_sql_tok_str,
                        in_exp,
                        &mut cur_exp_syntax,
                        in_logic_unit,
                        in_logic_lines,
                        &mut lu_level,
                        &mut lu_type,
                        &mut lu_disabled,
                        &mut lu_always_false,
                        &mut cur_block,
                        &mut cur_sel_disabled,
                        &mut cur_upd_parent_depth,
                        in_pending_link,
                        &mut pending_link,
                        &mut cur_select,
                        &mut cur_update,
                        &mut cur_call,
                        &mut cur_invoke,
                        &mut cur_arg,
                    ),
                }
            }
            Ok(Event::End(ref e)) => match e.name().as_ref() {
                b"Header" if in_header => in_header = false,
                b"Information" if in_info => in_info = false,
                b"DB" if in_res_db => {
                    in_res_db = false;
                    if cur_db_decl.table_id > 0 {
                        if let Some(t) = stack.last_mut() {
                            t.db_decls.push(cur_db_decl.clone());
                        }
                    }
                }
                b"Resource" if in_resource => in_resource = false,
                b"SQL_FORM" if in_sql_form => in_sql_form = false,
                b"TaskForms" if in_task_forms => in_task_forms = false,
                b"TOKEN" if in_sql_where && in_sql_token => {
                    in_sql_token = false;
                    if let Some(t) = stack.last_mut() {
                        if let Some(vfid) = cur_sql_tok_var.take() {
                            t.sql_where_refs.push((cur_sql_tok_parent, vfid));
                        }
                        if !cur_sql_tok_str.is_empty() {
                            t.sql_where_strs.push(std::mem::take(&mut cur_sql_tok_str));
                        }
                    }
                    cur_sql_tok_parent = 0;
                    cur_sql_tok_str.clear();
                }
                b"SQL_WHERE_U" if in_sql_where => {
                    in_sql_where = false;
                    in_sql_token = false;
                    cur_sql_tok_var = None;
                    cur_sql_tok_parent = 0;
                    cur_sql_tok_str.clear();
                }
                b"Expression" if in_exp => {
                    in_exp = false;
                    if let Some(t) = stack.last_mut() {
                        t.expressions.push(cur_exp_syntax.clone());
                    }
                }
                b"Expressions" if in_expressions => in_expressions = false,
                b"LNK" if in_pending_link => {
                    in_pending_link = false;
                    if let Some(lnk) = pending_link.take() {
                        if !lnk.disabled && lnk.table_id > 0 {
                            if let Some(t) = stack.last_mut() {
                                t.links.push(lnk.clone());
                            }
                        }
                        link_stack.push(lnk);
                    }
                }
                b"END_LINK" if in_logic_unit && lu_level == "R" && lu_type == "M" => {
                    link_stack.pop();
                }
                b"BLOCK" if cur_block.is_some() => {
                    if let Some((skip_blk, is_else)) = cur_block.take() {
                        if is_else {
                            if let Some(top) = block_skip_stack.last_mut() {
                                *top = skip_blk;
                            }
                        } else {
                            block_skip_stack.push(skip_blk);
                        }
                        skipped_block_depth = block_skip_stack.iter().filter(|&&s| s).count();
                    }
                }
                b"END_BLK" if in_logic_unit => {
                    block_skip_stack.pop();
                    skipped_block_depth = block_skip_stack.iter().filter(|&&s| s).count();
                }
                b"Select" if cur_select.is_some() => {
                    if let (Some(t), Some(sel)) = (stack.last_mut(), cur_select.take()) {
                        // t.selects.push(sel);
                        if !lu_disabled && !lu_always_false && !cur_sel_disabled {
                            t.selects.push(sel);
                        }
                    }
                    cur_sel_disabled = false;
                }
                b"Update" if cur_update.is_some() => {
                    if let (Some(t), Some((Some(fid), Some(exp), false))) =
                        (stack.last_mut(), cur_update.take())
                    {
                        if !lu_disabled
                            && !lu_always_false
                            && skipped_block_depth == 0
                        {
                            t.updates.push(RawUpdate {
                                field_id: fid,
                                with_exp: exp,
                                parent_depth: cur_upd_parent_depth,
                            });
                        }
                    }
                    cur_upd_parent_depth = 0;
                }
                b"Argument" if cur_arg.is_some() => {
                    if let Some(arg) = cur_arg.take() {
                        if let Some((_, _, args, _)) = &mut cur_call {
                            args.push(arg);
                        } else if cur_invoke.is_some() {
                            if let Some(vfid) = arg.variable_fid {
                                cur_invoke_var_refs.push((arg.parent_depth, vfid));
                            }
                        }
                    }
                }
                b"CallTask" if cur_call.is_some() => {
                    if let (Some(t), Some((op_type, Some(tid), args, false))) =
                        (stack.last_mut(), cur_call.take())
                    {
                        if !lu_disabled && !lu_always_false && skipped_block_depth == 0 {
                            // Gene - Dec 22, 2026: Record real variable arguments (with Parent depth) passed to subtasks or programs
                            for arg in &args {
                                if let Some(vfid) = arg.variable_fid {
                                    t.call_var_refs.push((arg.parent_depth, vfid));
                                }
                            }
                            if op_type == "T" {
                                t.subtask_calls.push(RawSubtaskCall {
                                    target_isn2: tid,
                                    args,
                                });
                            } else if op_type == "P" {
                                // Gene - Dec 19, 2026: Record active CallTask(P) external program call
                                t.prog_calls.push(RawProgCall {
                                    target_program_id: Some(tid),
                                    public_name_literal: None,
                                    public_name_exp: None,
                                    call_kind: "call_prog".to_string(),
                                    arg_count: args.len(),
                                });
                            }
                        }
                    }
                }
                b"Invoke" if cur_invoke.is_some() => {
                    let inv_refs = std::mem::take(&mut cur_invoke_var_refs);
                    if let (Some(t), Some((op_type, static_name, name_exp, arg_count, false))) =
                        (stack.last_mut(), cur_invoke.take())
                    {
                        if !lu_disabled && !lu_always_false && skipped_block_depth == 0 {
                            // Gene - Dec 22, 2026: Record real variable arguments passed via Invoke
                            t.call_var_refs.extend(inv_refs);
                            if op_type == "B" && (static_name.is_some() || name_exp.is_some()) {
                                // Gene - Dec 19, 2026: Record active Invoke(B) Call By Name program call
                                t.prog_calls.push(RawProgCall {
                                    target_program_id: None,
                                    public_name_literal: static_name,
                                    public_name_exp: name_exp,
                                    call_kind: "call_by_name".to_string(),
                                    arg_count,
                                });
                            }
                        }
                    }
                }
                b"LogicLines" if in_logic_lines => {
                    in_logic_lines = false;
                }
                b"LogicUnit" if in_logic_unit => {
                    in_logic_unit = false;
                    in_logic_lines = false;
                    lu_disabled = false;
                    lu_always_false = false;
                    skipped_block_depth = 0;
                    block_skip_stack.clear();
                    cur_block = None;
                    link_stack.clear();
                }
                b"Task" => {
                    if let Some(finished) = stack.pop() {
                        if let Some(parent) = stack.last_mut() {
                            parent.subtasks.push(finished);
                        } else {
                            roots.push(finished);
                        }
                    }
                }
                _ => {}
            },
            Ok(Event::Eof) => break,
            Err(e) => return Err(format!("XML parse error: {e}")),
            _ => {}
        }
        buf.clear();
    }

    Ok(roots)
}

#[allow(clippy::too_many_arguments)]
fn handle_inner_tag(
    e: &BytesStart<'_>,
    stack: &mut [RawTask],
    in_header: bool,
    in_info: bool,
    in_res_db: bool,
    cur_db_decl: &mut RawDbDecl,
    in_sql_form: bool,
    in_task_forms: bool,
    in_sql_where: bool,
    in_sql_token: bool,
    cur_sql_tok_var: &mut Option<i64>,
    cur_sql_tok_parent: &mut usize,
    cur_sql_tok_str: &mut String,
    in_exp: bool,
    cur_exp_syntax: &mut String,
    in_logic_unit: bool,
    in_logic_lines: bool,
    lu_level: &mut String,
    lu_type: &mut String,
    lu_disabled: &mut bool,
    lu_always_false: &mut bool,
    cur_block: &mut Option<(bool, bool)>,
    cur_sel_disabled: &mut bool,
    cur_upd_parent_depth: &mut usize,
    in_pending_link: bool,
    pending_link: &mut Option<RawLink>,
    cur_select: &mut Option<RawSelect>,
    cur_update: &mut Option<(Option<i64>, Option<usize>, bool)>,
    cur_call: &mut Option<(String, Option<i64>, Vec<RawCallArg>, bool)>,
    cur_invoke: &mut Option<(String, Option<String>, Option<usize>, usize, bool)>,
    cur_arg: &mut Option<RawCallArg>,
) {
    let tag = e.name();
    if in_header {
        if tag.as_ref() == b"TaskType" {
            if let Some(t) = stack.last_mut() {
                t.task_type = attr_val(e, b"val").unwrap_or_default();
            }
        }
        return;
    }

    if in_info {
        match tag.as_ref() {
            b"DB" => {
                if attr_val(e, b"comp").as_deref() == Some("-1") {
                    if let Some(oid) = attr_val(e, b"obj").and_then(|s| s.parse::<i64>().ok()) {
                        if let Some(t) = stack.last_mut() {
                            t.main_table_id = Some(oid);
                        }
                    }
                }
            }
            b"InitialMode" => {
                if let Some(t) = stack.last_mut() {
                    t.initial_mode = attr_val(e, b"val").unwrap_or_default();
                }
            }
            _ => {}
        }
        return;
    }

    if in_res_db {
        match tag.as_ref() {
            b"DataObject" => {
                if attr_val(e, b"comp").as_deref() == Some("-1") {
                    cur_db_decl.table_id =
                        attr_val(e, b"obj").and_then(|s| s.parse().ok()).unwrap_or(0);
                }
            }
            b"Access" => {
                cur_db_decl.access = attr_val(e, b"val").unwrap_or_default();
            }
            _ => {}
        }
        return;
    }

    if in_task_forms {
        // Gene - Dec 22, 2026: Capture Form control Data bindings without letting TaskForms tags leak into Logic/Resource state
        if tag.as_ref() == b"Data" {
            if let Some(fid) = attr_val(e, b"FieldID").and_then(|s| s.parse::<i64>().ok()) {
                let parent_depth = attr_val(e, b"Parent").and_then(|s| s.parse::<usize>().ok()).unwrap_or(0);
                if let Some(t) = stack.last_mut() {
                    t.form_refs.push((parent_depth, fid));
                }
            }
        }
        return;
    }

    if in_sql_where {
        // Gene - Dec 22, 2026: Capture SQL_WHERE_U token variable references and raw SQL text fragments
        if in_sql_token {
            match tag.as_ref() {
                b"VAR_ISN" => {
                    *cur_sql_tok_var = attr_val(e, b"val").and_then(|s| s.parse::<i64>().ok());
                }
                b"Parent" | b"PARENT" => {
                    *cur_sql_tok_parent = attr_val(e, b"val").and_then(|s| s.parse::<usize>().ok()).unwrap_or(0);
                }
                b"STR_U" => {
                    if let Some(s) = attr_val(e, b"val") {
                        cur_sql_tok_str.push_str(&s);
                    }
                }
                _ => {}
            }
        }
        return;
    }

    if in_sql_form {
        if tag.as_ref() == b"SQL_STMT_U" {
            if let Some(stmt) = attr_val(e, b"val") {
                if let Some(t) = stack.last_mut() {
                    t.sql_stmts.push(stmt);
                }
            }
        }
        return;
    }

    if in_exp {
        if tag.as_ref() == b"ExpSyntax" {
            *cur_exp_syntax = attr_val(e, b"val").unwrap_or_default();
        }
        return;
    }

    if in_logic_unit {
        if lu_level.is_empty() && tag.as_ref() == b"Level" {
            *lu_level = attr_val(e, b"val").unwrap_or_default();
            return;
        }
        if lu_type.is_empty() && tag.as_ref() == b"Type" {
            *lu_type = attr_val(e, b"val").unwrap_or_default();
            return;
        }
        // Gene - Dec 21, 2026: only direct LogicUnit Disabled/Condition tags apply to the whole unit;
        // ignore Condition/Disabled inside LogicLines (e.g. DATAVIEW_SRC, Remark, Evaluate)
        if !in_logic_lines {
            match tag.as_ref() {
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                    {
                        *lu_disabled = true;
                    }
                    return;
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v.eq_ignore_ascii_case("N") || v == "78")
                    {
                        *lu_always_false = true;
                    }
                    return;
                }
                _ => {}
            }
        }
        if let Some((ref mut skip_blk, _)) = cur_block {
            match tag.as_ref() {
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v.eq_ignore_ascii_case("N") || v == "78")
                    {
                        *skip_blk = true;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                    {
                        *skip_blk = true;
                    }
                }
                _ => {}
            }
            return;
        }
        if in_pending_link {
            if let Some(ref mut lnk) = pending_link {
                match tag.as_ref() {
                    b"DB" => {
                        if attr_val(e, b"comp").as_deref() == Some("-1") {
                            lnk.table_id =
                                attr_val(e, b"obj").and_then(|s| s.parse().ok()).unwrap_or(0);
                        }
                    }
                    b"Condition" => {
                        if attr_val(e, b"val")
                            .as_deref()
                            .is_some_and(|v| v.eq_ignore_ascii_case("N") || v == "78")
                        {
                            lnk.disabled = true;
                        }
                    }
                    b"Disabled" => {
                        if attr_val(e, b"val")
                            .as_deref()
                            .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                        {
                            lnk.disabled = true;
                        }
                    }
                    _ => {}
                }
            }
            return;
        }
        if let Some(ref mut sel) = cur_select {
            match tag.as_ref() {
                b"Column" => {
                    sel.col_val = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                }
                b"Type" => {
                    sel.sel_type = attr_val(e, b"val").unwrap_or_default();
                }
                b"IsParameter" => {
                    sel.is_parameter = attr_val(e, b"val").as_deref() == Some("Y");
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                    {
                        *cur_sel_disabled = true;
                    }
                }
                b"Locate" => {
                    sel.locate_min = attr_val(e, b"MIN").and_then(|s| s.parse().ok());
                    sel.locate_max = attr_val(e, b"MAX").and_then(|s| s.parse().ok());
                }
                b"Range" => {
                    sel.range_min = attr_val(e, b"MIN").and_then(|s| s.parse().ok());
                    sel.range_max = attr_val(e, b"MAX").and_then(|s| s.parse().ok());
                }
                b"ASS" => {
                    sel.ass_exp = attr_val(e, b"val").and_then(|s| s.parse().ok());
                }
                _ => {}
            }
            return;
        }
        if let Some(ref mut upd) = cur_update {
            match tag.as_ref() {
                b"FieldID" => upd.0 = attr_val(e, b"val").and_then(|s| s.parse().ok()),
                b"WithValue" => upd.1 = attr_val(e, b"val").and_then(|s| s.parse().ok()),
                b"Parent" => {
                    let pv = attr_val(e, b"val").unwrap_or_default();
                    if let Ok(depth) = pv.trim().parse::<usize>() {
                        *cur_upd_parent_depth = depth;
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v.eq_ignore_ascii_case("N") || v == "78")
                    {
                        upd.2 = true;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                    {
                        upd.2 = true;
                    }
                }
                _ => {}
            }
            return;
        }
        if let Some(ref mut arg) = cur_arg {
            match tag.as_ref() {
                b"Variable" => arg.variable_fid = attr_val(e, b"val").and_then(|s| s.parse().ok()),
                b"Expression" => arg.exp_pos = attr_val(e, b"val").and_then(|s| s.parse().ok()),
                b"Parent" => {
                    arg.parent_depth = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                }
                _ => {}
            }
            return;
        }
        if let Some(ref mut call) = cur_call {
            match tag.as_ref() {
                b"OperationType" => call.0 = attr_val(e, b"val").unwrap_or_default(),
                b"TaskID" => {
                    if attr_val(e, b"comp").as_deref() == Some("-1") {
                        call.1 = attr_val(e, b"obj").and_then(|s| s.parse().ok());
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v.eq_ignore_ascii_case("N") || v == "78")
                    {
                        call.3 = true;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                    {
                        call.3 = true;
                    }
                }
                _ => {}
            }
            return;
        }
        // Gene - Dec 19, 2026: Parse Invoke(OperationType="B") Call By Name tags and disabled flag
        if let Some(ref mut inv) = cur_invoke {
            match tag.as_ref() {
                b"OperationType" => inv.0 = attr_val(e, b"val").unwrap_or_default(),
                b"ProgramName" => {
                    if let Some(v) = attr_val(e, b"val") {
                        let cleaned = v.trim().to_string();
                        if !cleaned.is_empty() {
                            inv.1 = Some(cleaned);
                        }
                    }
                    if let Some(pos) = attr_val(e, b"Exp").and_then(|s| s.parse().ok()) {
                        inv.2 = Some(pos);
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v.eq_ignore_ascii_case("N") || v == "78")
                    {
                        inv.4 = true;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(|v| v == "1" || v.eq_ignore_ascii_case("Y"))
                    {
                        inv.4 = true;
                    }
                }
                _ => {}
            }
        }
    }
}

fn count_subtasks_recursive(task: &RawTask) -> usize {
    let mut n = 1;
    for child in &task.subtasks {
        n += count_subtasks_recursive(child);
    }
    n
}

fn resolve_ref(
    stack: &[TaskBinding],
    depth: usize,
    fid: i64,
) -> Option<ResolvedCol> {
    if depth == 32768 || depth >= stack.len() {
        return None;
    }
    let frame = &stack[stack.len() - 1 - depth];
    if let Some(&(tid, cid)) = frame.real_cols.get(&fid) {
        return Some(ResolvedCol {
            table_id: tid,
            col_id: cid,
            resolution: "direct",
        });
    }
    if let Some(&(tid, cid, res_kind)) = frame.virtual_sources.get(&fid) {
        return Some(ResolvedCol {
            table_id: tid,
            col_id: cid,
            resolution: res_kind,
        });
    }
    None
}

fn walk_task<'a>(
    task: &'a RawTask,
    ancestor_stack: &mut Vec<TaskBinding>,
    inherited_param_sources: HashMap<i64, (i64, i64)>,
    path_parts: &mut Vec<String>,
    prog_is_unused: bool,
    include_unused: bool,
    ds: &DataSourcesCatalog,
    out: &mut FileScanResult,
) {
    let task_name = if task.name.trim().is_empty() {
        if path_parts.is_empty() {
            "Root".to_string()
        } else {
            format!("Task {}", task.isn2)
        }
    } else {
        task.name.trim().to_string()
    };

    let task_unused = prog_is_unused || is_unused_name(&task_name);
    if !include_unused && !path_parts.is_empty() && task_unused {
        out.subtasks_skipped_unused += count_subtasks_recursive(task);
        return;
    }

    path_parts.push(task_name);
    let task_path = path_parts.join(" > ");

    // Build real column map and parameter list for this task
    let mut real_cols: HashMap<i64, (i64, i64)> = HashMap::new();
    let mut param_fids: Vec<i64> = Vec::new();
    let mut virtual_fids: HashSet<i64> = HashSet::new();

    for sel in &task.selects {
        if sel.sel_type == "R" {
            if let Some(tid) = sel.table_id {
                if ds.col_by_isn.contains_key(&(tid, sel.col_val)) {
                    real_cols.insert(sel.field_id, (tid, sel.col_val));
                }
            }
        } else if sel.sel_type == "V" {
            virtual_fids.insert(sel.field_id);
            if sel.is_parameter {
                param_fids.push(sel.field_id);
            }
        }
    }

    // 1-hop resolution through incoming subtask parameters and direct virtual init/update assignments
    let mut virtual_sources: HashMap<i64, (i64, i64, &'static str)> = HashMap::new();
    for (pfid, (tid, cid)) in inherited_param_sources {
        if virtual_fids.contains(&pfid) {
            virtual_sources.insert(pfid, (tid, cid, "via_param"));
        }
    }

    // Push current frame temporarily so expression refs in ASS/Update can resolve {0, fid} or {1, fid}
    ancestor_stack.push(TaskBinding {
        real_cols: real_cols.clone(),
        virtual_sources: virtual_sources.clone(),
    });

    let mut extra_virtuals: Vec<(i64, i64, i64)> = Vec::new();
    for sel in &task.selects {
        if sel.sel_type == "V" {
            if let Some(exp_pos) = sel.ass_exp {
                if exp_pos >= 1 && exp_pos <= task.expressions.len() {
                    if let Some((d, ref_fid)) = single_field_ref(&task.expressions[exp_pos - 1]) {
                        if let Some(r) = resolve_ref(ancestor_stack, d, ref_fid) {
                            if r.resolution == "direct" {
                                extra_virtuals.push((sel.field_id, r.table_id, r.col_id));
                            }
                        }
                    }
                }
            }
        }
    }
    for upd in &task.updates {
        // Gene - Dec 22, 2026: Only local updates participate in virtual source resolution
        if upd.parent_depth == 0 && virtual_fids.contains(&upd.field_id) && upd.with_exp >= 1 && upd.with_exp <= task.expressions.len() {
            if let Some((d, ref_fid)) = single_field_ref(&task.expressions[upd.with_exp - 1]) {
                if let Some(r) = resolve_ref(ancestor_stack, d, ref_fid) {
                    if r.resolution == "direct" {
                        extra_virtuals.push((upd.field_id, r.table_id, r.col_id));
                    }
                }
            }
        }
    }
    if let Some(top) = ancestor_stack.last_mut() {
        for (vfid, tid, cid) in extra_virtuals {
            top.virtual_sources
                .entry(vfid)
                .or_insert((tid, cid, "via_virtual"));
        }
    }

    // Record table usages
    let mut access_map: HashMap<i64, String> = HashMap::new();
    for d in &task.db_decls {
        if ds.table_by_id.contains_key(&d.table_id) {
            let acc = if d.access == "W" { "W" } else { "R" };
            access_map
                .entry(d.table_id)
                .and_modify(|cur| {
                    if acc == "W" {
                        *cur = "W".to_string();
                    }
                })
                .or_insert_with(|| acc.to_string());
        }
    }

    let mut recorded_tables: HashSet<i64> = HashSet::new();
    if let Some(mtid) = task.main_table_id {
        if ds.table_by_id.contains_key(&mtid) {
            let acc = access_map.get(&mtid).cloned().unwrap_or_else(|| {
                if matches!(task.initial_mode.as_str(), "C" | "M" | "D") {
                    "W".to_string()
                } else {
                    "R".to_string()
                }
            });
            out.table_usages.push(PendingTableUsage {
                table_id: mtid,
                task_path: task_path.clone(),
                usage_kind: "main".to_string(),
                access_mode: acc,
                initial_mode: task.initial_mode.clone(),
                is_unused: task_unused,
            });
            recorded_tables.insert(mtid);
        }
    }

    for lnk in &task.links {
        if lnk.disabled || !ds.table_by_id.contains_key(&lnk.table_id) {
            continue;
        }
        let u_kind = match lnk.mode.as_str() {
            "J" => "link_inner",
            "O" => "link_outer",
            "W" => "link_write",
            "A" | "C" => "link_create",
            _ => "link_query",
        };
        let acc = access_map.get(&lnk.table_id).cloned().unwrap_or_else(|| {
            if matches!(lnk.mode.as_str(), "W" | "A" | "C") {
                "W".to_string()
            } else {
                "R".to_string()
            }
        });
        out.table_usages.push(PendingTableUsage {
            table_id: lnk.table_id,
            task_path: task_path.clone(),
            usage_kind: u_kind.to_string(),
            access_mode: acc,
            initial_mode: task.initial_mode.clone(),
            is_unused: task_unused,
        });
        recorded_tables.insert(lnk.table_id);
    }

    // Gene - Dec 22, 2026: Collect task-scoped real column usages across select, filter, init, update, expr, link, and Direct SQL
    let mut task_col_usages: HashMap<(i64, i64), (BTreeSet<&'static str>, bool)> = HashMap::new();
    for sel in &task.selects {
        if sel.sel_type != "R" {
            continue;
        }
        let Some(tid) = sel.table_id else {
            continue;
        };
        record_col_usage(&mut task_col_usages, ds, tid, sel.col_val, "select", false);
        if sel.range_min.is_some() || sel.range_max.is_some() {
            record_col_usage(&mut task_col_usages, ds, tid, sel.col_val, "range", false);
        }
        if sel.locate_min.is_some() || sel.locate_max.is_some() {
            record_col_usage(&mut task_col_usages, ds, tid, sel.col_val, "locate", false);
        }
        if sel.ass_exp.is_some() {
            let is_write_init = (sel.in_link && matches!(sel.link_mode.as_str(), "W" | "A" | "C"))
                || (!sel.in_link && task.initial_mode == "C");
            record_col_usage(&mut task_col_usages, ds, tid, sel.col_val, "init", is_write_init);
        }
    }
    for upd in &task.updates {
        if upd.parent_depth != 32768 && upd.parent_depth < ancestor_stack.len() {
            let frame = &ancestor_stack[ancestor_stack.len() - 1 - upd.parent_depth];
            if let Some(&(tid, cid)) = frame.real_cols.get(&upd.field_id) {
                record_col_usage(&mut task_col_usages, ds, tid, cid, "update", true);
            }
        }
    }
    for exp in &task.expressions {
        for caps in field_ref_re().captures_iter(exp) {
            let (Ok(depth), Ok(fid)) = (caps[1].parse::<usize>(), caps[2].parse::<i64>()) else {
                continue;
            };
            if depth != 32768 && depth < ancestor_stack.len() {
                let frame = &ancestor_stack[ancestor_stack.len() - 1 - depth];
                if let Some(&(tid, cid)) = frame.real_cols.get(&fid) {
                    record_col_usage(&mut task_col_usages, ds, tid, cid, "expr_ref", false);
                }
            }
        }
    }
    // Gene - Dec 22, 2026: Record call_arg (CallTask/Invoke variable args), form controls, and SQL_WHERE_U references
    for &(depth, fid) in &task.call_var_refs {
        if depth != 32768 && depth < ancestor_stack.len() {
            let frame = &ancestor_stack[ancestor_stack.len() - 1 - depth];
            if let Some(&(tid, cid)) = frame.real_cols.get(&fid) {
                record_col_usage(&mut task_col_usages, ds, tid, cid, "call_arg", false);
            }
        }
    }
    for &(depth, fid) in &task.form_refs {
        if depth != 32768 && depth < ancestor_stack.len() {
            let frame = &ancestor_stack[ancestor_stack.len() - 1 - depth];
            if let Some(&(tid, cid)) = frame.real_cols.get(&fid) {
                record_col_usage(&mut task_col_usages, ds, tid, cid, "form", false);
            }
        }
    }
    for &(depth, fid) in &task.sql_where_refs {
        if depth != 32768 && depth < ancestor_stack.len() {
            let frame = &ancestor_stack[ancestor_stack.len() - 1 - depth];
            if let Some(&(tid, cid)) = frame.real_cols.get(&fid) {
                record_col_usage(&mut task_col_usages, ds, tid, cid, "sql_where", false);
            }
        }
    }
    if !task.sql_where_strs.is_empty() {
        let joined = task.sql_where_strs.join(" ");
        let cleaned = strip_sql_single_quoted(&joined);
        let tokens: HashSet<String> = sql_ident_re()
            .find_iter(&cleaned)
            .map(|m| m.as_str().to_ascii_lowercase())
            .collect();
        let mut where_tids: HashSet<i64> = HashSet::new();
        if let Some(mtid) = task.main_table_id {
            where_tids.insert(mtid);
        }
        for lnk in &task.links {
            if !lnk.disabled && lnk.table_id > 0 {
                where_tids.insert(lnk.table_id);
            }
        }
        for tid in where_tids {
            if let Some(&t_idx) = ds.table_by_id.get(&tid) {
                for col in &ds.tables[t_idx].columns {
                    let db_low = col.db_column_name.to_ascii_lowercase();
                    let nm_low = col.name.to_ascii_lowercase();
                    if (!db_low.is_empty() && tokens.contains(&db_low))
                        || (!nm_low.is_empty() && tokens.contains(&nm_low))
                    {
                        record_col_usage(&mut task_col_usages, ds, tid, col.xml_col_id, "sql_where", false);
                    }
                }
            }
        }
    }
    for &(depth, fid) in &task.merge_refs {
        if depth != 32768 && depth < ancestor_stack.len() {
            let frame = &ancestor_stack[ancestor_stack.len() - 1 - depth];
            if let Some(&(tid, cid)) = frame.real_cols.get(&fid) {
                record_col_usage(&mut task_col_usages, ds, tid, cid, "expr_ref", false);
            }
        }
    }

    // Direct SQL statements
    for stmt in &task.sql_stmts {
        // Gene - Dec 26, 2026: Strip comments and strings and use word boundaries for Direct SQL write detection
        let cleaned = strip_sql_comments_and_strings(stmt);
        let acc = if direct_sql_dml_re().is_match(&cleaned) {
            "W"
        } else {
            "R"
        };
        let mut matched_tids: HashSet<i64> = HashSet::new();
        for caps in direct_sql_table_re().captures_iter(&cleaned) {
            let tbl_name = caps[1].to_ascii_lowercase();
            if let Some(&tid) = ds.table_id_by_lower_name.get(&tbl_name) {
                matched_tids.insert(tid);
                out.table_usages.push(PendingTableUsage {
                    table_id: tid,
                    task_path: task_path.clone(),
                    usage_kind: "direct_sql".to_string(),
                    access_mode: acc.to_string(),
                    initial_mode: task.initial_mode.clone(),
                    is_unused: task_unused,
                });
                recorded_tables.insert(tid);
            }
        }
        // Gene - Dec 22, 2026: Extract column references and UPDATE SET / INSERT target writes from Direct SQL
        if !matched_tids.is_empty() {
            let tokens: HashSet<String> = sql_ident_re()
                .find_iter(&cleaned)
                .map(|m| m.as_str().to_ascii_lowercase())
                .collect();
            let write_cols = extract_direct_sql_write_cols(&cleaned);
            for tid in matched_tids {
                if let Some(&t_idx) = ds.table_by_id.get(&tid) {
                    for col in &ds.tables[t_idx].columns {
                        let db_low = col.db_column_name.to_ascii_lowercase();
                        let nm_low = col.name.to_ascii_lowercase();
                        if tokens.contains(&db_low) || tokens.contains(&nm_low) {
                            let is_w = write_cols.contains(&db_low) || write_cols.contains(&nm_low);
                            record_col_usage(
                                &mut task_col_usages,
                                ds,
                                tid,
                                col.xml_col_id,
                                "direct_sql",
                                is_w,
                            );
                        }
                    }
                }
            }
        }
    }

    // Fallback declared tables not yet recorded as main/link/direct_sql
    for d in &task.db_decls {
        if !recorded_tables.contains(&d.table_id) && ds.table_by_id.contains_key(&d.table_id) {
            out.table_usages.push(PendingTableUsage {
                table_id: d.table_id,
                task_path: task_path.clone(),
                usage_kind: "declare".to_string(),
                access_mode: if d.access == "W" { "W" } else { "R" }.to_string(),
                initial_mode: task.initial_mode.clone(),
                is_unused: task_unused,
            });
            recorded_tables.insert(d.table_id);
        }
    }

    // Extract column links from Locate, Range, and Link Write/Create Init (ASS)
    for sel in &task.selects {
        if sel.sel_type != "R" {
            continue;
        }
        let Some(to_table_id) = sel.table_id else {
            continue;
        };
        let to_col_id = sel.col_val;
        if !ds.col_by_isn.contains_key(&(to_table_id, to_col_id)) {
            continue;
        }

        let mut checks: Vec<(&'static str, Option<usize>, Option<usize>)> = Vec::new();
        if sel.locate_min.is_some() || sel.locate_max.is_some() {
            checks.push(("locate", sel.locate_min, sel.locate_max));
        }
        if sel.range_min.is_some() || sel.range_max.is_some() {
            checks.push(("range", sel.range_min, sel.range_max));
        }
        if sel.in_link && matches!(sel.link_mode.as_str(), "W" | "A" | "C") {
            if let Some(ass) = sel.ass_exp {
                checks.push(("link_write_init", Some(ass), Some(ass)));
            }
        }

        for (via, min_opt, max_opt) in checks {
            let min_str = min_opt
                .and_then(|p| if p >= 1 && p <= task.expressions.len() { Some(task.expressions[p - 1].as_str()) } else { None });
            let max_str = max_opt
                .and_then(|p| if p >= 1 && p <= task.expressions.len() { Some(task.expressions[p - 1].as_str()) } else { None });

            let match_kind = if via == "link_write_init" {
                "init"
            } else {
                match (min_opt, max_opt) {
                    (Some(a), Some(b)) if a == b => "exact",
                    (Some(_), Some(_)) => {
                        if min_str == max_str && min_str.is_some() {
                            "exact"
                        } else {
                            "range_both"
                        }
                    }
                    (Some(_), None) => "range_min",
                    (None, Some(_)) => "range_max",
                    (None, None) => continue,
                }
            };

            let combined_expr = match (min_str, max_str) {
                (Some(a), Some(b)) if a == b => a.to_string(),
                (Some(a), Some(b)) => format!("MIN:{a} | MAX:{b}"),
                (Some(a), None) => format!("MIN:{a}"),
                (None, Some(b)) => format!("MAX:{b}"),
                (None, None) => continue,
            };
            let snippet = truncate_snippet(&combined_expr, 200);

            let mut seen_sources: HashSet<(i64, i64)> = HashSet::new();
            for caps in field_ref_re().captures_iter(&combined_expr) {
                let Ok(depth) = caps[1].parse::<usize>() else {
                    continue;
                };
                let Ok(fid) = caps[2].parse::<i64>() else {
                    continue;
                };
                let Some(resolved) = resolve_ref(ancestor_stack, depth, fid) else {
                    continue;
                };
                // Skip identical column self-reference; keep self-joins on different columns
                if resolved.table_id == to_table_id && resolved.col_id == to_col_id {
                    continue;
                }
                if !ds.col_by_isn.contains_key(&(resolved.table_id, resolved.col_id)) {
                    continue;
                }
                if !seen_sources.insert((resolved.table_id, resolved.col_id)) {
                    continue;
                }
                out.links.push(PendingLinkUsage {
                    from_table_id: resolved.table_id,
                    from_col_id: resolved.col_id,
                    to_table_id,
                    to_col_id,
                    via: via.to_string(),
                    link_mode: if sel.in_link {
                        sel.link_mode.clone()
                    } else {
                        "MAIN".to_string()
                    },
                    match_kind: match_kind.to_string(),
                    resolution: resolved.resolution.to_string(),
                    expression_snippet: snippet.clone(),
                    task_path: task_path.clone(),
                    is_unused: task_unused,
                });
                // Gene - Dec 22, 2026: Mark both sides of an inferred link as "link" column usages
                record_col_usage(&mut task_col_usages, ds, resolved.table_id, resolved.col_id, "link", false);
                record_col_usage(&mut task_col_usages, ds, to_table_id, to_col_id, "link", false);
            }
        }
    }

    // Gene - Dec 22, 2026: Flush task-level real column usages into FileScanResult
    for ((tid, cid), (kinds, has_write)) in task_col_usages {
        out.column_usages.push(PendingColumnUsage {
            table_id: tid,
            col_id: cid,
            task_path: task_path.clone(),
            usage_kinds: kinds.into_iter().map(|k| k.to_string()).collect(),
            has_write,
            is_unused: task_unused,
        });
    }

    // Gene - Dec 19, 2026: Emit external program calls from CallTask(P), Invoke(B), and CallProg expressions
    for pc in &task.prog_calls {
        if let Some(pid) = pc.target_program_id {
            out.prog_calls.push(PendingProgCall {
                target_program_id: Some(pid),
                public_name_lower: None,
                task_path: task_path.clone(),
                call_kind: pc.call_kind.clone(),
                arg_count: pc.arg_count,
                is_unused: task_unused,
            });
        } else {
            let resolved_name = pc.public_name_literal.clone().or_else(|| {
                pc.public_name_exp.and_then(|exp_pos| {
                    if exp_pos >= 1 && exp_pos <= task.expressions.len() {
                        single_quoted_literal(&task.expressions[exp_pos - 1])
                    } else {
                        None
                    }
                })
            });
            if let Some(pub_name) = resolved_name {
                out.prog_calls.push(PendingProgCall {
                    target_program_id: None,
                    public_name_lower: Some(pub_name.to_ascii_lowercase()),
                    task_path: task_path.clone(),
                    call_kind: pc.call_kind.clone(),
                    arg_count: pc.arg_count,
                    is_unused: task_unused,
                });
            }
        }
    }
    for exp in &task.expressions {
        for caps in call_prog_expr_re().captures_iter(exp) {
            if let Ok(pid) = caps[1].parse::<i64>() {
                out.prog_calls.push(PendingProgCall {
                    target_program_id: Some(pid),
                    public_name_lower: None,
                    task_path: task_path.clone(),
                    call_kind: "call_prog_expr".to_string(),
                    arg_count: 0,
                    is_unused: task_unused,
                });
            }
        }
    }

    // Build subtask parameter binding map from CallTask(OperationType="T")
    let mut child_param_maps: HashMap<i64, HashMap<i64, (i64, i64)>> = HashMap::new();
    for call in &task.subtask_calls {
        if let Some(child_task) = task.subtasks.iter().find(|c| c.isn2 == call.target_isn2) {
            let child_params: Vec<i64> = child_task
                .selects
                .iter()
                .filter(|s| s.sel_type == "V" && s.is_parameter)
                .map(|s| s.field_id)
                .collect();
            let entry = child_param_maps.entry(child_task.isn2).or_default();
            for (idx, arg) in call.args.iter().enumerate() {
                let Some(&child_pfid) = child_params.get(idx) else {
                    break;
                };
                if let Some(var_fid) = arg.variable_fid {
                    // Gene - Dec 26, 2026: Respect arg.parent_depth when binding subtask arguments from ancestor tasks
                    if let Some(r) = resolve_ref(ancestor_stack, arg.parent_depth, var_fid) {
                        if r.resolution == "direct" {
                            entry.entry(child_pfid).or_insert((r.table_id, r.col_id));
                        }
                    }
                } else if let Some(exp_pos) = arg.exp_pos {
                    if exp_pos >= 1 && exp_pos <= task.expressions.len() {
                        if let Some((d, ref_fid)) = single_field_ref(&task.expressions[exp_pos - 1])
                        {
                            if let Some(r) = resolve_ref(ancestor_stack, d, ref_fid) {
                                if r.resolution == "direct" {
                                    entry.entry(child_pfid).or_insert((r.table_id, r.col_id));
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Recurse into subtasks
    for child in &task.subtasks {
        let pmap = child_param_maps.remove(&child.isn2).unwrap_or_default();
        walk_task(
            child,
            ancestor_stack,
            pmap,
            path_parts,
            task_unused,
            include_unused,
            ds,
            out,
        );
    }

    ancestor_stack.pop();
    path_parts.pop();
}

fn scan_prg_str(
    xml: &str,
    prog_is_unused: bool,
    include_unused: bool,
    ds: &DataSourcesCatalog,
) -> FileScanResult {
    let mut res = FileScanResult::default();
    let roots = match parse_prg_xml(xml) {
        Ok(r) => r,
        Err(err) => {
            res.warning = Some(err);
            return res;
        }
    };
    if let Some(first) = roots.first() {
        if !first.name.is_empty() {
            res.parsed_program_name = Some(first.name.clone());
        }
    }
    let mut stack = Vec::new();
    let mut path_parts = Vec::new();
    for root in &roots {
        walk_task(
            root,
            &mut stack,
            HashMap::new(),
            &mut path_parts,
            prog_is_unused,
            include_unused,
            ds,
            &mut res,
        );
    }
    res
}

pub struct ProgramScanAggregate {
    pub programs_out: Vec<OutProgram>,
    pub programs_scanned: usize,
    pub programs_skipped_unused: usize,
    pub subtasks_skipped_unused: usize,
    pub program_files_missing: usize,
    pub links: Vec<OutLink>,
    pub table_usages: Vec<OutTableUsage>,
    pub program_calls: Vec<OutProgramCall>,
    // Gene - Dec, 19, 2026: carry generated per-task SQL records
    pub program_tasks: Vec<OutProgramTask>,
    // Gene - Dec 22, 2026: carry aggregated per-program column usages
    pub column_usages: Vec<OutColumnUsage>,
    pub warnings: Vec<String>,
}

// pub fn scan_programs_parallel(
//     source_dir: &Path,
//     catalog: Vec<ProgramMeta>,
//     include_unused: bool,
//     ds: &DataSourcesCatalog,
// ) -> ProgramScanAggregate {
// Gene - Dec, 19, 2026: accept Models.xml and Main Program globals for SQL conversion
pub fn scan_programs_parallel(
    source_dir: &Path,
    catalog: Vec<ProgramMeta>,
    include_unused: bool,
    ds: &DataSourcesCatalog,
    models: &HashMap<i64, ModelDef>,
    main_globals: &HashMap<i64, GlobalVarInfo>,
) -> ProgramScanAggregate {
    let mut to_scan = Vec::new();
    let mut skipped_unused = 0usize;
    let mut missing = 0usize;
    let mut programs_out = Vec::new();

    for meta in catalog {
        if !include_unused && meta.is_unused {
            skipped_unused += 1;
            continue;
        }
        let path = source_dir.join(&meta.filename);
        if !path.is_file() {
            missing += 1;
            continue;
        }
        to_scan.push((meta, path));
    }

    let results: Vec<(ProgramMeta, FileScanResult)> = to_scan
        .into_par_iter()
        .map(|(meta, path)| {
            let mut file_res = match fs::read(&path) {
                Ok(bytes) => {
                    let text = String::from_utf8_lossy(&bytes);
                    // scan_prg_str(&text, meta.is_unused, include_unused, ds)
                    let mut scanned = scan_prg_str(&text, meta.is_unused, include_unused, ds);
                    scanned.sql_result = Some(sql_gen::parse_program_for_sql(
                        meta.program_id,
                        &text,
                        meta.is_unused,
                        include_unused,
                        ds,
                        models,
                        main_globals,
                    ));
                    scanned
                }
                Err(e) => FileScanResult {
                    warning: Some(format!("Failed reading {}: {e}", meta.filename)),
                    ..Default::default()
                },
            };
            if let Some(ref mut w) = file_res.warning {
                *w = format!("{}: {w}", meta.filename);
            }
            (meta, file_res)
        })
        .collect();

    let mut agg_warnings = Vec::new();
    let mut subtasks_skipped_unused = 0usize;

    struct LinkBucket {
        via_kinds: BTreeSet<String>,
        link_modes: BTreeSet<String>,
        exact_count: usize,
        range_count: usize,
        program_ids: HashSet<i64>,
        usages: Vec<OutLinkUsage>,
        seen_usage_keys: HashSet<(i64, String, String, String)>,
    }

    let mut link_buckets: HashMap<(i64, i64, i64, i64), LinkBucket> = HashMap::new();
    // Gene - Dec 22, 2026: Aggregate column usages by (table_id, col_id, program_id)
    struct ColUsageBucket {
        usage_kinds: BTreeSet<String>,
        has_write: bool,
        task_paths: BTreeSet<String>,
        all_unused: bool,
    }
    let mut col_usage_buckets: HashMap<(i64, i64, i64), ColUsageBucket> = HashMap::new();
    // Gene - Dec 26, 2026: Map deduplicated table_usages to their index so WRITE upgrades READ on the same task/kind
    let mut seen_table_usages: HashMap<(i64, i64, String, String), usize> = HashMap::new();
    let mut table_usages: Vec<OutTableUsage> = Vec::new();
    // Gene - Dec 19, 2026: Index included programs so program_calls only reference active scanned programs
    let mut included_meta_by_id: HashMap<i64, &ProgramMeta> = HashMap::new();
    let mut public_to_id: HashMap<String, i64> = HashMap::new();
    for (meta, _) in &results {
        included_meta_by_id.insert(meta.program_id, meta);
        let pub_key = meta.public_name.trim().to_ascii_lowercase();
        if !pub_key.is_empty() {
            public_to_id
                .entry(pub_key)
                .and_modify(|existing| {
                    if meta.program_id < *existing {
                        *existing = meta.program_id;
                    }
                })
                .or_insert(meta.program_id);
        }
    }
    let mut call_map: HashMap<(i64, i64, String, String), OutProgramCall> = HashMap::new();
    // Gene - Dec, 19, 2026: collect root params and SQL tasks across scanned programs
    let mut root_params_by_prog: HashMap<i64, Vec<(String, String)>> = HashMap::new();
    let mut all_prog_tasks: Vec<OutProgramTask> = Vec::new();
    let mut pending_call_args: Vec<(i64, ResolvedProgCallArgs)> = Vec::new();

    for (meta, file_res) in &results {
        if let Some(ref sql_res) = file_res.sql_result {
            root_params_by_prog.insert(meta.program_id, sql_res.root_params.clone());
            all_prog_tasks.extend(sql_res.tasks.clone());
            for rca in &sql_res.resolved_calls {
                pending_call_args.push((meta.program_id, rca.clone()));
            }
        }
        if let Some(ref w) = file_res.warning {
            agg_warnings.push(w.clone());
        }
        subtasks_skipped_unused += file_res.subtasks_skipped_unused;

        programs_out.push(OutProgram {
            program_id: meta.program_id,
            name: meta.name.clone(),
            public_name: meta.public_name.clone(),
            folder_name: meta.folder_name.clone(),
            filename: meta.filename.clone(),
            task_type: meta.task_type.clone(),
            last_modified: meta.last_modified.clone(),
            is_unused: meta.is_unused,
            is_orphan: meta.is_orphan,
        });

        for pc in &file_res.prog_calls {
            let target_id = pc.target_program_id.or_else(|| {
                pc.public_name_lower
                    .as_ref()
                    .and_then(|pub_low| public_to_id.get(pub_low).copied())
            });
            let Some(tid) = target_id else {
                continue;
            };
            let Some(tmeta) = included_meta_by_id.get(&tid) else {
                continue;
            };
            let ckey = (meta.program_id, tid, pc.task_path.clone(), pc.call_kind.clone());
            call_map
                .entry(ckey)
                .and_modify(|existing| {
                    if pc.arg_count > existing.arg_count {
                        existing.arg_count = pc.arg_count;
                    }
                })
                .or_insert_with(|| OutProgramCall {
                    from_program_id: meta.program_id,
                    from_program_name: meta.name.clone(),
                    from_program_file: meta.filename.clone(),
                    from_program_folder: meta.folder_name.clone(),
                    to_program_id: tmeta.program_id,
                    to_program_name: tmeta.name.clone(),
                    to_program_file: tmeta.filename.clone(),
                    to_program_folder: tmeta.folder_name.clone(),
                    task_path: pc.task_path.clone(),
                    call_kind: pc.call_kind.clone(),
                    arg_count: pc.arg_count,
                    is_unused: pc.is_unused,
                    arg_bindings: Vec::new(),
                });
        }

        for u in &file_res.table_usages {
            let key = (u.table_id, meta.program_id, u.task_path.clone(), u.usage_kind.clone());
            if let Some(&existing_idx) = seen_table_usages.get(&key) {
                if u.access_mode == "W" && table_usages[existing_idx].access_mode != "W" {
                    table_usages[existing_idx].access_mode = "W".to_string();
                }
            } else {
                let idx = table_usages.len();
                seen_table_usages.insert(key, idx);
                let tname = ds.table_by_id.get(&u.table_id).map(|&i| ds.tables[i].name.clone()).unwrap_or_default();
                table_usages.push(OutTableUsage {
                    table_xml_id: u.table_id,
                    table_name: tname,
                    program_id: meta.program_id,
                    program_name: meta.name.clone(),
                    program_file: meta.filename.clone(),
                    program_folder: meta.folder_name.clone(),
                    task_path: u.task_path.clone(),
                    usage_kind: u.usage_kind.clone(),
                    access_mode: u.access_mode.clone(),
                    initial_mode: u.initial_mode.clone(),
                    is_unused: u.is_unused,
                });
            }
        }

        for l in &file_res.links {
            let key = (l.from_table_id, l.from_col_id, l.to_table_id, l.to_col_id);
            let bucket = link_buckets.entry(key).or_insert_with(|| LinkBucket {
                via_kinds: BTreeSet::new(),
                link_modes: BTreeSet::new(),
                exact_count: 0,
                range_count: 0,
                program_ids: HashSet::new(),
                usages: Vec::new(),
                seen_usage_keys: HashSet::new(),
            });
            bucket.via_kinds.insert(l.via.clone());
            bucket.link_modes.insert(l.link_mode.clone());
            bucket.program_ids.insert(meta.program_id);
            let ukey = (meta.program_id, l.task_path.clone(), l.via.clone(), l.link_mode.clone());
            // Gene - Dec 26, 2026: Count exact/range only on deduplicated usages so exact_count + range_count == occurrence_count
            if bucket.seen_usage_keys.insert(ukey) {
                if l.match_kind == "exact" || l.match_kind == "init" {
                    bucket.exact_count += 1;
                } else {
                    bucket.range_count += 1;
                }
                bucket.usages.push(OutLinkUsage {
                    program_id: meta.program_id,
                    program_name: meta.name.clone(),
                    program_file: meta.filename.clone(),
                    program_folder: meta.folder_name.clone(),
                    task_path: l.task_path.clone(),
                    via: l.via.clone(),
                    link_mode: l.link_mode.clone(),
                    match_kind: l.match_kind.clone(),
                    resolution: l.resolution.clone(),
                    expression_snippet: l.expression_snippet.clone(),
                    is_unused: l.is_unused,
                });
            }
        }

        // Gene - Dec 22, 2026: Fold task-level column usages into per-program buckets
        for cu in &file_res.column_usages {
            let bucket = col_usage_buckets
                .entry((cu.table_id, cu.col_id, meta.program_id))
                .or_insert_with(|| ColUsageBucket {
                    usage_kinds: BTreeSet::new(),
                    has_write: false,
                    task_paths: BTreeSet::new(),
                    all_unused: true,
                });
            for k in &cu.usage_kinds {
                bucket.usage_kinds.insert(k.clone());
            }
            if cu.has_write {
                bucket.has_write = true;
            }
            bucket.task_paths.insert(cu.task_path.clone());
            if !cu.is_unused {
                bucket.all_unused = false;
            }
        }
    }

    let mut links: Vec<OutLink> = Vec::with_capacity(link_buckets.len());
    for ((ft, fc, tt, tc), bucket) in link_buckets {
        let (&ft_idx, &fc_idx) = match (ds.table_by_id.get(&ft), ds.col_by_isn.get(&(ft, fc))) {
            (Some(a), Some(b)) => (a, b),
            _ => continue,
        };
        let (&tt_idx, &tc_idx) = match (ds.table_by_id.get(&tt), ds.col_by_isn.get(&(tt, tc))) {
            (Some(a), Some(b)) => (a, b),
            _ => continue,
        };
        let is_target_pk = ds
            .pk_cols_by_table
            .get(&tt)
            .map(|s| s.contains(&tc))
            .unwrap_or(false);
        let has_direct_exact = bucket
            .usages
            .iter()
            .any(|u| u.resolution == "direct" && (u.match_kind == "exact" || u.match_kind == "init"));
        let has_any_exact = bucket.exact_count > 0;
        let program_count = bucket.program_ids.len();
        let confidence = if has_direct_exact && (is_target_pk || program_count >= 3) {
            "high"
        } else if has_any_exact || program_count >= 2 {
            "medium"
        } else {
            "low"
        };
        let occurrence_count = bucket.usages.len();

        let mut usages = bucket.usages;
        usages.sort_by(|a, b| a.program_name.cmp(&b.program_name).then_with(|| a.task_path.cmp(&b.task_path)));

        links.push(OutLink {
            from_table_xml_id: ft,
            from_table: ds.tables[ft_idx].name.clone(),
            from_col_xml_id: fc,
            from_column: ds.tables[ft_idx].columns[fc_idx].name.clone(),
            to_table_xml_id: tt,
            to_table: ds.tables[tt_idx].name.clone(),
            to_col_xml_id: tc,
            to_column: ds.tables[tt_idx].columns[tc_idx].name.clone(),
            via_kinds: bucket.via_kinds.into_iter().collect(),
            link_modes: bucket.link_modes.into_iter().collect(),
            exact_count: bucket.exact_count,
            range_count: bucket.range_count,
            program_count,
            occurrence_count,
            is_target_pk,
            confidence: confidence.to_string(),
            usages,
        });
    }

    links.sort_by(|a, b| {
        a.from_table
            .cmp(&b.from_table)
            .then_with(|| a.from_column.cmp(&b.from_column))
            .then_with(|| a.to_table.cmp(&b.to_table))
            .then_with(|| a.to_column.cmp(&b.to_column))
    });
    table_usages.sort_by(|a, b| {
        a.table_name
            .cmp(&b.table_name)
            .then_with(|| a.program_name.cmp(&b.program_name))
            .then_with(|| a.usage_kind.cmp(&b.usage_kind))
    });
    programs_out.sort_by(|a, b| a.name.cmp(&b.name).then_with(|| a.program_id.cmp(&b.program_id)));
    // Gene - Dec, 19, 2026: zip caller arguments with target program root parameters before consuming call_map
    for (from_pid, rca) in pending_call_args {
        let target_id = rca.target_program_id.or_else(|| {
            rca.public_name_lower
                .as_ref()
                .and_then(|pn| public_to_id.get(pn).copied())
        });
        let Some(tid) = target_id else {
            continue;
        };
        let ckey = (from_pid, tid, rca.task_path, rca.call_kind);
        let Some(entry) = call_map.get_mut(&ckey) else {
            continue;
        };
        if rca.args.len() > entry.arg_count {
            entry.arg_count = rca.args.len();
        }
        if rca.args.is_empty() || !entry.arg_bindings.is_empty() {
            continue;
        }
        let target_params = root_params_by_prog.get(&tid);
        entry.arg_bindings = rca
            .args
            .into_iter()
            .enumerate()
            .map(|(idx, arg)| {
                let (param_name, param_type) = target_params
                    .and_then(|ps| ps.get(idx))
                    .cloned()
                    .unwrap_or_else(|| (format!("Arg{}", arg.arg_index), String::new()));
                OutCallArgBinding {
                    arg_index: arg.arg_index,
                    param_name,
                    param_type,
                    caller_expr: arg.caller_expr,
                    source_table: arg.source_table,
                    source_column: arg.source_column,
                }
            })
            .collect();
    }
    let mut program_calls: Vec<OutProgramCall> = call_map.into_values().collect();
    program_calls.sort_by(|a, b| {
        a.from_program_name
            .cmp(&b.from_program_name)
            .then_with(|| a.to_program_name.cmp(&b.to_program_name))
            .then_with(|| a.task_path.cmp(&b.task_path))
            .then_with(|| a.call_kind.cmp(&b.call_kind))
    });
    all_prog_tasks.sort_by(|a, b| a.program_id.cmp(&b.program_id).then_with(|| a.sort_order.cmp(&b.sort_order)));

    // Gene - Dec 22, 2026: Materialize sorted OutColumnUsage rows with compact sample task lists
    let mut column_usages: Vec<OutColumnUsage> = Vec::with_capacity(col_usage_buckets.len());
    for ((tid, cid, pid), bucket) in col_usage_buckets {
        let (&t_idx, &c_idx) = match (ds.table_by_id.get(&tid), ds.col_by_isn.get(&(tid, cid))) {
            (Some(a), Some(b)) => (a, b),
            _ => continue,
        };
        let task_count = bucket.task_paths.len();
        let sample_tasks: Vec<String> = bucket.task_paths.into_iter().take(8).collect();
        column_usages.push(OutColumnUsage {
            table_xml_id: tid,
            col_xml_id: cid,
            col_name: ds.tables[t_idx].columns[c_idx].name.clone(),
            program_id: pid,
            usage_kinds: bucket.usage_kinds.into_iter().collect(),
            access_mode: if bucket.has_write { "W" } else { "R" }.to_string(),
            task_count,
            sample_tasks,
            is_unused: bucket.all_unused,
        });
    }
    column_usages.sort_by(|a, b| {
        a.table_xml_id
            .cmp(&b.table_xml_id)
            .then_with(|| a.col_xml_id.cmp(&b.col_xml_id))
            .then_with(|| a.program_id.cmp(&b.program_id))
    });

    let programs_scanned = programs_out.len();
    ProgramScanAggregate {
        programs_out,
        programs_scanned,
        programs_skipped_unused: skipped_unused,
        subtasks_skipped_unused,
        program_files_missing: missing,
        links,
        table_usages,
        program_calls,
        program_tasks: all_prog_tasks,
        column_usages,
        warnings: agg_warnings,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::datasources::parse_datasources_str;

    #[test]
    fn extracts_locate_range_and_parent_task_links_and_skips_unused_subtree() {
        let ds_xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="131" name="dJobs" PhysicalName="dJobs" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="jobID"/>
                  <Column id="22" name="jobCustomerID"/>
                </Columns>
                <Indexes>
                  <Index id="1" name="pk_jobs"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
              <DataObject id="66" name="mCustomers" PhysicalName="mCustomers" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="cusID"/>
                  <Column id="2" name="cusName"/>
                </Columns>
                <Indexes>
                  <Index id="1" name="pk_cus"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>"#;
        let ds = parse_datasources_str(ds_xml, &HashMap::new()).unwrap();

        let prg_xml = r#"
        <Application>
          <ProgramsRepository>
            <Programs>
              <Task MainProgram="N">
                <Header Description="Job Details" ISN_2="1"/>
                <Information>
                  <DB comp="-1" obj="131"/>
                  <InitialMode val="M"/>
                </Information>
                <Resource>
                  <DB><DataObject comp="-1" obj="131"/><Access val="R"/></DB>
                  <DB><DataObject comp="-1" obj="66"/><Access val="R"/></DB>
                </Resource>
                <TaskLogic>
                  <LogicUnit>
                    <Level val="R"/>
                    <Type val="M"/>
                    <LogicLines>
                      <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/><Condition val="Y"/></Select></LogicLine>
                      <LogicLine><Select FieldID="2"><Column val="22"/><Type val="R"/><Condition val="Y"/></Select></LogicLine>
                      <LogicLine><LNK Mode="R"><DB comp="-1" obj="66"/><Condition val="Y"/></LNK></LogicLine>
                      <LogicLine><Select FieldID="3"><Column val="1"/><Type val="R"/><Locate MIN="1" MAX="1"/><Condition val="N"/></Select></LogicLine>
                      <LogicLine><END_LINK/></LogicLine>
                    </LogicLines>
                  </LogicUnit>
                </TaskLogic>
                <Expressions>
                  <Expression id="99"><ExpSyntax val="{0,2}"/></Expression>
                </Expressions>
                <Task>
                  <Header Description="Child Lookup" ISN_2="2"/>
                  <Information>
                    <DB comp="-1" obj="66"/>
                    <InitialMode val="E"/>
                  </Information>
                  <TaskLogic>
                    <LogicUnit>
                      <Level val="R"/>
                      <Type val="M"/>
                      <LogicLines>
                        <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/><Range MIN="1" MAX="1"/></Select></LogicLine>
                      </LogicLines>
                    </LogicUnit>
                  </TaskLogic>
                  <Expressions>
                    <Expression id="1"><ExpSyntax val="{1,2}"/></Expression>
                  </Expressions>
                </Task>
                <Task>
                  <Header Description="oldCopyBU" ISN_2="3"/>
                  <Task>
                    <Header Description="Nested Inside BU" ISN_2="4"/>
                    <Information><DB comp="-1" obj="66"/></Information>
                  </Task>
                </Task>
              </Task>
            </Programs>
          </ProgramsRepository>
        </Application>"#;

        let res = scan_prg_str(prg_xml, false, false, &ds);
        assert_eq!(res.subtasks_skipped_unused, 2);
        assert_eq!(res.links.len(), 2);
        assert!(res.links.iter().any(|l| l.from_table_id == 131 && l.from_col_id == 22 && l.to_table_id == 66 && l.to_col_id == 1 && l.via == "locate" && l.match_kind == "exact"));
        assert!(res.links.iter().any(|l| l.from_table_id == 131 && l.from_col_id == 22 && l.to_table_id == 66 && l.to_col_id == 1 && l.via == "range" && l.task_path == "Job Details > Child Lookup"));
    }

    // Gene - Dec 19, 2026: Verify CallTask(P), Disabled filter, Invoke(B), CallProg, and BU subtask exclusion
    #[test]
    fn extracts_program_calls_and_ignores_disabled_or_unused() {
        // let ds = DataSourcesCatalog {
        //     tables: Vec::new(),
        //     unnamed_placeholders_skipped: 0,
        //     table_by_id: HashMap::new(),
        //     table_id_by_lower_name: HashMap::new(),
        //     col_by_isn: HashMap::new(),
        //     pk_cols_by_table: HashMap::new(),
        // };
        let ds = DataSourcesCatalog::default();
        let prg_xml = r#"
        <Application>
          <ProgramsRepository>
            <Programs>
              <Task MainProgram="N">
                <Header Description="Caller" ISN_2="1"/>
                <TaskLogic>
                  <LogicUnit>
                    <Level val="T"/>
                    <Type val="P"/>
                    <LogicLines>
                      <LogicLine>
                        <CallTask FlowIsn="1">
                          <OperationType val="P"/>
                          <TaskID comp="-1" obj="200"/>
                          <Arguments>
                            <Argument><Expression val="1"/></Argument>
                            <Argument><Expression val="2"/></Argument>
                          </Arguments>
                          <Condition val="Y"/>
                        </CallTask>
                      </LogicLine>
                      <LogicLine>
                        <CallTask FlowIsn="2">
                          <OperationType val="P"/>
                          <TaskID comp="-1" obj="201"/>
                          <Disabled val="1"/>
                          <Condition val="Y"/>
                        </CallTask>
                      </LogicLine>
                      <LogicLine>
                        <Invoke FlowIsn="3">
                          <OperationType val="B"/>
                          <ProgramName Exp="1"/>
                          <Arguments>
                            <Argument><Expression val="2"/></Argument>
                          </Arguments>
                          <Condition val="Y"/>
                        </Invoke>
                      </LogicLine>
                    </LogicLines>
                  </LogicUnit>
                </TaskLogic>
                <Expressions>
                  <Expression id="1"><ExpSyntax val="'TargetPublic'"/></Expression>
                  <Expression id="2"><ExpSyntax val="CallProg('{300,-1}'PROG,{0,1})"/></Expression>
                </Expressions>
                <Task>
                  <Header Description="OldHelperBU" ISN_2="2"/>
                  <TaskLogic>
                    <LogicUnit>
                      <Level val="T"/>
                      <Type val="P"/>
                      <LogicLines>
                        <LogicLine>
                          <CallTask FlowIsn="4">
                            <OperationType val="P"/>
                            <TaskID comp="-1" obj="400"/>
                            <Condition val="Y"/>
                          </CallTask>
                        </LogicLine>
                      </LogicLines>
                    </LogicUnit>
                  </TaskLogic>
                </Task>
              </Task>
            </Programs>
          </ProgramsRepository>
        </Application>"#;

        let res = scan_prg_str(prg_xml, false, false, &ds);
        assert!(res.prog_calls.iter().any(|c| c.target_program_id == Some(200) && c.call_kind == "call_prog" && c.arg_count == 2));
        assert!(!res.prog_calls.iter().any(|c| c.target_program_id == Some(201)));
        assert!(res.prog_calls.iter().any(|c| c.public_name_lower.as_deref() == Some("targetpublic") && c.call_kind == "call_by_name" && c.arg_count == 1));
        assert!(res.prog_calls.iter().any(|c| c.target_program_id == Some(300) && c.call_kind == "call_prog_expr"));
        assert!(!res.prog_calls.iter().any(|c| c.target_program_id == Some(400)));
    }

    // Gene - Dec 21, 2026: Ensure Condition="N" on DATAVIEW_SRC/Remark inside LogicLines never disables the LogicUnit
    #[test]
    fn preserves_links_and_calls_after_dataview_src_and_remark_condition_n() {
        let ds_xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="1" name="dJobs" PhysicalName="dJobs" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="jobCustomerID"/>
                </Columns>
              </DataObject>
              <DataObject id="2" name="mCustomers" PhysicalName="mCustomers" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="cusID"/>
                </Columns>
                <Indexes>
                  <Index id="1" name="pk_cus"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>"#;
        let ds = parse_datasources_str(ds_xml, &HashMap::new()).unwrap();

        let prg_xml = r#"
        <Application>
          <ProgramsRepository>
            <Programs>
              <Task MainProgram="N">
                <Header Description="Job Viewer" ISN_2="1"/>
                <Information><DB comp="-1" obj="1"/></Information>
                <TaskLogic>
                  <LogicUnit>
                    <Level val="R"/>
                    <Type val="M"/>
                    <Condition val="89"/>
                    <LogicLines>
                      <LogicLine>
                        <DATAVIEW_SRC Type="M"><Condition val="N"/></DATAVIEW_SRC>
                      </LogicLine>
                      <LogicLine>
                        <Remark><Condition val="N"/></Remark>
                      </LogicLine>
                      <LogicLine>
                        <Select FieldID="1"><Column val="1"/><Type val="R"/></Select>
                      </LogicLine>
                      <LogicLine>
                        <LNK Mode="R"><DB comp="-1" obj="2"/></LNK>
                      </LogicLine>
                      <LogicLine>
                        <Select FieldID="2"><Column val="1"/><Type val="R"/><Locate MIN="1" MAX="1"/></Select>
                      </LogicLine>
                      <LogicLine>
                        <END_LINK/>
                      </LogicLine>
                    </LogicLines>
                  </LogicUnit>
                  <LogicUnit>
                    <Level val="R"/>
                    <Type val="S"/>
                    <Condition val="78"/>
                    <LogicLines>
                      <LogicLine>
                        <CallTask>
                          <OperationType val="P"/>
                          <TaskID comp="-1" obj="999"/>
                          <Condition val="Y"/>
                        </CallTask>
                      </LogicLine>
                    </LogicLines>
                  </LogicUnit>
                  <LogicUnit>
                    <Level val="T"/>
                    <Type val="S"/>
                    <LogicLines>
                      <LogicLine>
                        <Remark><Condition val="N"/></Remark>
                      </LogicLine>
                      <LogicLine>
                        <CallTask>
                          <OperationType val="P"/>
                          <TaskID comp="-1" obj="555"/>
                          <Condition val="Y"/>
                        </CallTask>
                      </LogicLine>
                    </LogicLines>
                  </LogicUnit>
                </TaskLogic>
                <Expressions>
                  <Expression id="1"><ExpSyntax val="{0,1}"/></Expression>
                </Expressions>
              </Task>
            </Programs>
          </ProgramsRepository>
        </Application>"#;

        let res = scan_prg_str(prg_xml, false, false, &ds);
        assert_eq!(res.links.len(), 1);
        assert_eq!(res.links[0].from_table_id, 1);
        assert_eq!(res.links[0].to_table_id, 2);
        assert!(res.prog_calls.iter().any(|c| c.target_program_id == Some(555)));
        assert!(!res.prog_calls.iter().any(|c| c.target_program_id == Some(999)));
    }

    // Gene - Dec 22, 2026: Verify per-column usage kinds across Select, Range, Locate, Link Write Init, Update (local+parent), Expr, CallTask, Direct SQL, and BU skip
    #[test]
    fn extracts_column_usages_across_operations_and_skips_unused_subtasks() {
        let ds_xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="10" name="dJobs" PhysicalName="dJobs" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="jobID"/>
                  <Column id="2" name="jobStatus"/>
                  <Column id="3" name="jobCustID"/>
                  <Column id="4" name="jobNote"/>
                  <Column id="5" name="jobUnused"/>
                </Columns>
              </DataObject>
              <DataObject id="20" name="mCustomers" PhysicalName="mCustomers" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="cusID"/>
                  <Column id="2" name="cusTier"/>
                </Columns>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>"#;
        let ds = parse_datasources_str(ds_xml, &HashMap::new()).unwrap();

        let prg_xml = r#"
        <Application>
          <ProgramsRepository>
            <Programs>
              <Task MainProgram="N">
                <Header Description="Job Worker" ISN_2="1"/>
                <Information><DB comp="-1" obj="10"/><InitialMode val="M"/></Information>
                <SQL_WHERE_U>
                  <TOKEN><CODE val="1"/><VAR_ISN val="1"/></TOKEN>
                </SQL_WHERE_U>
                <TaskForms>
                  <FormEntry id="1">
                    <Control id="10">
                      <PropertyList model="CTRL_GUI0_EDIT">
                        <Data FieldID="4" id="43"/>
                      </PropertyList>
                    </Control>
                  </FormEntry>
                </TaskForms>
                <TaskLogic>
                  <LogicUnit>
                    <Level val="R"/>
                    <Type val="M"/>
                    <LogicLines>
                      <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/><Range MIN="1" MAX="1"/></Select></LogicLine>
                      <LogicLine><Select FieldID="2"><Column val="2"/><Type val="R"/></Select></LogicLine>
                      <LogicLine><Select FieldID="3"><Column val="3"/><Type val="R"/></Select></LogicLine>
                      <LogicLine><Select FieldID="4"><Column val="4"/><Type val="R"/></Select></LogicLine>
                      <LogicLine><LNK Mode="W"><DB comp="-1" obj="20"/></LNK></LogicLine>
                      <LogicLine><Select FieldID="5"><Column val="1"/><Type val="R"/><Locate MIN="2" MAX="2"/></Select></LogicLine>
                      <LogicLine><Select FieldID="6"><Column val="2"/><Type val="R"/><ASS val="3"/></Select></LogicLine>
                      <LogicLine><END_LINK/></LogicLine>
                    </LogicLines>
                  </LogicUnit>
                  <LogicUnit>
                    <Level val="R"/>
                    <Type val="S"/>
                    <LogicLines>
                      <LogicLine><Update><FieldID val="2"/><WithValue val="3"/></Update></LogicLine>
                      <LogicLine><CallTask><OperationType val="P"/><TaskID comp="-1" obj="77"/><Arguments><Argument><Variable val="4"/></Argument></Arguments></CallTask></LogicLine>
                      <LogicLine><Invoke><OperationType val="B"/><ProgramName val="DynProg"/><Arguments><Argument><Variable val="4"/></Argument></Arguments></Invoke></LogicLine>
                    </LogicLines>
                  </LogicUnit>
                </TaskLogic>
                <Expressions>
                  <Expression id="1"><ExpSyntax val="123"/></Expression>
                  <Expression id="2"><ExpSyntax val="{0,3}"/></Expression>
                  <Expression id="3"><ExpSyntax val="'OPEN'"/></Expression>
                </Expressions>
                <Task>
                  <Header Description="Parent Updater" ISN_2="2"/>
                  <TaskForms>
                    <FormEntry id="1">
                      <Control id="11">
                        <PropertyList model="CTRL_GUI0_EDIT">
                          <Data FieldID="2" Parent="1" id="43"/>
                        </PropertyList>
                      </Control>
                    </FormEntry>
                  </TaskForms>
                  <SQL_FORM DB="MyFlo">
                    <SQL_STMT_U val="UPDATE dJobs SET jobNote = 'jobID literal' WHERE jobID = :1"/>
                  </SQL_FORM>
                  <TaskLogic>
                    <LogicUnit>
                      <Level val="R"/>
                      <Type val="S"/>
                      <LogicLines>
                        <LogicLine><Update><Parent val="1"/><FieldID val="3"/><WithValue val="1"/></Update></LogicLine>
                      </LogicLines>
                    </LogicUnit>
                  </TaskLogic>
                  <Expressions>
                    <Expression id="1"><ExpSyntax val="456"/></Expression>
                  </Expressions>
                </Task>
                <Task>
                  <Header Description="SkipBU" ISN_2="3"/>
                  <Information><DB comp="-1" obj="10"/></Information>
                  <TaskLogic>
                    <LogicUnit>
                      <Level val="R"/>
                      <Type val="M"/>
                      <LogicLines>
                        <LogicLine><Select FieldID="1"><Column val="5"/><Type val="R"/></Select></LogicLine>
                      </LogicLines>
                    </LogicUnit>
                  </TaskLogic>
                </Task>
              </Task>
            </Programs>
          </ProgramsRepository>
        </Application>"#;

        let res = scan_prg_str(prg_xml, false, false, &ds);
        let find_all = |tid: i64, cid: i64| {
            let mut kinds = BTreeSet::new();
            let mut write = false;
            for cu in res.column_usages.iter().filter(|u| u.table_id == tid && u.col_id == cid) {
                for k in &cu.usage_kinds {
                    kinds.insert(k.clone());
                }
                write |= cu.has_write;
            }
            (kinds, write)
        };

        // jobID: ranged + sql_where + Direct SQL read (NOT write despite literal 'jobID literal')
        let (k1, w1) = find_all(10, 1);
        assert!(k1.contains("select") && k1.contains("range") && k1.contains("sql_where") && k1.contains("direct_sql"));
        assert!(!w1);

        // jobStatus: locally updated + displayed in child TaskForms via Parent=1
        let (k2, w2) = find_all(10, 2);
        assert!(k2.contains("select") && k2.contains("update") && k2.contains("form"));
        assert!(w2);

        // jobCustID: referenced in expr, linked to mCustomers.cusID, and updated by child task via Parent=1
        let (k3, w3) = find_all(10, 3);
        assert!(k3.contains("expr_ref") && k3.contains("link") && k3.contains("update"));
        assert!(w3);

        // jobNote: passed as CallTask/Invoke variable arg, bound on form control, and written by Direct SQL UPDATE SET
        let (k4, w4) = find_all(10, 4);
        assert!(k4.contains("call_arg") && k4.contains("form") && k4.contains("direct_sql"));
        assert!(w4);

        // jobUnused: only inside SkipBU, must not appear
        let (k5, _) = find_all(10, 5);
        assert!(k5.is_empty());

        // mCustomers.cusID: locate + link
        let (kc1, wc1) = find_all(20, 1);
        assert!(kc1.contains("locate") && kc1.contains("link"));
        assert!(!wc1);

        // mCustomers.cusTier: ASS init inside Link Write => write
        let (kc2, wc2) = find_all(20, 2);
        assert!(kc2.contains("init"));
        assert!(wc2);
    }

    // Gene - Dec 26, 2026: verify Block Else, empty Expression placeholder, Direct SQL read vs write, END_LINK end tag, and grandparent arg depth
    #[test]
    fn handles_block_else_empty_expression_direct_sql_comments_and_grandparent_args() {
        let ds_xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="10" name="dJobs" PhysicalName="dJobs">
                <Columns>
                  <Column id="1" name="jobID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><DbColumnName val="jobID"/></PropertyList></Column>
                  <Column id="2" name="last_updated_at"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><DbColumnName val="last_updated_at"/></PropertyList></Column>
                  <Column id="3" name="is_deleted"><PropertyList model="FIELD"><Model attr_obj="FIELD_LOGICAL"/><DbColumnName val="is_deleted"/></PropertyList></Column>
                </Columns>
                <Indexes>
                  <Index id="1" name="pk_jobs"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/><Order val="A"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
              <DataObject id="20" name="dTasks" PhysicalName="dTasks">
                <Columns>
                  <Column id="1" name="taskJobID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><DbColumnName val="taskJobID"/></PropertyList></Column>
                </Columns>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>"#;
        let ds = parse_datasources_str(ds_xml, &HashMap::new()).unwrap();

        let prg_xml = r#"
        <Application>
          <ProgramsRepository>
            <Programs>
              <Task>
                <Header Description="Edge Cases" ISN_2="1"/>
                <Information><DB comp="-1" obj="10"/><InitialMode val="E"/></Information>
                <SQL_FORM DB="MyFlo">
                  <SQL_STMT_U val="SELECT jobID, last_updated_at, is_deleted FROM dJobs -- UPDATE dJobs SET is_deleted=1"/>
                </SQL_FORM>
                <TaskLogic>
                  <LogicUnit>
                    <Level val="R"/><Type val="M"/>
                    <LogicLines>
                      <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/></Select></LogicLine>
                      <LogicLine><LNK Mode="R"><DB comp="-1" obj="20"/></LNK></LogicLine>
                      <LogicLine><Select FieldID="2"><Column val="1"/><Type val="R"/><Locate MIN="2" MAX="2"/></Select></LogicLine>
                      <LogicLine><END_LINK></END_LINK></LogicLine>
                    </LogicLines>
                  </LogicUnit>
                  <LogicUnit>
                    <Level val="R"/><Type val="S"/>
                    <LogicLines>
                      <LogicLine><BLOCK Type="I"><Condition val="N"/></BLOCK></LogicLine>
                      <LogicLine><CallTask><OperationType val="P"/><TaskID comp="-1" obj="777"/></CallTask></LogicLine>
                      <LogicLine><BLOCK Type="E"></BLOCK></LogicLine>
                      <LogicLine><CallTask><OperationType val="P"/><TaskID comp="-1" obj="888"/></CallTask></LogicLine>
                      <LogicLine><END_BLK/></LogicLine>
                      <LogicLine><CallTask><OperationType val="P"/><TaskID comp="-1" obj="999"/></CallTask></LogicLine>
                    </LogicLines>
                  </LogicUnit>
                </TaskLogic>
                <Expressions>
                  <Expression id="1"/>
                  <Expression id="2"><ExpSyntax val="{0,1}"/></Expression>
                </Expressions>
                <Task>
                  <Header Description="MidTask" ISN_2="2"/>
                  <TaskLogic>
                    <LogicUnit>
                      <Level val="R"/><Type val="S"/>
                      <LogicLines>
                        <LogicLine>
                          <CallTask>
                            <OperationType val="T"/>
                            <TaskID comp="-1" obj="3"/>
                            <Arguments><Argument><Variable val="1"/><Parent val="1"/></Argument></Arguments>
                          </CallTask>
                        </LogicLine>
                      </LogicLines>
                    </LogicUnit>
                  </TaskLogic>
                  <Task>
                    <Header Description="LeafTask" ISN_2="3"/>
                    <Information><DB comp="-1" obj="20"/><InitialMode val="E"/></Information>
                    <TaskLogic>
                      <LogicUnit>
                        <Level val="R"/><Type val="M"/>
                        <LogicLines>
                          <LogicLine><Select FieldID="1"><Column val="1"/><Type val="V"/><IsParameter val="Y"/></Select></LogicLine>
                          <LogicLine><Select FieldID="2"><Column val="1"/><Type val="R"/><Range MIN="1" MAX="1"/></Select></LogicLine>
                        </LogicLines>
                      </LogicUnit>
                    </TaskLogic>
                    <Expressions>
                      <Expression id="1"><ExpSyntax val="{0,1}"/></Expression>
                    </Expressions>
                  </Task>
                </Task>
              </Task>
            </Programs>
          </ProgramsRepository>
        </Application>"#;

        let res = scan_prg_str(prg_xml, false, false, &ds);
        // Direct SQL SELECT with last_updated_at / is_deleted and commented UPDATE must be Read ("R")
        let dsql = res.table_usages.iter().find(|u| u.usage_kind == "direct_sql" && u.table_id == 10).unwrap();
        assert_eq!(dsql.access_mode, "R");
        // Block If(N) skipped 777; Block Else ran 888; after single END_BLK, 999 also ran
        let pids: HashSet<i64> = res.prog_calls.iter().filter_map(|c| c.target_program_id).collect();
        assert!(!pids.contains(&777));
        assert!(pids.contains(&888));
        assert!(pids.contains(&999));
        // Empty <Expression id="1"/> preserved index 2 for {0,1} locate link dJobs.jobID -> dTasks.taskJobID
        assert!(res.links.iter().any(|l| l.from_table_id == 10 && l.from_col_id == 1 && l.to_table_id == 20 && l.to_col_id == 1 && l.via == "locate"));
        // Grandparent arg (<Parent val="1"/>) bound into LeafTask range link dJobs.jobID -> dTasks.taskJobID
        assert!(res.links.iter().any(|l| l.from_table_id == 10 && l.from_col_id == 1 && l.to_table_id == 20 && l.to_col_id == 1 && l.via == "range"));
    }
}
