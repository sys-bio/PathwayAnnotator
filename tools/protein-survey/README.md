# Protein survey

Step 1 of the version 2 plan (proteins): what the curated BioModels'
protein annotations look like. The results, with their caveats, are in
DESIGN.md ("Protein survey", under "Planned for version 2").

Needs the benchmark's inputs: `packs/kpack-train.bin` and the cached
models in `data/cache/biomodels` (see the main README).

From this folder:

```
cargo run --release > species.tsv     # every species: name, id, taxon, MIRIAM terms
python fetch.py                       # UniProt organism and names for each accession (network) -> uniprot.json
python analyse.py                     # namespaces, organisms, qualifiers, names, coverage, complexes
python dig.py                         # taxon mismatches, concentration by model, complexes
python without470.py                  # the same without BIOMD0000000470; combined name coverage
```

`ns.py` reads `species.tsv` and parses identifiers.org and MIRIAM URNs.
`species.tsv` and `uniprot.json` are generated and not kept in git. UniProt
changes over time, so a later run can resolve a few accessions differently.
