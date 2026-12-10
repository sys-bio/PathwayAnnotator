//! Dumps every species of the cached curated models, for planning protein
//! support: model, test set or not, id, name, resolution against the
//! training pack, model taxon, and all biology terms.
use annot_model::{Element, Resolution};

fn clean(s: &str) -> String {
    s.replace(['\t', '\n', '\r'], " ")
}

fn main() {
    // The repository root: the first argument, else two folders up.
    let root = std::env::args().nth(1).unwrap_or_else(|| "../..".to_string());
    let pack = kpack::decode(&std::fs::read(format!("{root}/packs/kpack-train.bin")).unwrap()).unwrap();
    let mut files: Vec<_> = std::fs::read_dir(format!("{root}/data/cache/biomodels"))
        .unwrap()
        .filter_map(|e| e.ok().map(|e| e.path()))
        .filter(|p| p.extension().is_some_and(|x| x == "xml"))
        .collect();
    files.sort();
    println!("model\ttest\ttaxon\tindex\tid\tname\tresolution\tterms");
    for path in files {
        let id = path.file_stem().unwrap().to_string_lossy().to_string();
        let digits: String = id.chars().filter(char::is_ascii_digit).collect();
        let test = digits.parse::<u64>().is_ok_and(|n| n % 5 == 0);
        let Ok(xml) = std::fs::read_to_string(&path) else { continue };
        let Ok(w) = annot_model::load_sbml(&xml) else {
            eprintln!("unreadable {id}");
            continue;
        };
        let m = w.engine_model();
        let taxon = w.model_taxon().map(|t| t.to_string()).unwrap_or_default();
        for (i, s) in m.species.iter().enumerate() {
            let el = Element::Species(i);
            let res = match w.resolution(&pack, el) {
                Resolution::Unannotated => "unannotated",
                Resolution::OutsidePack => "outside",
                Resolution::Known { .. } => "known",
            };
            let terms: Vec<String> = w
                .terms(el)
                .into_iter()
                .filter(|t| !t.model)
                .map(|t| format!("{}|{}", t.qualifier, t.uri))
                .collect();
            println!(
                "{id}\t{test}\t{taxon}\t{i}\t{}\t{}\t{res}\t{}",
                clean(&s.id),
                clean(s.name.as_deref().unwrap_or("")),
                clean(&terms.join(" "))
            );
        }
    }
}
