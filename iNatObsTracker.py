#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
iNatObsTracker
==============

根据 iNaturalist 用户名和观察日期范围，
获取该用户指定日期范围内的所有 observations，
提取 GPS 坐标和观察时间，
生成 KML/KMZ 轨迹。

同时可以选择下载每条 observation 的第一张照片，
并将照片打包进 KMZ 文件。

Usage
-----

单日：

    python iNatObsTracker.py USERNAME DATE

例如：

    python iNatObsTracker.py taqini 2026-08-20


日期范围：

    python iNatObsTracker.py USERNAME START_DATE END_DATE

例如：

    python iNatObsTracker.py taqini 2026-08-20 2026-08-25


Name display
------------

    --name-mode 1
        标签显示俗名

    --name-mode 2
        标签显示学名

    --name-mode 0
        标签显示俗名 + 学名

Default:

    --name-mode 1


Locale
------

Default:

    --locale zh-CN


Photos
------

默认不下载照片：

    --photos 0

下载第一张照片：

    --photos 1
        large.jpg

    --photos 2
        medium.jpg

    --photos 3
        small.jpg

    --photos 4
        original.jpg


Output
------

默认：

    USERNAME_START_DATE_END_DATE.kmz


Requirements
------------

    pip install requests
"""

import argparse
import html
import re
import sys
import time
import tempfile
import zipfile

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests


# ============================================================
# Configuration
# ============================================================

API_URL = (
    "https://api.inaturalist.org/v1/observations"
)

PER_PAGE = 200

REQUEST_TIMEOUT = 30

MAX_RETRIES = 3

RETRY_DELAY = 2.0

REQUEST_DELAY = 0.15

HEADERS = {
    "User-Agent": (
        "iNatObsTracker/1.0 "
        "(https://www.inaturalist.org/)"
    ),
    "Accept": "application/json",
}


# ============================================================
# Argument parsing
# ============================================================

def parse_args():

    parser = argparse.ArgumentParser(
        description=(
            "Generate a KML/KMZ track from "
            "iNaturalist observations."
        )
    )

    # --------------------------------------------------------
    # Username
    # --------------------------------------------------------

    parser.add_argument(
        "username",
        help=(
            "iNaturalist username, "
            "e.g. taqini"
        ),
    )

    # --------------------------------------------------------
    # Start date
    # --------------------------------------------------------

    parser.add_argument(
        "start_date",
        help=(
            "Start date, "
            "format YYYY-MM-DD"
        ),
    )

    # --------------------------------------------------------
    # End date
    # --------------------------------------------------------

    parser.add_argument(
        "end_date",
        nargs="?",
        default=None,
        help=(
            "End date, format YYYY-MM-DD. "
            "If omitted, same as start date."
        ),
    )

    # --------------------------------------------------------
    # Locale
    # --------------------------------------------------------

    parser.add_argument(
        "--locale",
        default="zh-CN",
        help=(
            "iNaturalist locale used for "
            "preferred_common_name "
            "(default: zh-CN)"
        ),
    )

    # --------------------------------------------------------
    # Name mode
    # --------------------------------------------------------

    parser.add_argument(
        "--name-mode",
        type=int,
        choices=[0, 1, 2],
        default=1,
        help=(
            "Name display mode: "
            "1=common name, "
            "2=scientific name, "
            "0=both "
            "(default: 1)"
        ),
    )

    # --------------------------------------------------------
    # Photos
    # --------------------------------------------------------

    parser.add_argument(
        "--photos",
        type=int,
        choices=[0, 1, 2, 3, 4],
        default=0,
        help=(
            "Download the first observation photo: "
            "0=disabled, "
            "1=large, "
            "2=medium, "
            "3=small, "
            "4=original "
            "(default: 0)"
        ),
    )

    # --------------------------------------------------------
    # Output
    # --------------------------------------------------------

    parser.add_argument(
        "-o",
        "--output",
        help=(
            "Output KMZ filename"
        ),
    )

    # --------------------------------------------------------
    # No placemarks
    # --------------------------------------------------------

    parser.add_argument(
        "--no-placemarks",
        action="store_true",
        help=(
            "Do not create individual "
            "observation placemarks "
            "in the KMZ."
        ),
    )

    # --------------------------------------------------------
    # Request delay
    # --------------------------------------------------------

    parser.add_argument(
        "--delay",
        type=float,
        default=REQUEST_DELAY,
        help=(
            "Delay between API requests "
            f"(default: {REQUEST_DELAY}s)"
        ),
    )

    return parser.parse_args()


# ============================================================
# Date validation
# ============================================================

def validate_date(
    date_string: str,
) -> str:

    try:

        datetime.strptime(
            date_string,
            "%Y-%m-%d",
        )

    except ValueError:

        raise ValueError(
            f"Invalid date: {date_string}. "
            "Expected format YYYY-MM-DD."
        )

    return date_string


def validate_date_range(
    start_date: str,
    end_date: str,
):

    start = datetime.strptime(
        start_date,
        "%Y-%m-%d",
    )

    end = datetime.strptime(
        end_date,
        "%Y-%m-%d",
    )

    if start > end:

        raise ValueError(
            "Start date must not be later "
            "than end date."
        )


# ============================================================
# HTTP request with retry
# ============================================================

def request_with_retry(
    session: requests.Session,
    url: str,
    params: Optional[
        Dict[str, Any]
    ] = None,
) -> Optional[requests.Response]:

    for attempt in range(
        1,
        MAX_RETRIES + 1,
    ):

        try:

            response = session.get(
                url,
                params=params,
                timeout=REQUEST_TIMEOUT,
            )

            if response.status_code == 200:

                return response

            print(
                f"  HTTP {response.status_code} "
                f"(attempt "
                f"{attempt}/{MAX_RETRIES})"
            )

        except requests.RequestException as e:

            print(
                f"  Request failed: {e} "
                f"(attempt "
                f"{attempt}/{MAX_RETRIES})"
            )

        if attempt < MAX_RETRIES:

            time.sleep(
                RETRY_DELAY
            )

    return None


# ============================================================
# Get observations
# ============================================================

def get_observations(
    session: requests.Session,
    username: str,
    start_date: str,
    end_date: str,
    locale: str,
    delay: float,
) -> List[Dict[str, Any]]:

    observations = []

    page = 1

    print()
    print("=" * 60)
    print("Fetching iNaturalist observations")
    print("=" * 60)

    print(
        f"User        : {username}"
    )

    print(
        f"Start date  : {start_date}"
    )

    print(
        f"End date    : {end_date}"
    )

    print(
        f"Locale      : {locale}"
    )

    print()

    while True:

        params = {
            "user_id": username,

            "d1": start_date,

            "d2": end_date,

            "per_page": PER_PAGE,

            "page": page,

            "order_by": "observed_on",

            "order": "asc",

            "locale": locale,
        }

        response = request_with_retry(
            session=session,
            url=API_URL,
            params=params,
        )

        if response is None:

            raise RuntimeError(
                "Failed to retrieve observations "
                "from iNaturalist API."
            )

        try:

            data = response.json()

        except ValueError:

            raise RuntimeError(
                "iNaturalist API returned "
                "invalid JSON."
            )

        results = data.get(
            "results",
            [],
        )

        if not results:

            break

        observations.extend(
            results
        )

        print(
            f"  Page {page}: "
            f"{len(results)} observations"
        )

        if len(results) < PER_PAGE:

            break

        page += 1

        if delay > 0:

            time.sleep(delay)

    print()

    print(
        f"Total observations: "
        f"{len(observations)}"
    )

    return observations


# ============================================================
# Extract GPS
# ============================================================

def extract_gps(
    observation: Dict[str, Any],
) -> Optional[
    Tuple[float, float]
]:

    """
    Extract GPS coordinates from:

        observation["location"]

    Example:

        "34.5295916667,113.0052833333"

    Returns:

        (latitude, longitude)
    """

    location = observation.get(
        "location"
    )

    if not location:

        return None

    location = str(
        location
    ).strip()

    match = re.match(
        r"^\s*"
        r"(-?\d+(?:\.\d+)?)"
        r"\s*,\s*"
        r"(-?\d+(?:\.\d+)?)"
        r"\s*$",
        location,
    )

    if not match:

        return None

    try:

        latitude = float(
            match.group(1)
        )

        longitude = float(
            match.group(2)
        )

    except ValueError:

        return None

    if not (
        -90 <= latitude <= 90
        and
        -180 <= longitude <= 180
    ):

        return None

    return latitude, longitude


# ============================================================
# Get observation time
# ============================================================

def get_observation_time(
    observation: Dict[str, Any],
) -> Optional[str]:

    """
    Prefer:

        time_observed_at

    Fallback:

        observed_on
    """

    value = observation.get(
        "time_observed_at"
    )

    if value:

        return str(
            value
        )

    value = observation.get(
        "observed_on"
    )

    if value:

        return (
            f"{value}T00:00:00Z"
        )

    return None


# ============================================================
# Get species names
# ============================================================

def get_species_names(
    observation: Dict[str, Any],
) -> Tuple[str, str]:

    """
    Return:

        (common_name, scientific_name)

    The common name comes from:

        taxon.preferred_common_name

    and is affected by the API locale.
    """

    taxon = observation.get(
        "taxon"
    )

    common_name = "[无俗名]"

    scientific_name = "[无学名]"

    if isinstance(
        taxon,
        dict,
    ):

        value = taxon.get(
            "preferred_common_name"
        )

        if value:

            common_name = str(
                value
            ).strip()

        value = taxon.get(
            "name"
        )

        if value:

            scientific_name = str(
                value
            ).strip()

    return (
        common_name,
        scientific_name,
    )


# ============================================================
# Format species name
# ============================================================

def format_species_name(
    common_name: str,
    scientific_name: str,
    name_mode: int,
) -> str:

    """
    This controls the Placemark <name> only.

        1 = common name

        2 = scientific name

        0 = common + scientific
    """

    if name_mode == 1:

        return common_name

    if name_mode == 2:

        return scientific_name

    return (
        f"{common_name} | "
        f"{scientific_name}"
    )


# ============================================================
# Get first photo
# ============================================================

def get_first_photo_url(
    observation: Dict[str, Any],
    photos_mode: int,
) -> Optional[str]:

    """
    Get the first observation photo.

    photos_mode:

        0 = disabled
        1 = large.jpg
        2 = medium.jpg
        3 = small.jpg
        4 = original.jpg
    """

    if photos_mode == 0:

        return None

    photos = observation.get(
        "photos"
    )

    if not isinstance(
        photos,
        list,
    ):

        return None

    if not photos:

        return None

    first_photo = photos[0]

    if not isinstance(
        first_photo,
        dict,
    ):

        return None

    url = first_photo.get(
        "url"
    )

    if not url:

        return None

    url = str(
        url
    ).strip()

    # --------------------------------------------------------
    # iNaturalist photo URL
    #
    # square.jpg
    # medium.jpg
    # large.jpg
    # original.jpg
    #
    # --------------------------------------------------------

    size_map = {
        1: "large.jpg",
        2: "medium.jpg",
        3: "small.jpg",
        4: "original.jpg",
    }

    target_name = size_map[
        photos_mode
    ]

    # Usually API URL is square.jpg.
    # Replace the filename suffix.
    #
    # Also handle square.jpeg / medium.jpeg etc.
    #

    url = re.sub(
        r"/(?:square|small|medium|large|original)"
        r"\.(?:jpg|jpeg)$",
        f"/{target_name}",
        url,
        flags=re.IGNORECASE,
    )

    return url


# ============================================================
# Collect track points
# ============================================================

def collect_track_points(
    observations: List[
        Dict[str, Any]
    ],
    name_mode: int,
    photos_mode: int,
) -> List[
    Dict[str, Any]
]:

    points = []

    total = len(
        observations
    )

    gps_count = 0

    time_count = 0

    gps_and_time_count = 0

    photo_count = 0

    print()
    print("=" * 60)
    print("Processing observations")
    print("=" * 60)

    for index, observation in enumerate(
        observations,
        start=1,
    ):

        observation_id = (
            observation.get("id")
        )

        common_name, scientific_name = (
            get_species_names(
                observation
            )
        )

        # ----------------------------------------------------
        # Name shown on map
        # ----------------------------------------------------

        species = format_species_name(
            common_name,
            scientific_name,
            name_mode,
        )

        # ----------------------------------------------------
        # GPS
        # ----------------------------------------------------

        gps = extract_gps(
            observation
        )

        if gps:

            latitude, longitude = gps

            gps_count += 1

        else:

            latitude = None

            longitude = None

        # ----------------------------------------------------
        # Observation time
        # ----------------------------------------------------

        observation_time = (
            get_observation_time(
                observation
            )
        )

        if observation_time:

            time_count += 1

        # ----------------------------------------------------
        # First photo
        # ----------------------------------------------------

        photo_url = get_first_photo_url(
            observation,
            photos_mode,
        )

        if photo_url:

            photo_count += 1

        # ----------------------------------------------------
        # Console output
        # ----------------------------------------------------

        print(
            f"[{index}/{total}] "
            f"{observation_id} "
            f"{species}"
        )

        if gps:

            print(
                f"    GPS: "
                f"{latitude:.10f}, "
                f"{longitude:.10f}"
            )

        else:

            print(
                "    GPS: NOT FOUND"
            )

        if observation_time:

            print(
                f"    Time: "
                f"{observation_time}"
            )

        else:

            print(
                "    Time: NOT FOUND"
            )

        if photo_url:

            print(
                f"    Photo: "
                f"{photo_url}"
            )

        elif photos_mode != 0:

            print(
                "    Photo: NOT FOUND"
            )

        # ----------------------------------------------------
        # Only GPS + time enter the track
        # ----------------------------------------------------

        if (
            gps
            and
            observation_time
        ):

            gps_and_time_count += 1

            points.append(
                {
                    "id": observation_id,

                    "latitude": latitude,

                    "longitude": longitude,

                    "time": observation_time,

                    # Name used by Placemark
                    "species": species,

                    # Always keep both names
                    "common_name":
                        common_name,

                    "scientific_name":
                        scientific_name,

                    "photo_url":
                        photo_url,

                    "url": (
                        "https://www.inaturalist.org/"
                        "observations/"
                        f"{observation_id}"
                    ),
                }
            )

    # --------------------------------------------------------
    # Sort by observation time
    # --------------------------------------------------------

    points.sort(
        key=lambda point:
        point["time"]
    )

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("Collection summary")
    print("=" * 60)

    print(
        f"Total observations       : "
        f"{total}"
    )

    print(
        f"Observations with GPS    : "
        f"{gps_count}"
    )

    print(
        f"Observations with time   : "
        f"{time_count}"
    )

    print(
        f"GPS + time               : "
        f"{gps_and_time_count}"
    )

    if photos_mode != 0:

        print(
            f"Observations with photo  : "
            f"{photo_count}"
        )

    return points


# ============================================================
# XML escaping
# ============================================================

def escape_xml(
    value: Any,
) -> str:

    if value is None:

        return ""

    return html.escape(
        str(value),
        quote=True,
    )


# ============================================================
# Generate KML
# ============================================================

def generate_kml(
    points: List[
        Dict[str, Any]
    ],
    username: str,
    start_date: str,
    end_date: str,
    locale: str,
    name_mode: int,
    include_placemarks: bool,
) -> str:

    # --------------------------------------------------------
    # gx:Track <when>
    # --------------------------------------------------------

    when_elements = []

    for point in points:

        when_elements.append(
            "        <when>"
            + escape_xml(
                point["time"]
            )
            + "</when>"
        )

    # --------------------------------------------------------
    # gx:Track <gx:coord>
    # --------------------------------------------------------

    coord_elements = []

    for point in points:

        coord_elements.append(
            "        <gx:coord>"
            f"{point['longitude']:.10f} "
            f"{point['latitude']:.10f} "
            "0"
            "</gx:coord>"
        )

    # --------------------------------------------------------
    # Observation placemarks
    # --------------------------------------------------------

    placemarks = []

    if include_placemarks:

        for point in points:

            # ------------------------------------------------
            # This name respects --name-mode
            # ------------------------------------------------

            species = escape_xml(
                point["species"]
            )

            # ------------------------------------------------
            # Description ALWAYS shows both names
            # ------------------------------------------------

            common_name = escape_xml(
                point["common_name"]
            )

            scientific_name = escape_xml(
                point["scientific_name"]
            )

            observation_url = escape_xml(
                point["url"]
            )

            description_parts = [
                "<![CDATA[",
                "<b>iNaturalist Observation</b>",
                "<br/>",
                f"<b>ID:</b> {point['id']}",
                "<br/>",
                f"<b>俗名:</b> {common_name}",
                "<br/>",
                f"<b>学名:</b> <i>{scientific_name}</i>",
                "<br/>",
                f"<b>Time:</b> "
                f"{escape_xml(point['time'])}",
                "<br/>",
                f"<b>Latitude:</b> "
                f"{point['latitude']:.10f}",
                "<br/>",
                f"<b>Longitude:</b> "
                f"{point['longitude']:.10f}",
                "<br/>",
                f'<b>iNaturalist:</b> '
                f'<a href="{observation_url}">'
                f"{observation_url}"
                "</a>",
            ]

            # ------------------------------------------------
            # Photo
            # ------------------------------------------------

            photo_path = point.get(
                "photo_path"
            )

            if photo_path:

                photo_path_xml = escape_xml(
                    photo_path
                )

                description_parts.extend(
                    [
                        "<br/>",
                        "<br/>",
                        "<b>Photo:</b>",
                        "<br/>",
                        f'<img src="{photo_path_xml}" '
                        'width="600"/>',
                    ]
                )

            description_parts.append(
                "]]>"
            )

            description = "".join(
                description_parts
            )

            placemarks.append(
                f"""
      <Placemark>

        <name>{species}</name>

        <description>
          {description}
        </description>

        <TimeStamp>

          <when>
            {escape_xml(point["time"])}
          </when>

        </TimeStamp>

        <Point>

          <coordinates>
            {point["longitude"]:.10f},
            {point["latitude"]:.10f},
            0
          </coordinates>

        </Point>

      </Placemark>
"""
            )

    # --------------------------------------------------------
    # Placemark section
    # --------------------------------------------------------

    if include_placemarks:

        placemark_section = f"""
    <Folder>

      <name>
        Observations
      </name>

      {''.join(placemarks)}

    </Folder>
"""

    else:

        placemark_section = ""

    # --------------------------------------------------------
    # KML
    # --------------------------------------------------------

    kml = f"""<?xml version="1.0" encoding="UTF-8"?>

<kml
  xmlns="http://www.opengis.net/kml/2.2"
  xmlns:gx="http://www.google.com/kml/ext/2.2">

  <Document>

    <name>
      iNatObsTracker -
      {escape_xml(username)} -
      {escape_xml(start_date)} -
      {escape_xml(end_date)}
    </name>

    <description>
      iNaturalist observation track
    </description>


    <!-- ================================================= -->
    <!-- Observation Track -->
    <!-- ================================================= -->

    <Placemark>

      <name>
        iNaturalist Track
      </name>

      <Style>

        <LineStyle>

          <width>4</width>

        </LineStyle>

      </Style>

      <gx:Track>

{chr(10).join(when_elements)}

{chr(10).join(coord_elements)}

      </gx:Track>

    </Placemark>


{placemark_section}

  </Document>

</kml>
"""

    return kml


# ============================================================
# Download photos
# ============================================================

def download_photos(
    session: requests.Session,
    points: List[
        Dict[str, Any]
    ],
    photo_dir: Path,
    delay: float,
) -> int:

    """
    Download the first photo of every observation.

    Photos are stored in:

        photo_dir/

    and later added to the KMZ.

    Returns number of successfully
    downloaded photos.
    """

    if not points:

        return 0

    print()
    print("=" * 60)
    print("Downloading observation photos")
    print("=" * 60)

    photo_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    success_count = 0

    photo_points = [
        point
        for point in points
        if point.get("photo_url")
    ]

    if not photo_points:

        print(
            "No observation photos found."
        )

        return 0

    total = len(
        photo_points
    )

    for index, point in enumerate(
        photo_points,
        start=1,
    ):

        photo_url = point.get(
            "photo_url"
        )

        observation_id = point.get(
            "id"
        )

        if not photo_url:

            continue

        filename = (
            f"{observation_id}.jpg"
        )

        output_path = (
            photo_dir / filename
        )

        print(
            f"[{index}/{total}] "
            f"Observation {observation_id}"
        )

        print(
            f"    URL: {photo_url}"
        )

        try:

            response = request_with_retry(
                session=session,
                url=photo_url,
            )

            if response is None:

                print(
                    "    Download: FAILED"
                )

                continue

            content_type = (
                response.headers.get(
                    "Content-Type",
                    ""
                ).lower()
            )

            content = response.content

            if not content:

                print(
                    "    Download: EMPTY"
                )

                continue

            output_path.write_bytes(
                content
            )

            # ------------------------------------------------
            # Relative path inside KMZ
            # ------------------------------------------------

            point["photo_path"] = (
                f"photos/{filename}"
            )

            success_count += 1

            print(
                f"    Saved: "
                f"{output_path.name}"
            )

            print(
                f"    Size: "
                f"{len(content) / 1024:.1f} KB"
            )

        except (
            requests.RequestException,
            OSError,
        ) as e:

            print(
                f"    Download: FAILED "
                f"({e})"
            )

        if delay > 0:

            time.sleep(
                delay
            )

    print()

    print(
        f"Photos downloaded: "
        f"{success_count}/{total}"
    )

    return success_count


# ============================================================
# Create KMZ
# ============================================================

def create_kmz(
    kml_content: str,
    output_file: Path,
    photo_dir: Optional[Path] = None,
) -> None:

    """
    Create KMZ.

    KMZ is simply a ZIP archive containing:

        doc.kml

        photos/
            observation_id.jpg
    """

    with zipfile.ZipFile(
        output_file,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as kmz:

        # ----------------------------------------------------
        # KML
        # ----------------------------------------------------

        kmz.writestr(
            "doc.kml",
            kml_content.encode(
                "utf-8"
            ),
        )

        # ----------------------------------------------------
        # Photos
        # ----------------------------------------------------

        if (
            photo_dir
            and
            photo_dir.exists()
        ):

            for photo_file in sorted(
                photo_dir.iterdir()
            ):

                if not photo_file.is_file():

                    continue

                kmz.write(
                    photo_file,
                    arcname=(
                        "photos/"
                        + photo_file.name
                    ),
                )


# ============================================================
# Main
# ============================================================

def main():

    args = parse_args()

    # --------------------------------------------------------
    # Username
    # --------------------------------------------------------

    username = (
        args.username.strip()
    )

    if not username:

        print(
            "Error: username cannot be empty."
        )

        sys.exit(1)

    # --------------------------------------------------------
    # Dates
    #
    # If only one date is supplied:
    #
    # start_date == end_date
    # --------------------------------------------------------

    try:

        start_date = validate_date(
            args.start_date.strip()
        )

        if args.end_date:

            end_date = validate_date(
                args.end_date.strip()
            )

        else:

            end_date = start_date

        validate_date_range(
            start_date,
            end_date,
        )

    except ValueError as e:

        print(
            f"Error: {e}"
        )

        sys.exit(1)

    # --------------------------------------------------------
    # Locale
    # --------------------------------------------------------

    locale = (
        args.locale.strip()
    )

    if not locale:

        locale = "zh-CN"

    # --------------------------------------------------------
    # Output
    # --------------------------------------------------------

    if args.output:

        output_file = Path(
            args.output
        )

        # If user gives .kml,
        # automatically change to .kmz.
        if (
            output_file.suffix.lower()
            == ".kml"
        ):

            output_file = (
                output_file.with_suffix(
                    ".kmz"
                )
            )

    else:

        output_file = Path(
            f"{username}_"
            f"{start_date}_"
            f"{end_date}.kmz"
        )

    # --------------------------------------------------------
    # Session
    # --------------------------------------------------------

    session = requests.Session()

    session.headers.update(
        HEADERS
    )

    # --------------------------------------------------------
    # Temporary photo directory
    #
    # Deleted automatically when
    # the program exits.
    # --------------------------------------------------------

    temp_directory = None

    try:

        # ====================================================
        # 1. Get observations
        # ====================================================

        observations = get_observations(
            session=session,
            username=username,
            start_date=start_date,
            end_date=end_date,
            locale=locale,
            delay=args.delay,
        )

        if not observations:

            print()
            print(
                "No observations found."
            )

            sys.exit(0)

        # ====================================================
        # 2. Extract GPS + time + names + photo URL
        # ====================================================

        points = collect_track_points(
            observations=observations,
            name_mode=args.name_mode,
            photos_mode=args.photos,
        )

        if not points:

            print()
            print(
                "Warning: No observations "
                "with both GPS coordinates "
                "and observation time."
            )

            sys.exit(0)

        # ====================================================
        # 3. Download photos if enabled
        # ====================================================

        photo_dir = None

        if args.photos != 0:

            temp_directory = tempfile.TemporaryDirectory(
                prefix="iNatObsTracker_"
            )

            photo_dir = (
                Path(
                    temp_directory.name
                )
                / "photos"
            )

            download_photos(
                session=session,
                points=points,
                photo_dir=photo_dir,
                delay=args.delay,
            )

        # ====================================================
        # 4. Generate KML
        # ====================================================

        print()
        print("=" * 60)
        print("Generating KML")
        print("=" * 60)

        kml = generate_kml(
            points=points,
            username=username,
            start_date=start_date,
            end_date=end_date,
            locale=locale,
            name_mode=args.name_mode,
            include_placemarks=(
                not args.no_placemarks
            ),
        )

        # ====================================================
        # 5. Create KMZ
        # ====================================================

        print()
        print("=" * 60)
        print("Creating KMZ")
        print("=" * 60)

        # Create parent directory if necessary
        output_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        create_kmz(
            kml_content=kml,
            output_file=output_file,
            photo_dir=photo_dir,
        )

        # ====================================================
        # 6. Result
        # ====================================================

        print()
        print("=" * 60)
        print("KMZ generated successfully")
        print("=" * 60)

        print(
            f"Output : "
            f"{output_file.resolve()}"
        )

        print(
            f"Points : "
            f"{len(points)}"
        )

        print(
            f"Locale : "
            f"{locale}"
        )

        name_mode_text = {
            0: "Common + Scientific",
            1: "Common name",
            2: "Scientific name",
        }[
            args.name_mode
        ]

        print(
            f"Names  : "
            f"{name_mode_text}"
        )

        photo_mode_text = {
            0: "Disabled",
            1: "large.jpg",
            2: "medium.jpg",
            3: "small.jpg",
            4: "original.jpg",
        }[
            args.photos
        ]

        print(
            f"Photos : "
            f"{photo_mode_text}"
        )

        # ----------------------------------------------------
        # Time range
        # ----------------------------------------------------

        if points:

            print()
            print(
                "Time range:"
            )

            print(
                f"  Start: "
                f"{points[0]['time']}"
            )

            print(
                f"  End  : "
                f"{points[-1]['time']}"
            )

        # ----------------------------------------------------
        # File size
        # ----------------------------------------------------

        if output_file.exists():

            size_mb = (
                output_file.stat().st_size
                / 1024
                / 1024
            )

            print(
                f"Size   : "
                f"{size_mb:.2f} MB"
            )

    except KeyboardInterrupt:

        print()
        print(
            "Interrupted by user."
        )

        sys.exit(1)

    except Exception as e:

        print()
        print(
            f"Error: {e}"
        )

        sys.exit(1)

    finally:

        session.close()

        if temp_directory:

            temp_directory.cleanup()


# ============================================================
# Entry point
# ============================================================

if __name__ == "__main__":

    main()