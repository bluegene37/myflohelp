// Gene - Dec 19, 2026: Serializable output schema for uniPaaS XML scanner results
use serde::Serialize;

#[derive(Debug, Serialize)]
pub struct ScanOutput {
    pub scanner_version: String,
    pub source_dir: String,
    pub include_unused: bool,
    pub include_orphans: bool,
    pub duration_ms: u64,
    pub stats: ScanStats,
    pub tables: Vec<OutTable>,
    pub programs: Vec<OutProgram>,
    pub links: Vec<OutLink>,
    pub table_usages: Vec<OutTableUsage>,
    // Gene - Dec 19, 2026: Program-to-program calls emitted in scanner snapshot
    pub program_calls: Vec<OutProgramCall>,
    pub warnings: Vec<String>,
}

#[derive(Debug, Default, Serialize)]
pub struct ScanStats {
    pub tables_total: usize,
    pub unnamed_placeholders_skipped: usize,
    pub columns_total: usize,
    pub xml_indexes_total: usize,
    pub xml_foreign_keys_total: usize,
    pub programs_listed: usize,
    pub programs_scanned: usize,
    pub programs_skipped_unused: usize,
    pub subtasks_skipped_unused: usize,
    pub program_files_missing: usize,
    pub links_total: usize,
    pub link_usages_total: usize,
    pub table_usages_total: usize,
    pub program_calls_total: usize,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutTable {
    pub xml_id: i64,
    pub name: String,
    pub physical_name: String,
    pub data_source: String,
    pub folder_name: String,
    pub object_type: String,
    pub comment: String,
    pub position_index: Option<i64>,
    pub columns: Vec<OutColumn>,
    pub indexes: Vec<OutIndex>,
    pub foreign_keys: Vec<OutForeignKey>,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutColumn {
    pub xml_col_id: i64,
    pub ordinal: i64,
    pub name: String,
    pub db_column_name: String,
    pub data_type: String,
    pub picture: String,
    pub size_len: Option<i64>,
    pub decimals: Option<i64>,
    pub nullable: bool,
    pub default_value: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutIndex {
    pub xml_index_id: i64,
    pub name: String,
    pub physical_name: String,
    pub is_primary: bool,
    pub is_position_index: bool,
    pub is_unique: bool,
    pub is_clustered: bool,
    pub columns: Vec<OutIndexColumn>,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutIndexColumn {
    pub name: String,
    pub db_column_name: String,
    pub xml_col_id: Option<i64>,
    pub ordinal: i64,
    pub order: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutForeignKey {
    pub name: String,
    pub from_column: String,
    pub to_table_xml_id: Option<i64>,
    pub to_column: String,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutProgram {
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

#[derive(Debug, Clone, Serialize)]
pub struct OutLink {
    pub from_table_xml_id: i64,
    pub from_table: String,
    pub from_col_xml_id: i64,
    pub from_column: String,
    pub to_table_xml_id: i64,
    pub to_table: String,
    pub to_col_xml_id: i64,
    pub to_column: String,
    pub via_kinds: Vec<String>,
    pub link_modes: Vec<String>,
    pub exact_count: usize,
    pub range_count: usize,
    pub program_count: usize,
    pub occurrence_count: usize,
    pub is_target_pk: bool,
    pub confidence: String,
    pub usages: Vec<OutLinkUsage>,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutLinkUsage {
    pub program_id: i64,
    pub program_name: String,
    pub program_file: String,
    pub program_folder: String,
    pub task_path: String,
    pub via: String,
    pub link_mode: String,
    pub match_kind: String,
    pub resolution: String,
    pub expression_snippet: String,
    pub is_unused: bool,
}

#[derive(Debug, Clone, Serialize)]
pub struct OutTableUsage {
    pub table_xml_id: i64,
    pub table_name: String,
    pub program_id: i64,
    pub program_name: String,
    pub program_file: String,
    pub program_folder: String,
    pub task_path: String,
    pub usage_kind: String,
    pub access_mode: String,
    pub initial_mode: String,
    pub is_unused: bool,
}

// Gene - Dec 19, 2026: Program-to-program call link extracted from CallTask, Invoke, and CallProg
#[derive(Debug, Clone, Serialize)]
pub struct OutProgramCall {
    pub from_program_id: i64,
    pub from_program_name: String,
    pub from_program_file: String,
    pub from_program_folder: String,
    pub to_program_id: i64,
    pub to_program_name: String,
    pub to_program_file: String,
    pub to_program_folder: String,
    pub task_path: String,
    pub call_kind: String, // "call_prog" | "call_by_name" | "call_prog_expr"
    pub arg_count: usize,
    pub is_unused: bool,
}
