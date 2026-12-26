// Gene - Dec, 19, 2026: uniPaaS XML to T-SQL converter with scoped task parsing, globals, and caller arg bindings
use crate::datasources::{DataSourcesCatalog, TableKey};
use crate::models::{resolve_field_sql_type, ModelDef};
use crate::output::{OutDirectSqlArg, OutProgramTask, OutTaskParam};
use crate::unused::is_unused_name;
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::Path;
use std::sync::OnceLock;

const GLOBAL_GENERATION: i64 = 32768;

#[derive(Debug, Clone)]
pub struct GlobalVarInfo {
    pub name: String,
    pub sql_type: String,
}

#[derive(Debug, Clone)]
pub struct ResolvedCallArg {
    pub arg_index: usize,
    pub caller_expr: String,
    pub source_table: String,
    pub source_column: String,
}

#[derive(Debug, Clone)]
pub struct ResolvedProgCallArgs {
    pub target_program_id: Option<i64>,
    pub public_name_lower: Option<String>,
    pub task_path: String,
    pub call_kind: String,
    pub args: Vec<ResolvedCallArg>,
}

pub struct ProgramSqlResult {
    pub tasks: Vec<OutProgramTask>,
    pub root_params: Vec<(String, String)>,
    pub resolved_calls: Vec<ResolvedProgCallArgs>,
}

// ---------------------------------------------------------------------------
// Regex helpers
// ---------------------------------------------------------------------------

fn field_ref_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"\{(\d+)\s*,\s*(\d+)\}").unwrap())
}

fn exp_calc_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)\bExpCalc\s*\(\s*'(\d+)'EXP\s*\)").unwrap())
}

fn cnd_range_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)\bCndRange\s*\(").unwrap())
}

fn cnd_range_prefix_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)^CndRange\s*\(").unwrap())
}

fn call_prog_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)\bCallProg\s*\(\s*'\{(\d+)\s*,\s*-1\}'PROG").unwrap())
}

// fn param_token_re() -> &'static Regex {
//     static RE: OnceLock<Regex> = OnceLock::new();
//     RE.get_or_init(|| Regex::new(r"@([A-Za-z_][A-Za-z0-9_]*)").unwrap())
// }

fn iso_date_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"^\d{4}[-/]\d{2}[-/]\d{2}$").unwrap())
}

fn neg_is_not_null_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?i)\bNOT\s*\(\s*\(([^()]+?\bIS\s+NOT\s+NULL)\)\s*\)").unwrap()
    })
}

fn is_not_null_kw_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)\bIS\s+NOT\s+NULL\b").unwrap())
}

fn simple_is_not_null_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)^\(?\s*([^()]+?)\s+IS\s+NOT\s+NULL\s*\)?$").unwrap())
}

fn simple_is_null_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(?i)^\(?\s*([^()]+?)\s+IS\s+NULL\s*\)?$").unwrap())
}

fn multi_underscore_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"_{2,}").unwrap())
}

fn non_ident_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[^A-Za-z0-9_]+").unwrap())
}

fn attr_val(e: &BytesStart<'_>, key: &[u8]) -> Option<String> {
    for a in e.attributes().flatten() {
        if a.key.as_ref() == key {
            return a.unescape_value().ok().map(|v| v.into_owned());
        }
    }
    None
}

fn sanitise_name(raw: &str) -> String {
    let replaced = non_ident_re().replace_all(raw.trim(), "_");
    let collapsed = multi_underscore_re().replace_all(&replaced, "_");
    let trimmed = collapsed.trim_end_matches('_');
    if trimmed.is_empty() {
        return "Field".to_string();
    }
    if trimmed.chars().next().is_some_and(|c| c.is_ascii_digit()) {
        return format!("v{trimmed}");
    }
    trimmed.to_string()
}

fn alias_base_name(table_name: &str) -> String {
    if table_name.is_empty() {
        return String::new();
    }
    let stripped = table_name.replace(['[', ']'], "");
    if !stripped.contains('.') {
        return stripped;
    }
    stripped
        .split('.')
        .filter(|p| !p.is_empty())
        .next_back()
        .unwrap_or(&stripped)
        .to_string()
}

fn allocate_alias(table_name: &str, counts: &mut HashMap<String, usize>) -> String {
    let base = alias_base_name(table_name);
    if base.is_empty() {
        return String::new();
    }
    let next = counts.entry(base.clone()).or_insert(0);
    *next += 1;
    if *next == 1 {
        base
    } else {
        format!("{base}_{next}")
    }
}

fn quote_table_name(raw: &str) -> String {
    if raw.is_empty() {
        return String::new();
    }
    let parts: Vec<String> = raw
        .split('.')
        .map(|p| p.trim().replace(['[', ']'], ""))
        .filter(|p| !p.is_empty())
        .collect();
    if parts.is_empty() {
        return format!("[{raw}]");
    }
    parts
        .iter()
        .map(|p| format!("[{p}]"))
        .collect::<Vec<_>>()
        .join(".")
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

fn is_ident_start(b: u8) -> bool {
    b.is_ascii_alphabetic() || b == b'_'
}

fn is_ident_part(b: u8) -> bool {
    b.is_ascii_alphanumeric() || b == b'_'
}

fn end_of_string_literal(s: &str, start: usize) -> usize {
    let bytes = s.as_bytes();
    let mut i = start + 1;
    while i < bytes.len() {
        if bytes[i] == b'\'' {
            if i + 1 < bytes.len() && bytes[i + 1] == b'\'' {
                i += 2;
                continue;
            }
            return i + 1;
        }
        i += 1;
    }
    bytes.len()
}

fn end_of_bracket_ident(s: &str, start: usize) -> usize {
    let bytes = s.as_bytes();
    let mut i = start + 1;
    while i < bytes.len() {
        if bytes[i] == b']' {
            if i + 1 < bytes.len() && bytes[i + 1] == b']' {
                i += 2;
                continue;
            }
            return i + 1;
        }
        i += 1;
    }
    bytes.len()
}

fn end_of_balanced_parens(s: &str, open_idx: usize) -> usize {
    let bytes = s.as_bytes();
    let mut depth = 0i32;
    let mut i = open_idx;
    while i < bytes.len() {
        match bytes[i] {
            b'\'' => {
                i = end_of_string_literal(s, i);
                continue;
            }
            b'[' => {
                i = end_of_bracket_ident(s, i);
                continue;
            }
            b'(' => depth += 1,
            b')' => {
                depth -= 1;
                if depth == 0 {
                    return i + 1;
                }
            }
            _ => {}
        }
        i += 1;
    }
    bytes.len()
}

fn split_top_level_args(inner: &str) -> Vec<String> {
    if inner.trim().is_empty() {
        return Vec::new();
    }
    let bytes = inner.as_bytes();
    let mut args = Vec::new();
    let mut depth = 0i32;
    let mut start = 0usize;
    let mut i = 0usize;
    while i < bytes.len() {
        match bytes[i] {
            b'\'' => {
                i = end_of_string_literal(inner, i);
                continue;
            }
            b'[' => {
                i = end_of_bracket_ident(inner, i);
                continue;
            }
            b'(' | b'{' => depth += 1,
            b')' | b'}' => {
                if depth > 0 {
                    depth -= 1;
                }
            }
            b',' if depth == 0 => {
                args.push(inner[start..i].trim().to_string());
                start = i + 1;
            }
            _ => {}
        }
        i += 1;
    }
    args.push(inner[start..].trim().to_string());
    args
}

// ---------------------------------------------------------------------------
// Raw XML task structures
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Default)]
struct RawResourceCol {
    id: i64,
    name: String,
    attr_obj: String,
    picture: String,
    whole: i64,
    dec: i64,
    size_len: i64,
    model_obj: Option<i64>,
    model_comp: String,
}

#[derive(Debug, Clone, Default)]
struct RawFilterSpec {
    kind: &'static str, // "Locate" or "Range"
    min_exp: String,
    max_exp: String,
}

#[derive(Debug, Clone, Default)]
struct RawSelectOp {
    field_id: String,
    type_val: String,
    col_val: String,
    is_parameter: bool,
    disabled: bool,
    ass_exp: String,
    real_var_name: String,
    part_of_dataview: bool,
    filters: Vec<RawFilterSpec>,
}

#[derive(Debug, Clone, Default)]
struct RawLinkOp {
    table_key: Option<TableKey>,
    mode: String,
    key_id: String,
    descending: bool,
    db_name: String,
    field_id: String,
    parent: String,
    disabled: bool,
    always_false: bool,
    cond_exp: String,
}

#[derive(Debug, Clone, Default)]
struct RawUpdateOp {
    field_id: String,
    with_value: String,
    incremental: bool,
    has_parent: bool,
    disabled: bool,
    always_false: bool,
    cond_exp: String,
}

#[derive(Debug, Clone, Default)]
struct RawCallArg {
    variable: String,
    parent: String,
    exp_pos: String,
    skip: bool,
}

#[derive(Debug, Clone, Default)]
struct RawCallOp {
    is_invoke: bool,
    op_type: String,
    target_prog_id: Option<i64>,
    target_comp: String,
    public_name: String,
    public_name_exp: String,
    args: Vec<RawCallArg>,
    disabled: bool,
    always_false: bool,
}

#[derive(Debug, Clone)]
enum RawLogicOp {
    DataviewSrc { idx: String },
    Lnk(RawLinkOp),
    EndLink,
    Select(RawSelectOp),
    Block { disabled: bool, always_false: bool, is_else: bool },
    EndBlock,
    Update(RawUpdateOp),
    Call(RawCallOp),
}

#[derive(Debug, Clone, Default)]
struct RawLogicUnit {
    level: String,
    lu_type: String,
    disabled: bool,
    always_false: bool,
    has_dataview_src: bool,
    ops: Vec<RawLogicOp>,
}

#[derive(Debug, Clone, Default)]
struct RawSqlToken {
    code: String,
    var_isn: String,
    parent: String,
    str_u: String,
}

#[derive(Debug, Clone, Default)]
struct RawDirectSqlInArg {
    id: String,
    exp: String,
    variable: String,
    parent: String,
}

#[derive(Debug, Clone, Default)]
struct RawDirectSqlOutArg {
    variable: String,
}

#[derive(Debug, Clone, Default)]
struct RawDirectSql {
    db: String,
    restab: String,
    stmt: String,
    in_args: Vec<RawDirectSqlInArg>,
    out_args: Vec<RawDirectSqlOutArg>,
}

#[derive(Debug, Clone, Default)]
struct RawSortSeg {
    field: String,
    descending: bool,
}

#[derive(Debug, Clone, Default)]
struct SqlRawTask {
    is_main_program: bool,
    task_id: String,
    task_isn: i64,
    description: String,
    header_sql_flag: bool,
    main_table_key: Option<TableKey>,
    initial_mode: String,
    task_range_exp: String,
    range_direction: Option<String>,
    locate_direction: Option<String>,
    info_key_col: String,
    sort_segs: Vec<RawSortSeg>,
    resource_cols: Vec<RawResourceCol>,
    expressions: Vec<(String, String)>, // (id_attr, syntax)
    magic_sql_exp: String,
    sql_where_tokens: Vec<RawSqlToken>,
    direct_sql: Option<RawDirectSql>,
    logic_units: Vec<RawLogicUnit>,
    subtasks: Vec<SqlRawTask>,
}

#[derive(Default)]
struct TaskFrame {
    task: SqlRawTask,
    // Depth trackers for direct task sections (avoids cross-section bleed)
    in_header: bool,
    in_info: bool,
    info_db_depth: usize,
    in_info_range: bool,
    in_info_key: bool,
    in_sort: bool,
    in_sort_seg: bool,
    in_resource: bool,
    in_res_col: bool,
    col_prop_depth: usize,
    in_col_prop_top: bool,
    cur_res_col: RawResourceCol,
    in_expressions: bool,
    in_exp: bool,
    cur_exp_id: String,
    cur_exp_syntax: String,
    in_sql_form: bool,
    in_sql_inarg: bool,
    in_sql_outarg: bool,
    in_sql_arg: bool,
    cur_in_arg: RawDirectSqlInArg,
    cur_out_arg: RawDirectSqlOutArg,
    in_sql_where: bool,
    in_sql_token: bool,
    cur_sql_token: RawSqlToken,
    // Gene - Dec 26, 2026: Skip <TaskForms> subtree so form controls never bleed into TaskLogic/Resource state
    in_task_forms: bool,
    in_task_logic: bool,
    in_logic_unit: bool,
    cur_lu: RawLogicUnit,
    in_logic_line: bool,
    active_op: ActiveOp,
    in_arg: bool,
    cur_call_arg: RawCallArg,
    in_lnk_db: bool,
}

#[derive(Default)]
enum ActiveOp {
    #[default]
    None,
    Lnk(RawLinkOp),
    Select(RawSelectOp),
    Block { disabled: bool, always_false: bool, is_else: bool },
    Update(RawUpdateOp),
    Call(RawCallOp),
}

fn is_disabled_str(v: &str) -> bool {
    v == "1" || v.eq_ignore_ascii_case("Y")
}

fn is_false_cond_val(v: &str) -> bool {
    v.eq_ignore_ascii_case("N") || v == "78"
}

fn parse_db_attrs(e: &BytesStart<'_>) -> (String, Option<i64>) {
    let comp = attr_val(e, b"comp").unwrap_or_else(|| "-1".to_string());
    let obj = attr_val(e, b"obj").and_then(|s| s.parse::<i64>().ok());
    (comp, obj)
}

fn parse_sql_tasks(xml: &str) -> Vec<SqlRawTask> {
    let mut reader = Reader::from_str(xml);
    reader.config_mut().trim_text(true);
    let mut buf = Vec::new();
    let mut roots: Vec<SqlRawTask> = Vec::new();
    let mut stack: Vec<TaskFrame> = Vec::new();

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(ref e)) => {
                let tag = e.name();
                if tag.as_ref() == b"Task" {
                    let mut frame = TaskFrame::default();
                    frame.task.is_main_program =
                        attr_val(e, b"MainProgram").as_deref() == Some("Y");
                    stack.push(frame);
                } else if let Some(f) = stack.last_mut() {
                    handle_frame_start(f, e, false);
                }
            }
            Ok(Event::Empty(ref e)) => {
                if let Some(f) = stack.last_mut() {
                    handle_frame_start(f, e, true);
                }
            }
            Ok(Event::End(ref e)) => {
                let tag = e.name();
                if tag.as_ref() == b"Task" {
                    if let Some(finished) = stack.pop() {
                        if let Some(parent) = stack.last_mut() {
                            parent.task.subtasks.push(finished.task);
                        } else {
                            roots.push(finished.task);
                        }
                    }
                } else if let Some(f) = stack.last_mut() {
                    handle_frame_end(f, tag.as_ref());
                }
            }
            Ok(Event::Eof) => break,
            Err(_) => break,
            _ => {}
        }
        buf.clear();
    }
    roots
}

fn handle_frame_start(f: &mut TaskFrame, e: &BytesStart<'_>, is_empty: bool) {
    let tag = e.name();
    let name = tag.as_ref();

    if f.in_task_forms {
        return;
    }

    // Top-level task sections
    if !f.in_header
        && !f.in_info
        && !f.in_resource
        && !f.in_expressions
        && !f.in_sql_form
        && !f.in_sql_where
        && !f.in_task_logic
    {
        match name {
            b"TaskForms" => {
                if !is_empty {
                    f.in_task_forms = true;
                }
                return;
            }
            b"Header" => {
                if let Some(id) = attr_val(e, b"id") {
                    f.task.task_id = id;
                }
                if let Some(isn) = attr_val(e, b"ISN_2").and_then(|s| s.parse().ok()) {
                    f.task.task_isn = isn;
                }
                if let Some(desc) = attr_val(e, b"Description") {
                    if !desc.is_empty() {
                        f.task.description = desc;
                    }
                }
                if !is_empty {
                    f.in_header = true;
                }
                return;
            }
            b"Information" => {
                if !is_empty {
                    f.in_info = true;
                }
                return;
            }
            b"Resource" => {
                if !is_empty {
                    f.in_resource = true;
                }
                return;
            }
            b"Expressions" => {
                if !is_empty {
                    f.in_expressions = true;
                }
                return;
            }
            b"SQL_FORM" => {
                f.task.direct_sql = Some(RawDirectSql {
                    db: attr_val(e, b"DB").unwrap_or_default(),
                    restab: attr_val(e, b"RESTAB").unwrap_or_default(),
                    ..Default::default()
                });
                if !is_empty {
                    f.in_sql_form = true;
                }
                return;
            }
            b"SQL_WHERE_U" => {
                if !is_empty {
                    f.in_sql_where = true;
                }
                return;
            }
            b"TaskLogic" => {
                if !is_empty {
                    f.in_task_logic = true;
                }
                return;
            }
            b"MAGIC_SQL" => {
                let v = attr_val(e, b"val").unwrap_or_default();
                if !v.is_empty() && v != "0" {
                    f.task.magic_sql_exp = v;
                }
                return;
            }
            _ => {}
        }
    }

    if f.in_header {
        if name == b"SQL" && attr_val(e, b"val").as_deref() == Some("Y") {
            f.task.header_sql_flag = true;
        }
        return;
    }

    if f.in_info {
        match name {
            b"DB" => {
                let (comp, obj_opt) = parse_db_attrs(e);
                if let Some(obj) = obj_opt {
                    if let Some(tk) = TableKey::from_comp_obj(&comp, obj) {
                        f.task.main_table_key = Some(tk);
                    }
                }
                if !is_empty {
                    f.info_db_depth += 1;
                }
            }
            b"DataObject" if f.info_db_depth > 0 => {
                let (comp, obj_opt) = parse_db_attrs(e);
                if f.task.main_table_key.is_none() {
                    if let Some(obj) = obj_opt {
                        f.task.main_table_key = TableKey::from_comp_obj(&comp, obj);
                    }
                }
            }
            b"InitialMode" => {
                if let Some(v) = attr_val(e, b"val") {
                    f.task.initial_mode = v;
                }
            }
            b"Range" => {
                if let Some(exp) = attr_val(e, b"Exp") {
                    if !exp.is_empty() && exp != "0" {
                        f.task.task_range_exp = exp;
                    }
                }
                if let Some(dir) = attr_val(e, b"Direction") {
                    f.task.range_direction = Some(dir);
                }
                if !is_empty {
                    f.in_info_range = true;
                }
            }
            b"Locate" => {
                if let Some(dir) = attr_val(e, b"Direction") {
                    f.task.locate_direction = Some(dir);
                }
            }
            b"Key" => {
                if !is_empty {
                    f.in_info_key = true;
                }
            }
            b"Column" if f.in_info_key => {
                if let Some(v) = attr_val(e, b"val") {
                    if !v.is_empty() && v != "0" {
                        f.task.info_key_col = v;
                    }
                }
            }
            b"Sort" => {
                if !is_empty {
                    f.in_sort = true;
                }
            }
            b"Segment" if f.in_sort => {
                f.task.sort_segs.push(RawSortSeg::default());
                if !is_empty {
                    f.in_sort_seg = true;
                }
            }
            b"Field" if f.in_sort_seg => {
                if let (Some(seg), Some(v)) = (f.task.sort_segs.last_mut(), attr_val(e, b"val")) {
                    seg.field = v;
                }
            }
            b"Direction" if f.in_sort_seg => {
                if let (Some(seg), Some(v)) = (f.task.sort_segs.last_mut(), attr_val(e, b"val")) {
                    seg.descending = v == "D";
                }
            }
            b"MAGIC_SQL" => {
                let v = attr_val(e, b"val").unwrap_or_default();
                if !v.is_empty() && v != "0" {
                    f.task.magic_sql_exp = v;
                }
            }
            _ => {}
        }
        return;
    }

    if f.in_resource {
        if !f.in_res_col && name == b"Column" {
            let col = RawResourceCol {
                id: attr_val(e, b"id").and_then(|s| s.parse().ok()).unwrap_or(0),
                name: attr_val(e, b"name").unwrap_or_default(),
                model_comp: "-1".to_string(),
                ..Default::default()
            };
            if is_empty {
                f.task.resource_cols.push(col);
            } else {
                f.cur_res_col = col;
                f.in_res_col = true;
                f.col_prop_depth = 0;
                f.in_col_prop_top = false;
            }
            return;
        }
        if f.in_res_col {
            if name == b"PropertyList" {
                if !is_empty {
                    f.col_prop_depth += 1;
                    if f.col_prop_depth == 1 {
                        let kind = attr_val(e, b"model");
                        f.in_col_prop_top = kind.is_none() || kind.as_deref() == Some("FIELD");
                    }
                }
                return;
            }
            if f.in_col_prop_top && f.col_prop_depth == 1 {
                match name {
                    b"Model" => {
                        if let Some(a) = attr_val(e, b"attr_obj") {
                            f.cur_res_col.attr_obj = a;
                        }
                        if let Some(o) = attr_val(e, b"obj").and_then(|s| s.parse::<i64>().ok()) {
                            if o > 0 {
                                f.cur_res_col.model_obj = Some(o);
                            }
                        }
                        if let Some(c) = attr_val(e, b"comp") {
                            f.cur_res_col.model_comp = c;
                        }
                    }
                    b"Picture" => {
                        if let Some(p) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                            f.cur_res_col.picture = p;
                        }
                    }
                    b"_Whole" => {
                        f.cur_res_col.whole = attr_val(e, b"val")
                            .and_then(|s| s.parse().ok())
                            .unwrap_or(0);
                    }
                    b"_Dec" => {
                        f.cur_res_col.dec = attr_val(e, b"val")
                            .and_then(|s| s.parse().ok())
                            .unwrap_or(0);
                    }
                    b"Size" => {
                        f.cur_res_col.size_len = attr_val(e, b"val")
                            .and_then(|s| s.parse().ok())
                            .unwrap_or(0);
                    }
                    _ => {}
                }
            }
        }
        return;
    }

    if f.in_expressions {
        match name {
            b"Expression" => {
                f.cur_exp_id = attr_val(e, b"id").unwrap_or_default();
                f.cur_exp_syntax.clear();
                if is_empty {
                    // Gene - Dec 26, 2026: Preserve 1-based positional expression index on self-closing <Expression/>
                    f.task.expressions.push((
                        std::mem::take(&mut f.cur_exp_id),
                        String::new(),
                    ));
                } else {
                    f.in_exp = true;
                }
            }
            b"ExpSyntax" if f.in_exp => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_exp_syntax = v;
                }
            }
            _ => {}
        }
        return;
    }

    if f.in_sql_form {
        match name {
            b"SQL_STMT_U" => {
                if let (Some(ds), Some(v)) = (f.task.direct_sql.as_mut(), attr_val(e, b"val")) {
                    ds.stmt = v.replace("\r\n", "\n").replace('\r', "\n");
                }
            }
            b"INARG" => {
                if !is_empty {
                    f.in_sql_inarg = true;
                }
            }
            b"OUTARG" => {
                if !is_empty {
                    f.in_sql_outarg = true;
                }
            }
            b"Argument" if f.in_sql_inarg => {
                let arg = RawDirectSqlInArg {
                    id: attr_val(e, b"id").unwrap_or_default(),
                    exp: attr_val(e, b"Exp").unwrap_or_default(),
                    variable: attr_val(e, b"Variable").unwrap_or_default(),
                    parent: attr_val(e, b"Parent").unwrap_or_default(),
                };
                if is_empty {
                    if let Some(ds) = f.task.direct_sql.as_mut() {
                        ds.in_args.push(arg);
                    }
                } else {
                    f.cur_in_arg = arg;
                    f.in_sql_arg = true;
                }
            }
            b"Argument" if f.in_sql_outarg => {
                let arg = RawDirectSqlOutArg {
                    variable: attr_val(e, b"Variable").unwrap_or_default(),
                };
                if is_empty {
                    if let Some(ds) = f.task.direct_sql.as_mut() {
                        ds.out_args.push(arg);
                    }
                } else {
                    f.cur_out_arg = arg;
                    f.in_sql_arg = true;
                }
            }
            b"id" if f.in_sql_arg && f.in_sql_inarg => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_in_arg.id = v;
                }
            }
            b"Exp" if f.in_sql_arg && f.in_sql_inarg => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_in_arg.exp = v;
                }
            }
            b"Variable" if f.in_sql_arg && f.in_sql_inarg => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_in_arg.variable = v;
                }
            }
            b"Parent" if f.in_sql_arg && f.in_sql_inarg => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_in_arg.parent = v;
                }
            }
            b"Variable" if f.in_sql_arg && f.in_sql_outarg => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_out_arg.variable = v;
                }
            }
            _ => {}
        }
        return;
    }

    if f.in_sql_where {
        match name {
            b"TOKEN" => {
                if !is_empty {
                    f.cur_sql_token = RawSqlToken::default();
                    f.in_sql_token = true;
                }
            }
            b"CODE" if f.in_sql_token => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_sql_token.code = v;
                }
            }
            b"VAR_ISN" if f.in_sql_token => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_sql_token.var_isn = v;
                }
            }
            b"Parent" | b"PARENT" if f.in_sql_token => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_sql_token.parent = v;
                }
            }
            b"STR_U" if f.in_sql_token => {
                if let Some(v) = attr_val(e, b"val") {
                    f.cur_sql_token.str_u = v;
                }
            }
            _ => {}
        }
        return;
    }

    if f.in_task_logic {
        if !f.in_logic_unit {
            if name == b"LogicUnit" {
                let disabled = attr_val(e, b"Disabled")
                    .as_deref()
                    .is_some_and(is_disabled_str);
                f.cur_lu = RawLogicUnit {
                    disabled,
                    ..Default::default()
                };
                if !is_empty {
                    f.in_logic_unit = true;
                }
            }
            return;
        }

        if !f.in_logic_line {
            match name {
                b"Level" => {
                    if let Some(v) = attr_val(e, b"val") {
                        f.cur_lu.level = v;
                    }
                }
                b"Type" => {
                    if let Some(v) = attr_val(e, b"val") {
                        f.cur_lu.lu_type = v;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_disabled_str)
                    {
                        f.cur_lu.disabled = true;
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_false_cond_val)
                    {
                        f.cur_lu.always_false = true;
                    }
                }
                b"LogicLine" => {
                    if !is_empty {
                        f.in_logic_line = true;
                        f.active_op = ActiveOp::None;
                        f.in_arg = false;
                        f.in_lnk_db = false;
                    }
                }
                _ => {}
            }
            return;
        }

        // Inside <LogicLine>
        if matches!(f.active_op, ActiveOp::None) {
            match name {
                b"DATAVIEW_SRC" => {
                    f.cur_lu.has_dataview_src = true;
                    let idx = attr_val(e, b"IDX").unwrap_or_default();
                    f.cur_lu.ops.push(RawLogicOp::DataviewSrc { idx });
                }
                b"LNK" => {
                    let lnk = RawLinkOp {
                        mode: attr_val(e, b"Mode").unwrap_or_else(|| "R".to_string()),
                        key_id: attr_val(e, b"Key").unwrap_or_default(),
                        descending: attr_val(e, b"Direction").as_deref() == Some("D"),
                        field_id: attr_val(e, b"FieldID").unwrap_or_default(),
                        parent: attr_val(e, b"Parent").unwrap_or_default(),
                        disabled: attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(is_disabled_str),
                        ..Default::default()
                    };
                    if is_empty {
                        f.cur_lu.ops.push(RawLogicOp::Lnk(lnk));
                    } else {
                        f.active_op = ActiveOp::Lnk(lnk);
                    }
                }
                b"END_LINK" => {
                    f.cur_lu.ops.push(RawLogicOp::EndLink);
                }
                b"Select" => {
                    let sel = RawSelectOp {
                        field_id: attr_val(e, b"FieldID").unwrap_or_default(),
                        type_val: "V".to_string(),
                        part_of_dataview: true,
                        disabled: attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(is_disabled_str),
                        ..Default::default()
                    };
                    if is_empty {
                        f.cur_lu.ops.push(RawLogicOp::Select(sel));
                    } else {
                        f.active_op = ActiveOp::Select(sel);
                    }
                }
                b"BLOCK" => {
                    let is_else = attr_val(e, b"Type").as_deref() == Some("E");
                    let disabled = attr_val(e, b"Disabled")
                        .as_deref()
                        .is_some_and(is_disabled_str);
                    if is_empty {
                        f.cur_lu.ops.push(RawLogicOp::Block {
                            disabled,
                            always_false: false,
                            is_else,
                        });
                    } else {
                        f.active_op = ActiveOp::Block {
                            disabled,
                            always_false: false,
                            is_else,
                        };
                    }
                }
                b"END_BLK" => {
                    f.cur_lu.ops.push(RawLogicOp::EndBlock);
                }
                b"Update" => {
                    let upd = RawUpdateOp {
                        disabled: attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(is_disabled_str),
                        ..Default::default()
                    };
                    if is_empty {
                        f.cur_lu.ops.push(RawLogicOp::Update(upd));
                    } else {
                        f.active_op = ActiveOp::Update(upd);
                    }
                }
                b"CallTask" | b"Invoke" => {
                    let call = RawCallOp {
                        is_invoke: name == b"Invoke",
                        disabled: attr_val(e, b"Disabled")
                            .as_deref()
                            .is_some_and(is_disabled_str),
                        ..Default::default()
                    };
                    if !is_empty {
                        f.active_op = ActiveOp::Call(call);
                    }
                }
                _ => {}
            }
            return;
        }

        // Inside an active op inside <LogicLine>
        match &mut f.active_op {
            ActiveOp::Lnk(ref mut lnk) => match name {
                b"DB" => {
                    let (comp, obj_opt) = parse_db_attrs(e);
                    if let Some(obj) = obj_opt {
                        lnk.table_key = TableKey::from_comp_obj(&comp, obj);
                    }
                    if !is_empty {
                        f.in_lnk_db = true;
                    }
                }
                b"DataObject" if f.in_lnk_db => {
                    let (comp, obj_opt) = parse_db_attrs(e);
                    if lnk.table_key.is_none() {
                        if let Some(obj) = obj_opt {
                            lnk.table_key = TableKey::from_comp_obj(&comp, obj);
                        }
                    }
                }
                b"DBNAME" => {
                    if let Some(v) = attr_val(e, b"val") {
                        lnk.db_name = v;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_disabled_str)
                    {
                        lnk.disabled = true;
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_false_cond_val)
                    {
                        lnk.always_false = true;
                    }
                    if let Some(exp) = attr_val(e, b"Exp") {
                        if !exp.is_empty() && exp != "0" {
                            lnk.cond_exp = exp;
                        }
                    }
                }
                b"Expression" if lnk.cond_exp.is_empty() => {
                    if let Some(exp) = attr_val(e, b"val") {
                        if !exp.is_empty() && exp != "0" {
                            lnk.cond_exp = exp;
                        }
                    }
                }
                _ => {}
            },
            ActiveOp::Select(ref mut sel) => match name {
                b"Column" => {
                    if let Some(v) = attr_val(e, b"val") {
                        sel.col_val = v;
                    }
                }
                b"Type" => {
                    if let Some(v) = attr_val(e, b"val") {
                        sel.type_val = v;
                    }
                }
                b"IsParameter" => {
                    sel.is_parameter = attr_val(e, b"val").as_deref() == Some("Y");
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_disabled_str)
                    {
                        sel.disabled = true;
                    }
                }
                b"ASS" => {
                    if let Some(v) = attr_val(e, b"val") {
                        sel.ass_exp = v;
                    }
                }
                b"REAL_VNAME_TXT" => {
                    if let Some(v) = attr_val(e, b"val") {
                        sel.real_var_name = v;
                    }
                }
                b"PartOfDataview" => {
                    sel.part_of_dataview = attr_val(e, b"val").as_deref() != Some("N");
                }
                b"Locate" => {
                    let min_exp = attr_val(e, b"MIN").unwrap_or_default();
                    let max_exp = attr_val(e, b"MAX").unwrap_or_default();
                    if !min_exp.is_empty() || !max_exp.is_empty() {
                        sel.filters.push(RawFilterSpec {
                            kind: "Locate",
                            min_exp,
                            max_exp,
                        });
                    }
                }
                b"Range" => {
                    let min_exp = attr_val(e, b"MIN").unwrap_or_default();
                    let max_exp = attr_val(e, b"MAX").unwrap_or_default();
                    if !min_exp.is_empty() || !max_exp.is_empty() {
                        sel.filters.push(RawFilterSpec {
                            kind: "Range",
                            min_exp,
                            max_exp,
                        });
                    }
                }
                _ => {}
            },
            ActiveOp::Block {
                ref mut disabled,
                ref mut always_false,
                ..
            } => match name {
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_disabled_str)
                    {
                        *disabled = true;
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_false_cond_val)
                    {
                        *always_false = true;
                    }
                }
                _ => {}
            },
            ActiveOp::Update(ref mut upd) => match name {
                b"FieldID" => {
                    if let Some(v) = attr_val(e, b"val") {
                        upd.field_id = v;
                    }
                }
                b"WithValue" => {
                    if let Some(v) = attr_val(e, b"val") {
                        upd.with_value = v;
                    }
                }
                b"Incremental" => {
                    if let Some(v) = attr_val(e, b"val") {
                        upd.incremental = v == "Y" || v == "I";
                    }
                }
                b"Parent" => {
                    let pv = attr_val(e, b"val").unwrap_or_default();
                    if !pv.is_empty() && pv != "0" {
                        upd.has_parent = true;
                    }
                }
                b"Disabled" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_disabled_str)
                    {
                        upd.disabled = true;
                    }
                }
                b"Condition" => {
                    if attr_val(e, b"val")
                        .as_deref()
                        .is_some_and(is_false_cond_val)
                    {
                        upd.always_false = true;
                    }
                    if let Some(exp) = attr_val(e, b"Exp") {
                        if !exp.is_empty() && exp != "0" {
                            upd.cond_exp = exp;
                        }
                    }
                }
                b"Expression" if upd.cond_exp.is_empty() => {
                    if let Some(exp) = attr_val(e, b"val") {
                        if !exp.is_empty() && exp != "0" {
                            upd.cond_exp = exp;
                        }
                    }
                }
                _ => {}
            },
            ActiveOp::Call(ref mut call) => {
                if !f.in_arg {
                    match name {
                        b"OperationType" => {
                            if let Some(v) = attr_val(e, b"val") {
                                call.op_type = v;
                            }
                        }
                        b"TaskID" => {
                            let comp = attr_val(e, b"comp").unwrap_or_else(|| "-1".to_string());
                            call.target_comp = comp;
                            if let Some(obj) = attr_val(e, b"obj").and_then(|s| s.parse::<i64>().ok())
                            {
                                call.target_prog_id = Some(obj);
                            }
                        }
                        b"ProgramName" => {
                            if let Some(v) = attr_val(e, b"val") {
                                let cleaned = v.trim().to_string();
                                if !cleaned.is_empty() {
                                    call.public_name = cleaned;
                                }
                            }
                            if let Some(exp) = attr_val(e, b"Exp") {
                                if !exp.is_empty() && exp != "0" {
                                    call.public_name_exp = exp;
                                }
                            }
                        }
                        b"Disabled" => {
                            if attr_val(e, b"val")
                                .as_deref()
                                .is_some_and(is_disabled_str)
                            {
                                call.disabled = true;
                            }
                        }
                        b"Condition" => {
                            if attr_val(e, b"val")
                                .as_deref()
                                .is_some_and(is_false_cond_val)
                            {
                                call.always_false = true;
                            }
                        }
                        b"Argument" => {
                            let arg = RawCallArg {
                                variable: attr_val(e, b"Variable").unwrap_or_default(),
                                parent: attr_val(e, b"Parent").unwrap_or_default(),
                                exp_pos: attr_val(e, b"Expression").unwrap_or_default(),
                                skip: attr_val(e, b"Skip").as_deref() == Some("Y"),
                            };
                            if is_empty {
                                call.args.push(arg);
                            } else {
                                f.cur_call_arg = arg;
                                f.in_arg = true;
                            }
                        }
                        _ => {}
                    }
                } else {
                    match name {
                        b"Variable" => {
                            if let Some(v) = attr_val(e, b"val") {
                                f.cur_call_arg.variable = v;
                            }
                        }
                        b"Parent" => {
                            if let Some(v) = attr_val(e, b"val") {
                                f.cur_call_arg.parent = v;
                            }
                        }
                        b"Expression" => {
                            if let Some(v) = attr_val(e, b"val") {
                                f.cur_call_arg.exp_pos = v;
                            }
                        }
                        b"Skip" => {
                            f.cur_call_arg.skip = attr_val(e, b"val").as_deref() == Some("Y");
                        }
                        _ => {}
                    }
                }
            }
            ActiveOp::None => {}
        }
    }
}

fn handle_frame_end(f: &mut TaskFrame, name: &[u8]) {
    if f.in_task_forms {
        if name == b"TaskForms" {
            f.in_task_forms = false;
        }
        return;
    }
    if f.in_header {
        if name == b"Header" {
            f.in_header = false;
        }
        return;
    }
    if f.in_info {
        match name {
            b"DB" if f.info_db_depth > 0 => f.info_db_depth -= 1,
            b"Range" if f.in_info_range => f.in_info_range = false,
            b"Key" if f.in_info_key => f.in_info_key = false,
            b"Segment" if f.in_sort_seg => f.in_sort_seg = false,
            b"Sort" if f.in_sort => f.in_sort = false,
            b"Information" => f.in_info = false,
            _ => {}
        }
        return;
    }
    if f.in_resource {
        if f.in_res_col {
            match name {
                b"PropertyList" if f.col_prop_depth > 0 => {
                    if f.col_prop_depth == 1 {
                        f.in_col_prop_top = false;
                    }
                    f.col_prop_depth -= 1;
                }
                b"Column" if f.col_prop_depth == 0 => {
                    let col = std::mem::take(&mut f.cur_res_col);
                    f.task.resource_cols.push(col);
                    f.in_res_col = false;
                }
                _ => {}
            }
            return;
        }
        if name == b"Resource" {
            f.in_resource = false;
        }
        return;
    }
    if f.in_expressions {
        match name {
            b"Expression" if f.in_exp => {
                f.in_exp = false;
                f.task.expressions.push((
                    std::mem::take(&mut f.cur_exp_id),
                    std::mem::take(&mut f.cur_exp_syntax),
                ));
            }
            b"Expressions" => f.in_expressions = false,
            _ => {}
        }
        return;
    }
    if f.in_sql_form {
        match name {
            b"Argument" if f.in_sql_arg => {
                f.in_sql_arg = false;
                if f.in_sql_inarg {
                    let arg = std::mem::take(&mut f.cur_in_arg);
                    if let Some(ds) = f.task.direct_sql.as_mut() {
                        ds.in_args.push(arg);
                    }
                } else if f.in_sql_outarg {
                    let arg = std::mem::take(&mut f.cur_out_arg);
                    if let Some(ds) = f.task.direct_sql.as_mut() {
                        ds.out_args.push(arg);
                    }
                }
            }
            b"INARG" => f.in_sql_inarg = false,
            b"OUTARG" => f.in_sql_outarg = false,
            b"SQL_FORM" => f.in_sql_form = false,
            _ => {}
        }
        return;
    }
    if f.in_sql_where {
        match name {
            b"TOKEN" if f.in_sql_token => {
                f.in_sql_token = false;
                let tok = std::mem::take(&mut f.cur_sql_token);
                f.task.sql_where_tokens.push(tok);
            }
            b"SQL_WHERE_U" => f.in_sql_where = false,
            _ => {}
        }
        return;
    }
    if f.in_task_logic {
        if f.in_arg && name == b"Argument" {
            f.in_arg = false;
            if let ActiveOp::Call(ref mut call) = f.active_op {
                call.args.push(std::mem::take(&mut f.cur_call_arg));
            }
            return;
        }
        if f.in_lnk_db && name == b"DB" {
            f.in_lnk_db = false;
            return;
        }
        match name {
            b"LNK" if matches!(f.active_op, ActiveOp::Lnk(_)) => {
                if let ActiveOp::Lnk(lnk) = std::mem::take(&mut f.active_op) {
                    f.cur_lu.ops.push(RawLogicOp::Lnk(lnk));
                }
            }
            b"Select" if matches!(f.active_op, ActiveOp::Select(_)) => {
                if let ActiveOp::Select(sel) = std::mem::take(&mut f.active_op) {
                    f.cur_lu.ops.push(RawLogicOp::Select(sel));
                }
            }
            b"BLOCK" if matches!(f.active_op, ActiveOp::Block { .. }) => {
                if let ActiveOp::Block {
                    disabled,
                    always_false,
                    is_else,
                } = std::mem::take(&mut f.active_op)
                {
                    f.cur_lu
                        .ops
                        .push(RawLogicOp::Block { disabled, always_false, is_else });
                }
            }
            b"Update" if matches!(f.active_op, ActiveOp::Update(_)) => {
                if let ActiveOp::Update(upd) = std::mem::take(&mut f.active_op) {
                    f.cur_lu.ops.push(RawLogicOp::Update(upd));
                }
            }
            b"CallTask" | b"Invoke" if matches!(f.active_op, ActiveOp::Call(_)) => {
                if let ActiveOp::Call(call) = std::mem::take(&mut f.active_op) {
                    f.cur_lu.ops.push(RawLogicOp::Call(call));
                }
            }
            b"LogicLine" if f.in_logic_line => {
                f.in_logic_line = false;
                f.active_op = ActiveOp::None;
                f.in_arg = false;
                f.in_lnk_db = false;
            }
            b"LogicUnit" if f.in_logic_unit => {
                f.in_logic_unit = false;
                let lu = std::mem::take(&mut f.cur_lu);
                f.task.logic_units.push(lu);
            }
            b"TaskLogic" => f.in_task_logic = false,
            _ => {}
        }
    }
}

// ---------------------------------------------------------------------------
// Main Program globals (Prg_1.xml)
// ---------------------------------------------------------------------------

fn find_main_program_xml(source_dir: &Path) -> Option<std::path::PathBuf> {
    let mut dirs = vec![source_dir.to_path_buf(), source_dir.join("source")];
    if let Some(p) = source_dir.parent() {
        dirs.push(p.to_path_buf());
        dirs.push(p.join("source"));
    }
    for d in dirs {
        if let Ok(entries) = fs::read_dir(&d) {
            for entry in entries.flatten() {
                let fname = entry.file_name().to_string_lossy().to_ascii_lowercase();
                if fname == "prg_1.xml" || fname == "prg_0001.xml" || fname == "mainprogram.xml" {
                    let path = entry.path();
                    if path.is_file() {
                        return Some(path);
                    }
                }
            }
        }
    }
    None
}

pub fn load_main_program_globals(
    source_dir: &Path,
    models: &HashMap<i64, ModelDef>,
) -> HashMap<i64, GlobalVarInfo> {
    let Some(path) = find_main_program_xml(source_dir) else {
        return HashMap::new();
    };
    let Ok(bytes) = fs::read(&path) else {
        return HashMap::new();
    };
    let text = String::from_utf8_lossy(&bytes);
    parse_main_program_globals_str(&text, models)
}

pub fn parse_main_program_globals_str(
    xml: &str,
    models: &HashMap<i64, ModelDef>,
) -> HashMap<i64, GlobalVarInfo> {
    let roots = parse_sql_tasks(xml);
    let main_task = roots
        .iter()
        .find(|t| t.is_main_program || t.description == "Main Program")
        .or_else(|| roots.first());
    let Some(task) = main_task else {
        return HashMap::new();
    };

    let mut by_pos: HashMap<i64, GlobalVarInfo> = HashMap::new();
    let mut by_isn: HashMap<i64, GlobalVarInfo> = HashMap::new();
    for (idx, col) in task.resource_cols.iter().enumerate() {
        if col.name.trim().is_empty() {
            continue;
        }
        let info = GlobalVarInfo {
            name: sanitise_name(&col.name),
            sql_type: resolve_field_sql_type(
                models,
                &col.attr_obj,
                &col.picture,
                col.whole,
                col.dec,
                col.size_len,
                col.model_obj,
                &col.model_comp,
            ),
        };
        by_pos.insert((idx + 1) as i64, info.clone());
        if col.id > 0 {
            by_isn.insert(col.id, info);
        }
    }

    let dv_units = select_dataview_units(&task.logic_units);
    let mut globals: HashMap<i64, GlobalVarInfo> = HashMap::new();
    let mut selected_positions: Vec<i64> = Vec::new();
    for lu in dv_units {
        for op in &lu.ops {
            if let RawLogicOp::Select(sel) = op {
                if sel.disabled || sel.type_val == "R" {
                    continue;
                }
                let Ok(col_num) = sel.col_val.parse::<i64>() else {
                    continue;
                };
                if let Some(info) = by_pos.get(&col_num).or_else(|| by_isn.get(&col_num)) {
                    if let Ok(fid) = sel.field_id.parse::<i64>() {
                        globals.insert(fid, info.clone());
                    }
                    selected_positions.push(col_num);
                }
            }
        }
    }

    if !selected_positions.is_empty() {
        for pos in selected_positions {
            if let Some(info) = by_pos.get(&pos) {
                globals.entry(pos).or_insert_with(|| info.clone());
            }
        }
    } else {
        for (pos, info) in by_pos {
            globals.entry(pos).or_insert(info);
        }
    }
    globals
}

fn select_dataview_units(units: &[RawLogicUnit]) -> Vec<&RawLogicUnit> {
    let active: Vec<&RawLogicUnit> = units
        .iter()
        .filter(|u| !u.disabled && !u.always_false)
        .collect();
    let with_dv: Vec<&RawLogicUnit> = active.iter().copied().filter(|u| u.has_dataview_src).collect();
    if !with_dv.is_empty() {
        return with_dv;
    }
    let rm: Vec<&RawLogicUnit> = active
        .iter()
        .copied()
        .filter(|u| u.level == "R" && u.lu_type == "M")
        .collect();
    if !rm.is_empty() {
        return rm;
    }
    active
        .into_iter()
        .filter(|u| u.level.is_empty())
        .collect()
}

// ---------------------------------------------------------------------------
// Intermediate SQL model
// ---------------------------------------------------------------------------

#[derive(Clone)]
struct AncestorField {
    sql_ref: String,
    sql_type: String,
    note: String,
    source_table: String,
    source_column: String,
}

#[derive(Clone)]
struct SelectRec {
    field_id: String,
    type_val: String,
    col_val: String,
    is_param: bool,
    table_key: Option<TableKey>,
    table_alias: String,
    join_index: isize, // -1 = main source, >=0 = join index
    ass_exp: String,
    real_var_name: String,
    part_of_dataview: bool,
    filters: Vec<RawFilterSpec>,
}

#[derive(Clone)]
struct OrderByTerm {
    table_name: String,
    col_name: String,
    descending: bool,
}

#[derive(Clone)]
struct JoinCond {
    target_col: String,
    operator: &'static str, // "=", ">=", "<=", "BETWEEN"
    source_expr: String,
    upper_expr: String,
}

impl JoinCond {
    fn is_conditional_range(&self) -> bool {
        cnd_range_re().is_match(&self.source_expr) || cnd_range_re().is_match(&self.upper_expr)
    }
}

#[derive(Clone)]
struct TableJoin {
    join_type: &'static str,
    target_table_key: Option<TableKey>,
    target_table_name: String,
    alias: String,
    mode: String,
    conditions: Vec<JoinCond>,
    index_id: String,
    index_is_unique: bool,
    index_order: Vec<OrderByTerm>,
    descending: bool,
    is_sql_source: bool,
    condition_expr: String,
    return_field_id: String,
}

impl TableJoin {
    fn is_write(&self) -> bool {
        matches!(self.mode.as_str(), "W" | "A" | "C")
    }

    fn needs_alias(&self) -> bool {
        self.alias != self.target_table_name
    }

    fn matches_at_most_one_row(&self) -> bool {
        if !self.index_is_unique || self.index_order.is_empty() {
            return false;
        }
        let bound_eq: HashSet<String> = self
            .conditions
            .iter()
            .filter(|c| c.operator == "=" && !c.is_conditional_range())
            .map(|c| c.target_col.to_ascii_lowercase())
            .collect();
        self.index_order
            .iter()
            .all(|t| bound_eq.contains(&t.col_name.to_ascii_lowercase()))
    }

    fn needs_top_one_apply(&self) -> bool {
        (self.mode == "R" || self.mode == "V") && !self.matches_at_most_one_row()
    }
}

#[derive(Clone)]
struct SelectedCol {
    table_alias: String,
    col_name: String,
    alias: String,
    init_expr: String,
}

#[derive(Clone)]
struct WhereCond {
    table_alias: String,
    col_name: String,
    operator: String,
    value_expr: String,
    upper_expr: String,
    is_raw_expr: bool,
    lhs_expr: String,
}

#[derive(Clone)]
struct Assignment {
    table_alias: String,
    col_name: String,
    expr: String,
    incremental: bool,
    cond_expr: String,
}

// ---------------------------------------------------------------------------
// Expression translation (T-SQL parity with flutter_sql_converter)
// ---------------------------------------------------------------------------

fn expand_exp_calc(
    syntax: &str,
    exp_by_id: &HashMap<String, String>,
    exp_map: &HashMap<String, String>,
    visited: &mut HashSet<String>,
) -> String {
    if syntax.is_empty() || !syntax.to_ascii_uppercase().contains("EXPCALC") {
        return syntax.to_string();
    }
    exp_calc_re()
        .replace_all(syntax, |caps: &regex::Captures<'_>| {
            let id = caps[1].to_string();
            if visited.contains(&id) {
                return caps[0].to_string();
            }
            let Some(target) = exp_by_id.get(&id).or_else(|| exp_map.get(&id)) else {
                return caps[0].to_string();
            };
            visited.insert(id.clone());
            let inner = expand_exp_calc(target, exp_by_id, exp_map, visited);
            visited.remove(&id);
            format!("({inner})")
        })
        .into_owned()
}

fn resolve_field_ref_str(
    generation: &str,
    field_id: &str,
    field_refs: &HashMap<String, String>,
    gen_chain: &[HashMap<String, AncestorField>],
    main_globals: &HashMap<i64, GlobalVarInfo>,
) -> String {
    let gen_num = generation.trim().parse::<i64>().unwrap_or(0);
    if gen_num == GLOBAL_GENERATION {
        if let Ok(fid) = field_id.trim().parse::<i64>() {
            if let Some(g) = main_globals.get(&fid) {
                return format!("@{}", g.name);
            }
        }
        return format!("@Global_{field_id}");
    }
    if gen_num == 0 {
        if let Some(r) = field_refs.get(field_id) {
            return r.clone();
        }
        return format!("@Param_{field_id}");
    }
    if gen_num > 0 {
        let idx = (gen_num - 1) as usize;
        if let Some(frame) = gen_chain.get(idx) {
            if let Some(af) = frame.get(field_id) {
                return af.sql_ref.clone();
            }
        }
    }
    format!("@Caller_{gen_num}_{field_id}")
}

fn resolve_field_source(
    generation: &str,
    field_id: &str,
    real_sources: &HashMap<String, (String, String)>,
    gen_chain: &[HashMap<String, AncestorField>],
) -> (String, String) {
    let gen_num = generation.trim().parse::<i64>().unwrap_or(0);
    if gen_num == 0 {
        return real_sources.get(field_id).cloned().unwrap_or_default();
    }
    if gen_num > 0 && gen_num != GLOBAL_GENERATION {
        if let Some(af) = gen_chain
            .get((gen_num - 1) as usize)
            .and_then(|m| m.get(field_id))
        {
            return (af.source_table.clone(), af.source_column.clone());
        }
    }
    (String::new(), String::new())
}

fn single_field_ref_parts(expr: &str) -> Option<(String, String)> {
    let trimmed = expr.trim();
    let caps = field_ref_re().captures(trimmed)?;
    let full = caps.get(0)?;
    if full.start() == 0 && full.end() == trimmed.len() {
        return Some((caps[1].to_string(), caps[2].to_string()));
    }
    None
}

fn resolve_expression(
    syntax: &str,
    field_refs: &HashMap<String, String>,
    gen_chain: &[HashMap<String, AncestorField>],
    main_globals: &HashMap<i64, GlobalVarInfo>,
    exp_by_id: &HashMap<String, String>,
    exp_map: &HashMap<String, String>,
) -> String {
    let mut visited = HashSet::new();
    let expanded = expand_exp_calc(syntax, exp_by_id, exp_map, &mut visited);
    let replaced = field_ref_re().replace_all(&expanded, |caps: &regex::Captures<'_>| {
        resolve_field_ref_str(&caps[1], &caps[2], field_refs, gen_chain, main_globals)
    });
    translate_to_tsql(&replaced)
}

fn translate_to_tsql(expr: &str) -> String {
    let bytes = expr.as_bytes();
    let mut out = String::with_capacity(expr.len() + 16);
    let mut i = 0usize;

    while i < bytes.len() {
        let b = bytes[i];
        if b == b'\'' {
            let end = end_of_string_literal(expr, i);
            let lit = &expr[i..end];
            let mut j = end;
            while j < bytes.len() && is_ident_part(bytes[j]) {
                j += 1;
            }
            let suffix = expr[end..j].to_ascii_uppercase();
            out.push_str(&translate_typed_literal(lit, &suffix));
            i = j;
            continue;
        }
        if b == b'[' {
            let end = end_of_bracket_ident(expr, i);
            out.push_str(&expr[i..end]);
            i = end;
            continue;
        }
        if b == b'@' {
            let mut j = i + 1;
            while j < bytes.len() && is_ident_part(bytes[j]) {
                j += 1;
            }
            out.push_str(&expr[i..j]);
            i = j;
            continue;
        }
        if b == b'&' {
            out.push('+');
            i += 1;
            continue;
        }
        if is_ident_start(b) {
            let mut j = i;
            while j < bytes.len() && is_ident_part(bytes[j]) {
                j += 1;
            }
            let word = &expr[i..j];
            let upper = word.to_ascii_uppercase();
            if upper != "AND" && upper != "OR" && upper != "MOD" {
                let mut k = j;
                while k < bytes.len() && (bytes[k] == b' ' || bytes[k] == b'\t') {
                    k += 1;
                }
                if k < bytes.len() && bytes[k] == b'(' {
                    let close_idx = end_of_balanced_parens(expr, k);
                    let inner = if close_idx > k + 1 && bytes[close_idx - 1] == b')' {
                        &expr[k + 1..close_idx - 1]
                    } else {
                        &expr[k + 1..close_idx]
                    };
                    let args: Vec<String> = split_top_level_args(inner)
                        .into_iter()
                        .map(|a| translate_to_tsql(&a))
                        .collect();
                    out.push_str(&translate_function_call(word, &args));
                    i = close_idx;
                    continue;
                }
            }
            if upper == "MOD" {
                out.push('%');
            } else {
                out.push_str(translate_identifier(word));
            }
            i = j;
            continue;
        }
        let ch = expr[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }

    normalize_null_comparisons(&out)
}

fn translate_identifier(word: &str) -> &str {
    match word.to_ascii_uppercase().as_str() {
        "TRIM" => "TRIM",
        "UPPER" => "UPPER",
        "LOWER" => "LOWER",
        "AND" => "AND",
        "OR" => "OR",
        "NOT" => "NOT",
        "ABS" => "ABS",
        "ROUND" => "ROUND",
        "REPSTR" => "REPLACE",
        _ => word,
    }
}

fn translate_function_call(name: &str, a: &[String]) -> String {
    let upper = name.to_ascii_uppercase();
    match upper.as_str() {
        "IF" if a.len() == 3 => {
            // Gene - Dec 26, 2026: Ensure non-boolean Magic logical conditions become valid T-SQL predicates
            let cond = if looks_boolean_expr(&a[0]) {
                a[0].clone()
            } else {
                format!("({}) = 1", a[0])
            };
            return format!("CASE WHEN {} THEN {} ELSE {} END", cond, a[1], a[2]);
        }
        "CASE" if a.len() >= 4 && a.len() % 2 == 0 => {
            let mut whens = Vec::new();
            let mut idx = 1;
            while idx < a.len() - 1 {
                whens.push(format!("WHEN {} THEN {}", a[idx], a[idx + 1]));
                idx += 2;
            }
            return format!("CASE {} {} ELSE {} END", a[0], whens.join(" "), a[a.len() - 1]);
        }
        "ISNULL" if a.len() == 1 => return format!("({} IS NULL)", a[0]),
        "NULL" if a.is_empty() => return "NULL".to_string(),
        "DATE" if a.is_empty() => return "CAST(GETDATE() AS DATE)".to_string(),
        "TIME" if a.is_empty() => return "CAST(GETDATE() AS TIME)".to_string(),
        "MID" if a.len() == 3 => return format!("SUBSTRING({}, {}, {})", a[0], a[1], a[2]),
        "INSTR" if a.len() == 2 => return format!("CHARINDEX({}, {})", a[1], a[0]),
        "REPSTR" if a.len() == 3 => return format!("REPLACE({}, {}, {})", a[0], a[1], a[2]),
        "IN" if a.len() >= 2 => return format!("({} IN ({}))", a[0], a[1..].join(", ")),
        "RANGE" if a.len() == 3 => return format!("({} BETWEEN {} AND {})", a[0], a[1], a[2]),
        "STR" if a.len() == 2 => return format!("CAST({} AS NVARCHAR(50))", a[0]),
        "VAL" if a.len() == 2 => return format!("TRY_CAST({} AS DECIMAL(18, 4))", a[0]),
        "DSTR" if a.len() == 2 => {
            let pic_arg = a[1].trim();
            let pic = if pic_arg.starts_with('\'') && pic_arg.ends_with('\'') && pic_arg.len() >= 2 {
                pic_arg[1..pic_arg.len() - 1].trim().to_ascii_uppercase()
            } else {
                String::new()
            };
            return match pic.as_str() {
                "YYYY-MM-DD" => format!("CONVERT(VARCHAR(10), {}, 23)", a[0]),
                "YYYYMMDD" => format!("CONVERT(VARCHAR(8), {}, 112)", a[0]),
                "DD/MM/YYYY" | "##/##/####" => format!("CONVERT(VARCHAR(10), {}, 103)", a[0]),
                "YYYY/MM/DD" => format!("CONVERT(VARCHAR(10), {}, 111)", a[0]),
                "DD-MM-YYYY" => format!("CONVERT(VARCHAR(10), {}, 105)", a[0]),
                "DD/MM/YY" => format!("CONVERT(VARCHAR(8), {}, 3)", a[0]),
                "DD-MM-YY" => format!("CONVERT(VARCHAR(8), {}, 5)", a[0]),
                "YYMMDD" => format!("CONVERT(VARCHAR(6), {}, 12)", a[0]),
                "MM/DD/YYYY" => format!("CONVERT(VARCHAR(10), {}, 101)", a[0]),
                "YYYY" => format!("CONVERT(VARCHAR(4), YEAR({}))", a[0]),
                _ => format!("CONVERT(NVARCHAR(50), {}, 103)", a[0]),
            };
        }
        "DVAL" if a.len() == 2 => {
            // Gene - Dec 26, 2026: Map Magic DVal picture format to the matching SQL Server CONVERT style code
            let pic_arg = a[1].trim();
            let pic = if pic_arg.starts_with('\'') && pic_arg.ends_with('\'') && pic_arg.len() >= 2 {
                pic_arg[1..pic_arg.len() - 1].trim().to_ascii_uppercase()
            } else {
                String::new()
            };
            let style = match pic.as_str() {
                "YYYY-MM-DD" => 23,
                "YYYYMMDD" => 112,
                "YYYY/MM/DD" => 111,
                "DD-MM-YYYY" => 105,
                "MM/DD/YYYY" => 101,
                "DD/MM/YY" => 3,
                "DD-MM-YY" => 5,
                "YYMMDD" => 12,
                _ => 103,
            };
            return format!("TRY_CONVERT(DATETIME, {}, {style})", a[0]);
        }
        "GETPARAM" if a.len() == 1 => {
            if let Some(body) = single_quoted_literal(&a[0]) {
                return format!("@gp_{}", sanitise_name(&body));
            }
        }
        "DOW" if a.len() == 1 => return format!("DATEPART(WEEKDAY, {})", a[0]),
        "ASCIICHR" if a.len() == 1 => return format!("CHAR({})", a[0]),
        "ASCIIVAL" if a.len() == 1 => return format!("ASCII({})", a[0]),
        "ADDTIME" if a.len() == 4 => {
            let mut res = a[0].clone();
            if a[1] != "0" {
                res = format!("DATEADD(HOUR, {}, {})", a[1], res);
            }
            if a[2] != "0" {
                res = format!("DATEADD(MINUTE, {}, {})", a[2], res);
            }
            if a[3] != "0" {
                res = format!("DATEADD(SECOND, {}, {})", a[3], res);
            }
            return res;
        }
        "TSTR" if a.len() == 2 => return format!("CONVERT(NVARCHAR(50), {}, 108)", a[0]),
        "ADDDATE" if a.len() == 4 => {
            let mut res = a[0].clone();
            if a[1] != "0" {
                res = format!("DATEADD(YEAR, {}, {})", a[1], res);
            }
            if a[2] != "0" {
                res = format!("DATEADD(MONTH, {}, {})", a[2], res);
            }
            if a[3] != "0" {
                res = format!("DATEADD(DAY, {}, {})", a[3], res);
            }
            return res;
        }
        "BOM" if a.len() == 1 => {
            return format!("DATEFROMPARTS(YEAR({}), MONTH({}), 1)", a[0], a[0]);
        }
        "EOM" if a.len() == 1 => return format!("EOMONTH({})", a[0]),
        "BOY" if a.len() == 1 => return format!("DATEFROMPARTS(YEAR({}), 1, 1)", a[0]),
        "EOY" if a.len() == 1 => return format!("DATEFROMPARTS(YEAR({}), 12, 31)", a[0]),
        "CNDRANGE" if a.len() == 2 => return format!("CndRange({}, {})", a[0], a[1]),
        _ => {}
    }
    format!("{}({})", translate_identifier(name), a.join(", "))
}

fn translate_typed_literal(literal: &str, suffix: &str) -> String {
    if suffix.is_empty() {
        return literal.to_string();
    }
    let body = if literal.len() >= 2 {
        &literal[1..literal.len() - 1]
    } else {
        ""
    };
    match suffix {
        "LOG" => {
            if body.eq_ignore_ascii_case("TRUE") {
                "1".to_string()
            } else {
                "0".to_string()
            }
        }
        "DATE" => {
            if body.is_empty() {
                return "NULL".to_string();
            }
            if body.starts_with("00/00/")
                || body.starts_with("00-00-")
                || body == "01/01/1901"
                || body == "1901-01-01"
                || body == "1901/01/01"
            {
                return "CONVERT(DATETIME, '1901-01-01', 120)".to_string();
            }
            if iso_date_re().is_match(body) {
                return format!("CONVERT(DATETIME, '{body}', 120)");
            }
            let parts: Vec<&str> = body.split(['-', '/']).collect();
            if parts.len() == 3 {
                let p1 = parts[0].parse::<i32>().unwrap_or(0);
                let p2 = parts[1].parse::<i32>().unwrap_or(0);
                if p2 > 12 && (1..=12).contains(&p1) {
                    return format!("CONVERT(DATETIME, '{body}', 101)");
                }
            }
            format!("CONVERT(DATETIME, '{body}', 103)")
        }
        "TIME" => {
            if body.is_empty() {
                "NULL".to_string()
            } else {
                format!("CONVERT(TIME, '{body}')")
            }
        }
        _ => format!("{literal}{suffix}"),
    }
}

fn normalize_null_comparisons(sql: &str) -> String {
    let bytes = sql.as_bytes();
    let mut out = String::with_capacity(sql.len() + 8);
    let mut i = 0usize;

    let match_null_after = |pos: usize| -> Option<usize> {
        let mut k = pos;
        while k < bytes.len() && (bytes[k] == b' ' || bytes[k] == b'\t') {
            k += 1;
        }
        if k + 4 <= bytes.len() && sql[k..k + 4].eq_ignore_ascii_case("NULL") {
            let end = k + 4;
            if end == bytes.len() || !is_ident_part(bytes[end]) {
                return Some(end);
            }
        }
        None
    };

    let push_spaced = |buf: &mut String, text: &str| {
        if let Some(last) = buf.as_bytes().last().copied() {
            if !matches!(last, b' ' | b'\t' | b'\n' | b'\r' | b'(') {
                buf.push(' ');
            }
        }
        buf.push_str(text);
    };

    while i < bytes.len() {
        if bytes[i] == b'\'' {
            let end = end_of_string_literal(sql, i);
            out.push_str(&sql[i..end]);
            i = end;
            continue;
        }
        if bytes[i] == b'[' {
            let end = end_of_bracket_ident(sql, i);
            out.push_str(&sql[i..end]);
            i = end;
            continue;
        }
        if sql[i..].starts_with("<=") || sql[i..].starts_with(">=") {
            out.push_str(&sql[i..i + 2]);
            i += 2;
            continue;
        }
        if sql[i..].starts_with("<>") || sql[i..].starts_with("!=") {
            if let Some(end) = match_null_after(i + 2) {
                push_spaced(&mut out, "IS NOT NULL");
                i = end;
                continue;
            }
            out.push_str(&sql[i..i + 2]);
            i += 2;
            continue;
        }
        if bytes[i] == b'=' {
            if let Some(end) = match_null_after(i + 1) {
                push_spaced(&mut out, "IS NULL");
                i = end;
                continue;
            }
        }
        let ch = sql[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

fn parse_cnd_range(expr: &str) -> Option<(String, String)> {
    let trimmed = expr.trim();
    let m = cnd_range_prefix_re().find(trimmed)?;
    let open_idx = m.end() - 1;
    let bytes = trimmed.as_bytes();
    let mut depth = 0i32;
    let mut i = open_idx;
    let mut comma_idx: Option<usize> = None;

    while i < bytes.len() {
        match bytes[i] {
            b'\'' => {
                i = end_of_string_literal(trimmed, i);
                continue;
            }
            b'[' => {
                i = end_of_bracket_ident(trimmed, i);
                continue;
            }
            b'(' => depth += 1,
            b')' => {
                depth -= 1;
                if depth == 0 {
                    let c_idx = comma_idx?;
                    if i != bytes.len() - 1 {
                        return None;
                    }
                    let cond = trimmed[open_idx + 1..c_idx].trim();
                    let val = trimmed[c_idx + 1..i].trim();
                    if cond.is_empty() || val.is_empty() {
                        return None;
                    }
                    return Some((cond.to_string(), val.to_string()));
                }
            }
            b',' if depth == 1 => {
                if comma_idx.is_some() {
                    return None;
                }
                comma_idx = Some(i);
            }
            _ => {}
        }
        i += 1;
    }
    None
}

fn looks_boolean_expr(expr: &str) -> bool {
    let mut trimmed = expr.trim();
    if trimmed.is_empty() {
        return false;
    }
    while trimmed.starts_with('(')
        && trimmed.ends_with(')')
        && end_of_balanced_parens(trimmed, 0) == trimmed.len()
    {
        trimmed = trimmed[1..trimmed.len() - 1].trim();
    }
    let bytes = trimmed.as_bytes();
    let mut depth = 0i32;
    let mut case_depth = 0i32;
    let mut i = 0usize;
    while i < bytes.len() {
        match bytes[i] {
            b'\'' => {
                i = end_of_string_literal(trimmed, i);
                continue;
            }
            b'[' => {
                i = end_of_bracket_ident(trimmed, i);
                continue;
            }
            b'(' | b'{' => depth += 1,
            b')' | b'}' => {
                if depth > 0 {
                    depth -= 1;
                }
            }
            b'=' | b'<' | b'>' if depth == 0 && case_depth == 0 => return true,
            b'!' if depth == 0
                && case_depth == 0
                && i + 1 < bytes.len()
                && bytes[i + 1] == b'=' =>
            {
                return true;
            }
            c if depth == 0 && is_ident_start(c) => {
                let mut j = i;
                while j < bytes.len() && is_ident_part(bytes[j]) {
                    j += 1;
                }
                match trimmed[i..j].to_ascii_uppercase().as_str() {
                    "CASE" => case_depth += 1,
                    "END" if case_depth > 0 => case_depth -= 1,
                    "AND" | "OR" | "NOT" | "IS" | "LIKE" | "BETWEEN" | "IN"
                        if case_depth == 0 =>
                    {
                        return true;
                    }
                    _ => {}
                }
                i = j;
                continue;
            }
            _ => {}
        }
        i += 1;
    }
    false
}

fn convert_wildcard_literal(lit: &str) -> Option<String> {
    if lit.len() < 2 {
        return None;
    }
    let body = &lit[1..lit.len() - 1];
    let chars: Vec<char> = body.chars().collect();
    let mut out = String::with_capacity(lit.len() + 2);
    out.push('\'');
    let mut found = false;
    let mut i = 0usize;
    while i < chars.len() {
        if chars[i] == '\\' && i + 1 < chars.len() && (chars[i + 1] == '*' || chars[i + 1] == '?') {
            out.push(chars[i + 1]);
            i += 2;
            continue;
        }
        match chars[i] {
            '*' => {
                out.push('%');
                found = true;
            }
            '?' => {
                out.push('_');
                found = true;
            }
            // Gene - Dec 26, 2026: Escape literal SQL LIKE metacharacters when converting Magic wildcards
            '%' => out.push_str("[%]"),
            '_' => out.push_str("[_]"),
            '[' => out.push_str("[[]"),
            c => out.push(c),
        }
        i += 1;
    }
    out.push('\'');
    if found {
        Some(out)
    } else {
        None
    }
}

fn convert_wildcard_eq_to_like(expr: &str) -> Option<String> {
    let trimmed = expr.trim();
    if trimmed.is_empty() {
        return None;
    }
    let bytes = trimmed.as_bytes();
    let mut has_wildcard = false;
    let mut out = String::new();
    let mut depth = 0i32;
    let mut i = 0usize;
    while i < bytes.len() {
        match bytes[i] {
            b'\'' => {
                let end = end_of_string_literal(trimmed, i);
                let lit = &trimmed[i..end];
                if depth == 0 {
                    if let Some(conv) = convert_wildcard_literal(lit) {
                        has_wildcard = true;
                        out.push_str(&conv);
                    } else {
                        out.push_str(lit);
                    }
                } else {
                    out.push_str(lit);
                }
                i = end;
                continue;
            }
            b'[' => {
                let end = end_of_bracket_ident(trimmed, i);
                out.push_str(&trimmed[i..end]);
                i = end;
                continue;
            }
            b'(' => {
                depth += 1;
                out.push('(');
            }
            b')' => {
                if depth > 0 {
                    depth -= 1;
                }
                out.push(')');
            }
            _ => {
                let ch = trimmed[i..].chars().next().unwrap();
                out.push(ch);
                i += ch.len_utf8();
                continue;
            }
        }
        i += 1;
    }
    if has_wildcard {
        Some(out)
    } else {
        None
    }
}

fn render_atomic_comparison(lhs: &str, op: &str, val: &str) -> String {
    if op == "=" {
        if val.trim().eq_ignore_ascii_case("NULL") {
            return format!("{lhs} IS NULL");
        }
        if let Some(like_expr) = convert_wildcard_eq_to_like(val) {
            return format!("{lhs} LIKE {like_expr}");
        }
    }
    format!("{lhs} {op} {val}")
}

fn render_single_condition(lhs: &str, op: &str, val: &str) -> String {
    if let Some((cond, inner_val)) = parse_cnd_range(val) {
        let cond_bool = if looks_boolean_expr(&cond) {
            cond
        } else {
            format!("{cond} = 1")
        };
        return format!(
            "(NOT ({cond_bool}) OR {})",
            render_atomic_comparison(lhs, op, &inner_val)
        );
    }
    render_atomic_comparison(lhs, op, val)
}

fn render_condition(lhs: &str, op: &str, low: &str, high: &str) -> String {
    if op == "BETWEEN" {
        let low_cnd = parse_cnd_range(low).is_some();
        let high_cnd = parse_cnd_range(high).is_some();
        let low_null = low.trim().eq_ignore_ascii_case("NULL");
        let high_null = high.trim().eq_ignore_ascii_case("NULL");
        if low_cnd || high_cnd {
            if low_null && high_cnd {
                return format!("({lhs} IS NULL OR {})", render_single_condition(lhs, "<=", high));
            }
            if high_null && low_cnd {
                return render_single_condition(lhs, ">=", low);
            }
            return format!(
                "{} AND {}",
                render_single_condition(lhs, ">=", low),
                render_single_condition(lhs, "<=", high)
            );
        }
        if low_null && high_null {
            return format!("{lhs} IS NULL");
        }
        if low_null {
            return format!("({lhs} IS NULL OR {lhs} <= {high})");
        }
        if high_null {
            return format!("{lhs} >= {low}");
        }
        return format!("{lhs} BETWEEN {low} AND {high}");
    }
    render_single_condition(lhs, op, low)
}

fn simplify_link_return_predicates(expr: &str) -> String {
    neg_is_not_null_re()
        .replace_all(expr, |caps: &regex::Captures<'_>| {
            let inner = is_not_null_kw_re().replace(&caps[1], "IS NULL");
            format!("({inner})")
        })
        .into_owned()
}

fn strip_outer_double_parens(expr: &str) -> String {
    let mut s = expr.trim().to_string();
    while s.starts_with('(') && s.ends_with(')') && end_of_balanced_parens(&s, 0) == s.len() {
        let inner = s[1..s.len() - 1].trim();
        if inner.starts_with('(')
            && inner.ends_with(')')
            && end_of_balanced_parens(inner, 0) == inner.len()
        {
            s = inner.to_string();
        } else {
            break;
        }
    }
    s
}

fn negate_simple_is_not_null(expr: &str) -> Option<String> {
    let s = strip_outer_double_parens(expr);
    if let Some(caps) = simple_is_not_null_re().captures(&s) {
        return Some(format!("({} IS NULL)", caps[1].trim()));
    }
    if let Some(caps) = simple_is_null_re().captures(&s) {
        return Some(format!("({} IS NOT NULL)", caps[1].trim()));
    }
    None
}

fn collect_referenced_params(text: &str) -> Vec<String> {
    // Gene - Dec 26, 2026: Skip SQL comments, strings, @@ globals, email addresses, and local DECLARE variables
    let bytes = text.as_bytes();
    let mut local_declared: HashSet<String> = HashSet::new();
    let mut out = Vec::new();
    let mut seen = HashSet::new();
    let mut i = 0usize;
    let mut expect_declare_var = false;
    while i < bytes.len() {
        if bytes[i] == b'\'' {
            i = end_of_string_literal(text, i);
            expect_declare_var = false;
            continue;
        }
        if i + 1 < bytes.len() && bytes[i] == b'-' && bytes[i + 1] == b'-' {
            i += 2;
            while i < bytes.len() && bytes[i] != b'\n' {
                i += 1;
            }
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
            continue;
        }
        if is_ident_start(bytes[i]) {
            let mut j = i;
            while j < bytes.len() && is_ident_part(bytes[j]) {
                j += 1;
            }
            if text[i..j].eq_ignore_ascii_case("DECLARE") {
                expect_declare_var = true;
            } else if text[i..j].eq_ignore_ascii_case("SELECT")
                || text[i..j].eq_ignore_ascii_case("SET")
                || text[i..j].eq_ignore_ascii_case("INSERT")
                || text[i..j].eq_ignore_ascii_case("UPDATE")
                || text[i..j].eq_ignore_ascii_case("DELETE")
            {
                expect_declare_var = false;
            }
            i = j;
            continue;
        }
        if bytes[i] == b';' {
            expect_declare_var = false;
            i += 1;
            continue;
        }
        if bytes[i] == b'@' {
            // Skip @@IDENTITY / @@ROWCOUNT / @@TRANCOUNT system globals
            if i + 1 < bytes.len() && bytes[i + 1] == b'@' {
                i += 2;
                while i < bytes.len() && is_ident_part(bytes[i]) {
                    i += 1;
                }
                continue;
            }
            // Skip email addresses like user@domain.com
            if i > 0 && (is_ident_part(bytes[i - 1]) || bytes[i - 1] == b'.') {
                i += 1;
                continue;
            }
            if i + 1 < bytes.len() && is_ident_start(bytes[i + 1]) {
                let mut j = i + 1;
                while j < bytes.len() && is_ident_part(bytes[j]) {
                    j += 1;
                }
                let name = text[i + 1..j].to_string();
                if expect_declare_var {
                    local_declared.insert(name.to_ascii_lowercase());
                } else if !local_declared.contains(&name.to_ascii_lowercase()) && seen.insert(name.clone()) {
                    out.push(name);
                }
                i = j;
                continue;
            }
        }
        let ch = text[i..].chars().next().unwrap();
        i += ch.len_utf8();
    }
    out
}

fn join_type_for_mode(mode: &str) -> &'static str {
    match mode {
        "J" | "W" | "A" | "C" => "INNER JOIN",
        _ => "LEFT OUTER JOIN",
    }
}

fn unique_alias(base_raw: &str, table_alias: &str, used: &mut HashSet<String>) -> String {
    if used.insert(base_raw.to_string()) {
        return base_raw.to_string();
    }
    let qualified = format!("{table_alias}_{base_raw}");
    if used.insert(qualified.clone()) {
        return qualified;
    }
    let mut n = 2usize;
    loop {
        let cand = format!("{qualified}_{n}");
        if used.insert(cand.clone()) {
            return cand;
        }
        n += 1;
    }
}

fn parent_ref_name(
    alias: &str,
    table_alias: &str,
    col_name: &str,
    claimed: &mut HashMap<String, String>,
) -> String {
    let source = format!("{table_alias}.{col_name}");
    let preferred = format!("parent_{}", sanitise_name(alias));
    match claimed.get(&preferred) {
        None => {
            claimed.insert(preferred.clone(), source);
            preferred
        }
        Some(existing) if existing == &source => preferred,
        Some(_) => {
            let qualified = sanitise_name(&format!("parent_{table_alias}_{col_name}"));
            claimed.insert(qualified.clone(), source);
            qualified
        }
    }
}

fn parse_call_prog_args(expr: &str, match_end: usize) -> Vec<String> {
    let bytes = expr.as_bytes();
    let mut i = match_end;
    while i < bytes.len() && (bytes[i] == b' ' || bytes[i] == b'\t') {
        i += 1;
    }
    if i >= bytes.len() || bytes[i] != b',' {
        return Vec::new();
    }
    let args_start = i + 1;
    let mut depth = 1i32;
    let mut j = args_start;
    while j < bytes.len() {
        match bytes[j] {
            b'\'' => {
                j = end_of_string_literal(expr, j);
                continue;
            }
            b'[' => {
                j = end_of_bracket_ident(expr, j);
                continue;
            }
            b'(' => depth += 1,
            b')' => {
                depth -= 1;
                if depth == 0 {
                    return split_top_level_args(&expr[args_start..j]);
                }
            }
            _ => {}
        }
        j += 1;
    }
    Vec::new()
}

// ---------------------------------------------------------------------------
// Public entry point
// ---------------------------------------------------------------------------

pub fn parse_program_for_sql(
    program_id: i64,
    xml: &str,
    prog_is_unused: bool,
    include_unused: bool,
    ds: &DataSourcesCatalog,
    models: &HashMap<i64, ModelDef>,
    main_globals: &HashMap<i64, GlobalVarInfo>,
) -> ProgramSqlResult {
    let roots = parse_sql_tasks(xml);
    let mut out_tasks: Vec<OutProgramTask> = Vec::new();
    let mut root_params: Vec<(String, String)> = Vec::new();
    let mut resolved_calls: Vec<ResolvedProgCallArgs> = Vec::new();
    let mut parent_ref_sources: HashMap<String, String> = HashMap::new();
    let mut sort_order: usize = 0;

    let multi_root = roots.len() > 1;
    for (r_idx, root) in roots.iter().enumerate() {
        let h_path = if multi_root {
            format!("{}", r_idx + 1)
        } else {
            String::new()
        };
        let mut path_parts: Vec<String> = Vec::new();
        let mut gen_chain: Vec<HashMap<String, AncestorField>> = Vec::new();
        let mut type_by_name: HashMap<String, String> = HashMap::new();
        let mut note_by_name: HashMap<String, String> = HashMap::new();
        for g in main_globals.values() {
            type_by_name.entry(g.name.clone()).or_insert_with(|| g.sql_type.clone());
            note_by_name
                .entry(g.name.clone())
                .or_insert_with(|| "Main Program global".to_string());
        }

        walk_sql_task(
            program_id,
            root,
            0,
            &h_path,
            &mut path_parts,
            prog_is_unused,
            include_unused,
            ds,
            models,
            main_globals,
            &mut gen_chain,
            &mut type_by_name,
            &mut note_by_name,
            &mut parent_ref_sources,
            &mut sort_order,
            &mut out_tasks,
            if r_idx == 0 { Some(&mut root_params) } else { None },
            &mut resolved_calls,
        );
    }

    ProgramSqlResult {
        tasks: out_tasks,
        root_params,
        resolved_calls,
    }
}

#[allow(clippy::too_many_arguments)]
fn walk_sql_task(
    program_id: i64,
    task: &SqlRawTask,
    level: usize,
    hierarchy_path: &str,
    path_parts: &mut Vec<String>,
    parent_unused: bool,
    include_unused: bool,
    ds: &DataSourcesCatalog,
    models: &HashMap<i64, ModelDef>,
    main_globals: &HashMap<i64, GlobalVarInfo>,
    gen_chain: &mut Vec<HashMap<String, AncestorField>>,
    type_by_name: &mut HashMap<String, String>,
    note_by_name: &mut HashMap<String, String>,
    parent_ref_sources: &mut HashMap<String, String>,
    sort_order: &mut usize,
    out_tasks: &mut Vec<OutProgramTask>,
    mut capture_root_params: Option<&mut Vec<(String, String)>>,
    resolved_calls: &mut Vec<ResolvedProgCallArgs>,
) {
    let task_desc = if task.description.trim().is_empty() {
        if level == 0 {
            "Main Task".to_string()
        } else {
            format!("Task {}", task.task_isn)
        }
    } else {
        task.description.trim().to_string()
    };

    let task_unused = parent_unused || is_unused_name(&task_desc);
    if !include_unused && level > 0 && task_unused {
        return;
    }

    path_parts.push(task_desc.clone());
    let task_path = path_parts.join(" > ");

    // Build expression maps (1-based position and id attribute)
    let mut exp_map: HashMap<String, String> = HashMap::new();
    let mut exp_by_id: HashMap<String, String> = HashMap::new();
    for (idx, (id_attr, syntax)) in task.expressions.iter().enumerate() {
        let pos = (idx + 1).to_string();
        exp_map.insert(pos, syntax.clone());
        if !id_attr.is_empty() {
            exp_by_id.insert(id_attr.clone(), syntax.clone());
        }
    }

    // Build local variable maps (1-based position and id attribute)
    let mut var_by_pos: HashMap<String, String> = HashMap::new();
    let mut var_by_isn: HashMap<String, String> = HashMap::new();
    let mut var_type_by_pos: HashMap<String, String> = HashMap::new();
    let mut var_type_by_isn: HashMap<String, String> = HashMap::new();
    for (idx, col) in task.resource_cols.iter().enumerate() {
        let pos = (idx + 1).to_string();
        let name = if col.name.trim().is_empty() {
            format!("Var_{pos}")
        } else {
            sanitise_name(&col.name)
        };
        let sql_t = resolve_field_sql_type(
            models,
            &col.attr_obj,
            &col.picture,
            col.whole,
            col.dec,
            col.size_len,
            col.model_obj,
            &col.model_comp,
        );
        var_by_pos.insert(pos.clone(), name.clone());
        var_type_by_pos.insert(pos, sql_t.clone());
        if col.id > 0 {
            let id_str = col.id.to_string();
            var_by_isn.insert(id_str.clone(), name);
            var_type_by_isn.insert(id_str, sql_t);
        }
    }

    let main_table_name = task
        .main_table_key
        .as_ref()
        .map(|k| ds.get_table_name(k))
        .unwrap_or_default();
    let mut alias_counts: HashMap<String, usize> = HashMap::new();
    let main_table_alias = if main_table_name.is_empty() {
        String::new()
    } else {
        allocate_alias(&main_table_name, &mut alias_counts)
    };

    // Walk active DataView logic units
    let mut joins: Vec<TableJoin> = Vec::new();
    let mut link_cond_exps: Vec<(usize, String)> = Vec::new();
    let mut records: Vec<SelectRec> = Vec::new();
    let mut dv_idx_attr = String::new();

    for lu in select_dataview_units(&task.logic_units) {
        let mut cur_table_key = task.main_table_key.clone();
        let mut cur_alias = main_table_alias.clone();
        let mut cur_join_idx: isize = -1;
        let mut lnk_stack: Vec<(Option<TableKey>, String, isize)> = Vec::new();

        for op in &lu.ops {
            match op {
                RawLogicOp::DataviewSrc { idx } => {
                    if dv_idx_attr.is_empty() && !idx.is_empty() && idx != "0" {
                        dv_idx_attr = idx.clone();
                    }
                    cur_table_key = task.main_table_key.clone();
                    cur_alias = main_table_alias.clone();
                    cur_join_idx = -1;
                    lnk_stack.clear();
                }
                RawLogicOp::Lnk(lnk) => {
                    lnk_stack.push((cur_table_key.clone(), cur_alias.clone(), cur_join_idx));
                    if lnk.disabled || lnk.always_false {
                        cur_table_key = None;
                        cur_alias.clear();
                        cur_join_idx = -2;
                        continue;
                    }
                    let linked_name = lnk
                        .table_key
                        .as_ref()
                        .map(|k| ds.get_table_name(k))
                        .unwrap_or_else(|| "UnknownTable".to_string());
                    let alias_base = if !lnk.db_name.trim().is_empty() {
                        sanitise_name(&lnk.db_name)
                    } else {
                        linked_name.clone()
                    };
                    let linked_alias = allocate_alias(&alias_base, &mut alias_counts);
                    let ret_fid = if lnk.parent.is_empty() || lnk.parent == "0" {
                        lnk.field_id.clone()
                    } else {
                        String::new()
                    };
                    let idx_unique = lnk
                        .table_key
                        .as_ref()
                        .map(|k| ds.is_unique_index(k, &lnk.key_id))
                        .unwrap_or(false);
                    let idx_order = lnk
                        .table_key
                        .as_ref()
                        .map(|k| {
                            ds.get_index_order(k, &lnk.key_id)
                                .into_iter()
                                .map(|(c, d)| OrderByTerm {
                                    table_name: linked_alias.clone(),
                                    col_name: c,
                                    descending: d,
                                })
                                .collect()
                        })
                        .unwrap_or_default();
                    let is_sql = lnk
                        .table_key
                        .as_ref()
                        .map(|k| ds.is_sql_table(k))
                        .unwrap_or(true);
                    let j_idx = joins.len();
                    joins.push(TableJoin {
                        join_type: join_type_for_mode(&lnk.mode),
                        target_table_key: lnk.table_key.clone(),
                        target_table_name: linked_name,
                        alias: linked_alias.clone(),
                        mode: lnk.mode.clone(),
                        conditions: Vec::new(),
                        index_id: lnk.key_id.clone(),
                        index_is_unique: idx_unique,
                        index_order: idx_order,
                        descending: lnk.descending,
                        is_sql_source: is_sql,
                        condition_expr: String::new(),
                        return_field_id: ret_fid,
                    });
                    if !lnk.cond_exp.is_empty() {
                        link_cond_exps.push((j_idx, lnk.cond_exp.clone()));
                    }
                    cur_join_idx = j_idx as isize;
                    cur_table_key = lnk.table_key.clone();
                    cur_alias = linked_alias;
                }
                RawLogicOp::EndLink => {
                    if let Some((tk, al, ji)) = lnk_stack.pop() {
                        cur_table_key = tk;
                        cur_alias = al;
                        cur_join_idx = ji;
                    } else {
                        cur_table_key = task.main_table_key.clone();
                        cur_alias = main_table_alias.clone();
                        cur_join_idx = -1;
                    }
                }
                RawLogicOp::Select(sel) => {
                    if sel.disabled || cur_join_idx == -2 {
                        continue;
                    }
                    let is_real = sel.type_val == "R";
                    records.push(SelectRec {
                        field_id: sel.field_id.clone(),
                        type_val: sel.type_val.clone(),
                        col_val: sel.col_val.clone(),
                        is_param: sel.is_parameter,
                        table_key: if is_real { cur_table_key.clone() } else { None },
                        table_alias: if is_real { cur_alias.clone() } else { String::new() },
                        join_index: if is_real { cur_join_idx } else { -1 },
                        ass_exp: sel.ass_exp.clone(),
                        real_var_name: sel.real_var_name.clone(),
                        part_of_dataview: sel.part_of_dataview,
                        filters: sel.filters.clone(),
                    });
                }
                _ => {}
            }
        }
    }

    // Build field references and descendant ancestor frame
    let mut field_refs: HashMap<String, String> = HashMap::new();
    let mut real_sources: HashMap<String, (String, String)> = HashMap::new();
    let mut desc_refs: HashMap<String, AncestorField> = HashMap::new();
    let mut explicit_params: Vec<(String, String)> = Vec::new();
    let mut local_types: HashMap<String, String> = type_by_name.clone();
    let local_notes: HashMap<String, String> = note_by_name.clone();
    let mut explicit_param_fids: HashSet<String> = HashSet::new();

    for rec in &records {
        if rec.type_val == "R" {
            let (Some(ref tk), Ok(col_isn)) = (&rec.table_key, rec.col_val.parse::<i64>()) else {
                continue;
            };
            let db_col = ds.get_column_db_name(tk, col_isn);
            let tbl_real = ds.get_table_name(tk);
            field_refs.insert(rec.field_id.clone(), format!("[{}].[{db_col}]", rec.table_alias));
            real_sources.insert(rec.field_id.clone(), (tbl_real.clone(), db_col.clone()));
            let alias = if !rec.real_var_name.is_empty() {
                sanitise_name(&rec.real_var_name)
            } else {
                ds.get_column_alias(tk, col_isn)
            };
            let p_name = parent_ref_name(&alias, &rec.table_alias, &db_col, parent_ref_sources);
            let sql_t = ds.get_column_sql_type(tk, col_isn);
            desc_refs.insert(
                rec.field_id.clone(),
                AncestorField {
                    sql_ref: format!("@{p_name}"),
                    sql_type: sql_t,
                    note: format!("{task_desc} · [{}].[{db_col}]", rec.table_alias),
                    source_table: tbl_real,
                    source_column: db_col,
                },
            );
        } else {
            let v_name = var_by_pos
                .get(&rec.col_val)
                .or_else(|| var_by_isn.get(&rec.col_val))
                .cloned()
                .unwrap_or_else(|| format!("Var_{}", rec.col_val));
            let sql_t = var_type_by_pos
                .get(&rec.col_val)
                .or_else(|| var_type_by_isn.get(&rec.col_val))
                .cloned()
                .unwrap_or_else(|| "NVARCHAR(255)".to_string());
            field_refs.insert(rec.field_id.clone(), format!("@{v_name}"));
            local_types.insert(v_name.clone(), sql_t.clone());
            desc_refs.insert(
                rec.field_id.clone(),
                AncestorField {
                    sql_ref: format!("@{v_name}"),
                    sql_type: sql_t.clone(),
                    note: String::new(),
                    source_table: String::new(),
                    source_column: String::new(),
                },
            );
            if rec.is_param || v_name.starts_with("p_") {
                explicit_param_fids.insert(rec.field_id.clone());
                if !explicit_params.iter().any(|(n, _)| n == &v_name) {
                    explicit_params.push((v_name, sql_t));
                }
            }
        }
    }

    if let Some(rp) = capture_root_params.as_mut() {
        **rp = explicit_params.clone();
    }

    let resolve_exp = |exp_id: &str| -> String {
        let Some(syn) = exp_map.get(exp_id) else {
            return String::new();
        };
        resolve_expression(syn, &field_refs, gen_chain, main_globals, &exp_by_id, &exp_map)
    };

    // Resolve deferred link conditions
    for (j_idx, exp_id) in link_cond_exps {
        let cond_sql = resolve_exp(&exp_id);
        if !cond_sql.is_empty() {
            joins[j_idx].condition_expr = cond_sql;
        }
    }

    // Selected columns, Range WHEREs, Link Locate ONs, Main Locate comments
    let mut selected_cols: Vec<SelectedCol> = Vec::new();
    let mut col_by_fid: HashMap<String, SelectedCol> = HashMap::new();
    let mut where_conds: Vec<WhereCond> = Vec::new();
    let mut locate_conds: Vec<WhereCond> = Vec::new();

    let build_filter = |f: &RawFilterSpec| -> Option<(String, String, &'static str)> {
        let has_min = !f.min_exp.is_empty() && exp_map.contains_key(&f.min_exp);
        let has_max = !f.max_exp.is_empty() && exp_map.contains_key(&f.max_exp);
        if has_min && has_max {
            if f.min_exp == f.max_exp {
                let v = resolve_exp(&f.min_exp);
                return if v.is_empty() { None } else { Some((v, String::new(), "=")) };
            }
            let lo = resolve_exp(&f.min_exp);
            let hi = resolve_exp(&f.max_exp);
            return if lo.is_empty() || hi.is_empty() {
                None
            } else {
                Some((lo, hi, "BETWEEN"))
            };
        }
        if has_min {
            let v = resolve_exp(&f.min_exp);
            return if v.is_empty() { None } else { Some((v, String::new(), ">=")) };
        }
        if has_max {
            let v = resolve_exp(&f.max_exp);
            return if v.is_empty() { None } else { Some((v, String::new(), "<=")) };
        }
        None
    };

    for rec in &records {
        if rec.type_val != "R" {
            continue;
        }
        let (Some(ref tk), Ok(col_isn)) = (&rec.table_key, rec.col_val.parse::<i64>()) else {
            continue;
        };
        let col_name = ds.get_column_db_name(tk, col_isn);
        let alias = if !rec.real_var_name.is_empty() {
            sanitise_name(&rec.real_var_name)
        } else {
            ds.get_column_alias(tk, col_isn)
        };
        let init_expr = if !rec.ass_exp.is_empty() {
            resolve_exp(&rec.ass_exp)
        } else {
            String::new()
        };
        let scol = SelectedCol {
            table_alias: rec.table_alias.clone(),
            col_name: col_name.clone(),
            alias,
            init_expr,
        };
        col_by_fid.insert(rec.field_id.clone(), scol.clone());
        if rec.part_of_dataview {
            selected_cols.push(scol);
        }

        for filt in &rec.filters {
            let Some((lo, hi, op)) = build_filter(filt) else {
                continue;
            };
            if rec.join_index >= 0 {
                if filt.kind == "Range" {
                    where_conds.push(WhereCond {
                        table_alias: rec.table_alias.clone(),
                        col_name: col_name.clone(),
                        operator: op.to_string(),
                        value_expr: lo,
                        upper_expr: hi,
                        is_raw_expr: false,
                        lhs_expr: String::new(),
                    });
                } else {
                    joins[rec.join_index as usize].conditions.push(JoinCond {
                        target_col: col_name.clone(),
                        operator: op,
                        source_expr: lo,
                        upper_expr: hi,
                    });
                }
            } else {
                let wc = WhereCond {
                    table_alias: rec.table_alias.clone(),
                    col_name: col_name.clone(),
                    operator: op.to_string(),
                    value_expr: lo,
                    upper_expr: hi,
                    is_raw_expr: false,
                    lhs_expr: String::new(),
                };
                if filt.kind == "Locate" {
                    locate_conds.push(wc);
                } else {
                    where_conds.push(wc);
                }
            }
        }
    }

    // Link return code virtuals and computed virtual Ranges
    let probe_col_for = |j: &TableJoin| -> String {
        if let Some(c) = j.conditions.first() {
            return c.target_col.clone();
        }
        if let Some(sc) = col_by_fid.values().find(|c| c.table_alias == j.alias) {
            return sc.col_name.clone();
        }
        if let Some(t) = j.index_order.first() {
            return t.col_name.clone();
        }
        String::new()
    };

    let mut join_by_ret: HashMap<String, usize> = HashMap::new();
    let mut range_field_refs = field_refs.clone();
    for (idx, j) in joins.iter().enumerate() {
        if !j.return_field_id.is_empty() && j.return_field_id != "0" {
            join_by_ret.insert(j.return_field_id.clone(), idx);
            if j.is_sql_source && !j.is_write() && !explicit_param_fids.contains(&j.return_field_id)
            {
                let probe = probe_col_for(j);
                if !probe.is_empty() {
                    range_field_refs.insert(
                        j.return_field_id.clone(),
                        format!("([{}].[{probe}] IS NOT NULL)", j.alias),
                    );
                }
            }
        }
    }

    for rec in &records {
        if rec.type_val == "R" {
            continue;
        }
        let range_filters: Vec<&RawFilterSpec> =
            rec.filters.iter().filter(|f| f.kind == "Range").collect();
        if range_filters.is_empty() {
            continue;
        }
        if let Some(&j_idx) = join_by_ret.get(&rec.field_id) {
            let j = &joins[j_idx];
            if j.is_sql_source && !j.is_write() {
                let probe = probe_col_for(j);
                if !probe.is_empty() {
                    for rf in range_filters {
                        let Some((lo, hi, op)) = build_filter(rf) else {
                            continue;
                        };
                        if op == "=" && lo == "1" {
                            where_conds.push(WhereCond {
                                table_alias: j.alias.clone(),
                                col_name: probe.clone(),
                                operator: "IS NOT NULL".to_string(),
                                value_expr: format!("[{}].[{probe}] IS NOT NULL", j.alias),
                                upper_expr: String::new(),
                                is_raw_expr: true,
                                lhs_expr: String::new(),
                            });
                        } else if op == "=" && lo == "0" {
                            where_conds.push(WhereCond {
                                table_alias: j.alias.clone(),
                                col_name: probe.clone(),
                                operator: "IS NULL".to_string(),
                                value_expr: format!("[{}].[{probe}] IS NULL", j.alias),
                                upper_expr: String::new(),
                                is_raw_expr: true,
                                lhs_expr: String::new(),
                            });
                        } else {
                            where_conds.push(WhereCond {
                                table_alias: j.alias.clone(),
                                col_name: probe.clone(),
                                operator: op.to_string(),
                                value_expr: lo,
                                upper_expr: hi,
                                is_raw_expr: false,
                                lhs_expr: format!(
                                    "CASE WHEN [{}].[{probe}] IS NOT NULL THEN 1 ELSE 0 END",
                                    j.alias
                                ),
                            });
                        }
                    }
                    continue;
                }
            }
        }
        if !rec.ass_exp.is_empty() {
            if let Some(raw_syn) = exp_map.get(&rec.ass_exp) {
                let init_sql = simplify_link_return_predicates(&resolve_expression(
                    raw_syn,
                    &range_field_refs,
                    gen_chain,
                    main_globals,
                    &exp_by_id,
                    &exp_map,
                ))
                .trim()
                .to_string();
                if init_sql.is_empty() {
                    continue;
                }
                for rf in range_filters {
                    let Some((lo, hi, op)) = build_filter(rf) else {
                        continue;
                    };
                    if op == "=" && lo == "1" && looks_boolean_expr(&init_sql) {
                        let clean = strip_outer_double_parens(&init_sql);
                        let wrapped = if clean.starts_with('(')
                            && end_of_balanced_parens(&clean, 0) == clean.len()
                        {
                            clean
                        } else {
                            format!("({clean})")
                        };
                        where_conds.push(WhereCond {
                            table_alias: String::new(),
                            col_name: String::new(),
                            operator: "EXPR".to_string(),
                            value_expr: wrapped,
                            upper_expr: String::new(),
                            is_raw_expr: true,
                            lhs_expr: String::new(),
                        });
                    } else if op == "=" && lo == "0" && looks_boolean_expr(&init_sql) {
                        let neg = negate_simple_is_not_null(&init_sql)
                            .unwrap_or_else(|| format!("NOT ({init_sql})"));
                        where_conds.push(WhereCond {
                            table_alias: String::new(),
                            col_name: String::new(),
                            operator: "EXPR".to_string(),
                            value_expr: neg,
                            upper_expr: String::new(),
                            is_raw_expr: true,
                            lhs_expr: String::new(),
                        });
                    } else {
                        where_conds.push(WhereCond {
                            table_alias: String::new(),
                            col_name: String::new(),
                            operator: op.to_string(),
                            value_expr: lo,
                            upper_expr: hi,
                            is_raw_expr: false,
                            lhs_expr: format!("({init_sql})"),
                        });
                    }
                }
            }
        }
    }

    // Collect active Update operations from Record/Task units (respecting disabled blocks)
    let mut assignments: Vec<Assignment> = Vec::new();
    for lu in &task.logic_units {
        if lu.disabled || lu.always_false {
            continue;
        }
        if !lu.level.is_empty() && lu.level != "R" && lu.level != "T" {
            continue;
        }
        let mut block_skips: Vec<bool> = Vec::new();
        for op in &lu.ops {
            match op {
                RawLogicOp::Block {
                    disabled,
                    always_false,
                    is_else,
                } => {
                    let skip_here = *disabled || *always_false;
                    if *is_else {
                        if let Some(top) = block_skips.last_mut() {
                            *top = skip_here;
                        }
                    } else {
                        block_skips.push(skip_here);
                    }
                }
                RawLogicOp::EndBlock => {
                    block_skips.pop();
                }
                RawLogicOp::Update(upd) if !block_skips.iter().any(|&s| s) => {
                    if upd.disabled || upd.always_false || upd.has_parent {
                        continue;
                    }
                    let Some(col) = col_by_fid.get(&upd.field_id) else {
                        continue;
                    };
                    let expr = resolve_exp(&upd.with_value);
                    if expr.is_empty() {
                        continue;
                    }
                    let cond_expr = if !upd.cond_exp.is_empty() {
                        resolve_exp(&upd.cond_exp)
                    } else {
                        String::new()
                    };
                    assignments.push(Assignment {
                        table_alias: col.table_alias.clone(),
                        col_name: col.col_name.clone(),
                        expr,
                        incremental: upd.incremental,
                        cond_expr,
                    });
                }
                _ => {}
            }
        }
    }

    // Collect active external program calls + argument bindings
    for lu in &task.logic_units {
        if lu.disabled || lu.always_false {
            continue;
        }
        let mut block_skips: Vec<bool> = Vec::new();
        for op in &lu.ops {
            match op {
                RawLogicOp::Block {
                    disabled,
                    always_false,
                    is_else,
                } => {
                    let skip_here = *disabled || *always_false;
                    if *is_else {
                        if let Some(top) = block_skips.last_mut() {
                            *top = skip_here;
                        }
                    } else {
                        block_skips.push(skip_here);
                    }
                }
                RawLogicOp::EndBlock => {
                    block_skips.pop();
                }
                RawLogicOp::Call(call) if !block_skips.iter().any(|&s| s) => {
                    if call.disabled || call.always_false {
                        continue;
                    }
                    let is_prog_call = !call.is_invoke
                        && call.op_type == "P"
                        && (call.target_comp.is_empty() || call.target_comp == "-1")
                        && call.target_prog_id.is_some();
                    let is_by_name = call.is_invoke
                        && call.op_type == "B"
                        && (!call.public_name.is_empty() || !call.public_name_exp.is_empty());
                    if !is_prog_call && !is_by_name {
                        continue;
                    }

                    let mut args_out = Vec::new();
                    for (idx, a) in call.args.iter().enumerate() {
                        let (caller_expr, src_tbl, src_col) = if a.skip {
                            ("(skipped)".to_string(), String::new(), String::new())
                        } else if !a.variable.is_empty() {
                            let pgen = if a.parent.is_empty() { "0" } else { &a.parent };
                            let expr_s = resolve_field_ref_str(
                                pgen,
                                &a.variable,
                                &field_refs,
                                gen_chain,
                                main_globals,
                            );
                            let (st, sc) = resolve_field_source(pgen, &a.variable, &real_sources, gen_chain);
                            (expr_s, st, sc)
                        } else if !a.exp_pos.is_empty() {
                            let raw_opt = exp_map.get(&a.exp_pos).cloned();
                            let expr_s = resolve_exp(&a.exp_pos);
                            let (st, sc) = raw_opt
                                .as_deref()
                                .and_then(single_field_ref_parts)
                                .map(|(d, fid)| resolve_field_source(&d, &fid, &real_sources, gen_chain))
                                .unwrap_or_default();
                            (expr_s, st, sc)
                        } else {
                            (String::new(), String::new(), String::new())
                        };
                        args_out.push(ResolvedCallArg {
                            arg_index: idx + 1,
                            caller_expr,
                            source_table: src_tbl,
                            source_column: src_col,
                        });
                    }

                    if is_prog_call {
                        resolved_calls.push(ResolvedProgCallArgs {
                            target_program_id: call.target_prog_id,
                            public_name_lower: None,
                            task_path: task_path.clone(),
                            call_kind: "call_prog".to_string(),
                            args: args_out,
                        });
                    } else {
                        let pub_name = if !call.public_name.is_empty() {
                            Some(call.public_name.to_ascii_lowercase())
                        } else {
                            exp_map
                                .get(&call.public_name_exp)
                                .and_then(|s| single_quoted_literal(s))
                                .map(|s| s.to_ascii_lowercase())
                        };
                        if let Some(pn) = pub_name {
                            resolved_calls.push(ResolvedProgCallArgs {
                                target_program_id: None,
                                public_name_lower: Some(pn),
                                task_path: task_path.clone(),
                                call_kind: "call_by_name".to_string(),
                                args: args_out,
                            });
                        }
                    }
                }
                _ => {}
            }
        }
    }

    // CallProg('{id,-1}'PROG, ...) expressions
    for (_, raw_syn) in &task.expressions {
        for caps in call_prog_re().captures_iter(raw_syn) {
            let Ok(target_pid) = caps[1].parse::<i64>() else {
                continue;
            };
            let full_match = caps.get(0).unwrap();
            let raw_args = parse_call_prog_args(raw_syn, full_match.end());
            let mut args_out = Vec::new();
            for (idx, ra) in raw_args.iter().enumerate() {
                let expr_s = resolve_expression(
                    ra,
                    &field_refs,
                    gen_chain,
                    main_globals,
                    &exp_by_id,
                    &exp_map,
                );
                let (st, sc) = single_field_ref_parts(ra)
                    .map(|(d, fid)| resolve_field_source(&d, &fid, &real_sources, gen_chain))
                    .unwrap_or_default();
                args_out.push(ResolvedCallArg {
                    arg_index: idx + 1,
                    caller_expr: expr_s,
                    source_table: st,
                    source_column: sc,
                });
            }
            resolved_calls.push(ResolvedProgCallArgs {
                target_program_id: Some(target_pid),
                public_name_lower: None,
                task_path: task_path.clone(),
                call_kind: "call_prog_expr".to_string(),
                args: args_out,
            });
        }
    }

    // Task-level Range, MAGIC_SQL, and SQL_WHERE_U
    let task_range_sql = if !task.task_range_exp.is_empty() {
        if let Some(raw_syn) = exp_map.get(&task.task_range_exp) {
            let s = simplify_link_return_predicates(&resolve_expression(
                raw_syn,
                &range_field_refs,
                gen_chain,
                main_globals,
                &exp_by_id,
                &exp_map,
            ))
            .trim()
            .to_string();
            match s.as_str() {
                "" | "1" => String::new(),
                "0" => "1 = 0".to_string(),
                _ if looks_boolean_expr(&s) => s,
                _ => format!("({s}) = 1"),
            }
        } else {
            String::new()
        }
    } else {
        String::new()
    };

    let magic_sql_where = if !task.magic_sql_exp.is_empty() {
        if let Some(raw_syn) = exp_map.get(&task.magic_sql_exp) {
            let s = simplify_link_return_predicates(&resolve_expression(
                raw_syn,
                &range_field_refs,
                gen_chain,
                main_globals,
                &exp_by_id,
                &exp_map,
            ))
            .trim()
            .to_string();
            if s.is_empty() {
                String::new()
            } else if looks_boolean_expr(&s) {
                s
            } else {
                format!("({s}) = 1")
            }
        } else {
            String::new()
        }
    } else {
        String::new()
    };

    let sql_where_clause = {
        let mut buf = String::new();
        for tok in &task.sql_where_tokens {
            let parent = if tok.parent.is_empty() { "0" } else { &tok.parent };
            match tok.code.as_str() {
                "1" => {
                    if tok.var_isn.is_empty() {
                        buf.push_str("/* missing variable */");
                    } else {
                        buf.push_str(&resolve_field_ref_str(
                            parent,
                            &tok.var_isn,
                            &field_refs,
                            gen_chain,
                            main_globals,
                        ));
                    }
                }
                "2" => {
                    if tok.var_isn.is_empty() {
                        buf.push_str("/* missing column */");
                    } else if parent == "0" {
                        if let Some(col) = col_by_fid.get(&tok.var_isn) {
                            buf.push_str(&format!("[{}].[{}]", col.table_alias, col.col_name));
                        } else if let Some(r) = field_refs.get(&tok.var_isn) {
                            buf.push_str(r);
                        } else {
                            buf.push_str(&format!("/* field {} */", tok.var_isn));
                        }
                    } else {
                        buf.push_str(&resolve_field_ref_str(
                            parent,
                            &tok.var_isn,
                            &field_refs,
                            gen_chain,
                            main_globals,
                        ));
                    }
                }
                "3" => buf.push_str(&tok.str_u),
                _ => {}
            }
        }
        buf.trim().to_string()
    };

    // Build ORDER BY
    let order_by: Vec<OrderByTerm> = {
        let mut sort_terms = Vec::new();
        for seg in &task.sort_segs {
            // Gene - Dec 26, 2026: Prefer exact FieldID lookup before falling back to 1-based record ordinal
            let col_opt = col_by_fid.get(&seg.field).or_else(|| {
                seg.field.parse::<usize>().ok().and_then(|pos| {
                    if pos >= 1 && pos <= records.len() {
                        col_by_fid.get(&records[pos - 1].field_id)
                    } else {
                        None
                    }
                })
            });
            if let Some(col) = col_opt {
                sort_terms.push(OrderByTerm {
                    table_name: col.table_alias.clone(),
                    col_name: col.col_name.clone(),
                    descending: seg.descending,
                });
            }
        }
        if !sort_terms.is_empty() {
            sort_terms
        } else if let Some(ref tk) = task.main_table_key {
            let idx_id = if !dv_idx_attr.is_empty() {
                dv_idx_attr.as_str()
            } else {
                task.info_key_col.as_str()
            };
            let desc_flip = match task.range_direction.as_deref() {
                Some(d) => d == "D",
                None => task.locate_direction.as_deref() == Some("D"),
            };
            ds.get_index_order(tk, idx_id)
                .into_iter()
                .map(|(col_name, d)| OrderByTerm {
                    table_name: main_table_alias.clone(),
                    col_name,
                    descending: if desc_flip { !d } else { d },
                })
                .collect()
        } else {
            Vec::new()
        }
    };

    // Determine external unresolved tables
    let mut external_tables: Vec<String> = Vec::new();
    let mut seen_ext: HashSet<String> = HashSet::new();
    if let Some(ref tk) = task.main_table_key {
        if tk.is_external() && !ds.has_table_schema(tk) {
            let name = ds.get_table_name(tk);
            if seen_ext.insert(name.clone()) {
                external_tables.push(name);
            }
        }
    }
    for j in &joins {
        if let Some(ref tk) = j.target_table_key {
            if tk.is_external() && !ds.has_table_schema(tk) {
                if seen_ext.insert(j.target_table_name.clone()) {
                    external_tables.push(j.target_table_name.clone());
                }
            }
        }
    }

    let is_direct_sql = task.direct_sql.is_some();
    let main_source_is_sql = is_direct_sql
        || task
            .main_table_key
            .as_ref()
            .map(|k| ds.is_sql_table(k))
            .unwrap_or(true);
    let data_source = if let Some(ref dsql) = task.direct_sql {
        dsql.db.clone()
    } else {
        task.main_table_key
            .as_ref()
            .map(|k| ds.get_data_source(k))
            .unwrap_or_default()
    };
    let has_data_source = is_direct_sql || task.main_table_key.is_some() || !joins.is_empty();

    // Build SQL text (task body without global DECLARE block)
    let task_label = if hierarchy_path.is_empty() {
        format!("#{program_id}")
    } else {
        format!("#{program_id}.{hierarchy_path}")
    };
    let kind_label = if level > 0 { "child task" } else { "main task" };
    let mut sql = String::new();
    sql.push_str("-- ----------------------------------------------------------------------------\n");
    sql.push_str(&format!("-- Task {task_label}: {task_desc}\n"));
    sql.push_str(&format!(
        "--   {kind_label}, ISN {}{}, level {level}\n",
        task.task_isn,
        if task.task_id.is_empty() {
            String::new()
        } else {
            format!(", program ID {}", task.task_id)
        }
    ));
    sql.push_str("-- ----------------------------------------------------------------------------\n");

    let mut direct_sql_args: Vec<OutDirectSqlArg> = Vec::new();
    let task_kind: String;

    if let Some(ref dsql) = task.direct_sql {
        task_kind = "direct_sql".to_string();
        sql.push_str("-- Direct SQL Query\n");
        let res_part = if !dsql.restab.is_empty() && dsql.restab != dsql.db {
            format!(" | Result Database: {}", dsql.restab)
        } else {
            String::new()
        };
        sql.push_str(&format!("-- Database: {}{res_part}\n", dsql.db));
        sql.push_str(&format!(
            "-- Input Arguments: {} | Output Arguments: {}\n",
            dsql.in_args.len(),
            dsql.out_args.len()
        ));
        if !dsql.in_args.is_empty() {
            sql.push_str("-- SQL Arguments:\n");
            for (i, a) in dsql.in_args.iter().enumerate() {
                let idx = i + 1;
                let expr_s = if !a.exp.is_empty() && exp_map.contains_key(&a.exp) {
                    resolve_exp(&a.exp)
                } else if !a.variable.is_empty() {
                    let p = if a.parent.is_empty() { "0" } else { &a.parent };
                    if p != "0" {
                        resolve_field_ref_str(p, &a.variable, &field_refs, gen_chain, main_globals)
                    } else if let Some(exact) = field_refs.get(&a.variable) {
                        // Gene - Dec 26, 2026: Prefer exact FieldID match before 1-based ordinal fallback on Direct SQL INARG
                        exact.clone()
                    } else if let Some(pos) = a.variable.parse::<usize>().ok().filter(|&n| n >= 1 && n <= records.len()) {
                        field_refs
                            .get(&records[pos - 1].field_id)
                            .cloned()
                            .unwrap_or_else(|| {
                                resolve_field_ref_str("0", &a.variable, &field_refs, gen_chain, main_globals)
                            })
                    } else if let Some(vn) = var_by_pos.get(&a.variable) {
                        format!("@{vn}")
                    } else {
                        resolve_field_ref_str("0", &a.variable, &field_refs, gen_chain, main_globals)
                    }
                } else {
                    String::new()
                };
                if !expr_s.is_empty() {
                    sql.push_str(&format!("--   :{idx} = {expr_s}\n"));
                } else {
                    sql.push_str(&format!("--   :{idx}\n"));
                }
                direct_sql_args.push(OutDirectSqlArg {
                    index: idx,
                    expression: expr_s,
                });
            }
        }
        sql.push('\n');
        let stmt = dsql.stmt.trim();
        if !stmt.is_empty() {
            sql.push_str(stmt);
            if !stmt.ends_with(';') {
                sql.push(';');
            }
            sql.push('\n');
        } else {
            sql.push_str("-- (Empty SQL statement)\n");
        }
        if !joins.is_empty() {
            sql.push_str("\n-- ----------------------------------------------------------------------------\n");
            sql.push_str("-- Secondary Link Queries for this Direct SQL task's record cycle\n");
            sql.push_str("-- ----------------------------------------------------------------------------\n");
            for j in &joins {
                let target = &j.target_table_name;
                let qual = if target.contains('.') { &j.alias } else { target };
                let from_c = if target.contains('.') {
                    format!("{} AS [{qual}]", quote_table_name(target))
                } else {
                    quote_table_name(target)
                };
                sql.push_str(&format!(
                    "-- {} on {}\n",
                    if j.mode == "R" { "Link Query" } else { "Link" },
                    quote_table_name(target)
                ));
                let cols: Vec<&SelectedCol> = selected_cols
                    .iter()
                    .filter(|c| c.table_alias == j.alias)
                    .collect();
                if !cols.is_empty() {
                    sql.push_str("SELECT\n");
                    for (ci, c) in cols.iter().enumerate() {
                        let cq = if target.contains('.') { qual } else { &c.table_alias };
                        let comma = if ci + 1 == cols.len() { "" } else { "," };
                        sql.push_str(&format!("    [{cq}].[{}] AS [{}]{comma}\n", c.col_name, c.alias));
                    }
                    sql.push_str(&format!("FROM {from_c} WITH (NOLOCK)\n"));
                    for (ci, jc) in j.conditions.iter().enumerate() {
                        let pref = if ci == 0 { "WHERE " } else { "  AND " };
                        sql.push_str(&format!(
                            "{pref}{}\n",
                            render_condition(
                                &format!("[{qual}].[{}]", jc.target_col),
                                jc.operator,
                                &jc.source_expr,
                                &jc.upper_expr
                            )
                        ));
                    }
                    sql.push_str(";\n");
                }
            }
        }
    } else if !has_data_source {
        task_kind = "logic_only".to_string();
        sql.push_str("-- This task has no data source; it is pure logic and produces no SQL.\n");
    } else {
        if !external_tables.is_empty() {
            sql.push_str(&format!(
                "-- Uses tables from another uniPaaS component: {}.\n",
                external_tables.join(", ")
            ));
            sql.push_str(
                "-- Comps.xml names them but carries no column definitions, so their columns appear as Col_<n>.\n",
            );
        }
        if !main_source_is_sql {
            task_kind = "non_sql".to_string();
            sql.push_str(&format!(
                "-- Main source is on the \"{data_source}\" connection, which is not a SQL database.\n"
            ));
            sql.push_str("-- No query generated.\n");
        } else if main_table_name.is_empty()
            && joins.first().is_some_and(|j| j.is_write())
        {
            // Gene - Dec 26, 2026: Emit all Link Create/Write joins when a task has no Main Source instead of dropping joins[1..]
            let write_joins: Vec<&TableJoin> = joins.iter().filter(|j| j.is_write()).collect();
            let first = write_joins[0];
            task_kind = if first.mode == "A" || first.mode == "C" {
                "insert".to_string()
            } else {
                "upsert".to_string()
            };
            for (wj_idx, wj) in write_joins.iter().enumerate() {
                if wj_idx > 0 {
                    sql.push('\n');
                }
                if wj.mode == "A" || wj.mode == "C" {
                    write_insert_sql(&mut sql, wj, &selected_cols, &assignments);
                } else {
                    write_upsert_sql(&mut sql, wj, &selected_cols, &assignments);
                }
            }
        } else {
            task_kind = "select".to_string();
            write_select_sql(
                &mut sql,
                &main_table_name,
                &main_table_alias,
                &joins,
                &selected_cols,
                &where_conds,
                &locate_conds,
                &task_range_sql,
                &magic_sql_where,
                &sql_where_clause,
                &order_by,
                &assignments,
            );
        }
    }

    // Collect parameters used in this task (plus root explicit params for caller mapping)
    let mut params_out: Vec<OutTaskParam> = Vec::new();
    let mut seen_params: HashSet<String> = HashSet::new();
    if level == 0 {
        for (idx, (pname, ptype)) in explicit_params.iter().enumerate() {
            if seen_params.insert(pname.clone()) {
                params_out.push(OutTaskParam {
                    name: pname.clone(),
                    sql_type: ptype.clone(),
                    is_parameter: true,
                    source_note: String::new(),
                    ordinal: idx + 1,
                });
            }
        }
    }

    let mut scan_blob = sql.clone();
    for da in &direct_sql_args {
        scan_blob.push(' ');
        scan_blob.push_str(&da.expression);
    }
    for pname in collect_referenced_params(&scan_blob) {
        if !seen_params.insert(pname.clone()) {
            continue;
        }
        let sql_t = local_types
            .get(&pname)
            .cloned()
            .unwrap_or_else(|| "NVARCHAR(255)".to_string());
        let note = local_notes.get(&pname).cloned().unwrap_or_default();
        params_out.push(OutTaskParam {
            name: pname,
            sql_type: sql_t,
            is_parameter: true,
            source_note: note,
            ordinal: 0,
        });
    }

    *sort_order += 1;
    let display_main_table = if !main_table_name.is_empty() {
        main_table_name.clone()
    } else if let Some(j) = joins.first() {
        j.target_table_name.clone()
    } else {
        String::new()
    };

    out_tasks.push(OutProgramTask {
        program_id,
        task_isn: task.task_isn,
        level,
        sort_order: *sort_order,
        hierarchy_path: hierarchy_path.to_string(),
        task_path,
        description: task_desc,
        main_table: display_main_table,
        data_source,
        initial_mode: task.initial_mode.clone(),
        task_kind,
        has_data_source,
        is_direct_sql,
        is_unused: task_unused,
        sql_text: sql.trim_end().to_string(),
        params: params_out,
        direct_sql_args,
    });

    // Push ancestor frame for children
    let mut added_types: Vec<(String, Option<String>)> = Vec::new();
    let mut added_notes: Vec<(String, Option<String>)> = Vec::new();
    for af in desc_refs.values() {
        if let Some(name) = af.sql_ref.strip_prefix('@') {
            let prev_t = type_by_name.insert(name.to_string(), af.sql_type.clone());
            added_types.push((name.to_string(), prev_t));
            if !af.note.is_empty() {
                let prev_n = note_by_name.insert(name.to_string(), af.note.clone());
                added_notes.push((name.to_string(), prev_n));
            }
        }
    }
    gen_chain.insert(0, desc_refs);

    for (c_idx, child) in task.subtasks.iter().enumerate() {
        let child_path = if hierarchy_path.is_empty() {
            format!("{}", c_idx + 1)
        } else {
            format!("{hierarchy_path}.{}", c_idx + 1)
        };
        walk_sql_task(
            program_id,
            child,
            level + 1,
            &child_path,
            path_parts,
            task_unused,
            include_unused,
            ds,
            models,
            main_globals,
            gen_chain,
            type_by_name,
            note_by_name,
            parent_ref_sources,
            sort_order,
            out_tasks,
            None,
            resolved_calls,
        );
    }

    gen_chain.remove(0);
    for (k, prev) in added_types.into_iter().rev() {
        if let Some(v) = prev {
            type_by_name.insert(k, v);
        } else {
            type_by_name.remove(&k);
        }
    }
    for (k, prev) in added_notes.into_iter().rev() {
        if let Some(v) = prev {
            note_by_name.insert(k, v);
        } else {
            note_by_name.remove(&k);
        }
    }
    path_parts.pop();
}

// ---------------------------------------------------------------------------
// Statement emitters
// ---------------------------------------------------------------------------

fn upsert_kv(map: &mut Vec<(String, String)>, k: String, v: String) {
    if let Some(entry) = map.iter_mut().find(|(ek, _)| ek == &k) {
        entry.1 = v;
    } else {
        map.push((k, v));
    }
}

fn write_insert_sql(
    sql: &mut String,
    join: &TableJoin,
    cols: &[SelectedCol],
    assignments: &[Assignment],
) {
    let target = &join.target_table_name;
    let quoted = quote_table_name(target);
    let qual = if target.contains('.') { &join.alias } else { target };
    let from_c = if target.contains('.') {
        format!("{quoted} AS [{qual}]")
    } else {
        quoted.clone()
    };
    sql.push_str(&format!("-- Link Create into {quoted}\n"));

    let mut values: Vec<(String, String)> = Vec::new();
    for c in cols.iter().filter(|c| c.table_alias == join.alias) {
        if !c.init_expr.is_empty() {
            upsert_kv(&mut values, c.col_name.clone(), c.init_expr.clone());
        }
    }
    for a in assignments.iter().filter(|a| a.table_alias == join.alias) {
        if !a.cond_expr.is_empty() {
            let cond_sql = if looks_boolean_expr(&a.cond_expr) {
                a.cond_expr.clone()
            } else {
                format!("({}) = 1", a.cond_expr)
            };
            let fallback = values
                .iter()
                .find(|(ek, _)| ek == &a.col_name)
                .map(|(_, ev)| ev.clone())
                .unwrap_or_else(|| "NULL".to_string());
            upsert_kv(
                &mut values,
                a.col_name.clone(),
                format!("CASE WHEN {} THEN {} ELSE {} END", cond_sql, a.expr, fallback),
            );
        } else {
            upsert_kv(&mut values, a.col_name.clone(), a.expr.clone());
        }
    }
    for jc in &join.conditions {
        if jc.operator == "=" && !values.iter().any(|(ek, _)| ek == &jc.target_col) {
            values.push((jc.target_col.clone(), jc.source_expr.clone()));
        }
    }

    if values.is_empty() {
        sql.push_str("-- No column values were assigned in this link.\n");
        return;
    }

    let guarded = !join.conditions.is_empty();
    if guarded {
        sql.push_str(&format!("IF NOT EXISTS (\n    SELECT 1 FROM {from_c} WITH (NOLOCK)\n"));
        for (i, jc) in join.conditions.iter().enumerate() {
            let pref = if i == 0 { "    WHERE " } else { "      AND " };
            sql.push_str(&format!(
                "{pref}{}\n",
                render_condition(
                    &format!("[{qual}].[{}]", jc.target_col),
                    jc.operator,
                    &jc.source_expr,
                    &jc.upper_expr
                )
            ));
        }
        sql.push_str(")\nBEGIN\n");
    }
    let indent = if guarded { "    " } else { "" };
    sql.push_str(&format!("{indent}INSERT INTO {quoted} (\n"));
    for (i, (k, _)) in values.iter().enumerate() {
        let comma = if i + 1 == values.len() { "" } else { "," };
        sql.push_str(&format!("{indent}    [{k}]{comma}\n"));
    }
    sql.push_str(&format!("{indent}) VALUES (\n"));
    for (i, (_, v)) in values.iter().enumerate() {
        let comma = if i + 1 == values.len() { "" } else { "," };
        sql.push_str(&format!("{indent}    {v}{comma}\n"));
    }
    sql.push_str(&format!("{indent});\n"));
    if guarded {
        sql.push_str("END;\n");
    }
}

fn write_upsert_sql(
    sql: &mut String,
    join: &TableJoin,
    cols: &[SelectedCol],
    assignments: &[Assignment],
) {
    let target = &join.target_table_name;
    let quoted = quote_table_name(target);
    let qual = if target.contains('.') { &join.alias } else { target };
    let from_c = if target.contains('.') {
        format!("{quoted} AS [{qual}]")
    } else {
        quoted.clone()
    };

    let mut set_exprs: Vec<(String, String)> = Vec::new();
    for a in assignments.iter().filter(|a| a.table_alias == join.alias) {
        let rhs = if a.incremental {
            format!("[{qual}].[{}] + {}", a.col_name, a.expr)
        } else {
            a.expr.clone()
        };
        if !a.cond_expr.is_empty() {
            let cond_sql = if looks_boolean_expr(&a.cond_expr) {
                a.cond_expr.clone()
            } else {
                format!("({}) = 1", a.cond_expr)
            };
            let fallback = set_exprs
                .iter()
                .find(|(ek, _)| ek == &a.col_name)
                .map(|(_, ev)| ev.clone())
                .unwrap_or_else(|| format!("[{qual}].[{}]", a.col_name));
            upsert_kv(
                &mut set_exprs,
                a.col_name.clone(),
                format!("CASE WHEN {} THEN {} ELSE {} END", cond_sql, rhs, fallback),
            );
        } else {
            upsert_kv(&mut set_exprs, a.col_name.clone(), rhs);
        }
    }

    let mut ins_vals: Vec<(String, String)> = Vec::new();
    for c in cols.iter().filter(|c| c.table_alias == join.alias) {
        if !c.init_expr.is_empty() {
            upsert_kv(&mut ins_vals, c.col_name.clone(), c.init_expr.clone());
        }
    }
    for a in assignments.iter().filter(|a| a.table_alias == join.alias) {
        if !a.cond_expr.is_empty() {
            let cond_sql = if looks_boolean_expr(&a.cond_expr) {
                a.cond_expr.clone()
            } else {
                format!("({}) = 1", a.cond_expr)
            };
            let fallback = ins_vals
                .iter()
                .find(|(ek, _)| ek == &a.col_name)
                .map(|(_, ev)| ev.clone())
                .unwrap_or_else(|| "NULL".to_string());
            upsert_kv(
                &mut ins_vals,
                a.col_name.clone(),
                format!("CASE WHEN {} THEN {} ELSE {} END", cond_sql, a.expr, fallback),
            );
        } else {
            upsert_kv(&mut ins_vals, a.col_name.clone(), a.expr.clone());
        }
    }
    for jc in &join.conditions {
        if jc.operator == "=" && !ins_vals.iter().any(|(ek, _)| ek == &jc.target_col) {
            ins_vals.push((jc.target_col.clone(), jc.source_expr.clone()));
        }
    }

    sql.push_str(&format!("-- Link Write into {quoted}\n"));
    if set_exprs.is_empty() && ins_vals.is_empty() {
        sql.push_str("-- The task locates a record here but assigns no columns to it.\n");
        if !join.conditions.is_empty() {
            sql.push_str("-- Located by:\n");
            for jc in &join.conditions {
                sql.push_str(&format!(
                    "--   {}\n",
                    render_condition(
                        &format!("[{qual}].[{}]", jc.target_col),
                        jc.operator,
                        &jc.source_expr,
                        &jc.upper_expr
                    )
                ));
            }
        }
        return;
    }

    let write_update = |buf: &mut String, indent: &str| {
        if target.contains('.') {
            buf.push_str(&format!("{indent}UPDATE [{qual}]\n"));
        } else {
            buf.push_str(&format!("{indent}UPDATE {quoted}\n"));
        }
        for (i, (k, v)) in set_exprs.iter().enumerate() {
            let pref = if i == 0 { "   SET " } else { "     , " };
            buf.push_str(&format!("{indent}{pref}[{k}] = {v}\n"));
        }
        if target.contains('.') {
            buf.push_str(&format!("{indent}  FROM {from_c}\n"));
        }
        for (i, jc) in join.conditions.iter().enumerate() {
            let pref = if i == 0 { " WHERE " } else { "   AND " };
            buf.push_str(&format!(
                "{indent}{pref}{}\n",
                render_condition(
                    &format!("[{qual}].[{}]", jc.target_col),
                    jc.operator,
                    &jc.source_expr,
                    &jc.upper_expr
                )
            ));
        }
        buf.push_str(&format!("{indent};\n"));
    };

    let write_insert = |buf: &mut String, indent: &str| {
        buf.push_str(&format!("{indent}INSERT INTO {quoted} (\n"));
        for (i, (k, _)) in ins_vals.iter().enumerate() {
            let comma = if i + 1 == ins_vals.len() { "" } else { "," };
            buf.push_str(&format!("{indent}    [{k}]{comma}\n"));
        }
        buf.push_str(&format!("{indent}) VALUES (\n"));
        for (i, (_, v)) in ins_vals.iter().enumerate() {
            let comma = if i + 1 == ins_vals.len() { "" } else { "," };
            buf.push_str(&format!("{indent}    {v}{comma}\n"));
        }
        buf.push_str(&format!("{indent});\n"));
    };

    if !join.conditions.is_empty() && !set_exprs.is_empty() && !ins_vals.is_empty() {
        sql.push_str(&format!("IF EXISTS (\n    SELECT 1 FROM {from_c} WITH (NOLOCK)\n"));
        for (i, jc) in join.conditions.iter().enumerate() {
            let pref = if i == 0 { "    WHERE " } else { "      AND " };
            sql.push_str(&format!(
                "{pref}{}\n",
                render_condition(
                    &format!("[{qual}].[{}]", jc.target_col),
                    jc.operator,
                    &jc.source_expr,
                    &jc.upper_expr
                )
            ));
        }
        sql.push_str(")\nBEGIN\n");
        write_update(sql, "    ");
        sql.push_str("END\nELSE\nBEGIN\n");
        write_insert(sql, "    ");
        sql.push_str("END;\n");
    } else if !join.conditions.is_empty() && set_exprs.is_empty() && !ins_vals.is_empty() {
        sql.push_str(&format!("IF NOT EXISTS (\n    SELECT 1 FROM {from_c} WITH (NOLOCK)\n"));
        for (i, jc) in join.conditions.iter().enumerate() {
            let pref = if i == 0 { "    WHERE " } else { "      AND " };
            sql.push_str(&format!(
                "{pref}{}\n",
                render_condition(
                    &format!("[{qual}].[{}]", jc.target_col),
                    jc.operator,
                    &jc.source_expr,
                    &jc.upper_expr
                )
            ));
        }
        sql.push_str(")\nBEGIN\n");
        write_insert(sql, "    ");
        sql.push_str("END;\n");
    } else if !set_exprs.is_empty() {
        write_update(sql, "");
    } else {
        write_insert(sql, "");
    }
}

#[allow(clippy::too_many_arguments)]
fn write_select_sql(
    sql: &mut String,
    main_table_name: &str,
    main_table_alias: &str,
    joins_raw: &[TableJoin],
    selected_cols: &[SelectedCol],
    where_raw: &[WhereCond],
    locate_conds: &[WhereCond],
    task_range_sql: &str,
    magic_sql_where: &str,
    sql_where_clause: &str,
    order_by: &[OrderByTerm],
    assignments: &[Assignment],
) {
    let mut from_table = main_table_name.to_string();
    let mut from_alias = main_table_alias.to_string();
    let mut joins = joins_raw.to_vec();
    let mut wheres = where_raw.to_vec();

    if (from_table.is_empty() || from_table == "UnknownTable") && !joins.is_empty() {
        let promoted = joins.remove(0);
        from_table = promoted.target_table_name.clone();
        from_alias = promoted.alias.clone();
        for jc in promoted.conditions {
            wheres.push(WhereCond {
                table_alias: promoted.alias.clone(),
                col_name: jc.target_col,
                operator: jc.operator.to_string(),
                value_expr: jc.source_expr,
                upper_expr: jc.upper_expr,
                is_raw_expr: false,
                lhs_expr: String::new(),
            });
        }
    }

    let mut write_links = Vec::new();
    let mut non_sql_links = Vec::new();
    let mut active_joins = Vec::new();
    for j in joins {
        if j.is_write() {
            write_links.push(j);
        } else if !j.is_sql_source {
            non_sql_links.push(j);
        } else {
            active_joins.push(j);
        }
    }

    let mut in_scope: HashSet<String> = HashSet::new();
    if !from_alias.is_empty() {
        in_scope.insert(from_alias.clone());
    }
    for j in &active_joins {
        in_scope.insert(j.alias.clone());
    }

    // Deduplicate selected columns
    let mut seen_cols = HashSet::new();
    let mut cols: Vec<&SelectedCol> = Vec::new();
    for c in selected_cols {
        if in_scope.contains(&c.table_alias)
            && seen_cols.insert(format!("{}.{}", c.table_alias, c.col_name))
        {
            cols.push(c);
        }
    }

    sql.push_str("SELECT\n");
    if cols.is_empty() {
        sql.push_str("    *\n");
    } else {
        let mut used_aliases = HashSet::new();
        for (i, c) in cols.iter().enumerate() {
            let base = if !c.alias.is_empty() { &c.alias } else { &c.col_name };
            let out_alias = unique_alias(base, &c.table_alias, &mut used_aliases);
            let comma = if i + 1 == cols.len() { "" } else { "," };
            sql.push_str(&format!(
                "    [{}].[{}] AS [{out_alias}]{comma}\n",
                c.table_alias, c.col_name
            ));
        }
    }

    if !from_table.is_empty() && from_table != "UnknownTable" {
        let alias_c = if from_alias != from_table && !from_alias.is_empty() {
            format!(" AS [{from_alias}]")
        } else {
            String::new()
        };
        sql.push_str(&format!(
            "FROM {}{alias_c} WITH (NOLOCK)\n",
            quote_table_name(&from_table)
        ));
    }

    let mut outer_aliases = HashSet::new();
    if !from_alias.is_empty() {
        outer_aliases.insert(from_alias.clone());
    }

    for j in &active_joins {
        if j.needs_top_one_apply() {
            let reason = if j.conditions.is_empty() {
                format!(
                    "unconditioned, so uniPaaS reads the first record of index \"{}\"",
                    j.index_id
                )
            } else {
                format!("index \"{}\" does not identify a single row", j.index_id)
            };
            let short_name = j
                .target_table_name
                .split('.')
                .next_back()
                .unwrap_or(&j.target_table_name);
            let needs_inner = outer_aliases.contains(&j.target_table_name)
                || outer_aliases.contains(short_name)
                || j.target_table_name.contains('.');
            let inner_alias = if needs_inner {
                "_lnk"
            } else {
                j.target_table_name.as_str()
            };
            let from_c = if needs_inner {
                format!("{} AS [_lnk] WITH (NOLOCK)", quote_table_name(&j.target_table_name))
            } else {
                format!("{} WITH (NOLOCK)", quote_table_name(&j.target_table_name))
            };
            sql.push_str(&format!("-- Link Query: {reason}\n"));
            sql.push_str(&format!("OUTER APPLY (\n    SELECT TOP 1 *\n    FROM {from_c}\n"));
            let mut apply_conds: Vec<String> = j
                .conditions
                .iter()
                .map(|jc| {
                    render_condition(
                        &format!("[{inner_alias}].[{}]", jc.target_col),
                        jc.operator,
                        &jc.source_expr,
                        &jc.upper_expr,
                    )
                })
                .collect();
            if !j.condition_expr.is_empty() {
                apply_conds.push(format!("({})", j.condition_expr));
            }
            for (ci, ac) in apply_conds.iter().enumerate() {
                let pref = if ci == 0 { "    WHERE " } else { "      AND " };
                sql.push_str(&format!("{pref}{ac}\n"));
            }
            if !j.index_order.is_empty() {
                let terms: Vec<String> = j
                    .index_order
                    .iter()
                    .map(|t| {
                        let d = if t.descending != j.descending {
                            " DESC"
                        } else {
                            ""
                        };
                        format!("[{inner_alias}].[{}]{d}", t.col_name)
                    })
                    .collect();
                sql.push_str(&format!("    ORDER BY {}\n", terms.join(", ")));
            }
            sql.push_str(&format!(") AS [{}]\n", j.alias));
        } else {
            let alias_c = if j.needs_alias() {
                format!(" AS [{}]", j.alias)
            } else {
                String::new()
            };
            if !j.condition_expr.is_empty() && j.join_type == "INNER JOIN" {
                sql.push_str(&format!(
                    "-- Conditional Link Inner Join: ({})\n",
                    j.condition_expr
                ));
            }
            sql.push_str(&format!(
                "{} {}{alias_c} WITH (NOLOCK)\n",
                j.join_type,
                quote_table_name(&j.target_table_name)
            ));
            let mut on_parts: Vec<String> = j
                .conditions
                .iter()
                .map(|jc| {
                    render_condition(
                        &format!("[{}].[{}]", j.alias, jc.target_col),
                        jc.operator,
                        &jc.source_expr,
                        &jc.upper_expr,
                    )
                })
                .collect();
            if !j.condition_expr.is_empty() {
                on_parts.push(format!("({})", j.condition_expr));
            }
            if on_parts.is_empty() {
                sql.push_str("    ON 1 = 1\n");
            } else {
                for (ci, op) in on_parts.iter().enumerate() {
                    let pref = if ci == 0 { "    ON " } else { "    AND " };
                    sql.push_str(&format!("{pref}{op}\n"));
                }
            }
        }
        if !j.alias.is_empty() {
            outer_aliases.insert(j.alias.clone());
        }
    }

    let mut active_wheres = Vec::new();
    let mut omitted_wheres = Vec::new();
    for wc in &wheres {
        if !wc.table_alias.is_empty() && !in_scope.contains(&wc.table_alias) {
            omitted_wheres.push(wc);
        } else {
            active_wheres.push(wc);
        }
    }

    let render_wc = |wc: &WhereCond| -> String {
        if wc.is_raw_expr {
            wc.value_expr.clone()
        } else {
            let lhs = if !wc.lhs_expr.is_empty() {
                wc.lhs_expr.clone()
            } else {
                format!("[{}].[{}]", wc.table_alias, wc.col_name)
            };
            render_condition(&lhs, &wc.operator, &wc.value_expr, &wc.upper_expr)
        }
    };

    let mut where_lines: Vec<String> = active_wheres.iter().map(|w| render_wc(w)).collect();
    if !task_range_sql.is_empty() {
        where_lines.push(format!("({task_range_sql})"));
    }
    if !magic_sql_where.is_empty() {
        where_lines.push(format!("({magic_sql_where})"));
    }
    if !sql_where_clause.is_empty() {
        where_lines.push(format!("({sql_where_clause})"));
    }
    for (i, wl) in where_lines.iter().enumerate() {
        let pref = if i == 0 { "WHERE " } else { "  AND " };
        sql.push_str(&format!("{pref}{wl}\n"));
    }

    let active_order: Vec<&OrderByTerm> = order_by
        .iter()
        .filter(|t| in_scope.contains(&t.table_name))
        .collect();
    if !active_order.is_empty() {
        let terms: Vec<String> = active_order
            .iter()
            .map(|t| {
                format!(
                    "[{}].[{}]{}",
                    t.table_name,
                    t.col_name,
                    if t.descending { " DESC" } else { "" }
                )
            })
            .collect();
        sql.push_str(&format!("ORDER BY {}\n", terms.join(", ")));
    }
    sql.push_str(";\n");

    for j in &non_sql_links {
        sql.push_str(&format!(
            "-- Link to {} omitted: it lives on a non-SQL connection.\n",
            quote_table_name(&j.target_table_name)
        ));
    }
    for j in &write_links {
        let lkind = if j.mode == "A" || j.mode == "C" {
            "Create"
        } else {
            "Write"
        };
        sql.push_str(&format!(
            "-- Note: this task also writes to {} (Link {lkind}).\n",
            quote_table_name(&j.target_table_name)
        ));
    }
    for ow in &omitted_wheres {
        sql.push_str(&format!(
            "-- Filter on [{}] omitted (non-SQL or out-of-scope source): {}\n",
            ow.table_alias,
            render_wc(ow)
        ));
    }
    if !locate_conds.is_empty() {
        sql.push_str("-- Initial cursor Locate (positions cursor in uniPaaS, does not filter rows):\n");
        for lc in locate_conds {
            sql.push_str(&format!("--   {}\n", render_wc(lc)));
        }
    }
    if !assignments.is_empty() {
        let main_upds: Vec<&Assignment> = assignments
            .iter()
            .filter(|a| a.table_alias == from_alias)
            .collect();
        if !main_upds.is_empty() {
            sql.push_str("-- Updates applied in Record/Task logic:\n");
            for a in main_upds {
                let op = if a.incremental { "+=" } else { "=" };
                let cond_note = if !a.cond_expr.is_empty() {
                    format!("  -- IF ({})", a.cond_expr)
                } else {
                    String::new()
                };
                sql.push_str(&format!(
                    "--   SET [{}].[{}] {op} {}{cond_note}\n",
                    a.table_alias, a.col_name, a.expr
                ));
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;
    use crate::datasources::parse_datasources_str;

    fn sample_ds() -> DataSourcesCatalog {
        let xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="7" name="dJobs" PhysicalName="dJobs" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="jobID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="10"/><DbColumnName val="jobID"/></PropertyList></Column>
                  <Column id="4" name="jobCompany"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="6"/><DbColumnName val="jobCompany"/></PropertyList></Column>
                  <Column id="9" name="jobStatus"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="20"/><DbColumnName val="jobStatus"/></PropertyList></Column>
                </Columns>
                <Indexes>
                  <Index id="1" name="jobsPk"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/><Order val="A"/></Segment></Segments></Index>
                  <Index id="2" name="jobsByCompany"><Mode val="N"/><Segments><Segment><Column val="2"/><Order val="A"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
              <DataObject id="9" name="dCustomers" PhysicalName="dCustomers" data_source="MyFlo">
                <Columns>
                  <Column id="1" name="custID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="10"/><DbColumnName val="custID"/></PropertyList></Column>
                  <Column id="2" name="custCode"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="20"/><DbColumnName val="custCode"/></PropertyList></Column>
                  <Column id="3" name="custName"><PropertyList model="FIELD"><Model attr_obj="FIELD_ALPHA"/><Picture valUnicode="50"/><DbColumnName val="custName"/></PropertyList></Column>
                </Columns>
                <Indexes>
                  <Index id="1" name="custPk"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/><Order val="A"/></Segment></Segments></Index>
                  <Index id="2" name="custByCode"><Mode val="N"/><Segments><Segment><Column val="2"/><Order val="D"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>"#;
        parse_datasources_str(xml, &HashMap::new()).unwrap()
    }

    #[test]
    fn isolates_subtask_sql_form_and_handles_locate_range_and_globals() {
        let ds = sample_ds();
        let main_xml = r#"
        <Application><ProgramsRepository><Programs>
          <Task MainProgram="Y">
            <Header Description="Main Program" ISN_2="1"/>
            <Resource>
              <Columns>
                <Column id="1" name="g_Company"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="6"/></PropertyList></Column>
              </Columns>
            </Resource>
            <TaskLogic>
              <LogicUnit><Level val="R"/><Type val="M"/>
                <LogicLines>
                  <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
                  <LogicLine><Select FieldID="1"><Column val="1"/><Type val="V"/></Select></LogicLine>
                </LogicLines>
              </LogicUnit>
            </TaskLogic>
          </Task>
        </Programs></ProgramsRepository></Application>"#;
        let globals = parse_main_program_globals_str(main_xml, &HashMap::new());

        let prg_xml = r#"
        <Application><ProgramsRepository><Programs>
          <Task>
            <Header Description="Job Lookup" id="20" ISN_2="1"/>
            <Information><DB comp="-1" obj="7"/><InitialMode val="E"/></Information>
            <Resource>
              <Columns>
                <Column id="1" name="p_JobID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><_Whole val="10"/></PropertyList></Column>
              </Columns>
            </Resource>
            <TaskLogic>
              <LogicUnit><Level val="R"/><Type val="M"/>
                <LogicLines>
                  <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
                  <LogicLine><Select FieldID="1"><Column val="1"/><Type val="V"/><IsParameter val="Y"/></Select></LogicLine>
                  <LogicLine><Select FieldID="2"><Column val="1"/><Type val="R"/><Locate MIN="1" MAX="1"/></Select></LogicLine>
                  <LogicLine><Select FieldID="3"><Column val="4"/><Type val="R"/><Range MIN="2" MAX="2"/></Select></LogicLine>
                  <LogicLine><Select FieldID="4"><Column val="9"/><Type val="R"/><Range MIN="3" MAX="3"/></Select></LogicLine>
                  <LogicLine><LNK Mode="R" Key="2"><DB comp="-1" obj="9"/></LNK></LogicLine>
                  <LogicLine><Select FieldID="5"><Column val="2"/><Type val="R"/><Locate MIN="4" MAX="4"/></Select></LogicLine>
                  <LogicLine><Select FieldID="6"><Column val="3"/><Type val="R"/></Select></LogicLine>
                  <LogicLine><END_LINK/></LogicLine>
                </LogicLines>
              </LogicUnit>
            </TaskLogic>
            <Expressions>
              <Expression id="1"><ExpSyntax val="{0,1}"/></Expression>
              <Expression id="2"><ExpSyntax val="{32768,1}"/></Expression>
              <Expression id="3"><ExpSyntax val="CndRange({0,1}>0,'OPEN*')"/></Expression>
              <Expression id="4"><ExpSyntax val="Trim({0,4})"/></Expression>
            </Expressions>
            <Task>
              <Header Description="Child Direct SQL" ISN_2="2"><SQL val="Y"/></Header>
              <SQL_FORM DB="MyFlo" RESTAB="MyFlo">
                <SQL_STMT_U val="SELECT custID FROM dCustomers WHERE custID = :1"/>
                <INARG><Arguments><Argument><id val="1"/><Exp val="1"/></Argument></Arguments></INARG>
              </SQL_FORM>
              <Expressions><Expression id="1"><ExpSyntax val="{1,2}"/></Expression></Expressions>
            </Task>
            <Task>
              <Header Description="BackupChildBU" ISN_2="3"/>
              <Information><DB comp="-1" obj="9"/></Information>
            </Task>
          </Task>
        </Programs></ProgramsRepository></Application>"#;

        let res = parse_program_for_sql(20, prg_xml, false, false, &ds, &HashMap::new(), &globals);
        assert_eq!(res.tasks.len(), 2); // BU subtask skipped
        let root = &res.tasks[0];
        let child = &res.tasks[1];
        assert_eq!(root.task_kind, "select");
        assert!(root.sql_text.contains("OUTER APPLY ("));
        assert!(root.sql_text.contains("SELECT TOP 1 *"));
        assert!(root.sql_text.contains("ORDER BY [dCustomers].[custCode] DESC"));
        assert!(root.sql_text.contains("[dJobs].[jobCompany] = @g_Company"));
        assert!(root.sql_text.contains("(NOT (@p_JobID>0) OR [dJobs].[jobStatus] LIKE 'OPEN%')"));
        assert!(root.sql_text.contains("-- Initial cursor Locate"));
        assert!(!root.sql_text.contains("Direct SQL Query"));
        assert_eq!(child.task_kind, "direct_sql");
        assert_eq!(child.direct_sql_args.len(), 1);
        assert_eq!(child.direct_sql_args[0].expression, "@parent_jobID");
        assert_eq!(res.root_params.len(), 1);
        assert_eq!(res.root_params[0].0, "p_JobID");
    }

    #[test]
    fn converts_link_write_upsert_expressions_and_caller_args() {
        let ds = sample_ds();
        let prg_xml = r#"
        <Application><ProgramsRepository><Programs>
          <Task>
            <Header Description="Upsert Job" id="10" ISN_2="1"/>
            <TaskLogic>
              <LogicUnit><Level val="R"/><Type val="M"/>
                <LogicLines>
                  <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
                  <LogicLine><LNK Mode="W" Key="1"><DB comp="-1" obj="7"/></LNK></LogicLine>
                  <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/><Locate MIN="1" MAX="1"/></Select></LogicLine>
                  <LogicLine><Select FieldID="2"><Column val="9"/><Type val="R"/><ASS val="2"/></Select></LogicLine>
                  <LogicLine><END_LINK/></LogicLine>
                </LogicLines>
              </LogicUnit>
              <LogicUnit><Level val="R"/><Type val="S"/>
                <LogicLines>
                  <LogicLine><Update><FieldID val="2"/><WithValue val="3"/><Condition Exp="4"/></Update></LogicLine>
                  <LogicLine>
                    <CallTask>
                      <OperationType val="P"/>
                      <TaskID comp="-1" obj="20"/>
                      <Arguments><Argument><Variable val="1"/></Argument></Arguments>
                      <Condition val="Y"/>
                    </CallTask>
                  </LogicLine>
                  <LogicLine>
                    <BLOCK><Condition val="N"/></BLOCK>
                  </LogicLine>
                  <LogicLine>
                    <CallTask>
                      <OperationType val="P"/>
                      <TaskID comp="-1" obj="99"/>
                      <Condition val="Y"/>
                    </CallTask>
                  </LogicLine>
                  <LogicLine><END_BLK/></LogicLine>
                </LogicLines>
              </LogicUnit>
            </TaskLogic>
            <Expressions>
              <Expression id="1"><ExpSyntax val="42"/></Expression>
              <Expression id="2"><ExpSyntax val="'NEW'"/></Expression>
              <Expression id="3"><ExpSyntax val="IF(InStr({0,2},'X')>0,DStr('01/01/2026'DATE,'YYYY-MM-DD'),'DONE')"/></Expression>
              <Expression id="4"><ExpSyntax val="{0,2}&lt;&gt;NULL()"/></Expression>
              <Expression id="5"><ExpSyntax val="CallProg('{30,-1}'PROG,{0,1})"/></Expression>
            </Expressions>
          </Task>
        </Programs></ProgramsRepository></Application>"#;

        let res = parse_program_for_sql(10, prg_xml, false, false, &ds, &HashMap::new(), &HashMap::new());
        assert_eq!(res.tasks[0].task_kind, "upsert");
        let sql = &res.tasks[0].sql_text;
        assert!(sql.contains("IF EXISTS ("));
        assert!(sql.contains("UPDATE [dJobs]"));
        assert!(sql.contains("INSERT INTO [dJobs]"));
        assert!(sql.contains("CHARINDEX('X', [dJobs].[jobStatus])"));
        assert!(sql.contains("IS NOT NULL"));
        assert!(sql.contains("CONVERT(VARCHAR(10), CONVERT(DATETIME, '01/01/2026', 103), 23)"));
        // Active CallTask(P) resolves argument to [dJobs].[jobID]; call inside false BLOCK skipped
        assert!(res.resolved_calls.iter().any(|c| {
            c.target_program_id == Some(20)
                && c.call_kind == "call_prog"
                && c.args.len() == 1
                && c.args[0].caller_expr == "[dJobs].[jobID]"
                && c.args[0].source_table == "dJobs"
                && c.args[0].source_column == "jobID"
        }));
        assert!(!res.resolved_calls.iter().any(|c| c.target_program_id == Some(99)));
        assert!(
            res.resolved_calls.iter().any(|c| {
                c.target_program_id == Some(30)
                    && c.call_kind == "call_prog_expr"
                    && c.args.len() == 1
                    && c.args[0].source_column == "jobID"
            }),
            "resolved_calls = {:?}",
            res.resolved_calls
        );
    }

    // Gene - Dec 26, 2026: verify collect_referenced_params, DVal, IF predicate wrapping, zero-date, wildcard escaping, TaskForms skip, and multi-write links
    #[test]
    fn handles_param_filtering_dval_if_wildcards_taskforms_and_multiple_write_links() {
        let params = collect_referenced_params(
            "DECLARE @localId INT;\n-- @commentParam\n/* @blockParam */\nSELECT @@IDENTITY, @@ROWCOUNT, 'user@example.com', @p_Real, @localId WHERE email <> 'a@b.com'",
        );
        assert_eq!(params, vec!["p_Real".to_string()]);

        assert_eq!(
            translate_to_tsql("IF(@Flag,'Yes','No')"),
            "CASE WHEN (@Flag) = 1 THEN 'Yes' ELSE 'No' END"
        );
        assert_eq!(
            translate_to_tsql("DVal(@s,'YYYY-MM-DD')"),
            "TRY_CONVERT(DATETIME, @s, 23)"
        );
        assert_eq!(
            translate_to_tsql("DVal(@s,'MM/DD/YYYY')"),
            "TRY_CONVERT(DATETIME, @s, 101)"
        );
        assert_eq!(
            translate_to_tsql("'00-00-0000'DATE"),
            "CONVERT(DATETIME, '1901-01-01', 120)"
        );
        assert_eq!(
            convert_wildcard_literal("'100%_A[1]*'"),
            Some("'100[%][_]A[[]1]%'".to_string())
        );

        let ds = sample_ds();
        let prg_xml = r#"
        <Application><ProgramsRepository><Programs>
          <Task>
            <Header Description="Multi Write + TaskForms" id="55" ISN_2="1"/>
            <TaskForms>
              <FormEntry id="1">
                <Column id="99" name="BogusFormCol"/>
                <Expression id="99"><ExpSyntax val="'SHOULD_IGNORE'"/></Expression>
              </FormEntry>
            </TaskForms>
            <TaskLogic>
              <LogicUnit><Level val="R"/><Type val="M"/>
                <LogicLines>
                  <LogicLine><DATAVIEW_SRC Type="M"/></LogicLine>
                  <LogicLine><LNK Mode="A" Key="1"><DB comp="-1" obj="7"/></LNK></LogicLine>
                  <LogicLine><Select FieldID="1"><Column val="1"/><Type val="R"/><ASS val="2"/></Select></LogicLine>
                  <LogicLine><END_LINK/></LogicLine>
                  <LogicLine><LNK Mode="W" Key="1"><DB comp="-1" obj="9"/></LNK></LogicLine>
                  <LogicLine><Select FieldID="2"><Column val="1"/><Type val="R"/><Locate MIN="2" MAX="2"/></Select></LogicLine>
                  <LogicLine><Select FieldID="3"><Column val="3"/><Type val="R"/><ASS val="3"/></Select></LogicLine>
                  <LogicLine><END_LINK/></LogicLine>
                </LogicLines>
              </LogicUnit>
            </TaskLogic>
            <Expressions>
              <Expression id="1"/>
              <Expression id="2"><ExpSyntax val="100"/></Expression>
              <Expression id="3"><ExpSyntax val="'Acme'"/></Expression>
            </Expressions>
          </Task>
        </Programs></ProgramsRepository></Application>"#;
        let res = parse_program_for_sql(55, prg_xml, false, false, &ds, &HashMap::new(), &HashMap::new());
        let sql = &res.tasks[0].sql_text;
        assert!(sql.contains("INSERT INTO [dJobs]"), "missing first write join: {sql}");
        assert!(sql.contains("INSERT INTO [dCustomers]"), "missing second write join: {sql}");
        assert!(sql.contains("'Acme'"), "empty Expression shifted index: {sql}");
        assert!(!sql.contains("SHOULD_IGNORE"), "TaskForms leaked into SQL: {sql}");
    }
}
