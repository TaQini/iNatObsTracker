# iNatObsTracker

Generate KML tracks from [iNaturalist](https://www.inaturalist.org/) observations.

iNatObsTracker retrieves observations for a specified iNaturalist user and date range, extracts observations with both GPS coordinates and observation times, and converts them into a KML track that can be viewed in Google Earth and other GIS applications.

> 📖 **Chinese documentation:** [README_zh.md](README_zh.md)

## Features

- Query iNaturalist observations by username

- Specify a start date and end date

- Extract GPS coordinates directly from the iNaturalist API

- Extract observation times

- Generate chronological KML tracks

- Add individual observation placemarks

- Display species names in different formats

- Support iNaturalist locale selection

- Default to Simplified Chinese common names

- No local species database required

- Uses the official iNaturalist API

### 📷 Embedded Observation Photos (new!)

iNatObsTracker can download the first photo of each iNaturalist observation and embed it directly into the generated KMZ file. The photos can then be viewed directly in Google Earth and other applications that support KMZ.

Use the `--photos` option to select the photo size:

- `--photos 1`: large.jpg (default)
- `--photos 2`: medium.jpg
- `--photos 3`: small.jpg
- `--photos 4`: original.jpg
- `--photos 0`: disable photo downloading

## Requirements

- Python 3.8+

- `requests`

Install the dependency:

```bash

pip install requests

```

## Installation

```bash

git clone https://github.com/YOUR_USERNAME/iNatObsTracker.git

cd iNatObsTracker

pip install -r requirements.txt

```

## Basic Usage

```bash

python iNatObsTracker.py USERNAME START_DATE END_DATE

```

Example:

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25

```

The output will be:

```text

taqini_2026-08-20_2026-08-25.kml

```

## Name Display

The `--name-mode` option controls species names in the KML and console output.

### Common name

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --name-mode 1

```

### Scientific name

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --name-mode 2

```

### Common name + scientific name

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --name-mode 0

```

| Value | Description |

|------:|-------------|

| `0` | Common name + scientific name |

| `1` | Common name |

| `2` | Scientific name |

Default: `1`

## Language / Locale

The `--locale` option controls the iNaturalist locale used for localized common names.

Default:

```text

zh-CN

```

Simplified Chinese:

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --locale zh-CN

```

English:

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --locale en-US

```

Traditional Chinese:

```bash

python iNatObsTracker.py taqini 2026-08-20 2026-08-25 --locale zh-TW

```

The localized common name is obtained from the iNaturalist API's `preferred_common_name` field. No local species database is required.

## Output

The generated KML contains a chronological `gx:Track`.

Each track point contains:

- Observation time

- Latitude

- Longitude

For example:

```text

Time:

2026-08-20T08:31:25+08:00

GPS:

34.5295916667, 113.0052833333

```

The KML also contains individual observation placemarks. Each placemark includes:

- Species name

- Observation ID

- Observation time

- Latitude

- Longitude

- Link to the original iNaturalist observation

## Supported Applications

The generated KML can be opened with:

- Google Earth Pro

- Google Earth

- QGIS

- ArcGIS

- Other KML-compatible GIS software

## Command Line Options

```text

python iNatObsTracker.py USERNAME START_DATE END_DATE [OPTIONS]

```

### `--locale`

Specify the iNaturalist locale.

Default:

```text

zh-CN

```

Example:

```bash

--locale en-US

```

### `--name-mode`

Control species name display.

```text

0 = Common name + scientific name

1 = Common name

2 = Scientific name

```

Default:

```text

1

```

### `-o`, `--output`

Specify the output KML filename.

Example:

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    -o birding_track.kml

```

### `--no-placemarks`

Generate only the track and omit individual observation placemarks.

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --no-placemarks

```

### `--delay`

Specify the delay between API requests.

Default: `0.15` seconds.

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --delay 0.5

```

## Typical Workflow

```text

iNaturalist observations

          |

          v

    iNatObsTracker

          |

          v

 GPS + observation time

          |

          v

       KML file

          |

          v

 Google Earth / QGIS / Ovital Map

```

Example:

```bash

python iNatObsTracker.py \

    taqini \

    2026-08-20 \

    2026-08-25 \

    --locale zh-CN \

    --name-mode 1

```

## How It Works

iNatObsTracker uses the official iNaturalist API to retrieve observations.

For each observation, it checks:

```text

location

time_observed_at

taxon.preferred_common_name

taxon.name

```

An observation is included in the track only when both GPS coordinates and observation time are available.

GPS coordinates are read from the iNaturalist `location` field, for example:

```json

{

    "location": "34.5295916667,113.0052833333"

}

```

Observation time is obtained primarily from:

```text

time_observed_at

```

The observations are sorted chronologically and written to a KML `gx:Track`.

## Why iNatObsTracker?

iNaturalist is excellent for recording observations, but observation records are not the same as a continuous GPS track.

iNatObsTracker provides a simple way to reconstruct a time-ordered spatial track from observations made during a birding or biodiversity survey.

It can be useful for:

- Birding trips

- Biodiversity surveys

- Field research

- Naturalist observations

- Reconstructing field routes

- Visualizing observation locations

- Combining species observations with geographic tracks

## Limitations

iNatObsTracker generates a track from observation locations. It is **not** a replacement for a dedicated GPS track recorder.

The generated track only contains locations where observations were made. The line between two observations represents a connection between observation points rather than the actual path traveled between them.

Therefore, the accuracy of the reconstructed track depends on:

- Number of observations

- Spatial distribution of observations

- Accuracy of observation GPS coordinates

- Accuracy of observation timestamps

## API

This project uses the official iNaturalist API:

```text

https://api.inaturalist.org/v1/observations

```

The project does not scrape individual iNaturalist observation pages. This avoids relying on the HTML structure of the iNaturalist website.

## License

MIT License

Copyright (c) 2026

See [LICENSE](LICENSE) for details.

## Disclaimer

This project is an independent open-source tool and is not affiliated with or endorsed by iNaturalist.

Please respect the iNaturalist API terms and usage guidelines when using this software.

