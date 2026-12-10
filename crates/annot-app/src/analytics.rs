//! Visitor counting with GoatCounter (hsauro-annotator.goatcounter.com).
//!
//! The counting script is loaded by `index.html`. It records each page
//! load, and ignores visits from localhost and private networks, so
//! `trunk serve` is not counted. Here the page also records each model
//! opened, as an event without the model's name or contents, and reads the
//! page's visit count to show it.
//!
//! An ad blocker may block GoatCounter; then nothing is counted or shown,
//! and nothing else is affected.

use wasm_bindgen::{JsCast, JsValue};

/// The GoatCounter site; `index.html` names the same one.
pub const SITE: &str = "https://hsauro-annotator.goatcounter.com";

/// Records that a model was opened, as the event `model-opened`. Nothing
/// about the model is sent: a user's model may be unpublished.
pub fn count_model_opened() {
    let _ = try_count_event("model-opened", "Model opened");
}

/// Records that the built-in example was opened, as the event
/// `example-opened`, apart from the user's own models.
pub fn count_example_opened() {
    let _ = try_count_event("example-opened", "Example opened");
}

/// Records that a curated BioModels model was opened, as the event
/// `biomodels/<id>`, titled with its name. These models are public, so
/// naming them shows which ones people annotate.
pub fn count_biomodels_opened(id: &str, name: &str) {
    let _ = try_count_event(&format!("biomodels/{id}"), name);
}

fn try_count_event(path: &str, title: &str) -> Option<()> {
    let window = web_sys::window()?;
    let goatcounter = js_sys::Reflect::get(&window, &JsValue::from_str("goatcounter")).ok()?;
    let count = js_sys::Reflect::get(&goatcounter, &JsValue::from_str("count"))
        .ok()?
        .dyn_into::<js_sys::Function>()
        .ok()?;
    let vars = js_sys::Object::new();
    js_sys::Reflect::set(&vars, &"path".into(), &path.into()).ok()?;
    js_sys::Reflect::set(&vars, &"title".into(), &title.into()).ok()?;
    js_sys::Reflect::set(&vars, &"event".into(), &JsValue::TRUE).ok()?;
    count.call1(&goatcounter, &vars).ok()?;
    Some(())
}

/// The number of visits to this page, formatted by GoatCounter ("1,234"),
/// or `None` if it cannot be read (the site's "allow using the visitor
/// counter" setting is off, or GoatCounter is blocked).
pub async fn visit_count() -> Option<String> {
    let path = web_sys::window()?.location().pathname().ok()?;
    let encoded: String = js_sys::encode_uri_component(&path).into();
    let text = crate::browser::fetch_text(&format!("{SITE}/counter/{encoded}.json"))
        .await
        .ok()?;
    let json: serde_json::Value = serde_json::from_str(&text).ok()?;
    match &json["count"] {
        serde_json::Value::String(s) => Some(s.trim().to_string()),
        serde_json::Value::Number(n) => Some(n.to_string()),
        _ => None,
    }
}
