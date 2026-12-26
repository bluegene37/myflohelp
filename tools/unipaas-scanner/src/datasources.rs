// Gene - Dec 19, 2026: Parser for uniPaaS DataSources.xml tables, columns, indexes, and foreign keys
// use crate::models::ModelDef;
// Gene - Dec, 19, 2026: compute SQL types via models::resolve_field_sql_type and track component schemas
use crate::models::{resolve_field_sql_type, resolve_model_meta, ModelDef};
use crate::output::{OutColumn, OutForeignKey, OutIndex, OutIndexColumn, OutTable};
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::Path;

const NON_SQL_SOURCES: &[&str] = &[
    "memory",
    "memory tables",
    "default xml database",
    "sqlite database",
    "email",
    "google",
];

#[derive(Debug, Clone, PartialEq, Eq, Hash)]
pub enum TableKey {
    Local(i64),
    External(i64, i64),
}

impl TableKey {
    pub fn from_comp_obj(comp: &str, obj: i64) -> Option<Self> {
        if obj <= 0 {
            return None;
        }
        let c = comp.trim();
        if c.is_empty() || c == "-1" {
            Some(TableKey::Local(obj))
        } else {
            let cid = c.parse::<i64>().ok()?;
            Some(TableKey::External(cid, obj))
        }
    }

    pub fn is_external(&self) -> bool {
        matches!(self, TableKey::External(_, _))
    }
}

#[derive(Default)]
pub struct DataSourcesCatalog {
    pub tables: Vec<OutTable>,
    pub table_by_id: HashMap<i64, usize>,
    pub col_by_isn: HashMap<(i64, i64), usize>,
    pub pk_cols_by_table: HashMap<i64, HashSet<i64>>,
    pub table_id_by_lower_name: HashMap<String, i64>,
    pub unnamed_placeholders_skipped: usize,
    // Gene - Dec, 19, 2026: SQL types and Comps.xml external table catalogs
    pub col_sql_type: HashMap<(i64, i64), String>,
    pub external_tables: HashMap<(i64, i64), OutTable>,
    pub external_col_by_isn: HashMap<(i64, i64, i64), usize>,
    pub external_col_sql_type: HashMap<(i64, i64, i64), String>,
    pub component_table_names: HashMap<(i64, i64), String>,
}

impl DataSourcesCatalog {
    pub fn get_table(&self, key: &TableKey) -> Option<&OutTable> {
        match key {
            TableKey::Local(id) => self.table_by_id.get(id).map(|&i| &self.tables[i]),
            TableKey::External(comp, item) => self.external_tables.get(&(*comp, *item)),
        }
    }

    pub fn has_table_schema(&self, key: &TableKey) -> bool {
        self.get_table(key).is_some()
    }

    pub fn get_table_name(&self, key: &TableKey) -> String {
        if let Some(t) = self.get_table(key) {
            if !t.physical_name.is_empty() {
                return t.physical_name.clone();
            }
            return t.name.clone();
        }
        match key {
            TableKey::Local(id) => format!("Table_{id}"),
            TableKey::External(comp, item) => self
                .component_table_names
                .get(&(*comp, *item))
                .cloned()
                .unwrap_or_else(|| format!("Component{comp}_Table{item}")),
        }
    }

    pub fn get_data_source(&self, key: &TableKey) -> String {
        self.get_table(key)
            .map(|t| t.data_source.clone())
            .unwrap_or_default()
    }

    pub fn is_sql_table(&self, key: &TableKey) -> bool {
        let Some(t) = self.get_table(key) else {
            return true;
        };
        let ds_low = t.data_source.trim().to_ascii_lowercase();
        if ds_low.is_empty() {
            return true;
        }
        !NON_SQL_SOURCES.contains(&ds_low.as_str())
    }

    pub fn get_column_db_name(&self, key: &TableKey, col_isn: i64) -> String {
        let Some(t) = self.get_table(key) else {
            return format!("Col_{col_isn}");
        };
        let idx = match key {
            TableKey::Local(tid) => self.col_by_isn.get(&(*tid, col_isn)).copied(),
            TableKey::External(c, item) => self.external_col_by_isn.get(&(*c, *item, col_isn)).copied(),
        };
        if let Some(i) = idx {
            let col = &t.columns[i];
            if !col.db_column_name.is_empty() {
                return col.db_column_name.clone();
            }
            return col.name.clone();
        }
        format!("Col_{col_isn}")
    }

    pub fn get_column_alias(&self, key: &TableKey, col_isn: i64) -> String {
        let Some(t) = self.get_table(key) else {
            return format!("Col_{col_isn}");
        };
        let idx = match key {
            TableKey::Local(tid) => self.col_by_isn.get(&(*tid, col_isn)).copied(),
            TableKey::External(c, item) => self.external_col_by_isn.get(&(*c, *item, col_isn)).copied(),
        };
        if let Some(i) = idx {
            let col = &t.columns[i];
            if !col.name.is_empty() {
                return col.name.clone();
            }
            return col.db_column_name.clone();
        }
        format!("Col_{col_isn}")
    }

    pub fn get_column_sql_type(&self, key: &TableKey, col_isn: i64) -> String {
        let found = match key {
            TableKey::Local(tid) => self.col_sql_type.get(&(*tid, col_isn)),
            TableKey::External(c, item) => self.external_col_sql_type.get(&(*c, *item, col_isn)),
        };
        found
            .cloned()
            .unwrap_or_else(|| "NVARCHAR(255)".to_string())
    }

    pub fn find_index(&self, key: &TableKey, index_id: &str) -> Option<&OutIndex> {
        let trimmed = index_id.trim();
        if trimmed.is_empty() || trimmed == "0" {
            return None;
        }
        let table = self.get_table(key)?;
        let parsed = trimmed.parse::<i64>().ok();
        if let Some(id_num) = parsed {
            if let Some(idx) = table.indexes.iter().find(|i| i.xml_index_id == id_num) {
                return Some(idx);
            }
            if id_num >= 1 && (id_num as usize) <= table.indexes.len() {
                return Some(&table.indexes[(id_num - 1) as usize]);
            }
        }
        None
    }

    pub fn is_unique_index(&self, key: &TableKey, index_id: &str) -> bool {
        self.find_index(key, index_id)
            .map(|i| i.is_unique || i.is_primary)
            .unwrap_or(false)
    }

    pub fn get_index_order(&self, key: &TableKey, index_id: &str) -> Vec<(String, bool)> {
        let Some(idx) = self.find_index(key, index_id) else {
            return Vec::new();
        };
        idx.columns
            .iter()
            .map(|c| {
                let name = if !c.db_column_name.is_empty() {
                    c.db_column_name.clone()
                } else {
                    c.name.clone()
                };
                (name, c.order.eq_ignore_ascii_case("DESC"))
            })
            .collect()
    }
}

#[derive(Default)]
struct FolderDef {
    name: String,
    starts_at: usize,
    count: usize,
}

#[derive(Default)]
struct TempCol {
    xml_col_id: i64,
    ordinal: i64,
    name: String,
    db_column_name: String,
    model_attr: String,
    model_ref_id: Option<i64>,
    // Gene - Dec, 19, 2026: capture model component and _Whole digits for SQL typing
    model_comp: String,
    whole: Option<i64>,
    phys_attr: String,
    picture: String,
    size_len: Option<i64>,
    decimals: Option<i64>,
    nullable: bool,
    default_value: String,
}

#[derive(Default)]
struct TempSeg {
    ordinal_ref: Option<i64>,
    order: String,
}

#[derive(Default)]
struct TempIndex {
    xml_index_id: i64,
    name: String,
    physical_name: String,
    mode: String,
    is_primary: bool,
    is_clustered: bool,
    segments: Vec<TempSeg>,
}

#[derive(Default)]
struct TempTable {
    entry_index: usize,
    xml_id: i64,
    name: String,
    physical_name: String,
    data_source: String,
    object_type: String,
    comment: String,
    position_index: Option<i64>,
    columns: Vec<TempCol>,
    indexes: Vec<TempIndex>,
    foreign_keys: Vec<OutForeignKey>,
}

fn attr_val(e: &BytesStart<'_>, key: &[u8]) -> Option<String> {
    for a in e.attributes().flatten() {
        if a.key.as_ref() == key {
            return a.unescape_value().ok().map(|v| v.into_owned());
        }
    }
    None
}

fn map_attr_type(raw: &str) -> String {
    match raw {
        "FIELD_ALPHA" | "A" => "ALPHA".to_string(),
        "FIELD_UNICODE" | "U" => "UNICODE".to_string(),
        "FIELD_NUMERIC" | "N" => "NUMERIC".to_string(),
        "FIELD_LOGICAL" | "B" | "L" => "LOGICAL".to_string(),
        "FIELD_DATE" | "D" => "DATE".to_string(),
        "FIELD_TIME" | "T" => "TIME".to_string(),
        "FIELD_BLOB" | "O" => "BLOB".to_string(),
        other if !other.is_empty() => other.to_string(),
        _ => "UNKNOWN".to_string(),
    }
}

pub fn load_datasources(
    source_dir: &Path,
    models: &HashMap<i64, ModelDef>,
) -> Result<DataSourcesCatalog, String> {
    let path = source_dir.join("DataSources.xml");
    let bytes = fs::read(&path).map_err(|e| format!("Failed to read DataSources.xml: {e}"))?;
    let text = String::from_utf8_lossy(&bytes);
    parse_datasources_str(&text, models)
}

pub fn parse_datasources_str(
    xml: &str,
    models: &HashMap<i64, ModelDef>,
) -> Result<DataSourcesCatalog, String> {
    let mut reader = Reader::from_str(xml);
    reader.config_mut().trim_text(true);

    let mut folders: Vec<FolderDef> = Vec::new();
    let mut cur_folder: Option<FolderDef> = None;

    let mut temp_tables: Vec<TempTable> = Vec::new();
    let mut entry_counter: usize = 0;

    let mut cur_table: Option<TempTable> = None;
    let mut cur_col: Option<TempCol> = None;
    let mut in_col_prop = false;
    let mut prop_depth: usize = 0;
    let mut cur_index: Option<TempIndex> = None;
    let mut cur_seg: Option<TempSeg> = None;
    let mut cur_fk: Option<OutForeignKey> = None;

    let mut buf = Vec::new();

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(ref e)) => match e.name().as_ref() {
                b"Folder" => {
                    cur_folder = Some(FolderDef::default());
                }
                b"Name" if cur_folder.is_some() => {
                    if let Some(ref mut f) = cur_folder {
                        f.name = attr_val(e, b"val").unwrap_or_default();
                    }
                }
                b"DataObject" if cur_table.is_none() => {
                    entry_counter += 1;
                    let mut t = TempTable::default();
                    t.entry_index = entry_counter;
                    t.xml_id = attr_val(e, b"id").and_then(|s| s.parse().ok()).unwrap_or(0);
                    t.name = attr_val(e, b"name").unwrap_or_default();
                    t.physical_name = attr_val(e, b"PhysicalName").unwrap_or_default();
                    t.data_source = attr_val(e, b"data_source").unwrap_or_default();
                    t.comment = attr_val(e, b"Comment").unwrap_or_default();
                    cur_table = Some(t);
                }
                b"Column" if cur_table.is_some() && cur_index.is_none() && cur_fk.is_none() => {
                    // let ordinal = cur_table.as_ref().unwrap().columns.len() as i64 + 1;
                    // Gene - Dec, 25, 2026: avoid unwrap panic on unexpected XML nesting
                    if let Some(ref t) = cur_table {
                        let ordinal = t.columns.len() as i64 + 1;
                        cur_col = Some(TempCol {
                            xml_col_id: attr_val(e, b"id").and_then(|s| s.parse().ok()).unwrap_or(ordinal),
                            ordinal,
                            name: attr_val(e, b"name").unwrap_or_default(),
                            ..Default::default()
                        });
                        in_col_prop = false;
                        prop_depth = 0;
                    }
                }
                b"PropertyList" if cur_col.is_some() => {
                    prop_depth += 1;
                    if prop_depth == 1 && attr_val(e, b"model").as_deref() == Some("FIELD") {
                        in_col_prop = true;
                    }
                }
                b"Index" if cur_table.is_some() => {
                    cur_index = Some(TempIndex {
                        xml_index_id: attr_val(e, b"id").and_then(|s| s.parse().ok()).unwrap_or(0),
                        name: attr_val(e, b"name").unwrap_or_default(),
                        ..Default::default()
                    });
                }
                b"Segment" if cur_index.is_some() => {
                    cur_seg = Some(TempSeg {
                        ordinal_ref: None,
                        order: "A".to_string(),
                    });
                }
                b"ForeignKey" if cur_table.is_some() => {
                    cur_fk = Some(OutForeignKey {
                        name: attr_val(e, b"name").unwrap_or_default(),
                        from_column: attr_val(e, b"Column").unwrap_or_default(),
                        to_table_xml_id: attr_val(e, b"Table").and_then(|s| s.parse().ok()),
                        to_column: attr_val(e, b"RefColumn").unwrap_or_default(),
                    });
                }
                _ => {
                    apply_scalar_tag(
                        e,
                        &mut cur_folder,
                        &mut cur_table,
                        &mut cur_col,
                        in_col_prop && prop_depth == 1,
                        &mut cur_index,
                        &mut cur_seg,
                    );
                }
            },
            Ok(Event::Empty(ref e)) => match e.name().as_ref() {
                b"DataObject" if cur_table.is_none() => {
                    entry_counter += 1;
                }
                // Gene - Dec 19, 2026: Support self-closing <Column id="..." name="..."/> entries
                b"Column" if cur_table.is_some() && cur_index.is_none() && cur_fk.is_none() => {
                    // let t = cur_table.as_mut().unwrap();
                    // Gene - Dec, 25, 2026: use safe if-let guard instead of unwrap on empty Column elements
                    if let Some(ref mut t) = cur_table {
                        let ordinal = t.columns.len() as i64 + 1;
                        t.columns.push(TempCol {
                            xml_col_id: attr_val(e, b"id").and_then(|s| s.parse().ok()).unwrap_or(ordinal),
                            ordinal,
                            name: attr_val(e, b"name").unwrap_or_default(),
                            ..Default::default()
                        });
                    }
                }
                b"ForeignKey" if cur_table.is_some() => {
                    if let Some(ref mut t) = cur_table {
                        t.foreign_keys.push(OutForeignKey {
                            name: attr_val(e, b"name").unwrap_or_default(),
                            from_column: attr_val(e, b"Column").unwrap_or_default(),
                            to_table_xml_id: attr_val(e, b"Table").and_then(|s| s.parse().ok()),
                            to_column: attr_val(e, b"RefColumn").unwrap_or_default(),
                        });
                    }
                }
                _ => {
                    apply_scalar_tag(
                        e,
                        &mut cur_folder,
                        &mut cur_table,
                        &mut cur_col,
                        in_col_prop && prop_depth == 1,
                        &mut cur_index,
                        &mut cur_seg,
                    );
                }
            },
            Ok(Event::End(ref e)) => match e.name().as_ref() {
                b"Folder" => {
                    if let Some(f) = cur_folder.take() {
                        if !f.name.is_empty() && f.starts_at > 0 && f.count > 0 {
                            folders.push(f);
                        }
                    }
                }
                b"PropertyList" if cur_col.is_some() => {
                    if prop_depth == 1 {
                        in_col_prop = false;
                    }
                    if prop_depth > 0 {
                        prop_depth -= 1;
                    }
                }
                b"Column" if cur_col.is_some() && cur_index.is_none() => {
                    if let (Some(ref mut t), Some(c)) = (&mut cur_table, cur_col.take()) {
                        t.columns.push(c);
                    }
                    in_col_prop = false;
                    prop_depth = 0;
                }
                b"Segment" if cur_seg.is_some() => {
                    if let (Some(ref mut idx), Some(seg)) = (&mut cur_index, cur_seg.take()) {
                        idx.segments.push(seg);
                    }
                }
                b"Index" if cur_index.is_some() => {
                    if let (Some(ref mut t), Some(idx)) = (&mut cur_table, cur_index.take()) {
                        t.indexes.push(idx);
                    }
                }
                b"ForeignKey" if cur_fk.is_some() => {
                    if let (Some(ref mut t), Some(fk)) = (&mut cur_table, cur_fk.take()) {
                        t.foreign_keys.push(fk);
                    }
                }
                b"DataObject" if cur_table.is_some() => {
                    if let Some(t) = cur_table.take() {
                        temp_tables.push(t);
                    }
                }
                _ => {}
            },
            Ok(Event::Eof) => break,
            Err(e) => return Err(format!("XML parse error in DataSources.xml: {e}")),
            _ => {}
        }
        buf.clear();
    }

    let mut folder_by_entry: HashMap<usize, String> = HashMap::new();
    for f in folders {
        for pos in f.starts_at..(f.starts_at + f.count) {
            folder_by_entry.insert(pos, f.name.clone());
        }
    }

    let mut tables = Vec::new();
    let mut table_by_id = HashMap::new();
    let mut col_by_isn = HashMap::new();
    let mut pk_cols_by_table: HashMap<i64, HashSet<i64>> = HashMap::new();
    let mut table_id_by_lower_name = HashMap::new();
    let mut col_sql_type: HashMap<(i64, i64), String> = HashMap::new();
    let mut unnamed_placeholders_skipped = 0usize;

    for t in temp_tables {
        if t.name.is_empty() && t.physical_name.is_empty() {
            unnamed_placeholders_skipped += 1;
            continue;
        }
        let name = if t.name.is_empty() {
            t.physical_name.clone()
        } else {
            t.name.clone()
        };
        let physical_name = if t.physical_name.is_empty() {
            name.clone()
        } else {
            t.physical_name.clone()
        };
        let folder_name = folder_by_entry
            .get(&t.entry_index)
            .cloned()
            .unwrap_or_default();

        let mut out_cols = Vec::with_capacity(t.columns.len());
        for c in &t.columns {
            // Gene - Dec 26, 2026: Resolve transitive local Models.xml metadata while honoring c.model_comp
            let inherited = resolve_model_meta(models, c.model_ref_id, &c.model_comp);
            let raw_type = if !c.model_attr.is_empty() {
                c.model_attr.as_str()
            } else if !inherited.attr_obj.is_empty() {
                inherited.attr_obj.as_str()
            } else {
                c.phys_attr.as_str()
            };
            let picture = if !c.picture.is_empty() {
                c.picture.clone()
            } else {
                inherited.picture
            };
            let size_len = c.size_len.or(inherited.size_len);
            let decimals = c.decimals.or(inherited.decimals);
            let db_col = if c.db_column_name.is_empty() {
                c.name.clone()
            } else {
                c.db_column_name.clone()
            };
            let col_idx = out_cols.len();
            col_by_isn.insert((t.xml_id, c.xml_col_id), col_idx);
            // Gene - Dec, 19, 2026: resolve SQL Server column type using transitive Models.xml inheritance
            let attr_for_sql = if !c.model_attr.is_empty() {
                c.model_attr.as_str()
            } else {
                c.phys_attr.as_str()
            };
            let sql_t = resolve_field_sql_type(
                models,
                attr_for_sql,
                &c.picture,
                c.whole.unwrap_or(0),
                c.decimals.unwrap_or(0),
                c.size_len.unwrap_or(0),
                c.model_ref_id,
                &c.model_comp,
            );
            col_sql_type.insert((t.xml_id, c.xml_col_id), sql_t);
            out_cols.push(OutColumn {
                xml_col_id: c.xml_col_id,
                ordinal: c.ordinal,
                name: c.name.clone(),
                db_column_name: db_col,
                data_type: map_attr_type(raw_type),
                picture,
                size_len,
                decimals,
                nullable: c.nullable,
                default_value: c.default_value.clone(),
            });
        }

        let pk_set = pk_cols_by_table.entry(t.xml_id).or_default();
        // Gene - Dec 26, 2026: Only populate pk_cols_by_table from explicit PK, position unique index, or single-column unique key (avoid tagging every column of multi-column unique indexes as PK)
        let has_explicit_pk = t.indexes.iter().any(|i| i.is_primary);
        let mut out_indexes = Vec::with_capacity(t.indexes.len());
        for idx in &t.indexes {
            let is_position_index = t.position_index == Some(idx.xml_index_id);
            let is_unique = idx.mode == "S";
            let counts_as_pk = idx.is_primary
                || (!has_explicit_pk && is_unique && (is_position_index || idx.segments.len() == 1));
            let mut seg_cols = Vec::new();
            for (pos, seg) in idx.segments.iter().enumerate() {
                // Gene - Dec 19, 2026: Index Segment Column val is a 1-based ordinal into <Columns>, NOT an ISN id
                let Some(ord_ref) = seg.ordinal_ref else {
                    continue;
                };
                if ord_ref >= 1 && (ord_ref as usize) <= out_cols.len() {
                    let target_col = &out_cols[(ord_ref - 1) as usize];
                    if counts_as_pk {
                        pk_set.insert(target_col.xml_col_id);
                    }
                    seg_cols.push(OutIndexColumn {
                        name: target_col.name.clone(),
                        db_column_name: target_col.db_column_name.clone(),
                        xml_col_id: Some(target_col.xml_col_id),
                        ordinal: pos as i64 + 1,
                        order: if seg.order == "D" {
                            "DESC".to_string()
                        } else {
                            "ASC".to_string()
                        },
                    });
                }
            }
            let idx_name = if idx.name.is_empty() {
                idx.physical_name.clone()
            } else {
                idx.name.clone()
            };
            let idx_phys = if idx.physical_name.is_empty() {
                idx_name.clone()
            } else {
                idx.physical_name.clone()
            };
            out_indexes.push(OutIndex {
                xml_index_id: idx.xml_index_id,
                name: idx_name,
                physical_name: idx_phys,
                is_primary: idx.is_primary,
                is_position_index,
                is_unique,
                is_clustered: idx.is_clustered,
                columns: seg_cols,
            });
        }

        let t_idx = tables.len();
        table_by_id.insert(t.xml_id, t_idx);
        table_id_by_lower_name
            .entry(physical_name.to_ascii_lowercase())
            .or_insert(t.xml_id);
        table_id_by_lower_name
            .entry(name.to_ascii_lowercase())
            .or_insert(t.xml_id);

        tables.push(OutTable {
            xml_id: t.xml_id,
            name,
            physical_name,
            data_source: t.data_source,
            folder_name,
            object_type: if t.object_type.is_empty() {
                "T".to_string()
            } else {
                t.object_type
            },
            comment: t.comment,
            position_index: t.position_index,
            columns: out_cols,
            indexes: out_indexes,
            foreign_keys: t.foreign_keys,
        });
    }

    Ok(DataSourcesCatalog {
        tables,
        table_by_id,
        col_by_isn,
        pk_cols_by_table,
        table_id_by_lower_name,
        unnamed_placeholders_skipped,
        col_sql_type,
        external_tables: HashMap::new(),
        external_col_by_isn: HashMap::new(),
        external_col_sql_type: HashMap::new(),
        component_table_names: HashMap::new(),
    })
}

fn apply_scalar_tag(
    e: &BytesStart<'_>,
    cur_folder: &mut Option<FolderDef>,
    cur_table: &mut Option<TempTable>,
    cur_col: &mut Option<TempCol>,
    in_col_prop_top: bool,
    cur_index: &mut Option<TempIndex>,
    cur_seg: &mut Option<TempSeg>,
) {
    let tag = e.name();
    if let Some(f) = cur_folder.as_mut() {
        match tag.as_ref() {
            b"Name" => {
                if let Some(v) = attr_val(e, b"val") {
                    f.name = v;
                }
            }
            b"StartsAt" => {
                f.starts_at = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
            }
            b"NumberOfEntries" => {
                f.count = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
            }
            _ => {}
        }
        return;
    }

    if let Some(seg) = cur_seg.as_mut() {
        match tag.as_ref() {
            b"Column" => {
                seg.ordinal_ref = attr_val(e, b"val").and_then(|s| s.parse().ok());
            }
            b"Order" => {
                if let Some(v) = attr_val(e, b"val") {
                    seg.order = v;
                }
            }
            _ => {}
        }
        return;
    }

    if let Some(idx) = cur_index.as_mut() {
        match tag.as_ref() {
            b"Mode" => {
                if let Some(v) = attr_val(e, b"val") {
                    idx.mode = v;
                }
            }
            b"PhysicalName" => {
                if let Some(v) = attr_val(e, b"val") {
                    idx.physical_name = v;
                }
            }
            b"Clustered" => {
                idx.is_clustered = attr_val(e, b"val").as_deref() == Some("Y");
            }
            b"Primary" => {
                idx.is_primary = attr_val(e, b"val").as_deref() == Some("Y");
            }
            _ => {}
        }
        return;
    }

    if let Some(col) = cur_col.as_mut() {
        if in_col_prop_top {
            match tag.as_ref() {
                b"Model" => {
                    if let Some(a) = attr_val(e, b"attr_obj") {
                        col.model_attr = a;
                    }
                    if let Some(o) = attr_val(e, b"obj") {
                        col.model_ref_id = o.parse().ok();
                    }
                    if let Some(c) = attr_val(e, b"comp") {
                        col.model_comp = c;
                    }
                }
                b"_Whole" => {
                    col.whole = attr_val(e, b"val").and_then(|s| s.parse().ok());
                }
                b"Picture" => {
                    if let Some(p) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                        col.picture = p;
                    }
                }
                b"Size" => {
                    col.size_len = attr_val(e, b"val").and_then(|s| s.parse().ok());
                }
                b"_Dec" => {
                    col.decimals = attr_val(e, b"val").and_then(|s| s.parse().ok());
                }
                b"DbColumnName" => {
                    if let Some(d) = attr_val(e, b"val") {
                        col.db_column_name = d;
                    }
                }
                b"DatabaseDefault" => {
                    if let Some(d) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                        col.default_value = d;
                    }
                }
                b"_FieldPhysical" => {
                    if let Some(a) = attr_val(e, b"attribute") {
                        col.phys_attr = a;
                    }
                    if let Some(n) = attr_val(e, b"allowed_null") {
                        col.nullable = n == "Y";
                    }
                    if col.size_len.is_none() {
                        col.size_len = attr_val(e, b"Size").and_then(|s| s.parse().ok());
                    }
                    if col.picture.is_empty() {
                        if let Some(p) = attr_val(e, b"PIC_U") {
                            col.picture = p;
                        }
                    }
                }
                _ => {}
            }
        }
        return;
    }

    if let Some(t) = cur_table.as_mut() {
        match tag.as_ref() {
            b"ObjectType" => {
                if let Some(v) = attr_val(e, b"val") {
                    t.object_type = v;
                }
            }
            b"PositionIndex" => {
                t.position_index = attr_val(e, b"val").and_then(|s| s.parse().ok());
            }
            _ => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resolves_index_segments_by_one_based_ordinal_not_isn_id() {
        let xml = r#"
        <Application>
          <Header>
            <Folders>
              <Folder id="1">
                <Name val="Core"/>
                <StartsAt val="1"/>
                <NumberOfEntries val="1"/>
              </Folder>
            </Folders>
          </Header>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="1" name="dSample" PhysicalName="dSample" data_source="MyFlo">
                <PositionIndex val="1"/>
                <Columns>
                  <Column id="10" name="colFirst">
                    <PropertyList model="FIELD">
                      <Model attr_obj="FIELD_NUMERIC"/>
                      <DbColumnName val="colFirst"/>
                      <Size val="4"/>
                    </PropertyList>
                  </Column>
                  <Column id="87" name="colGuid">
                    <PropertyList model="FIELD">
                      <Model attr_obj="FIELD_ALPHA"/>
                      <DbColumnName val="colGuid"/>
                      <Size val="36"/>
                    </PropertyList>
                  </Column>
                  <Column id="2" name="colOther">
                    <PropertyList model="FIELD">
                      <Model attr_obj="FIELD_ALPHA"/>
                      <DbColumnName val="colOther"/>
                      <Size val="20"/>
                    </PropertyList>
                  </Column>
                </Columns>
                <Indexes>
                  <Index id="1" name="pk_sample">
                    <Mode val="S"/>
                    <Clustered val="Y"/>
                    <Primary val="Y"/>
                    <Segments>
                      <Segment><Column val="1"/><Order val="A"/></Segment>
                    </Segments>
                  </Index>
                  <Index id="2" name="idx_guid">
                    <Mode val="N"/>
                    <Primary val="N"/>
                    <Segments>
                      <Segment><Column val="2"/><Order val="D"/></Segment>
                    </Segments>
                  </Index>
                  <Index id="3" name="idx_empty_seg">
                    <Mode val="N"/>
                    <Primary val="N"/>
                    <Segments>
                      <Segment><Order val="A"/></Segment>
                    </Segments>
                  </Index>
                </Indexes>
                <ForeignKeys/>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>
        "#;
        let models = HashMap::new();
        let cat = parse_datasources_str(xml, &models).unwrap();
        assert_eq!(cat.tables.len(), 1);
        let t = &cat.tables[0];
        assert_eq!(t.folder_name, "Core");
        assert_eq!(t.indexes[0].columns[0].name, "colFirst");
        // Ordinal 2 MUST resolve to colGuid (ISN 87), NOT colOther (ISN 2)
        assert_eq!(t.indexes[1].columns[0].name, "colGuid");
        assert_eq!(t.indexes[1].columns[0].xml_col_id, Some(87));
        assert_eq!(t.indexes[1].columns[0].order, "DESC");
        assert_eq!(t.indexes[2].columns.len(), 0);
    }

    // Gene - Dec, 25, 2026: verify unexpected or truncated XML elements never panic the parser
    #[test]
    fn handles_unexpected_empty_column_and_truncated_tags_safely() {
        let xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <Column id="1" name="StrayOutsideTable"/>
              <DataObject id="5" name="SafeTable">
                <Columns>
                  <Column id="1" name="SelfClosingCol"/>
                </Columns>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>
        "#;
        let models = HashMap::new();
        let cat = parse_datasources_str(xml, &models).unwrap();
        assert_eq!(cat.tables.len(), 1);
        assert_eq!(cat.tables[0].columns.len(), 1);
        assert_eq!(cat.tables[0].columns[0].name, "SelfClosingCol");
    }

    // Gene - Dec 26, 2026: verify transitive model inheritance, external model_comp isolation, and composite unique PK guard
    #[test]
    fn resolves_transitive_column_models_respects_comp_and_limits_pk_to_primary() {
        let mut models = HashMap::new();
        models.insert(
            1,
            ModelDef {
                attr_obj: "FIELD_NUMERIC".to_string(),
                picture: "10.2".to_string(),
                size_len: Some(8),
                decimals: Some(2),
                whole: Some(10),
                parent_obj: None,
                parent_comp: "-1".to_string(),
            },
        );
        models.insert(
            2,
            ModelDef {
                parent_obj: Some(1),
                parent_comp: "-1".to_string(),
                ..Default::default()
            },
        );
        let xml = r#"
        <Application>
          <DataSourceRepository>
            <DataObjects>
              <DataObject id="50" name="dLedger" PhysicalName="dLedger">
                <Columns>
                  <Column id="1" name="ledgerID"><PropertyList model="FIELD"><Model attr_obj="FIELD_NUMERIC"/><Size val="4"/></PropertyList></Column>
                  <Column id="2" name="amount"><PropertyList model="FIELD"><Model obj="2" comp="-1"/></PropertyList></Column>
                  <Column id="3" name="extCode"><PropertyList model="FIELD"><Model obj="1" comp="3"/><Picture valUnicode="16"/></PropertyList></Column>
                </Columns>
                <Indexes>
                  <Index id="1" name="pk_ledger"><Mode val="S"/><Primary val="Y"/><Segments><Segment><Column val="1"/><Order val="A"/></Segment></Segments></Index>
                  <Index id="2" name="uq_ledger_ext"><Mode val="S"/><Primary val="N"/><Segments><Segment><Column val="2"/><Order val="A"/><Column val="3"/></Segment><Segment><Column val="3"/><Order val="A"/></Segment></Segments></Index>
                </Indexes>
              </DataObject>
            </DataObjects>
          </DataSourceRepository>
        </Application>
        "#;
        let cat = parse_datasources_str(xml, &models).unwrap();
        let t = &cat.tables[0];
        assert_eq!(t.columns[1].data_type, "NUMERIC");
        assert_eq!(t.columns[1].picture, "10.2");
        assert_eq!(t.columns[1].decimals, Some(2));
        // External comp="3" must NOT inherit local model 1's NUMERIC type
        assert_ne!(t.columns[2].data_type, "NUMERIC");
        // Only primary key column (id=1) should be in pk_cols_by_table, not composite unique index columns (2, 3)
        let pks = cat.pk_cols_by_table.get(&50).unwrap();
        assert!(pks.contains(&1));
        assert!(!pks.contains(&2));
        assert!(!pks.contains(&3));
    }
}
