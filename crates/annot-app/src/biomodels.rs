//! The curated BioModels, read straight from GitHub as BioModelsViewer
//! (https://sys-bio.github.io/BioModelsViewer/) reads them: the metadata
//! index from sys-bio/biomodels_cache and the SBML files from
//! sys-bio/BiomodelsStore. Nothing is fetched until the user opens the
//! BioModels search.

use std::collections::{BTreeMap, HashMap};

use crate::browser::fetch_text;

/// Metadata for every curated model, one JSON object keyed by model id
/// (about 2 MB).
const INDEX_URL: &str = "https://raw.githubusercontent.com/sys-bio/biomodels_cache/main/cache/biomodels_cache.json";

/// Model id to SBML file name, published by BioModelsViewer's deploy
/// workflow beside its page (the file names in the store vary).
const MANIFEST_URL: &str = "https://sys-bio.github.io/BioModelsViewer/sbml_files.json";

/// The folder holding a model's SBML file. Each folder holds one file, whose
/// name varies: usually `<id>_url.xml`, but also `<id>.xml`, `Wang2016_1.xml`...
fn store_folder(id: &str) -> String {
    format!("https://raw.githubusercontent.com/sys-bio/BiomodelsStore/main/biomodels/{id}")
}

/// The model's page on the EBI BioModels site.
pub fn biomodels_page(id: &str) -> String {
    format!("https://www.ebi.ac.uk/biomodels/{id}")
}

/// One model's metadata.
#[derive(Debug, Clone, PartialEq)]
pub struct ModelEntry {
    pub id: String,
    pub name: String,
    pub title: String,
    pub authors: Vec<String>,
    pub journal: String,
    pub year: Option<i32>,
    pub synopsis: String,
}

/// The index, sorted by model id, with its search index and the store's
/// file names (if they could be read).
pub struct Catalog {
    pub entries: Vec<ModelEntry>,
    pub search: crate::bmsearch::SearchIndex,
    manifest: Option<HashMap<String, String>>,
}

/// Downloads the index and the file-name manifest.
pub async fn fetch_catalog() -> Result<Catalog, String> {
    let text = fetch_text(INDEX_URL)
        .await
        .map_err(|e| format!("the BioModels index could not be downloaded: {e}"))?;
    let entries = parse_index(&text)?;
    let manifest = match fetch_text(MANIFEST_URL).await {
        Ok(t) => serde_json::from_str::<HashMap<String, String>>(&t).ok(),
        Err(_) => None,
    };
    let search = crate::bmsearch::SearchIndex::new(&entries);
    Ok(Catalog { entries, search, manifest })
}

impl Catalog {
    /// Downloads a model's SBML. The file is named by the manifest if it is
    /// there, else `<id>_url.xml` is tried, and last the GitHub API is asked
    /// (unauthenticated, it allows 60 calls an hour, so it is the last resort).
    pub async fn fetch_sbml(&self, id: &str) -> Result<String, String> {
        if let Some(file) = self.manifest.as_ref().and_then(|m| m.get(id)) {
            return fetch_text(&format!("{}/{file}", store_folder(id))).await;
        }
        if let Ok(xml) = fetch_text(&format!("{}/{id}_url.xml", store_folder(id))).await {
            return Ok(xml);
        }
        let api = format!("https://api.github.com/repos/sys-bio/BiomodelsStore/contents/biomodels/{id}");
        let listing: serde_json::Value = serde_json::from_str(&fetch_text(&api).await?)
            .map_err(|e| format!("the store's file list for {id} could not be read: {e}"))?;
        let url = listing
            .as_array()
            .into_iter()
            .flatten()
            .find(|f| f["name"].as_str().is_some_and(|n| n.ends_with(".xml")))
            .and_then(|f| f["download_url"].as_str())
            .ok_or_else(|| format!("the store has no SBML file for {id}"))?
            .to_string();
        fetch_text(&url).await
    }
}

/// Parses the index, sorted by model id.
pub fn parse_index(text: &str) -> Result<Vec<ModelEntry>, String> {
    let raw: BTreeMap<String, serde_json::Value> =
        serde_json::from_str(text).map_err(|e| format!("the BioModels index could not be read: {e}"))?;
    let string = |v: &serde_json::Value, key: &str| v[key].as_str().unwrap_or_default().to_string();
    Ok(raw
        .into_iter()
        .map(|(key, v)| {
            // A string in all but one entry, which has a number.
            let date = match &v["date"] {
                serde_json::Value::String(s) => s.clone(),
                serde_json::Value::Number(n) => n.to_string(),
                _ => String::new(),
            };
            let id = Some(string(&v, "model_id")).filter(|s| !s.is_empty()).unwrap_or(key);
            ModelEntry {
                id,
                name: string(&v, "name"),
                title: string(&v, "title"),
                authors: v["authors"]
                    .as_array()
                    .into_iter()
                    .flatten()
                    .filter_map(|a| a.as_str().map(str::to_string))
                    .collect(),
                journal: string(&v, "journal"),
                year: first_year(&date),
                synopsis: string(&v, "synopsis"),
            }
        })
        .collect())
}

/// The first run of four digits in a date, as a year.
fn first_year(date: &str) -> Option<i32> {
    let bytes = date.as_bytes();
    bytes
        .windows(4)
        .position(|w| w.iter().all(u8::is_ascii_digit))
        .and_then(|i| date[i..i + 4].parse().ok())
}

/// "Edelstein, Schaad et al." style author list, for a result row.
pub fn short_authors(authors: &[String]) -> String {
    // Names come both ways round ("S J Edelstein", "Teusink B"): the
    // surname is the last word that is not just initials. A few old entries
    // are in capitals ("HODGKIN AL"): there the longest word, title-cased.
    let surname = |a: &String| {
        let words: Vec<&str> = a.split_whitespace().map(|w| w.trim_end_matches('.')).collect();
        if let Some(w) = words.iter().rev().find(|w| w.chars().any(char::is_lowercase)) {
            return w.to_string();
        }
        let longest = words.iter().copied().rev().max_by_key(|w| w.chars().count()).unwrap_or("");
        let mut chars = longest.chars();
        chars
            .next()
            .map(|c| c.to_string() + &chars.as_str().to_lowercase())
            .unwrap_or_default()
    };
    match authors {
        [] => String::new(),
        [a] => surname(a),
        [a, b] => format!("{} and {}", surname(a), surname(b)),
        [a, ..] => format!("{} et al.", surname(a)),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_string_and_number_dates() {
        let json = r#"{
            "BIOMD0000000002": {"model_id": "BIOMD0000000002", "name": "B", "authors": ["X Y"],
                "title": "t", "synopsis": "s", "citation": null, "date": 1997, "journal": "J", "url": "u"},
            "BIOMD0000000001": {"model_id": "BIOMD0000000001", "name": "A", "authors": [],
                "title": "t", "synopsis": "s", "citation": "c", "date": "1996-05", "journal": "J", "url": "u"}
        }"#;
        let entries = parse_index(json).unwrap();
        assert_eq!(entries[0].id, "BIOMD0000000001");
        assert_eq!(entries[0].year, Some(1996));
        assert_eq!(entries[1].year, Some(1997));
        assert_eq!(entries[1].authors, vec!["X Y".to_string()]);
    }

    #[test]
    fn short_author_lists() {
        let a = |v: &[&str]| v.iter().map(|s| s.to_string()).collect::<Vec<_>>();
        assert_eq!(short_authors(&a(&["J J Tyson"])), "Tyson");
        assert_eq!(short_authors(&a(&["Teusink B", "C D", "E F"])), "Teusink et al.");
        assert_eq!(short_authors(&a(&["Ann Bell", "Cy Dee"])), "Bell and Dee");
        assert_eq!(short_authors(&a(&["HODGKIN AL", "HUXLEY AF."])), "Hodgkin and Huxley");
        assert_eq!(short_authors(&a(&["C M Brands", "M A van Boekel"])), "Brands and Boekel");
    }
}
