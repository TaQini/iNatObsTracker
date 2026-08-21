# iNatObsTracker

Generate KML/KMZ tracks from [iNaturalist](https://www.inaturalist.org/) observations.

iNatObsTracker retrieves observations using flexible query filters (user, geographic range, bounding box, month, taxon, quality grade) and a date range, extracts observations with both GPS coordinates and observation times, and converts them into a KML/KMZ track viewable in Google Earth, QGIS, and other GIS applications.

> 📖 **中文文档:** [README_zh.md](README_zh.md)

## Features

### Query Filters

- **By user** (`--user` / `-u`): filter by iNaturalist username
- **By circle** (`--range` / `-r`): filter by geographic circle (center + radius in km)
- **By bounding box** (`--bbox` / `-b`): filter by rectangular area (SW + NE corners)
- **By place** (`--place` / `-p`): filter by iNaturalist place ID (e.g. `6907`)
- **By month** (`--month` / `-m`): filter by month(s), e.g. `7,8` for July and August
- **By taxon** (`--taxon` / `-t`): smart detection — numeric values (e.g. `343621`) treated as specific `taxon_id`; names (e.g. `Insecta,Aves`) treated as `iconic_taxa` groups
- **By taxon ID** (`--taxon-id`): filter by a specific taxon ID (species/genus/etc.)
- **By quality grade** (`--quality` / `-q`): filter by `research` or `needs_id`
- **Easy mode** (`--url`): paste an iNaturalist observations URL to auto-extract all parameters
- At least one of `--user`, `--range`, `--bbox`, or `--place` is required; all filters can be combined

### Observation Data

- Extract GPS coordinates directly from the iNaturalist API
- Extract observation times
- Generate chronological KML tracks (`gx:Track`)
- Add individual observation placemarks
- Display species names in common, scientific, or both formats
- Support iNaturalist locale selection (default: Simplified Chinese)
- No local species database required
- Uses the official iNaturalist API

### Placemark Organization & Icons

- **Taxon subfolders**: placemarks grouped under `Observations` by `iconic_taxon_name` (Insecta, Aves, Plantae, etc.)
- **Color-coded icons** by taxonomic group (7 colors)
- **Research-grade circle icons**: observations with `quality_grade=research` use a circle icon; others use a blank paddle
- **Obscured coordinate marker**: placemark name prefixed with `*` when `geoprivacy=obscured`

### Placemark Descriptions

Each placemark balloon includes:

- **Title**: common name (clickable, links to the iNaturalist taxon page) + scientific name + quality grade badge (all on one line)
  - Research grade: light green background, white text "研究级"
  - Needs ID: light yellow background, gray text "待鉴定"
  - Casual: gray background, gray text "随意"
- Observation date (formatted as `YYYY-MM-DD HH:MM:SS`)
- Location description (`place_guess` field, e.g. "Beijing, Beijing, CN")
- Location coordinates (latitude, longitude) + geoprivacy status (if set)
- **Observation ID** as a clickable link to the original iNaturalist observation
- **Observer username** as a clickable link to their iNaturalist profile
- **Taxonomy hierarchy tree**: full classification chain from kingdom to species, iNat-style nested indented display, each taxon clickable; current species highlighted
- **Photo size switcher** (4 buttons: small / medium / large / original)
- **Embedded photos** with inline "查看更多" expand (no external redirect)
- **Photo copyright/attribution** (deduplicated, small gray text)

### Photo Embedding

- Default photo size: `large` (`--photos 1`, always on by default)
- Three photo source modes (`--mode`): `online`, `offline`, `mixed`
- Only the first photo shown by default; click "查看更多" to inline-expand the rest
- **Photo size switcher**: four buttons (`small`, `medium`, `large`, `original`) above the photos — click to instantly switch all photo URLs to the selected size
- Copyright info shown for every observation (single or multiple photos)

### Output

- KMZ output with embedded or online-referenced photos
- Track (`iNaturalist Track`) hidden by default — toggle on in the layer panel
- Output filename auto-generated from filter and date range

## Quick Start

```bash
pip install requests
```

### By user

```bash
python iNatObsTracker.py 2026-08-20 2026-08-25 --user taqini
```

### By geographic circle

```bash
python iNatObsTracker.py 2026-08-20 -r 34.5978 113.8550 5.0
```

### By bounding box

```bash
python iNatObsTracker.py 2026-08-20 -b 34.4557 112.9042 34.5123 112.9668
```

### By place ID

```bash
python iNatObsTracker.py 2026-08-20 -p 6907
```

### By specific species (`-t` with numeric ID)

```bash
python iNatObsTracker.py 1999-08-20 2026-08-20 -t 343621 -u taqini
```

`-t` auto-detects: numeric values → specific `taxon_id`; names (e.g. `Insecta,Aves`) → `iconic_taxa` groups.

### Paste an iNaturalist URL (auto-extract all params)

```bash
python iNatObsTracker.py --url "https://www.inaturalist.org/observations?d1=2024-08-07&place_id=6907&user_id=renko30830&iconic_taxa=Aves"
```

### Combined filters

```bash
python iNatObsTracker.py 2020-01-01 2026-12-31 -r 34.5 113.8 50 -m 7,8 -t Insecta,Aves -q research
```

## Query Filters

### Required (at least one)

| Option | Args | Description |
|--------|------|-------------|
| `-u`, `--user` | `USERNAME` | iNaturalist username |
| `-r`, `--range` | `LAT LNG RADIUS` | Geographic circle, radius in km |
| `-b`, `--bbox` | `SWLAT SWLNG NELAT NELNG` | Rectangular area, SW corner + NE corner |
| `-p`, `--place` | `PLACE_ID` | iNaturalist place ID (e.g. `6907`) |

### Optional (can be combined with any required filter)

| Option | Args | Description |
|--------|------|-------------|
| `-m`, `--month` | `MONTHS` | Comma-separated months (1–12), e.g. `7,8` |
| `-t`, `--taxon` | `TAXA` | Taxon filter: numeric (e.g. `343621`) → specific `taxon_id`; names (e.g. `Insecta,Aves`) → `iconic_taxa` groups |
| `--taxon-id` | `TAXON_ID` | Specific taxon ID (species/genus/etc.), e.g. `1455918` |
| `-q`, `--quality` | `research` / `needs_id` | Quality grade filter |
| `--url` | `URL` | Paste an iNaturalist observations URL to auto-extract all parameters |

**`--taxon` usage:** numeric values (e.g. `343621`) → specific `taxon_id`; names → `iconic_taxa` groups. Valid group names: `Aves`, `Insecta`, `Plantae`, `Fungi`, `Mammalia`, `Reptilia`, `Amphibia`, `Arachnida`, `Mollusca`, `Actinopterygii`, `Protozoa`, `Chromista`

## Date Range

Positional arguments. Required unless `--url` provides `d1`/`d2`:

```bash
python iNatObsTracker.py START_DATE [END_DATE]
```

- Single date: `2026-08-20` (end date defaults to same day)
- Range: `2026-08-13 2026-08-20`

## Photo Options

### `--photos` (default: `1`)

| Value | Size |
|------:|------|
| `0` | Disabled |
| `1` | large.jpg (default) |
| `2` | medium.jpg |
| `3` | small.jpg |
| `4` | original.jpg |

### `--mode` (default: `online`)

| Mode | Download | First photo | Remaining photos |
|------|----------|-------------|------------------|
| `online` | none | online URL | online URL |
| `offline` | all | local | local |
| `mixed` | first only | local | online URL |

## Name Display (`--name-mode`, default: `1`)

| Value | Display |
|------:|---------|
| `0` | Common name + scientific name |
| `1` | Common name |
| `2` | Scientific name |

## Locale (`--locale`, default: `zh-CN`)

Controls the iNaturalist locale for localized common names. Examples: `zh-CN`, `en-US`, `zh-TW`.

## Taxon Color Reference

Placemark icons are color-coded by `iconic_taxon_name`:

| Color | Taxonomic groups |
|-------|-----------------|
| Blue | Amphibians, Birds, Ray-finned fishes, Mammals, Reptiles, Other animals |
| Red | Mollusks, Arachnids, Insects |
| Green | Plants |
| Pink | Fungi |
| Brown | Chromista |
| Purple | Protozoans |
| Black | Unknown |

Research-grade observations use a **circle** icon (`wht-circle.png`); all others use a **blank paddle** (`wht-blank.png`). Colors apply to both shapes.

## Other Options

| Option | Description | Default |
|--------|-------------|---------|
| `-o`, `--output` | Output KMZ filename | auto-generated |
| `--no-placemarks` | Generate only the track, omit placemarks | off |
| `--delay` | Delay between API requests (seconds) | `0.15` |

## Supported Applications

- Google Earth Pro / Google Earth
- QGIS
- ArcGIS
- Ovital Map (奥维地图)
- Other KML/KMZ-compatible GIS software

## How It Works

iNatObsTracker uses the official iNaturalist API (`https://api.inaturalist.org/v1/observations`). For each observation it reads:

- `location` — GPS coordinates
- `time_observed_at` — observation time
- `taxon.preferred_common_name` — localized common name
- `taxon.name` — scientific name
- `taxon.iconic_taxon_name` — taxonomic group for coloring and grouping
- `taxon.min_species_taxon_id` — species ID (used for common name link)
- `taxon.ancestor_ids` — list of ancestor taxon IDs (used to build the taxonomy hierarchy tree)
- `geoprivacy` — coordinate privacy status
- `quality_grade` — research / needs_id / casual
- `place_guess` — location description
- `user.login` — observer username
- `photos[].attribution` / `photos[].license_code` — photo copyright

After fetching observations, the tool batch-queries the taxa API (`https://api.inaturalist.org/v1/taxa?id=...`) to retrieve names, ranks, and localized common names for all ancestor taxa, used to build the taxonomy hierarchy tree.

An observation is included only when both GPS coordinates and observation time are available. Observations are sorted chronologically and written to a KML `gx:Track`.

## Limitations

iNatObsTracker generates a track from observation locations — it is **not** a replacement for a dedicated GPS track recorder. The line between two observations represents a spatial connection, not the actual path traveled. Track accuracy depends on observation count, spatial distribution, GPS accuracy, and timestamp accuracy.

## License

MIT License. Copyright (c) 2026. See [LICENSE](LICENSE) for details.

## Disclaimer

This project is an independent open-source tool and is not affiliated with or endorsed by iNaturalist. Please respect the iNaturalist API terms and usage guidelines.
