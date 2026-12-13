# pbmax-content

Offline content packs for Zadly, the offline-first travel companion app.
The app reads the catalogue from
`https://github.com/baker1000/pbmax-content/releases/latest/download/manifest.json`.

## Layout

```
pipeline/          builds the country packs (guide, phrases, emergency numbers,
                   places, offline map) and the visa-rule packs
data/countries.json  country list shared with the app (Wikidata, CC0)
content/packs/     hand-written pack sources (pack-meta.json + index.json + files)
tools/make_packs.py  zips every pack and writes dist/manifest.json
.github/workflows/content-packs.yml  weekly build and release (Mondays 03:17 UTC)
privacy-policy.html  the app's privacy policy (GitHub Pages)
```

To build and publish by hand: Actions → content-packs → Run workflow, with
"Publish a release" ticked.

## Sources and licences

- Travel guides: Wikivoyage contributors, CC BY-SA 4.0 (machine-translated parts are marked).
- Visa rules: Wikipedia contributors, CC BY-SA 4.0.
- Facts: Wikidata, CC0.
- Places and offline maps: © OpenStreetMap contributors, ODbL 1.0; maps from the Protomaps basemap.
- Translation models: OPUS-MT (Helsinki-NLP), CC BY 4.0 / Apache-2.0.
- Free-books catalogue (`books-gutenberg`): Project Gutenberg catalogue data, public domain. Only books public domain in the USA whose credited people all died at least 71 years ago; the app downloads the books themselves from the official mirror gutenberg.pglaf.org.
- Hand-written packs in `content/packs`: CC BY 4.0 unless stated in the pack.
