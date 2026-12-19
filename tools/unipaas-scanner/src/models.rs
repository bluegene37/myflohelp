// Gene - Dec 19, 2026: Parser for uniPaaS Models.xml reusable field definitions
use quick_xml::events::{BytesStart, Event};
use quick_xml::Reader;
use std::collections::HashMap;
use std::fs;
use std::path::Path;

#[derive(Debug, Clone, Default)]
pub struct ModelDef {
    pub attr_obj: String,
    pub picture: String,
    pub size_len: Option<i64>,
    pub decimals: Option<i64>,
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
    let mut buf = Vec::new();

    loop {
        match reader.read_event_into(&mut buf) {
            Ok(Event::Start(ref e)) => match e.name().as_ref() {
                b"Object" => {
                    cur_id = attr_val(e, b"id").and_then(|s| s.parse().ok());
                    cur_model = Some(ModelDef::default());
                    in_prop_list = false;
                }
                b"PropertyList" if cur_model.is_some() => {
                    let is_field = attr_val(e, b"model").as_deref() == Some("FIELD");
                    in_prop_list = is_field;
                }
                b"Model" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(a) = attr_val(e, b"attr_obj") {
                            m.attr_obj = a;
                        }
                    }
                }
                b"Picture" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(p) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                            m.picture = p;
                        }
                    }
                }
                b"Size" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        m.size_len = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"_Dec" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        m.decimals = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                _ => {}
            },
            Ok(Event::Empty(ref e)) => match e.name().as_ref() {
                b"Model" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(a) = attr_val(e, b"attr_obj") {
                            m.attr_obj = a;
                        }
                    }
                }
                b"Picture" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        if let Some(p) = attr_val(e, b"valUnicode").or_else(|| attr_val(e, b"val")) {
                            m.picture = p;
                        }
                    }
                }
                b"Size" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        m.size_len = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                b"_Dec" if in_prop_list => {
                    if let Some(ref mut m) = cur_model {
                        m.decimals = attr_val(e, b"val").and_then(|s| s.parse().ok());
                    }
                }
                _ => {}
            },
            Ok(Event::End(ref e)) => match e.name().as_ref() {
                b"PropertyList" => {
                    in_prop_list = false;
                }
                b"Object" => {
                    if let (Some(id), Some(m)) = (cur_id.take(), cur_model.take()) {
                        if !m.attr_obj.is_empty() {
                            map.insert(id, m);
                        }
                    }
                    in_prop_list = false;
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
