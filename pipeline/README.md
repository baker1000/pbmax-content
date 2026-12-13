# Zadly content pipeline

Builds one offline travel-guide pack per country and language (ar, de, en,
fr, tr). It runs on GitHub Actions (`.github/workflows/content-packs.yml`),
never in the app, and publishes zips plus `manifest.json` as a release of
`baker1000/pbmax-content`.

## Sources and licences

| Data | Source | How | Licence |
|---|---|---|---|
| Guide text: getting in, getting around, sights, money, food, where to stay, safety and scams, health, customs, phone/internet | Wikivoyage (en, de, fr, tr editions) | MediaWiki Action API `action=parse` (rendered HTML), split by level-2 headings | CC BY-SA 4.0, source URL with revision id in every text |
| Capital, currency, emergency numbers and their use, plugs, voltage, frequency, UTC offsets, driving side, official languages, calling code | Wikidata | Query Service (SPARQL) | CC0 |
| Hospitals, pharmacies, free WiFi, fast food/markets/supermarkets, stations and airports | OpenStreetMap via Geofabrik country extracts | osmium-tool `tags-filter` + pyosmium | ODbL 1.0, "© OpenStreetMap contributors" |
| Offline country map (`map-<cc>`): streets, places, borders, vector tiles up to zoom 14 | Protomaps daily basemap build (from OpenStreetMap), never hotlinked by the app | go-pmtiles `extract --region` with the country boundary from the OSM extract, `mappack.py` | ODbL 1.0 Produced Work, "Protomaps © OpenStreetMap" shown on the map |
| Taxi, help, doctor, police and basic phrases | English Wikivoyage phrasebooks of each official language | `phrasebook.py`, fixed prompts word for word | CC BY-SA 4.0, revision link and date |
| Visa requirement, allowed stay and notes per destination, one pack per passport (`visa-<cc>`) | English Wikipedia "Visa requirements for … citizens" articles (found via Wikidata Q28739943 / P2360) | MediaWiki Action API `action=parse`, first table | CC BY-SA 4.0, article URL with revision id and date in every pack |
| Country names, official languages, foreign ministry website (bundled in the app) | Wikidata | Query Service, `countries.py` | CC0 |
| Machine translation of sections a language edition lacks (all Arabic text: there is no Arabic Wikivoyage) | OPUS-MT (Helsinki-NLP) on Hugging Face | transformers, CPU | Models: CC BY 4.0 (en-ar tc-big, en-tr tc-big, en-de), Apache-2.0 (en-fr). Output stays CC BY-SA 4.0 |

Every text item ends with its source, licence and last-edit date;
machine-translated items carry a warning line. `guide.json` in each pack
lists the same per section, and `places.geojson` carries the ODbL notice.

No facts are typed in by hand. A fact the source does not have shows
"Not available in the source".

## Etiquette

- Wikimedia: set the `ZADLY_PIPELINE_UA` repository variable to a User-Agent
  with contact information (required by the Wikimedia User-Agent policy).
  Requests are serial with a 1 s gap, gzip, `maxlag=5`, and back off on 429.
- OpenStreetMap: no Overpass queries; one Geofabrik extract per country per
  week, checked with its `.md5`.

## Run locally

    pip install -r requirements.txt   # torch: --index-url https://download.pytorch.org/whl/cpu
    python -m pytest -q
    python -m zadly_pipeline.geofabrik AE        # which extract, whole or clip
    python -m zadly_pipeline.build --country JO --out ../generated \
        --osm jordan-latest.osm.pbf --mt-cache mt-cache/JO.json
    python ../tools/make_packs.py --src ../generated --dist ../dist --base-url https://…

`--no-mt` skips translation (sections missing in a language are left out).

## Pack layout

    guide-jo-ar/
      pack-meta.json      id, version (YYYY.MM.DD), category "guide", country,
                          language, titles in 5 languages, licence, attribution
      index.json          items of type "text" the app indexes and searches
      facts.txt           Wikidata facts
      get_in.txt …        Wikivoyage sections (see wikivoyage.SECTION_KEYS)
      places-*.txt        hospitals, pharmacies, free WiFi with coordinates
      places.geojson      all places, for the offline map (M6)
      guide.json          per-section source, edition, revision, date, MT flag
