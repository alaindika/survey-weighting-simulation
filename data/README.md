# Data provenance

- Publisher: U.S. Bureau of Labor Statistics (BLS).
- Product: American Time Use Survey, 2024 Activity Summary.
- Source: https://www.bls.gov/tus/data/datafiles-2024.htm
- Archive: https://www.bls.gov/tus/datafiles/atussum-2024.zip
- Required member: `atussum_2024.dat`, CSV-formatted despite its extension.
- Archive SHA-256: `25e070308c103946b7e1f7368526ca494373e35034f75cbdfa8c21c82cafd4e2`.
- Retrieved and verified: December 6, 2026.
- Source records: 7,669; source columns: 396.
- Adult cohort: 7,509 records after excluding 160 people under 18. No other exclusions occurred in the recorded run.
- 1,697 zero-minute records were retained.

Raw files are not included in the source archive or intended for Git commits. Download them through the script. The resulting input hash and actual exclusion counts are recorded in `reports/run_manifest.json`.

## Definitions

| Variable | Meaning |
|---|---|
| TUCASEID | Respondent identifier, loaded as a string |
| TEAGE | Age; grouped 18-34, 35-54, 55-64, 65+; top codes are not treated as exact old ages |
| TESEX | Edited sex, using source codes 1 and 2; not relabelled as gender |
| TUDIARYDAY | Diary day; 1=Sunday, 7=Saturday |
| TUFINLWGT | Original final survey weight |
| t120303 | Television and movies, not religious, in minutes |
| t120304 | Religious television, in minutes |

The outcome includes both television variables and retains zeros. Negative missing-value codes are not turned into zero. Weighting categories and the adult restriction are fixed before the simulation.

Dictionary: https://www.bls.gov/tus/dictionaries/atusintcodebk24.pdf

Lexicon: https://www.bls.gov/tus/lexicons/lexiconnoex2024.pdf

User guide: https://www.bls.gov/tus/atususersguide.pdf

## Reuse

BLS states that its published material is public domain except previously copyrighted photographs and illustrations, and asks for attribution: https://www.bls.gov/opub/copyright-information.htm

The MIT project license does not relicense BLS data. No BLS logo or restricted clinical data is included.

