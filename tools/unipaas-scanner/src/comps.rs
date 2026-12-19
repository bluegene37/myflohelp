// Gene - Dec, 19, 2026: Parser for uniPaaS Comps.xml external component DataObjects and schemas
use crate::datasources::{self, DataSourcesCatalog};
use crate::models;
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Default)]
struct CompObjectRef {
    item_isn: i64,
    comp_obj_id: Option<i64>,
    public_name: String,
}

fn attr_val(e: &BytesStart<'_>, key: &[u8]) -> Option<String> {
    for a in e.attributes().flatten() {
        if a.key.as_ref() == key {
            return a.unescape_value().ok().map(|v| v.into_owned());
        }
    }
    None
}

fn find_comps_xml(source_dir: &Path) -> Option<PathBuf> {
    let mut candidates = vec![
        source_dir.join("Comps.xml"),
        source_dir.join("source").join("Comps.xml"),
    ];
    if let Some(parent) = source_dir.parent() {
        candidates.push(parent.join("Comps.xml"));
        candidates.push(parent.join("source").join("Comps.xml"));
    }
    candidates.into_iter().find(|p| p.is_file())
}

pub fn load_components(source_dir: &Path, ds: &mut DataSourcesCatalog) {
    let Some(comps_path) = find_comps_xml(source_dir) else {
        return;
    };
    let Ok(bytes) = fs::read(&comps_path) else {
        return;
    };
    let text = String::from_utf8_lossy(&bytes);
    let base_dir = comps_path.parent().unwrap_or(source_dir);
    let (mci_files, refs_by_comp) = parse_comps_str(&text);

    for (comp_id, refs) in &refs_by_comp {
        for r in refs {
            if !r.public_name.is_empty() {
                ds.component_table_names
                    .insert((*comp_id, r.item_isn), r.public_name.clone());
            }
        }

        let Some(mci_path) = mci_files.get(comp_id) else {
            continue;
        };
        if mci_path.trim().is_empty() {
            continue;
        }
        let Some(comp_ds_path) = find_component_datasources(base_dir, mci_path) else {
            continue;
        };
        let comp_dir = comp_ds_path.parent().unwrap_or(base_dir);
        let comp_models = models::load_models(comp_dir);
        let Ok(comp_ds) = datasources::load_datasources(comp_dir, &comp_models) else {
            continue;
        };

        for r in refs {
            let resolved_idx = r
                .comp_obj_id
                .and_then(|oid| comp_ds.table_by_id.get(&oid).copied())
                .or_else(|| {
                    if r.public_name.is_empty() {
                        None
                    } else {
                        let lower = r.public_name.to_ascii_lowercase();
                        comp_ds.tables.iter().position(|t| {
                            t.name.to_ascii_lowercase() == lower
                                || t.physical_name.to_ascii_lowercase() == lower
                        })
                    }
                });
            let Some(t_idx) = resolved_idx else {
                continue;
            };
            let table = comp_ds.tables[t_idx].clone();
            let src_tid = table.xml_id;
            for (c_idx, col) in table.columns.iter().enumerate() {
                ds.external_col_by_isn
                    .insert((*comp_id, r.item_isn, col.xml_col_id), c_idx);
                if let Some(sql_t) = comp_ds.col_sql_type.get(&(src_tid, col.xml_col_id)) {
                    ds.external_col_sql_type
                        .insert((*comp_id, r.item_isn, col.xml_col_id), sql_t.clone());
                }
            }
            ds.external_tables.insert((*comp_id, r.item_isn), table);
        }
    }
}

fn find_component_datasources(base_dir: &Path, mci_path: &str) -> Option<PathBuf> {
    let sep_parts: Vec<&str> = mci_path
        .split(|c| c == '/' || c == '\\')
        .filter(|p| !p.is_empty())
        .collect();
    let folder_name = if sep_parts.len() >= 2 {
        sep_parts[sep_parts.len() - 2]
    } else {
        ""
    };
    let mci_dir = Path::new(mci_path).parent();
    let parent_root = base_dir.parent();
    let apps_root = parent_root.and_then(|p| p.parent());

    let mut candidates: Vec<PathBuf> = Vec::new();
    if let Some(md) = mci_dir {
        candidates.push(md.join("source").join("DataSources.xml"));
        candidates.push(md.join("DataSources.xml"));
    }
    if !folder_name.is_empty() {
        if let Some(ar) = apps_root {
            candidates.push(ar.join(folder_name).join("source").join("DataSources.xml"));
        }
        if let Some(pr) = parent_root {
            candidates.push(pr.join(folder_name).join("source").join("DataSources.xml"));
        }
    }
    candidates.into_iter().find(|p| p.is_file())
}

fn parse_comps_str(xml: &str) -> (HashMap<i64, String>, HashMap<i64, Vec<CompObjectRef>>) {
    let mut reader = Reader::from_str(xml);
    reader.config_mut().trim_text(true);
    let mut buf = Vec::new();

    let mut mci_files: HashMap<i64, String> = HashMap::new();
    let mut refs_by_comp: HashMap<i64, Vec<CompObjectRef>> = HashMap::new();

    let mut cur_comp_id: Option<i64> = None;
    let mut in_data_objects = false;
    let mut cur_obj: Option<CompObjectRef> = None;

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(ref e)) => match e.name().as_ref() {
                b"Component" => {
                    cur_comp_id = attr_val(e, b"id").and_then(|s| s.parse().ok());
                    in_data_objects = false;
                }
                b"MciFile" if cur_comp_id.is_some() && !in_data_objects => {
                    if let (Some(cid), Some(v)) = (cur_comp_id, attr_val(e, b"val")) {
                        if !v.is_empty() {
                            mci_files.insert(cid, v);
                        }
                    }
                }
                b"ComponentDataObjects" if cur_comp_id.is_some() => {
                    in_data_objects = true;
                }
                b"Object" if in_data_objects => {
                    cur_obj = Some(CompObjectRef::default());
                }
                b"id" if cur_obj.is_some() => {
                    if let Some(ref mut o) = cur_obj {
                        o.comp_obj_id = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"ItemIsn" if cur_obj.is_some() => {
                    if let Some(ref mut o) = cur_obj {
                        o.item_isn = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                    }
                }
                b"PublicName" if cur_obj.is_some() => {
                    if let Some(ref mut o) = cur_obj {
                        o.public_name = attr_val(e, b"val").unwrap_or_default();
                    }
                }
                _ => {}
            },
            Ok(Event::Empty(ref e)) => match e.name().as_ref() {
                b"MciFile" if cur_comp_id.is_some() && !in_data_objects => {
                    if let (Some(cid), Some(v)) = (cur_comp_id, attr_val(e, b"val")) {
                        if !v.is_empty() {
                            mci_files.insert(cid, v);
                        }
                    }
                }
                b"id" if cur_obj.is_some() => {
                    if let Some(ref mut o) = cur_obj {
                        o.comp_obj_id = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"ItemIsn" if cur_obj.is_some() => {
                    if let Some(ref mut o) = cur_obj {
                        o.item_isn = attr_val(e, b"val").and_then(|s| s.parse().ok()).unwrap_or(0);
                    }
                }
                b"PublicName" if cur_obj.is_some() => {
                    if let Some(ref mut o) = cur_obj {
                        o.public_name = attr_val(e, b"val").unwrap_or_default();
                    }
                }
                _ => {}
            },
            Ok(Event::End(ref e)) => match e.name().as_ref() {
                b"Object" if in_data_objects => {
                    if let (Some(cid), Some(o)) = (cur_comp_id, cur_obj.take()) {
                        if o.item_isn > 0 {
                            refs_by_comp.entry(cid).or_default().push(o);
                        }
                    }
                }
                b"ComponentDataObjects" => in_data_objects = false,
                b"Component" => {
                    cur_comp_id = None;
                    in_data_objects = false;
                }
                _ => {}
            },
            Ok(Event::Eof) => break,
            Err(_) => break,
            _ => {}
        }
        buf.clear();
    }

    (mci_files, refs_by_comp)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_component_data_object_mappings() {
        let xml = r#"
        <Application>
          <ComponentsRepository>
            <Components>
              <Component id="3">
                <MciFile val="C:\Apps\Shared\Shared.mci"/>
                <ComponentDataObjects>
                  <Object>
                    <id val="42"/>
                    <ItemIsn val="7"/>
                    <PublicName val="mSharedUsers"/>
                  </Object>
                </ComponentDataObjects>
              </Component>
            </Components>
          </ComponentsRepository>
        </Application>"#;
        let (mci, refs) = parse_comps_str(xml);
        assert_eq!(mci.get(&3).map(String::as_str), Some(r"C:\Apps\Shared\Shared.mci"));
        let r = &refs[&3][0];
        assert_eq!(r.item_isn, 7);
        assert_eq!(r.comp_obj_id, Some(42));
        assert_eq!(r.public_name, "mSharedUsers");
    }
}
