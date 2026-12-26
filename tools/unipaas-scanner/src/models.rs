// Gene - Dec 19, 2026: Parser for uniPaaS Models.xml reusable field definitions
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
// Gene - Dec, 19, 2026: add regex/set helpers for picture sizing and cycle-safe model inheritance
use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::Path;
use std::sync::OnceLock;

#[derive(Debug, Clone, Default)]
pub struct ModelDef {
    pub attr_obj: String,
    pub picture: String,
    pub size_len: Option<i64>,
    pub decimals: Option<i64>,
    // Gene - Dec, 19, 2026: store whole digits and parent model link for inherited SQL types
    pub whole: Option<i64>,
    pub parent_obj: Option<i64>,
    pub parent_comp: String,
}

fn attr_val(e: &BytesStart<'_>, key: &[u8]) -> Option<String> {
    for a in e.attributes().flatten() {
        if a.key.as_ref() == key {
            return a.unescape_value().ok().map(|v| v.into_owned());
        }
    }
    None
}

pub fn load_models(source_dir: &Path) -> HashMap<i64, ModelDef> {
    let mut map = HashMap::new();
    let path = source_dir.join("Models.xml");
    let Ok(bytes) = fs::read(&path) else {
        return map;
    };
    let text = String::from_utf8_lossy(&bytes);
    let mut reader = Reader::from_str(&text);
    reader.config_mut().trim_text(true);

    let mut cur_id: Option<i64> = None;
    let mut cur_model: Option<ModelDef> = None;
    let mut in_prop_list = false;
    // Gene - Dec, 19, 2026: track PropertyList depth so nested GUI controls don't overwrite field types
    let mut prop_depth: usize = 0;
    let mut buf = Vec::new();

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(ref e)) => match e.name().as_ref() {
                b"Object" if prop_depth == 0 => {
                    cur_id = attr_val(e, b"id").and_then(|s| s.parse().ok());
                    cur_model = Some(ModelDef {
                        parent_comp: "-1".to_string(),
                        ..Default::default()
                    });
                    in_prop_list = false;
                    prop_depth = 0;
                }
                b"PropertyList" if cur_model.is_some() => {
                    // let is_field = attr_val(e, b"model").as_deref() == Some("FIELD");
                    // in_prop_list = is_field;
                    prop_depth += 1;
                    if prop_depth == 1 {
                        let kind = attr_val(e, b"model");
                        in_prop_list = kind.is_none() || kind.as_deref() == Some("FIELD");
                    }
                }
                b"Model" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(a) = attr_val(e, b"attr_obj") {
                            if !a.is_empty() {
                                m.attr_obj = a;
                            }
                        }
                        if let Some(o) = attr_val(e, b"obj").and_then(|s| s.parse::<i64>().ok()) {
                            if o > 0 {
                                m.parent_obj = Some(o);
                            }
                        }
                        if let Some(c) = attr_val(e, b"comp") {
                            if !c.is_empty() {
                                m.parent_comp = c;
                            }
                        }
                    }
                }
                b"Picture" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(p) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                            m.picture = p;
                        }
                    }
                }
                b"_Whole" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        m.whole = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"Size" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        m.size_len = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"_Dec" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        m.decimals = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                _ => {}
            },
            Ok(Event::Empty(ref e)) => match e.name().as_ref() {
                b"Model" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(a) = attr_val(e, b"attr_obj") {
                            if !a.is_empty() {
                                m.attr_obj = a;
                            }
                        }
                        if let Some(o) = attr_val(e, b"obj").and_then(|s| s.parse::<i64>().ok()) {
                            if o > 0 {
                                m.parent_obj = Some(o);
                            }
                        }
                        if let Some(c) = attr_val(e, b"comp") {
                            if !c.is_empty() {
                                m.parent_comp = c;
                            }
                        }
                    }
                }
                b"Picture" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(p) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                            m.picture = p;
                        }
                    }
                }
                b"_Whole" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        m.whole = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"Size" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        m.size_len = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"_Dec" if in_prop_list && prop_depth == 1 => {
                    if let Some(ref mut m) = cur_model {
                        m.decimals = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                _ => {}
            },
            Ok(Event::End(ref e)) => match e.name().as_ref() {
                b"PropertyList" if cur_model.is_some() => {
                    if prop_depth == 1 {
                        in_prop_list = false;
                    }
                    if prop_depth > 0 {
                        prop_depth -= 1;
                    }
                }
                b"Object" if prop_depth == 0 => {
                    if let (Some(id), Some(m)) = (cur_id.take(), cur_model.take()) {
                        // if !m.attr_obj.is_empty() {
                        //     map.insert(id, m);
                        // }
                        let has_any = !m.attr_obj.is_empty()
                            || m.parent_obj.is_some()
                            || !m.picture.is_empty()
                            || m.size_len.is_some()
                            || m.whole.is_some()
                            || m.decimals.is_some();
                        if has_any {
                            map.insert(id, m);
                        }
                    }
                    in_prop_list = false;
                    prop_depth = 0;
                }
                _ => {}
            },
            Ok(Event::Eof) => break,
            Err(_) => break,
            _ => {}
        }
        buf.clear();
    }

    map
}

// Gene - Dec, 19, 2026: parse multi-segment uniPaaS picture lengths and resolve inherited T-SQL types
fn pic_segment_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"[A-Za-z#](\d+)?").unwrap())
}

pub fn picture_char_length(picture: &str) -> i64 {
    let trimmed = picture.trim();
    if trimmed.is_empty() {
        return 0;
    }
    if let Ok(pure) = trimmed.parse::<i64>() {
        return pure;
    }
    let mut total = 0i64;
    for caps in pic_segment_re().captures_iter(trimmed) {
        if let Some(m) = caps.get(1) {
            total += m.as_str().parse::<i64>().unwrap_or(0);
        } else {
            total += 1;
        }
    }
    total
}

// Gene - Dec 26, 2026: Resolve transitive Models.xml metadata (attr_obj, picture, size_len, decimals) safely across parent chains
#[derive(Debug, Clone, Default)]
pub struct ResolvedModelMeta {
    pub attr_obj: String,
    pub picture: String,
    pub size_len: Option<i64>,
    pub decimals: Option<i64>,
}

pub fn resolve_model_meta(
    models: &HashMap<i64, ModelDef>,
    model_obj: Option<i64>,
    model_comp: &str,
) -> ResolvedModelMeta {
    let mut out = ResolvedModelMeta::default();
    let mut cur_obj = model_obj;
    let mut cur_comp = model_comp.trim().to_string();
    let mut visited: HashSet<i64> = HashSet::new();
    while let Some(mid) = cur_obj {
        if !cur_comp.is_empty() && cur_comp != "-1" {
            break;
        }
        if !visited.insert(mid) {
            break;
        }
        let Some(def) = models.get(&mid) else {
            break;
        };
        if out.attr_obj.is_empty() && !def.attr_obj.is_empty() {
            out.attr_obj = def.attr_obj.clone();
        }
        if out.picture.is_empty() && !def.picture.is_empty() {
            out.picture = def.picture.clone();
        }
        if out.size_len.is_none() && def.size_len.is_some() {
            out.size_len = def.size_len;
        }
        if out.decimals.is_none() && def.decimals.is_some() {
            out.decimals = def.decimals;
        }
        cur_obj = def.parent_obj;
        cur_comp = def.parent_comp.clone();
    }
    out
}

#[allow(clippy::too_many_arguments)]
pub fn resolve_field_sql_type(
    models: &HashMap<i64, ModelDef>,
    attr_obj: &str,
    picture: &str,
    whole: i64,
    dec: i64,
    size: i64,
    model_obj: Option<i64>,
    model_comp: &str,
) -> String {
    let mut cur_attr = attr_obj.trim().to_string();
    let mut cur_pic = picture.to_string();
    let mut cur_whole = whole;
    let mut cur_dec = dec;
    let mut cur_size = size;
    let mut cur_obj = model_obj;
    let mut cur_comp = model_comp.trim().to_string();
    let mut visited: HashSet<i64> = HashSet::new();

    while let Some(mid) = cur_obj {
        if !cur_comp.is_empty() && cur_comp != "-1" {
            break;
        }
        if !visited.insert(mid) {
            break;
        }
        let Some(def) = models.get(&mid) else {
            break;
        };
        if cur_attr.is_empty() && !def.attr_obj.is_empty() {
            cur_attr = def.attr_obj.clone();
        }
        if cur_pic.is_empty() && !def.picture.is_empty() {
            cur_pic = def.picture.clone();
        }
        if cur_whole <= 0 {
            if let Some(w) = def.whole {
                if w > 0 {
                    cur_whole = w;
                }
            }
        }
        if cur_dec <= 0 {
            if let Some(d) = def.decimals {
                if d > 0 {
                    cur_dec = d;
                }
            }
        }
        if cur_size <= 0 {
            if let Some(s) = def.size_len {
                if s > 0 {
                    cur_size = s;
                }
            }
        }
        cur_obj = def.parent_obj;
        cur_comp = def.parent_comp.clone();
    }

    match cur_attr.to_ascii_uppercase().as_str() {
        "FIELD_NUMERIC" | "N" | "NUMERIC" => {
            if cur_dec > 0 {
                let raw_prec = (if cur_whole > 0 { cur_whole } else { 18 }) + cur_dec;
                let prec = raw_prec.min(38);
                format!("DECIMAL({prec}, {cur_dec})")
            } else if cur_whole > 9 {
                "BIGINT".to_string()
            } else {
                "INT".to_string()
            }
        }
        "FIELD_ALPHA" | "A" | "ALPHA" => {
            let mut len = if cur_size > 0 {
                cur_size
            } else {
                picture_char_length(&cur_pic)
            };
            if len <= 0 {
                len = 255;
            }
            if len > 4000 {
                "NVARCHAR(MAX)".to_string()
            } else {
                format!("NVARCHAR({len})")
            }
        }
        "FIELD_UNICODE" | "U" | "UNICODE" => {
            let mut len = if cur_size > 0 {
                if cur_size >= 2 { cur_size / 2 } else { cur_size }
            } else {
                picture_char_length(&cur_pic)
            };
            if len <= 0 {
                len = 255;
            }
            if len > 4000 {
                "NVARCHAR(MAX)".to_string()
            } else {
                format!("NVARCHAR({len})")
            }
        }
        "FIELD_DATE" | "D" | "DATE" => "DATETIME".to_string(),
        "FIELD_TIME" | "T" | "TIME" => "TIME".to_string(),
        "FIELD_LOGICAL" | "B" | "L" | "LOGICAL" => "BIT".to_string(),
        "FIELD_BLOB" | "O" | "BLOB" => "NVARCHAR(MAX)".to_string(),
        _ => {
            let len = picture_char_length(&cur_pic);
            if len > 0 {
                if len > 4000 {
                    "NVARCHAR(MAX)".to_string()
                } else {
                    format!("NVARCHAR({len})")
                }
            } else {
                "NVARCHAR(255)".to_string()
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn resolves_transitive_model_inheritance_and_sql_types() {
        let mut models = HashMap::new();
        models.insert(
            1,
            ModelDef {
                attr_obj: "FIELD_NUMERIC".to_string(),
                whole: Some(10),
                decimals: Some(2),
                parent_comp: "-1".to_string(),
                ..Default::default()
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
        models.insert(
            3,
            ModelDef {
                attr_obj: "FIELD_UNICODE".to_string(),
                size_len: Some(64),
                parent_comp: "-1".to_string(),
                ..Default::default()
            },
        );
        assert_eq!(
            resolve_field_sql_type(&models, "", "", 0, 0, 0, Some(2), "-1"),
            "DECIMAL(12, 2)"
        );
        assert_eq!(
            resolve_field_sql_type(&models, "", "", 0, 0, 0, Some(3), "-1"),
            "NVARCHAR(32)"
        );
        assert_eq!(picture_char_length("U8-U4-U4-U4-U12"), 32);
        assert_eq!(picture_char_length("UX14"), 15);
        assert_eq!(
            resolve_field_sql_type(&models, "FIELD_NUMERIC", "", 12, 0, 0, None, "-1"),
            "BIGINT"
        );
    }

    #[test]
    fn parses_models_xml_ignoring_nested_gui_property_lists() {
        let xml = r#"
        <Application>
          <ModelsRepository>
            <Models>
              <Object id="10">
                <PropertyList model="FIELD">
                  <Model attr_obj="FIELD_ALPHA"/>
                  <Picture valUnicode="20"/>
                  <GuiDisplay>
                    <PropertyList model="CTRL_GUI0_EDIT">
                      <Model attr_obj="FIELD_DATE"/>
                      <Picture valUnicode="999"/>
                    </PropertyList>
                  </GuiDisplay>
                </PropertyList>
              </Object>
              <Object id="11">
                <PropertyList model="FIELD">
                  <Model obj="10" comp="-1"/>
                </PropertyList>
              </Object>
            </Models>
          </ModelsRepository>
        </Application>"#;
        let tmp = std::env::temp_dir().join("myflo_models_test_dir");
        let _ = fs::create_dir_all(&tmp);
        fs::write(tmp.join("Models.xml"), xml).unwrap();
        let parsed = load_models(&tmp);
        let _ = fs::remove_file(tmp.join("Models.xml"));
        let _ = fs::remove_dir(&tmp);
        assert_eq!(
            resolve_field_sql_type(&parsed, "", "", 0, 0, 0, Some(11), "-1"),
            "NVARCHAR(20)"
        );
    }
}
