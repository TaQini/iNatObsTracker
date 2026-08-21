#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
iNatObsTracker
==============

根据 iNaturalist 用户名和观察日期范围，获取 observations，
提取 GPS 坐标和观察时间，生成 KML/KMZ 轨迹。

照片功能：
    默认开启照片，尺寸为 large。
    --photos 0/1/2/3/4 选择 disabled/large/medium/small/original。
    --mode 控制图片来源，默认 online：
        online  全部使用 iNaturalist 在线 URL，不下载图片。
        offline 下载所有图片到 KMZ，全部使用本地链接。
        mixed   仅下载第一张图片，剩余图片使用在线 URL。
    显示上始终只显示第一张，点击“查看更多”内联展开剩余照片。

Usage
-----

单日：
    python iNatObsTracker.py USERNAME DATE

日期范围：
    python iNatObsTracker.py USERNAME START_DATE END_DATE

照片：
    --photos 1              照片尺寸，默认 large（0=禁用）
    --mode online|offline|mixed  图片来源模式（默认 online）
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


API_URL = "https://api.inaturalist.org/v1/observations"
PER_PAGE = 200
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 2.0
REQUEST_DELAY = 0.15

HEADERS = {
    "User-Agent": "iNatObsTracker/1.0 (https://www.inaturalist.org/)",
    "Accept": "application/json",
}

# iconic_taxon_name → 颜色分组（同时兼容学名与俗名）
TAXON_COLOR = {
    # 蓝色
    "Amphibia": "blue",
    "Aves": "blue",
    "Actinopterygii": "blue",
    "Mammalia": "blue",
    "Reptilia": "blue",
    "Animalia": "blue",
    "Amphibians": "blue",
    "Birds": "blue",
    "Ray-Finned Fishes": "blue",
    "Mammals": "blue",
    "Reptiles": "blue",
    "Other Animals": "blue",
    # 红色
    "Mollusca": "red",
    "Arachnida": "red",
    "Insecta": "red",
    "Mollusks": "red",
    "Arachnids": "red",
    "Insects": "red",
    # 绿色
    "Plantae": "green",
    "Plants": "green",
    # 粉色
    "Fungi": "pink",
    # 棕色
    "Chromista": "brown",
    # 紫色
    "Protozoa": "purple",
    "Protozoans": "purple",
    # 黑色
    "Unknown": "black",
}

# KML 颜色格式 aabbggrr
COLOR_KML = {
    "blue": "ffff0000",
    "red": "ff0000ff",
    "green": "ff00ff00",
    "pink": "ffcc66ff",
    "brown": "ff3f85cd",
    "purple": "ffba55d3",
    "black": "ff000000",
}

PLACEMARK_ICON = (
    "http://maps.google.com/mapfiles/kml/paddle/wht-blank.png"
)


def get_taxon_style_id(iconic_taxon_name: Optional[str]) -> str:
    """根据 iconic_taxon_name 返回对应的 KML styleUrl。"""
    if not iconic_taxon_name:
        return "#obsBlack"
    color = TAXON_COLOR.get(str(iconic_taxon_name).strip(), "black")
    return f"#obs{color.capitalize()}"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate a KML/KMZ track from iNaturalist observations."
    )

    parser.add_argument("username", help="iNaturalist username")
    parser.add_argument("start_date", help="Start date, YYYY-MM-DD")
    parser.add_argument(
        "end_date",
        nargs="?",
        default=None,
        help="End date, YYYY-MM-DD. If omitted, same as start date.",
    )

    parser.add_argument(
        "--locale",
        default="zh-CN",
        help="iNaturalist locale (default: zh-CN)",
    )

    parser.add_argument(
        "--name-mode",
        type=int,
        choices=[0, 1, 2],
        default=1,
        help="1=common name, 2=scientific name, 0=both (default: 1)",
    )

    parser.add_argument(
        "--photos",
        type=int,
        choices=[0, 1, 2, 3, 4],
        default=1,
        help=(
            "Photo size: 0=disabled, 1=large, 2=medium, "
            "3=small, 4=original (default: 1)"
        ),
    )

    parser.add_argument(
        "--mode",
        type=str,
        choices=["online", "offline", "mixed"],
        default="online",
        help=(
            "Photo mode: online=all URLs, no download (default); "
            "offline=download all photos, all local; "
            "mixed=download first photo only, rest use online URLs."
        ),
    )

    parser.add_argument("-o", "--output", help="Output KMZ filename")

    parser.add_argument(
        "--no-placemarks",
        action="store_true",
        help="Do not create individual observation placemarks.",
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=REQUEST_DELAY,
        help=f"Delay between API requests (default: {REQUEST_DELAY}s)",
    )

    return parser.parse_args()


def validate_date(date_string: str) -> str:
    try:
        datetime.strptime(date_string, "%Y-%m-%d")
    except ValueError:
        raise ValueError(
            f"Invalid date: {date_string}. Expected format YYYY-MM-DD."
        )
    return date_string


def validate_date_range(start_date: str, end_date: str):
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    if start > end:
        raise ValueError("Start date must not be later than end date.")


def request_with_retry(
    session: requests.Session,
    url: str,
    params: Optional[Dict[str, Any]] = None,
) -> Optional[requests.Response]:

    for attempt in range(1, MAX_RETRIES + 1):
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
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

        except requests.RequestException as e:
            print(
                f"  Request failed: {e} "
                f"(attempt {attempt}/{MAX_RETRIES})"
            )

        if attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAY)

    return None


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
    print(f"User        : {username}")
    print(f"Start date  : {start_date}")
    print(f"End date    : {end_date}")
    print(f"Locale      : {locale}")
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

        response = request_with_retry(session, API_URL, params)

        if response is None:
            raise RuntimeError(
                "Failed to retrieve observations from iNaturalist API."
            )

        try:
            data = response.json()
        except ValueError:
            raise RuntimeError("iNaturalist API returned invalid JSON.")

        results = data.get("results", [])
        if not results:
            break

        observations.extend(results)

        print(f"  Page {page}: {len(results)} observations")

        if len(results) < PER_PAGE:
            break

        page += 1
        if delay > 0:
            time.sleep(delay)

    print()
    print(f"Total observations: {len(observations)}")
    return observations


def extract_gps(observation: Dict[str, Any]) -> Optional[Tuple[float, float]]:
    location = observation.get("location")
    if not location:
        return None

    match = re.match(
        r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$",
        str(location).strip(),
    )
    if not match:
        return None

    try:
        latitude = float(match.group(1))
        longitude = float(match.group(2))
    except ValueError:
        return None

    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        return None

    return latitude, longitude


def get_observation_time(observation: Dict[str, Any]) -> Optional[str]:
    value = observation.get("time_observed_at")
    if value:
        return str(value)

    value = observation.get("observed_on")
    if value:
        return f"{value}T00:00:00Z"

    return None


def get_species_names(
    observation: Dict[str, Any],
) -> Tuple[str, str]:

    taxon = observation.get("taxon")
    common_name = "[无俗名]"
    scientific_name = "[无学名]"

    if isinstance(taxon, dict):
        value = taxon.get("preferred_common_name")
        if value:
            common_name = str(value).strip()

        value = taxon.get("name")
        if value:
            scientific_name = str(value).strip()

    return common_name, scientific_name


def format_species_name(
    common_name: str,
    scientific_name: str,
    name_mode: int,
) -> str:

    if name_mode == 1:
        return common_name
    if name_mode == 2:
        return scientific_name

    return f"{common_name} | {scientific_name}"


def get_photo_url_from_photo(
    photo: Dict[str, Any],
    size_mode: int,
) -> Optional[str]:

    if not isinstance(photo, dict):
        return None

    url = photo.get("url")
    if not url:
        return None

    url = str(url).strip()

    size_map = {
        1: "large.jpg",
        2: "medium.jpg",
        3: "small.jpg",
        4: "original.jpg",
    }

    target = size_map[size_mode]

    # iNat API usually returns square.jpg. Also handle .jpeg.
    url = re.sub(
        r"/(?:square|small|medium|large|original)\.(?:jpg|jpeg)$",
        f"/{target}",
        url,
        flags=re.IGNORECASE,
    )

    return url


def get_all_photo_urls(
    observation: Dict[str, Any],
    photos_mode: int,
) -> List[str]:

    if photos_mode == 0:
        return []

    photos = observation.get("photos")
    if not isinstance(photos, list):
        return []

    urls = []
    for photo in photos:
        url = get_photo_url_from_photo(photo, photos_mode)
        if url:
            urls.append(url)

    return urls


def collect_track_points(
    observations: List[Dict[str, Any]],
    name_mode: int,
    photos_mode: int,
) -> List[Dict[str, Any]]:

    points = []
    total = len(observations)

    gps_count = 0
    time_count = 0
    gps_and_time_count = 0
    photo_count = 0

    print()
    print("=" * 60)
    print("Processing observations")
    print("=" * 60)

    for index, observation in enumerate(observations, start=1):
        observation_id = observation.get("id")

        common_name, scientific_name = get_species_names(observation)

        species = format_species_name(
            common_name,
            scientific_name,
            name_mode,
        )

        gps = extract_gps(observation)

        if gps:
            latitude, longitude = gps
            gps_count += 1
        else:
            latitude = None
            longitude = None

        geoprivacy = observation.get("geoprivacy")
        if geoprivacy is not None:
            geoprivacy = str(geoprivacy).strip()
            if not geoprivacy:
                geoprivacy = None

        iconic_taxon = None
        taxon_obj = observation.get("taxon")
        if isinstance(taxon_obj, dict):
            raw = taxon_obj.get("iconic_taxon_name")
            if raw is not None:
                raw = str(raw).strip()
                if raw:
                    iconic_taxon = raw

        observation_time = get_observation_time(observation)
        if observation_time:
            time_count += 1

        photo_urls = get_all_photo_urls(
            observation,
            photos_mode,
        )

        if photo_urls:
            photo_count += 1

        taxon_tag = f" [{iconic_taxon}]" if iconic_taxon else " [No iconic_taxon]"
        print(f"[{index}/{total}] {observation_id} {species}{taxon_tag}")

        if gps:
            print(
                f"    GPS: {latitude:.10f}, {longitude:.10f}"
            )
        else:
            print("    GPS: NOT FOUND")

        if geoprivacy:
            print(f"    Geoprivacy: {geoprivacy}")

        if observation_time:
            print(f"    Time: {observation_time}")
        else:
            print("    Time: NOT FOUND")

        if photo_urls:
            print(f"    Photos: {len(photo_urls)}")
            print(f"    Photo: {photo_urls[0]}")
        elif photos_mode != 0:
            print("    Photo: NOT FOUND")

        if gps and observation_time:
            gps_and_time_count += 1

            points.append(
                {
                    "id": observation_id,
                    "latitude": latitude,
                    "longitude": longitude,
                    "geoprivacy": geoprivacy,
                    "iconic_taxon_name": iconic_taxon,
                    "time": observation_time,
                    "species": species,
                    "common_name": common_name,
                    "scientific_name": scientific_name,
                    "photo_urls": photo_urls,
                    "url": (
                        "https://www.inaturalist.org/"
                        f"observations/{observation_id}"
                    ),
                }
            )

    points.sort(key=lambda point: point["time"])

    print()
    print("=" * 60)
    print("Collection summary")
    print("=" * 60)
    print(f"Total observations       : {total}")
    print(f"Observations with GPS    : {gps_count}")
    print(f"Observations with time   : {time_count}")
    print(f"GPS + time               : {gps_and_time_count}")

    if photos_mode != 0:
        print(f"Observations with photo  : {photo_count}")

    return points


def escape_xml(value: Any) -> str:
    if value is None:
        return ""
    return html.escape(str(value), quote=True)


def build_photo_html(
    point: Dict[str, Any],
    online: bool,
) -> str:

    urls = point.get("photo_urls") or []
    if not urls:
        return ""

    obs_id = point["id"]
    photo_paths = point.get("photo_paths", {}) or {}

    def resolve_src(index: int, url: str) -> str:
        """优先用本地路径（已下载时），否则用在线 URL。"""
        if not online:
            local = photo_paths.get(index)
            if local:
                return local
        return url

    parts = [
        "<br/>",
        "<br/>",
        "<b>Photos:</b>",
        "<br/>",
    ]

    # 第一张始终显示
    first_src = resolve_src(1, urls[0])
    parts.extend(
        [
            f'<a href="{escape_xml(urls[0])}">',
            f'<img src="{escape_xml(first_src)}" width="600"/>',
            "</a>",
            "<br/>",
        ]
    )

    if len(urls) == 1:
        return "".join(parts)

    # 剩余照片：隐藏，点击“查看更多”内联展开
    extra_parts = []
    for index, url in enumerate(urls[1:], start=2):
        src = resolve_src(index, url)
        extra_parts.extend(
            [
                f'<a href="{escape_xml(url)}">',
                f'<img src="{escape_xml(src)}" width="600"/>',
                "</a>",
                "<br/>",
            ]
        )

    more_id = f"more_{obs_id}"
    parts.append(f'<div id="{more_id}" style="display:none;">')
    parts.extend(extra_parts)
    parts.append("</div>")
    parts.append(
        f'<a href="javascript:void(0)" '
        f"onclick=\"document.getElementById('{more_id}')"
        f".style.display='block';this.style.display='none';\">"
        f"查看更多（共 {len(urls)} 张照片）"
        f"</a>"
    )

    return "".join(parts)


def generate_kml(
    points: List[Dict[str, Any]],
    username: str,
    start_date: str,
    end_date: str,
    locale: str,
    name_mode: int,
    include_placemarks: bool,
    online: bool,
) -> str:

    when_elements = [
        f"        <when>{escape_xml(point['time'])}</when>"
        for point in points
    ]

    coord_elements = [
        (
            "        <gx:coord>"
            f"{point['longitude']:.10f} "
            f"{point['latitude']:.10f} 0"
            "</gx:coord>"
        )
        for point in points
    ]

    grouped_placemarks: Dict[str, List[str]] = {}

    if include_placemarks:
        for point in points:
            # 标签名称严格遵守 --name-mode
            species = escape_xml(point["species"])

            # 备注信息始终同时显示俗名和学名
            common_name = escape_xml(point["common_name"])
            scientific_name = escape_xml(point["scientific_name"])
            observation_url = escape_xml(point["url"])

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
                f"<b>Time:</b> {escape_xml(point['time'])}",
                "<br/>",
                f"<b>Latitude:</b> {point['latitude']:.10f}",
                "<br/>",
                f"<b>Longitude:</b> {point['longitude']:.10f}",
                "<br/>",
            ]

            if point.get("geoprivacy"):
                description_parts.extend(
                    [
                        f"<b>Geoprivacy:</b> "
                        f"{escape_xml(point['geoprivacy'])}",
                        "<br/>",
                    ]
                )

            description_parts.extend(
                [
                    f'<b>iNaturalist:</b> '
                    f'<a href="{observation_url}">{observation_url}</a>',
                ]
            )

            photo_html = build_photo_html(
                point,
                online=online,
            )

            if photo_html:
                description_parts.append(photo_html)

            description_parts.append("]]>")

            description = "".join(description_parts)

            style_url = get_taxon_style_id(point.get("iconic_taxon_name"))

            taxon_group = point.get("iconic_taxon_name") or "Unknown"
            grouped_placemarks.setdefault(taxon_group, []).append(
                f"""
      <Placemark>
        <name>{species}</name>
        <description>{description}</description>
        <styleUrl>{style_url}</styleUrl>
        <TimeStamp>
          <when>{escape_xml(point["time"])}</when>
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

    if include_placemarks:
        subfolders = []
        for taxon_group, pm_list in grouped_placemarks.items():
            subfolders.append(
                f"""
      <Folder>
        <name>{escape_xml(taxon_group)}</name>
        {''.join(pm_list)}
      </Folder>
"""
            )
        placemark_section = f"""
    <Folder>
      <name>Observations</name>
      {''.join(subfolders)}
    </Folder>
"""
    else:
        placemark_section = ""

    # 按分类群颜色生成共享 Style
    style_defs = []
    for color_key, color_hex in COLOR_KML.items():
        style_id = f"obs{color_key.capitalize()}"
        style_defs.append(
            f"""    <Style id="{style_id}">
      <IconStyle>
        <color>{color_hex}</color>
        <scale>1.2</scale>
        <Icon>
          <href>{PLACEMARK_ICON}</href>
        </Icon>
      </IconStyle>
    </Style>
"""
        )
    style_section = "\n".join(style_defs)

    return f"""<?xml version="1.0" encoding="UTF-8"?>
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

{style_section}
    <Placemark>
      <name>iNaturalist Track</name>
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


def download_photos(
    session: requests.Session,
    points: List[Dict[str, Any]],
    photo_dir: Path,
    delay: float,
    download_all: bool = False,
) -> int:

    print()
    print("=" * 60)
    if download_all:
        print("Downloading all photos of each observation (offline mode)")
    else:
        print("Downloading first photo of each observation (mixed mode)")
    print("=" * 60)

    photo_dir.mkdir(parents=True, exist_ok=True)

    photo_items = []
    for point in points:
        urls = point.get("photo_urls", [])
        if not urls:
            continue
        if download_all:
            # offline：下载所有照片，全部用本地链接
            for index, url in enumerate(urls, start=1):
                photo_items.append((point, index, url))
        else:
            # mixed：仅下载第一张，剩余照片通过在线 URL 展示
            photo_items.append((point, 1, urls[0]))

    if not photo_items:
        print("No observation photos found.")
        return 0

    success_count = 0
    total = len(photo_items)

    for counter, (point, photo_index, photo_url) in enumerate(
        photo_items,
        start=1,
    ):
        observation_id = point["id"]

        # 每张照片单独命名，避免同一次 observation 的多张照片冲突。
        filename = f"{observation_id}_{photo_index}.jpg"
        output_path = photo_dir / filename

        print(
            f"[{counter}/{total}] "
            f"Observation {observation_id} photo {photo_index}"
        )
        print(f"    URL: {photo_url}")

        try:
            response = request_with_retry(
                session,
                photo_url,
            )

            if response is None:
                print("    Download: FAILED")
                continue

            content = response.content

            if not content:
                print("    Download: EMPTY")
                continue

            output_path.write_bytes(content)

            point.setdefault("photo_paths", {})[photo_index] = (
                f"photos/{filename}"
            )

            success_count += 1

            print(f"    Saved: {output_path.name}")
            print(f"    Size: {len(content) / 1024:.1f} KB")

        except (requests.RequestException, OSError) as e:
            print(f"    Download: FAILED ({e})")

        if delay > 0:
            time.sleep(delay)

    print()
    print(f"Photos downloaded: {success_count}/{total}")
    return success_count


def create_kmz(
    kml_content: str,
    output_file: Path,
    photo_dir: Optional[Path] = None,
) -> None:

    with zipfile.ZipFile(
        output_file,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as kmz:

        kmz.writestr(
            "doc.kml",
            kml_content.encode("utf-8"),
        )

        if photo_dir and photo_dir.exists():
            for photo_file in sorted(photo_dir.iterdir()):
                if photo_file.is_file():
                    kmz.write(
                        photo_file,
                        arcname="photos/" + photo_file.name,
                    )


def main():

    args = parse_args()

    username = args.username.strip()

    if not username:
        print("Error: username cannot be empty.")
        sys.exit(1)

    try:
        start_date = validate_date(args.start_date.strip())

        if args.end_date:
            end_date = validate_date(args.end_date.strip())
        else:
            end_date = start_date

        validate_date_range(start_date, end_date)

    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    locale = args.locale.strip() or "zh-CN"

    if args.output:
        output_file = Path(args.output)
        if output_file.suffix.lower() == ".kml":
            output_file = output_file.with_suffix(".kmz")
    else:
        output_file = Path(
            f"{username}_{start_date}_{end_date}.kmz"
        )

    session = requests.Session()
    session.headers.update(HEADERS)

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
            print("No observations found.")
            sys.exit(0)

        # ====================================================
        # 2. Extract GPS + time + names + photos
        # ====================================================

        points = collect_track_points(
            observations=observations,
            name_mode=args.name_mode,
            photos_mode=args.photos,
        )

        if not points:
            print()
            print(
                "Warning: No observations with both GPS "
                "coordinates and observation time."
            )
            sys.exit(0)

        # ====================================================
        # 3. Photo mode: online / offline / mixed
        # ====================================================

        photo_dir = None
        photos_downloaded = 0
        force_online = args.mode == "online"

        if args.mode == "online":
            print()
            print("=" * 60)
            print("Photo mode: online")
            print("=" * 60)
            print(
                "Photos will NOT be downloaded. "
                "KML will use iNaturalist image URLs."
            )

        elif args.photos != 0:
            temp_directory = tempfile.TemporaryDirectory(
                prefix="iNatObsTracker_"
            )

            photo_dir = Path(temp_directory.name) / "photos"

            photos_downloaded = download_photos(
                session=session,
                points=points,
                photo_dir=photo_dir,
                delay=args.delay,
                download_all=(args.mode == "offline"),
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
            include_placemarks=not args.no_placemarks,
            online=force_online,
        )

        # ====================================================
        # 5. Create KMZ
        # ====================================================

        print()
        print("=" * 60)
        print("Creating KMZ")
        print("=" * 60)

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

        print(f"Output : {output_file.resolve()}")
        print(f"Points : {len(points)}")
        print(f"Locale : {locale}")

        name_mode_text = {
            0: "Common + Scientific",
            1: "Common name",
            2: "Scientific name",
        }[args.name_mode]

        print(f"Names  : {name_mode_text}")

        print(f"Mode   : {args.mode}")

        photo_mode_text = {
            0: "Disabled",
            1: "large.jpg",
            2: "medium.jpg",
            3: "small.jpg",
            4: "original.jpg",
        }[args.photos]

        if args.mode == "online":
            print("Photos : Online URLs")
        else:
            print(f"Photos : {photo_mode_text}")

        if args.mode == "online":
            print("Download : Disabled (online mode)")
        elif args.photos != 0:
            print(f"Downloaded: {photos_downloaded}")

        if points:
            print()
            print("Time range:")
            print(f"  Start: {points[0]['time']}")
            print(f"  End  : {points[-1]['time']}")

        if output_file.exists():
            size_mb = output_file.stat().st_size / 1024 / 1024
            print(f"Size   : {size_mb:.2f} MB")

    except KeyboardInterrupt:
        print()
        print("Interrupted by user.")
        sys.exit(1)

    except Exception as e:
        print()
        print(f"Error: {e}")
        sys.exit(1)

    finally:
        session.close()
        if temp_directory:
            temp_directory.cleanup()


if __name__ == "__main__":
    main()
