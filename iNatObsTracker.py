#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
iNatObsTracker
==============

根据 iNaturalist 过滤器（用户名 / 地理圆形 / 矩形区域）和观察日期范围，
获取 observations，提取 GPS 坐标和观察时间，生成 KML/KMZ 轨迹。

查询过滤器（至少提供一个，可组合）：
    -u / --user USERNAME              按 iNaturalist 用户名过滤
    -r / --range LAT LNG RADIUS       按地理圆形区域过滤（半径单位 km）
    -b / --bbox SWLAT SWLNG NELAT NELNG  按矩形区域过滤（西南角+东北角）
    -p / --place PLACE_ID             按 iNaturalist 地点 ID 过滤

附加过滤器（可选，可与上述组合）：
    -m / --month MONTHS               按月份过滤，逗号分隔（1-12），如 7,8
    -t / --taxon TAXA                 分类过滤：传数字（如 343621）当具体物种 taxon_id，
                                       传名称（如 Insecta,Aves）当 iconic_taxa 大类过滤
                                       可选大类：Aves, Insecta, Plantae, Fungi,
                                       Mammalia, Reptilia, Amphibia, Arachnida,
                                       Mollusca, Actinopterygii, Protozoa, Chromista
    -q / --quality research|needs_id  按研究级别过滤
    --taxon-id TAXON_ID               按特定分类单元 ID 过滤（如物种/属 ID）

简易查询：
    --url URL                          粘贴 iNaturalist 观察列表 URL，自动提取所有参数
                                       （d1/d2, user_id, place_id, quality_grade,
                                       iconic_taxa, taxon_id, lat/lng/radius,
                                       swlat/swlng/nelat/nelng, month）
                                       CLI 参数优先于 URL 提取的参数

日期范围（位置参数，均可省略，省略时默认 1999-01-01 至 2099-01-01）：
    START_DATE [END_DATE]             如 2026-08-13 或 2026-08-13 2026-08-20

照片功能：
    默认开启照片，尺寸为 large。
    --photos 0/1/2/3/4 选择 disabled/large/medium/small/original。
    --mode 控制图片来源，默认 online：
        online  全部使用 iNaturalist 在线 URL，不下载图片。
        offline 下载所有图片到 KMZ，全部使用本地链接。
        mixed   仅下载第一张图片，剩余图片使用在线 URL。
    --photo-dir DIR 指定下载图片的保存目录（仅 offline/mixed 生效）：
        默认保存到临时目录并在运行结束后自动清理；
        指定 DIR 后，下载的图片会保留在该目录中。
        KMZ 始终内嵌所有已下载的图片，不受 --photo-dir 影响。
    显示上始终只显示第一张，点击“查看更多”内联展开剩余照片。
    每条观察描述包含观察者用户名和图片版权信息。

Usage
-----

按用户名查询：
    python iNatObsTracker.py DATE --user USERNAME
    python iNatObsTracker.py START_DATE END_DATE --user USERNAME

按地理圆形查询：
    python iNatObsTracker.py DATE --range 34.5978 113.8550 5.0

按矩形区域查询：
    python iNatObsTracker.py DATE --bbox 34.4557 112.9042 34.5123 112.9668

组合查询（用户 + 范围）：
    python iNatObsTracker.py START_DATE END_DATE -u taqini -r 34.5978 113.8550 5.0

按月份查询（每年的7-8月）：
    python iNatObsTracker.py 2020-01-01 2026-12-31 -r 34.5 113.8 50 -m 7,8

按分类群过滤（只看昆虫和鸟类）：
    python iNatObsTracker.py START_DATE END_DATE -r 34.5 113.8 50 -t Insecta,Aves

只看研究级记录：
    python iNatObsTracker.py START_DATE END_DATE -u taqini -q research

直接粘贴 iNaturalist URL（自动提取所有参数）：
    python iNatObsTracker.py --url "https://www.inaturalist.org/observations?d1=2024-08-07&place_id=6907&user_id=renko30830"

照片：
    --photos 1              照片尺寸，默认 large（0=禁用）
    --mode online|offline|mixed  图片来源模式（默认 online）
    --photo-dir DIR         下载图片的保存目录（仅 offline/mixed 生效）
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
from urllib.parse import urlparse, parse_qs

import requests


API_URL = "https://api.inaturalist.org/v1/observations"
PER_PAGE = 200
REQUEST_TIMEOUT = 30
MAX_RETRIES = 3
RETRY_DELAY = 2.0
REQUEST_DELAY = 0.15

# 日期范围默认值（未指定时使用）
DEFAULT_START_DATE = "1999-01-01"
DEFAULT_END_DATE = "2099-01-01"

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

PLACEMARK_ICON_BLANK = (
    "http://maps.google.com/mapfiles/kml/paddle/wht-blank.png"
)
PLACEMARK_ICON_CIRCLE = (
    "http://maps.google.com/mapfiles/kml/paddle/wht-circle.png"
)

# --taxon / --iconic-taxa 可选值
VALID_ICONIC_TAXA = [
    "Aves", "Insecta", "Plantae", "Fungi", "Mammalia",
    "Reptilia", "Amphibia", "Arachnida", "Mollusca",
    "Actinopterygii", "Protozoa", "Chromista",
]


def extract_params_from_url(url: str) -> Dict[str, Any]:
    """从 iNaturalist 观察列表 URL 中提取查询参数。

    返回 dict，键为内部参数名（与 argparse 对应）。
    """
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)

    def first(key: str) -> Optional[str]:
        vals = qs.get(key)
        if vals and vals[0]:
            return vals[0].strip()
        return None

    result: Dict[str, Any] = {}

    # 日期范围
    d1 = first("d1")
    if d1:
        result["start_date"] = d1
    d2 = first("d2")
    if d2:
        result["end_date"] = d2

    # 用户
    user_id = first("user_id")
    if user_id:
        result["user"] = user_id

    # 地点 ID
    place_id = first("place_id")
    if place_id:
        try:
            result["place"] = int(place_id)
        except ValueError:
            pass

    # 研究级别
    quality = first("quality_grade")
    if quality:
        result["quality"] = quality

    # 分类群（iconic_taxa）
    iconic = first("iconic_taxa")
    if iconic:
        result["taxon"] = iconic

    # 特定分类单元 ID
    taxon_id = first("taxon_id")
    if taxon_id:
        try:
            result["taxon_id"] = int(taxon_id)
        except ValueError:
            pass

    # 月份
    month = first("month")
    if month:
        result["month"] = month

    # 地理圆形
    lat = first("lat")
    lng = first("lng")
    radius = first("radius")
    if lat and lng and radius:
        try:
            result["range"] = [float(lat), float(lng), float(radius)]
        except ValueError:
            pass

    # 矩形区域
    swlat = first("swlat")
    swlng = first("swlng")
    nelat = first("nelat")
    nelng = first("nelng")
    if swlat and swlng and nelat and nelng:
        try:
            result["bbox"] = [
                float(swlat), float(swlng),
                float(nelat), float(nelng),
            ]
        except ValueError:
            pass

    return result


def get_taxon_style_id(
    iconic_taxon_name: Optional[str],
    quality_grade: Optional[str] = None,
) -> str:
    """根据 iconic_taxon_name 和 quality_grade 返回对应的 KML styleUrl。

    研究级（research）使用圆形图标，其余使用空白旗帜图标。
    """
    if not iconic_taxon_name:
        color = "black"
    else:
        color = TAXON_COLOR.get(str(iconic_taxon_name).strip(), "black")
    suffix = "R" if quality_grade == "research" else ""
    return f"#obs{color.capitalize()}{suffix}"


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate a KML/KMZ track from iNaturalist observations."
    )

    parser.add_argument(
        "start_date",
        nargs="?",
        default=None,
        help="Start date, YYYY-MM-DD (optional, default: 1999-01-01)",
    )
    parser.add_argument(
        "end_date",
        nargs="?",
        default=None,
        help="End date, YYYY-MM-DD (optional, default: 2099-01-01)",
    )

    parser.add_argument(
        "--url",
        default=None,
        help=(
            "Paste an iNaturalist observations URL to auto-extract "
            "all query parameters (d1, d2, user_id, place_id, "
            "quality_grade, iconic_taxa, taxon_id, lat/lng/radius, "
            "swlat/swlng/nelat/nelng, month). CLI args override URL params."
        ),
    )

    parser.add_argument(
        "--taxon-id",
        type=int,
        default=None,
        help=(
            "iNaturalist taxon ID filter (specific species/genus/etc.). "
            "e.g. --taxon-id 1455918"
        ),
    )

    parser.add_argument(
        "-u", "--user",
        default=None,
        help="iNaturalist username filter",
    )

    parser.add_argument(
        "-r", "--range",
        nargs=3,
        metavar=("LAT", "LNG", "RADIUS_KM"),
        default=None,
        help=(
            "Geographic circle filter: latitude, longitude, radius in km. "
            "e.g. --range 34.5978 113.8550 5.0"
        ),
    )

    parser.add_argument(
        "-b", "--bbox",
        nargs=4,
        metavar=("SWLAT", "SWLNG", "NELAT", "NELNG"),
        default=None,
        help=(
            "Bounding box rectangle filter: southwest lat/lng, "
            "northeast lat/lng. "
            "e.g. --bbox 34.4557 112.9042 34.5123 112.9668"
        ),
    )

    parser.add_argument(
        "-m", "--month",
        default=None,
        help=(
            "Month filter, comma-separated (1-12). "
            "e.g. --month 7,8 for July and August. "
            "Can be combined with date range."
        ),
    )

    parser.add_argument(
        "-p", "--place",
        type=int,
        default=None,
        help=(
            "iNaturalist place ID filter. "
            "e.g. --place 6907 for a specific region. "
            "Find place IDs from iNaturalist place URLs."
        ),
    )

    parser.add_argument(
        "-t", "--taxon",
        default=None,
        help=(
            "Taxon filter. If numeric (e.g. 343621), treated as specific "
            "taxon_id. If a name (e.g. Insecta,Aves), treated as "
            "iconic_taxa. Valid iconic taxa: "
            + ", ".join(VALID_ICONIC_TAXA)
            + "."
        ),
    )

    parser.add_argument(
        "-q", "--quality",
        type=str,
        choices=["research", "needs_id"],
        default=None,
        help=(
            "Quality grade filter: research=Research Grade, "
            "needs_id=Needs ID. If omitted, all grades included."
        ),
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

    parser.add_argument(
        "--photo-dir",
        default=None,
        metavar="DIR",
        help=(
            "Directory to save downloaded photos (only used when --mode "
            "is offline or mixed). Default: a temporary directory that is "
            "cleaned up after the run. If provided, downloaded photos "
            "persist in DIR. KMZ always embeds the downloaded photos."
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


def resolve_taxon_arg(
    taxon_str: Optional[str],
) -> tuple[Optional[str], Optional[int]]:
    """解析 -t/--taxon 参数：全数字则当 taxon_id，否则当 iconic_taxa。

    返回 (iconic_taxa, taxon_id)，其中一个为 None。
    """
    if not taxon_str:
        return None, None

    parts = [p.strip() for p in taxon_str.split(",") if p.strip()]
    if not parts:
        return None, None

    # 全部为数字 → taxon_id（取第一个，API 只支持单 ID）
    if all(p.isdigit() for p in parts):
        return None, int(parts[0])

    # 否则 → iconic_taxa
    return taxon_str, None


def get_observations(
    session: requests.Session,
    start_date: str,
    end_date: str,
    locale: str,
    delay: float,
    username: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius: Optional[float] = None,
    swlat: Optional[float] = None,
    swlng: Optional[float] = None,
    nelat: Optional[float] = None,
    nelng: Optional[float] = None,
    month: Optional[str] = None,
    iconic_taxa: Optional[str] = None,
    quality_grade: Optional[str] = None,
    place_id: Optional[int] = None,
    taxon_id: Optional[int] = None,
) -> List[Dict[str, Any]]:

    observations = []
    page = 1

    print()
    print("=" * 60)
    print("Fetching iNaturalist observations")
    print("=" * 60)
    if username:
        print(f"User        : {username}")
    if lat is not None and lng is not None and radius is not None:
        print(f"Circle      : {lat}, {lng} (radius {radius} km)")
    if swlat is not None and swlng is not None:
        print(
            f"Bounding box: SW({swlat}, {swlng}) "
            f"NE({nelat}, {nelng})"
        )
    if month:
        print(f"Month       : {month}")
    if iconic_taxa:
        print(f"Iconic taxa : {iconic_taxa}")
    if quality_grade:
        print(f"Quality     : {quality_grade}")
    if place_id is not None:
        print(f"Place ID    : {place_id}")
    if taxon_id is not None:
        print(f"Taxon ID    : {taxon_id}")
    print(f"Start date  : {start_date}")
    print(f"End date    : {end_date}")
    print(f"Locale      : {locale}")
    print()

    while True:
        params = {
            "d1": start_date,
            "d2": end_date,
            "per_page": PER_PAGE,
            "page": page,
            "order_by": "observed_on",
            "order": "asc",
            "locale": locale,
        }
        if username:
            params["user_id"] = username
        if lat is not None:
            params["lat"] = lat
        if lng is not None:
            params["lng"] = lng
        if radius is not None:
            params["radius"] = radius
        if swlat is not None:
            params["swlat"] = swlat
        if swlng is not None:
            params["swlng"] = swlng
        if nelat is not None:
            params["nelat"] = nelat
        if nelng is not None:
            params["nelng"] = nelng
        if month:
            params["month"] = month
        if iconic_taxa:
            params["iconic_taxa"] = iconic_taxa
        if quality_grade:
            params["quality_grade"] = quality_grade
        if place_id is not None:
            params["place_id"] = place_id
        if taxon_id is not None:
            params["taxon_id"] = taxon_id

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
        1: "large",
        2: "medium",
        3: "small",
        4: "original",
    }

    target = size_map.get(size_mode)
    if target is None:
        return url

    # 匹配 /size.ext，保留原始扩展名（.jpg/.jpeg/.png/.webp 等）
    url = re.sub(
        r"/(?:square|small|medium|large|original)\.([a-zA-Z0-9]+)$",
        f"/{target}.\\1",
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


def get_photo_attributions(
    observation: Dict[str, Any],
    photos_mode: int,
) -> List[str]:
    """提取每张照片的版权/署名信息，与 get_all_photo_urls 一一对应。"""
    if photos_mode == 0:
        return []

    photos = observation.get("photos")
    if not isinstance(photos, list):
        return []

    attributions = []
    # 兜底：无 attribution/license 时用观察者用户名
    fallback_user = None
    user_obj = observation.get("user")
    if isinstance(user_obj, dict):
        fallback_user = user_obj.get("login") or user_obj.get("name")

    for photo in photos:
        if not isinstance(photo, dict):
            attributions.append("")
            continue
        # 优先用 attribution 完整字符串，其次用 license_code，最后兜底用户名
        attr = photo.get("attribution")
        if attr and str(attr).strip():
            attributions.append(str(attr).strip())
        else:
            license_code = photo.get("license_code")
            if license_code and str(license_code).strip():
                attributions.append(f"License: {license_code}")
            elif fallback_user:
                attributions.append(f"Photo by {fallback_user}")
            else:
                attributions.append("")

    return attributions


def get_observer_username(observation: Dict[str, Any]) -> Optional[str]:
    """从 observation.user.login 提取观察者用户名。"""
    user = observation.get("user")
    if isinstance(user, dict):
        login = user.get("login")
        if login:
            return str(login).strip()
    return None


TAXA_API_URL = "https://api.inaturalist.org/v1/taxa"


def fetch_taxa_details(
    session: requests.Session,
    taxon_ids: List[int],
    locale: str,
    delay: float,
) -> Dict[int, Dict[str, Any]]:
    """批量查询 taxa 详情，返回 {taxon_id: {name, rank, preferred_common_name}}。"""
    if not taxon_ids:
        return {}

    unique_ids = list(set(t for t in taxon_ids if t and t > 0))
    result: Dict[int, Dict[str, Any]] = {}
    chunk_size = 200  # iNat API per_page 上限 200

    for i in range(0, len(unique_ids), chunk_size):
        chunk = unique_ids[i:i + chunk_size]
        ids_str = ",".join(str(tid) for tid in chunk)
        # 注意：taxa 批量查询用 ?id=1,2,3 查询参数，不能放在路径里
        url = TAXA_API_URL
        params = {"id": ids_str, "locale": locale, "per_page": chunk_size}

        response = request_with_retry(session, url, params)
        if response is None:
            print(f"Warning: failed to fetch taxa details for {len(chunk)} IDs")
            continue

        try:
            data = response.json()
            for taxon in data.get("results", []):
                tid = taxon.get("id")
                if tid is not None:
                    result[int(tid)] = {
                        "name": taxon.get("name", ""),
                        "rank": taxon.get("rank", ""),
                        "preferred_common_name": taxon.get(
                            "preferred_common_name", ""
                        ),
                    }
        except (ValueError, KeyError) as e:
            print(f"Warning: failed to parse taxa response: {e}")

        if i + chunk_size < len(unique_ids):
            time.sleep(delay)

    print(f"Fetched details for {len(result)}/{len(unique_ids)} taxa")
    return result


def build_taxonomy_chain(
    ancestor_ids: List[int],
    species_taxon_id: Optional[int],
    taxon_lookup: Dict[int, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """根据 ancestor_ids + taxon_lookup 构建分类学层级列表。

    过滤掉最顶层的 Life (stateofmatter)，并去重。
    每个条目包含 id, name, rank, common_name。
    """
    chain = []
    seen_ids = set()
    for tid in ancestor_ids:
        if tid in seen_ids:
            continue
        info = taxon_lookup.get(tid)
        if not info:
            continue
        rank = info.get("rank", "")
        # 过滤掉最顶层的 Life
        if rank == "stateofmatter":
            continue
        seen_ids.add(tid)
        chain.append(
            {
                "id": tid,
                "name": info.get("name", ""),
                "rank": rank,
                "common_name": info.get("preferred_common_name", ""),
            }
        )
    # 追加物种自身（如果不在 ancestor_ids 中）
    if species_taxon_id and species_taxon_id not in seen_ids:
        info = taxon_lookup.get(species_taxon_id)
        if info:
            chain.append(
                {
                    "id": species_taxon_id,
                    "name": info.get("name", ""),
                    "rank": info.get("rank", ""),
                    "common_name": info.get("preferred_common_name", ""),
                }
            )
    return chain


def collect_track_points(
    observations: List[Dict[str, Any]],
    name_mode: int,
    photos_mode: int,
    taxon_lookup: Optional[Dict[int, Dict[str, Any]]] = None,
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

        quality_grade = observation.get("quality_grade")
        if quality_grade is not None:
            quality_grade = str(quality_grade).strip()
            if not quality_grade:
                quality_grade = None

        place_guess = observation.get("place_guess")
        if place_guess is not None:
            place_guess = str(place_guess).strip()
            if not place_guess:
                place_guess = None

        iconic_taxon = None
        min_species_taxon_id = None
        taxon_id = None
        ancestor_ids = []
        taxon_obj = observation.get("taxon")
        if isinstance(taxon_obj, dict):
            raw = taxon_obj.get("iconic_taxon_name")
            if raw is not None:
                raw = str(raw).strip()
                if raw:
                    iconic_taxon = raw
            min_species_taxon_id = taxon_obj.get("min_species_taxon_id")
            taxon_id = taxon_obj.get("id")
            aid = taxon_obj.get("ancestor_ids")
            if isinstance(aid, list):
                ancestor_ids = [int(x) for x in aid if x is not None]

        observation_time = get_observation_time(observation)
        if observation_time:
            time_count += 1

        photo_urls = get_all_photo_urls(
            observation,
            photos_mode,
        )

        photo_attributions = get_photo_attributions(
            observation,
            photos_mode,
        )

        observer = get_observer_username(observation)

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
                    "quality_grade": quality_grade,
                    "place_guess": place_guess,
                    "iconic_taxon_name": iconic_taxon,
                    "min_species_taxon_id": min_species_taxon_id,
                    "ancestor_ids": ancestor_ids,
                    "time": observation_time,
                    "species": species,
                    "common_name": common_name,
                    "scientific_name": scientific_name,
                    "photo_urls": photo_urls,
                    "photo_attributions": photo_attributions,
                    "observer": observer,
                    "taxonomy": build_taxonomy_chain(
                        ancestor_ids, taxon_id, taxon_lookup or {}
                    ),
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


def format_time_display(time_str: str) -> str:
    """将 ISO 时间转为 'YYYY-MM-DD HH:MM:SS' 显示格式。"""
    # 2026-08-19T17:04:58+08:00 -> 2026-08-19 17:04:58
    m = re.match(
        r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})",
        str(time_str),
    )
    if m:
        return f"{m.group(1)} {m.group(2)}"
    return str(time_str)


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
        f'<div id="photos_{obs_id}">',
    ]

    # 第一张始终显示
    first_src = resolve_src(1, urls[0])
    parts.extend(
        [
            f'<a href="{escape_xml(urls[0])}">',
            f'<img src="{escape_xml(first_src)}" width="328"/>',
            "</a>",
            "<br/>",
        ]
    )

    # 剩余照片：隐藏，点击“查看更多”内联展开
    if len(urls) > 1:
        extra_parts = []
        for index, url in enumerate(urls[1:], start=2):
            src = resolve_src(index, url)
            extra_parts.extend(
                [
                    f'<a href="{escape_xml(url)}">',
                    f'<img src="{escape_xml(src)}" width="328"/>',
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

    # 关闭照片容器 div
    parts.append("</div>")

    # 图片版权/署名信息（去重，小字显示）
    attributions = point.get("photo_attributions") or []
    unique_attrs = []
    seen = set()
    for attr in attributions:
        if attr and attr not in seen:
            seen.add(attr)
            unique_attrs.append(attr)

    if unique_attrs:
        parts.append("<br/><br/>")
        parts.append(
            '<span style="font-size:small;color:#666;">'
        )
        for i, attr in enumerate(unique_attrs):
            if i > 0:
                parts.append("<br/>")
            parts.append(f"© {escape_xml(attr)}")
        parts.append("</span>")

    return "".join(parts)


def generate_kml(
    points: List[Dict[str, Any]],
    username: Optional[str],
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
            obs_id = point["id"]

            # 研究级别徽章
            qg_badge = ""
            if point.get("quality_grade"):
                qg = point["quality_grade"]
                if qg == "research":
                    qg_badge = (
                        '<span style="display:inline-block;'
                        'padding:2px 10px;border-radius:10px;'
                        'background:#66BB6A;color:#fff;'
                        'font-size:small;font-weight:bold;'
                        'margin-left:6px;vertical-align:middle;">'
                        '研究级</span>'
                    )
                elif qg == "needs_id":
                    qg_badge = (
                        '<span style="display:inline-block;'
                        'padding:2px 10px;border-radius:10px;'
                        'background:#FFF59D;color:#666;'
                        'font-size:small;font-weight:bold;'
                        'margin-left:6px;vertical-align:middle;">'
                        '待鉴定</span>'
                    )
                elif qg == "casual":
                    qg_badge = (
                        '<span style="display:inline-block;'
                        'padding:2px 10px;border-radius:10px;'
                        'background:#E0E0E0;color:#666;'
                        'font-size:small;font-weight:bold;'
                        'margin-left:6px;vertical-align:middle;">'
                        '非正式</span>'
                    )

            # 标题：俗名 (学名) + 研究级别徽章，同一行
            # 俗名可点击跳转到 iNaturalist 物种页
            title_name_parts = []
            if common_name:
                mstid = point.get("min_species_taxon_id")
                if mstid is not None:
                    taxon_url = f"https://www.inaturalist.org/taxa/{mstid}"
                    title_name_parts.append(
                        f'<a href="{taxon_url}">{common_name}</a>'
                    )
                else:
                    title_name_parts.append(common_name)
            if scientific_name:
                title_name_parts.append(f"(<i>{scientific_name}</i>)")
            title_name = " ".join(title_name_parts) if title_name_parts else species
            title_html = (
                f'<div style="font-size:large;font-weight:bold;'
                f'margin-bottom:6px;">{title_name}{qg_badge}</div>'
            )

            # 观察者链接
            observer_html = ""
            if point.get("observer"):
                obs_user = escape_xml(point["observer"])
                observer_url = (
                    f"https://www.inaturalist.org/people/{obs_user}"
                )
                observer_html = (
                    f'<b>👤</b>'
                    f'<a href="{observer_url}">{obs_user}</a>'
                    f"<br/>"
                )

            # 坐标隐私
            geoprivacy_html = ""
            if point.get("geoprivacy"):
                geoprivacy_html = (
                    f" &nbsp;({escape_xml(point['geoprivacy'])})"
                )

            # 位置描述
            place_guess_html = ""
            if point.get("place_guess"):
                place_guess_html = (
                    f'<b>🗺️</b>'
                    f'{escape_xml(point["place_guess"])}'
                    f"<br/>"
                )

            # 照片尺寸切换按钮
            photo_btns = ""
            if point.get("photo_urls"):
                btn_js = (
                    "var c=document.getElementById('photos_%s');"
                    "if(!c)return;"
                    "var re=/(square|small|medium|large|original)\\.([a-z0-9]+)/i;"
                    "var imgs=c.getElementsByTagName('img');"
                    "for(var i=0;i<imgs.length;i++)"
                    "{imgs[i].src=imgs[i].src.replace(re,'%s.$2');}"
                    "var lnks=c.getElementsByTagName('a');"
                    "for(var i=0;i<lnks.length;i++)"
                    "{lnks[i].href=lnks[i].href.replace(re,'%s.$2');}"
                )
                sizes = ["small", "medium", "large", "original"]
                btns = []
                for sz in sizes:
                    js = btn_js % (obs_id, sz, sz)
                    btns.append(
                        f'<button type="button" '
                        f'onclick="{js}" '
                        f'style="display:inline-block;padding:2px 8px;'
                        f'margin:2px;border:1px solid #999;border-radius:3px;'
                        f'background:#f5f5f5;color:#333;font-size:small;'
                        f'cursor:pointer;">{sz}</button>'
                    )
                photo_btns = (
                    "<div style='margin:4px 0;'>"
                    + "".join(btns)
                    + "</div>"
                )

            # 分类学层级（iNat 风格嵌套树）
            taxonomy_html = ""
            taxonomy = point.get("taxonomy") or []
            if taxonomy:
                rank_cn = {
                    "kingdom": "界", "phylum": "门", "subphylum": "亚门",
                    "class": "纲", "subclass": "亚纲", "order": "目",
                    "suborder": "亚目", "infraorder": "下目",
                    "superfamily": "总科", "family": "科",
                    "subfamily": "亚科", "tribe": "族",
                    "genus": "属", "species": "种",
                    "subspecies": "亚种",
                }
                last_idx = len(taxonomy) - 1
                tree_parts = ['<div class="taxonomy">']
                for idx, t in enumerate(taxonomy):
                    tid = t.get("id")
                    name = t.get("name", "")
                    rank = t.get("rank", "")
                    common = t.get("common_name", "")
                    label = rank_cn.get(rank, rank)
                    if not name:
                        continue
                    taxon_url = f"https://www.inaturalist.org/taxa/{tid}"
                    is_current = idx == last_idx
                    cur_class = ' class="current"' if is_current else ""

                    # 俗名链接
                    com_html = ""
                    if common and common != name:
                        com_html = (
                            f'<a class="comname" href="{taxon_url}">'
                            f'{common}</a> '
                        )

                    # 阶元 + 学名链接
                    sci_html = (
                        f'<a class="sciname" href="{taxon_url}">'
                        f'<span class="rank">{label}</span>&nbsp;{name}</a>'
                    )

                    tree_parts.append(
                        f'<ul><li{cur_class}><div class="name-row">'
                        f'{com_html}{sci_html}</div>'
                    )
                # 闭合所有嵌套标签
                tree_parts.append("</li></ul>" * len(taxonomy))
                tree_parts.append("</div>")
                taxonomy_html = "".join(tree_parts)

            description_parts = [
                "<![CDATA[",
                "<style>"
                "a{color:#000;text-decoration:none;}"
                "a:visited{color:#000;}"
                "a:hover{text-decoration:underline;}"
                ".taxonomy{font-size:small;margin-top:6px;line-height:1.6;}"
                ".taxonomy ul{list-style:none;margin:0;padding-left:14px;}"
                ".taxonomy>div>ul{padding-left:0;}"
                ".taxonomy li{margin:1px 0;}"
                ".taxonomy .comname{font-weight:bold;color:#222;}"
                ".taxonomy .sciname{color:#777;font-size:0.9em;}"
                ".taxonomy .rank{color:#aaa;font-size:0.85em;}"
                ".taxonomy .current{background:#e8f5e9;border-radius:3px;"
                "padding:1px 4px;display:inline-block;}"
                "</style>",
                title_html,
            ]

            description_parts.extend(
                [
                    f"<b>📅</b>"
                    f"{escape_xml(format_time_display(point['time']))}",
                    "<br/>",
                    place_guess_html,
                    f"<b>📍</b>"
                    f"{point['latitude']:.10f}, {point['longitude']:.10f}"
                    f"{geoprivacy_html}",
                    "<br/>",
                    f'<b>🆔</b>'
                    f'<a href="{observation_url}">{obs_id}</a>',
                    " ",
                    observer_html,
                    taxonomy_html,
                    photo_btns,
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

            style_url = get_taxon_style_id(
                point.get("iconic_taxon_name"),
                point.get("quality_grade"),
            )

            # 坐标被遮盖时，名称前加 *
            display_name = species
            if point.get("geoprivacy") == "obscured":
                display_name = f"*{species}"

            taxon_group = point.get("iconic_taxon_name") or "Unknown"
            grouped_placemarks.setdefault(taxon_group, []).append(
                f"""
      <Placemark>
        <name>{display_name}</name>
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

    # 按分类群颜色 + 研究级别生成共享 Style
    # 普通：空白旗帜（wht-blank），研究级：圆形（wht-circle）
    style_defs = []
    for color_key, color_hex in COLOR_KML.items():
        cap = color_key.capitalize()
        # 普通（空白旗帜）
        style_defs.append(
            f"""    <Style id="obs{cap}">
      <IconStyle>
        <color>{color_hex}</color>
        <scale>1.2</scale>
        <Icon>
          <href>{PLACEMARK_ICON_BLANK}</href>
        </Icon>
      </IconStyle>
    </Style>
"""
        )
        # 研究级（圆形）
        style_defs.append(
            f"""    <Style id="obs{cap}R">
      <IconStyle>
        <color>{color_hex}</color>
        <scale>1.2</scale>
        <Icon>
          <href>{PLACEMARK_ICON_CIRCLE}</href>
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
      {escape_xml(username) if username else "range"} -
      {escape_xml(start_date)} -
      {escape_xml(end_date)}
    </name>

    <description>
      iNaturalist observation track
    </description>

{style_section}
    <Placemark>
      <name>iNaturalist Track</name>
      <visibility>0</visibility>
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

    # 如果提供了 --url，从 URL 中提取参数，仅填充未通过 CLI 指定的参数
    if args.url:
        url_params = extract_params_from_url(args.url)
        print(f"Extracted {len(url_params)} parameter(s) from URL")
        for key, value in url_params.items():
            if getattr(args, key, None) is None:
                setattr(args, key, value)

    username = args.user.strip() if args.user else None

    # 解析地理圆形过滤器
    lat = lng = radius = None
    if args.range:
        try:
            lat = float(args.range[0])
            lng = float(args.range[1])
            radius = float(args.range[2])
        except (ValueError, IndexError):
            print(
                "Error: --range requires three numeric values: "
                "LAT LNG RADIUS_KM"
            )
            sys.exit(1)
        if radius <= 0:
            print("Error: --range RADIUS_KM must be positive.")
            sys.exit(1)

    # 解析矩形区域过滤器（西南角 + 东北角）
    swlat = swlng = nelat = nelng = None
    if args.bbox:
        try:
            swlat = float(args.bbox[0])
            swlng = float(args.bbox[1])
            nelat = float(args.bbox[2])
            nelng = float(args.bbox[3])
        except (ValueError, IndexError):
            print(
                "Error: --bbox requires four numeric values: "
                "SWLAT SWLNG NELAT NELNG"
            )
            sys.exit(1)
        if nelat <= swlat or nelng <= swlng:
            print(
                "Error: --bbox northeast corner must be greater "
                "than southwest corner."
            )
            sys.exit(1)

    # 至少需要一个过滤器
    if not username and lat is None and swlat is None and args.place is None:
        print(
            "Error: at least one filter is required. "
            "Use --user USERNAME, --range LAT LNG RADIUS_KM, "
            "--bbox SWLAT SWLNG NELAT NELNG, and/or --place PLACE_ID."
        )
        sys.exit(1)

    if not args.start_date:
        start_date = DEFAULT_START_DATE
    else:
        try:
            start_date = validate_date(args.start_date.strip())
        except ValueError as e:
            print(f"Error: {e}")
            sys.exit(1)

    if not args.end_date:
        end_date = DEFAULT_END_DATE
    else:
        try:
            end_date = validate_date(args.end_date.strip())
        except ValueError as e:
            print(f"Error: {e}")
            sys.exit(1)

    try:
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
        name_part = username if username else "range"
        output_file = Path(
            f"{name_part}_{start_date}_{end_date}.kmz"
        )

    session = requests.Session()
    session.headers.update(HEADERS)

    # 解析 -t/--taxon：数字→taxon_id，名称→iconic_taxa
    # --taxon-id 显式指定时优先
    resolved_iconic, resolved_taxon_id = resolve_taxon_arg(args.taxon)
    if args.taxon_id is not None:
        resolved_taxon_id = args.taxon_id
        resolved_iconic = None

    temp_directory = None

    try:
        # ====================================================
        # 1. Get observations
        # ====================================================

        observations = get_observations(
            session=session,
            start_date=start_date,
            end_date=end_date,
            locale=locale,
            delay=args.delay,
            username=username,
            lat=lat,
            lng=lng,
            radius=radius,
            swlat=swlat,
            swlng=swlng,
            nelat=nelat,
            nelng=nelng,
            month=args.month,
            iconic_taxa=resolved_iconic,
            quality_grade=args.quality,
            place_id=args.place,
            taxon_id=resolved_taxon_id,
        )

        if not observations:
            print()
            print("No observations found.")
            sys.exit(0)

        # ====================================================
        # 1.5. Fetch taxonomy details (ancestor names)
        # ====================================================

        all_taxon_ids: set = set()
        for obs in observations:
            taxon_obj = obs.get("taxon")
            if isinstance(taxon_obj, dict):
                tid = taxon_obj.get("id")
                if tid is not None:
                    all_taxon_ids.add(int(tid))
                for aid in taxon_obj.get("ancestor_ids", []):
                    if aid is not None:
                        all_taxon_ids.add(int(aid))

        taxon_lookup = fetch_taxa_details(
            session=session,
            taxon_ids=list(all_taxon_ids),
            locale=locale,
            delay=args.delay,
        )

        # ====================================================
        # 2. Extract GPS + time + names + photos
        # ====================================================

        points = collect_track_points(
            observations=observations,
            name_mode=args.name_mode,
            photos_mode=args.photos,
            taxon_lookup=taxon_lookup,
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
            if args.photo_dir:
                print(
                    "  (--photo-dir ignored: online mode does not "
                    "download photos)"
                )

        elif args.photos != 0:
            if args.photo_dir:
                # 用户指定了保存目录：图片保留在该目录中
                photo_dir = Path(args.photo_dir)
            else:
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

        if username:
            print(f"User   : {username}")
        if lat is not None:
            print(
                f"Range  : {lat}, {lng} "
                f"(radius {radius} km)"
            )
        if swlat is not None:
            print(
                f"BBox   : SW({swlat}, {swlng}) "
                f"NE({nelat}, {nelng})"
            )
        if args.month:
            print(f"Month  : {args.month}")
        if args.taxon:
            print(f"Taxon  : {args.taxon}")
        if args.quality:
            print(f"Quality: {args.quality}")
        if args.place is not None:
            print(f"Place  : {args.place}")
        if args.taxon_id is not None:
            print(f"TaxonID: {args.taxon_id}")

        name_mode_text = {
            0: "Common + Scientific",
            1: "Common name",
            2: "Scientific name",
        }[args.name_mode]

        print(f"Names  : {name_mode_text}")

        print(f"Mode   : {args.mode}")

        photo_mode_text = {
            0: "Disabled",
            1: "large",
            2: "medium",
            3: "small",
            4: "original",
        }[args.photos]

        if args.mode == "online":
            print("Photos : Online URLs")
        else:
            print(f"Photos : {photo_mode_text}")

        if args.mode == "online":
            print("Download : Disabled (online mode)")
        elif args.photos != 0:
            print(f"Downloaded: {photos_downloaded}")
            if photo_dir:
                print(f"Photo dir : {photo_dir.resolve()}")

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
