import math
from functools import lru_cache
from urllib.parse import quote

import requests

HEADERS = {"User-Agent": "RoamCraft-TravelPlanner/2.0 (https://localhost)"}

SKIP_KEYWORDS = (
    "constituency",
    "lok sabha",
    "vidhan sabha",
    "taluka",
    "tehsil",
    "census town",
    "railway station",
    "metro station",
    "municipal council",
    "gram panchayat",
    "list of ",
    "lists of ",
    "district",
    "division",
    "sub-district",
    "state highway",
    "national highway",
    "electoral",
)

WMO_CODES = {
    0: ("Clear Sky", "sun"),
    1: ("Mainly Clear", "sun"),
    2: ("Partly Cloudy", "cloud-sun"),
    3: ("Overcast", "cloud"),
    45: ("Foggy", "cloud-fog"),
    48: ("Depositing Rime Fog", "cloud-fog"),
    51: ("Light Drizzle", "cloud-drizzle"),
    53: ("Moderate Drizzle", "cloud-drizzle"),
    55: ("Dense Drizzle", "cloud-drizzle"),
    61: ("Light Rain", "cloud-rain"),
    63: ("Moderate Rain", "cloud-rain"),
    65: ("Heavy Rain", "cloud-rain"),
    66: ("Freezing Rain", "cloud-rain"),
    67: ("Heavy Freezing Rain", "cloud-rain"),
    71: ("Light Snow", "snowflake"),
    73: ("Moderate Snow", "snowflake"),
    75: ("Heavy Snow", "snowflake"),
    77: ("Snow Grains", "snowflake"),
    80: ("Light Showers", "cloud-rain"),
    81: ("Moderate Showers", "cloud-rain"),
    82: ("Violent Showers", "cloud-rain"),
    85: ("Light Snow Showers", "snowflake"),
    86: ("Heavy Snow Showers", "snowflake"),
    95: ("Thunderstorm", "cloud-lightning"),
    96: ("Thunderstorm with Hail", "cloud-lightning"),
    99: ("Severe Thunderstorm", "cloud-lightning"),
}


def describe_wmo(code: int):
    label, icon = WMO_CODES.get(code, ("Partly Cloudy", "cloud-sun"))
    return {"label": label, "icon": icon}


def proxy_image_url(raw_url: str) -> str:
    """Wrap Wikimedia/Wikipedia image URLs through local backend proxy so browsers never hit 403."""
    if not raw_url:
        return ""
    if raw_url.startswith("/api/image-proxy"):
        return raw_url
    if "wikimedia.org" in raw_url or "wikipedia.org" in raw_url:
        return f"/api/image-proxy?url={quote(raw_url, safe='')}"
    return raw_url


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def _is_junk_place(title: str, summary: str = "") -> bool:
    t = (title or "").lower()
    s = (summary or "").lower()
    if any(k in t for k in SKIP_KEYWORDS):
        return True
    if any(
        phrase in s
        for phrase in (
            "is a village in",
            "is a census town",
            "legislative assembly",
            "is a small railway station",
            "is a railway station",
            "parliamentary constituency",
        )
    ):
        return True
    return False


@lru_cache(maxsize=256)
def find_location(place: str):
    """Geocode any city, region, or landmark worldwide using Nominatim then Open-Meteo."""
    place = str(place or "").strip()
    if not place:
        return None

    try:
        res = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": place,
                "format": "jsonv2",
                "addressdetails": 1,
                "limit": 8,
                "accept-language": "en",
            },
            headers=HEADERS,
            timeout=10,
        )
        res.raise_for_status()
        results = res.json()
        if results:
            preferred = {
                "city",
                "town",
                "village",
                "municipality",
                "state",
                "region",
                "island",
                "administrative",
            }
            chosen = None
            for item in results:
                addr = item.get("address", {})
                if (
                    item.get("type", "").lower() in preferred
                    or addr.get("city")
                    or addr.get("town")
                    or addr.get("state")
                ):
                    chosen = item
                    break
            if not chosen:
                chosen = results[0]
            addr = chosen.get("address", {})
            name = (
                chosen.get("name")
                or addr.get("city")
                or addr.get("town")
                or addr.get("state")
                or place
            )
            state = addr.get("state", "")
            country = addr.get("country", "")
            parts = [p for p in [name, state, country] if p]
            dedup = []
            for p in parts:
                if not dedup or dedup[-1].lower() != p.lower():
                    dedup.append(p)
            return {
                "name": name,
                "state": state,
                "country": country,
                "latitude": float(chosen["lat"]),
                "longitude": float(chosen["lon"]),
                "display_name": ", ".join(dedup) or chosen.get("display_name", place),
            }
    except Exception:
        pass

    try:
        res = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": place, "count": 10, "language": "en", "format": "json"},
            timeout=10,
        )
        res.raise_for_status()
        results = res.json().get("results", [])
        if results:
            preferred = [
                r
                for r in results
                if r.get("feature_code", "").startswith(("PPL", "ADM"))
            ]
            item = preferred[0] if preferred else results[0]
            name = item.get("name", place)
            state = item.get("admin1", "")
            country = item.get("country", "")
            parts = [p for p in [name, state, country] if p]
            dedup = []
            for p in parts:
                if not dedup or dedup[-1].lower() != p.lower():
                    dedup.append(p)
            return {
                "name": name,
                "state": state,
                "country": country,
                "latitude": float(item["latitude"]),
                "longitude": float(item["longitude"]),
                "display_name": ", ".join(dedup) or place,
            }
    except Exception:
        pass

    return None


@lru_cache(maxsize=128)
def fetch_nearby_places(lat: float, lon: float, place_name: str = "", limit: int = 20):
    """Fetch real tourist attractions using Wikipedia tourism search + filtered Geosearch + Overpass."""
    places = []
    seen_titles = set()

    def _add_place(title, p_lat, p_lon, summary, raw_img):
        clean_title = (title or "").strip()
        key = clean_title.lower()
        if not clean_title or key in seen_titles or _is_junk_place(clean_title, summary):
            return
        # Skip overly generic country/state pages matching destination name alone if we have specifics
        if raw_img and raw_img.lower().endswith(".svg"):
            raw_img = ""
        dist = haversine_km(lat, lon, p_lat, p_lon) if (p_lat and p_lon) else 0.0
        seen_titles.add(key)
        places.append(
            {
                "title": clean_title,
                "lat": float(p_lat),
                "lon": float(p_lon),
                "dist_km": dist,
                "summary": (summary or f"Popular attraction near {place_name or clean_title}.").strip(),
                "image": proxy_image_url(raw_img),
                "wiki_url": f"https://en.wikipedia.org/wiki/{quote(clean_title.replace(' ', '_'))}",
            }
        )

    # 1. Wikipedia tourism search for iconic attractions of the destination
    if place_name:
        for query in (
            f"{place_name} beach OR fort OR museum OR temple OR palace OR waterfall",
            f"tourist attractions in {place_name}",
        ):
            try:
                res = requests.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={
                        "action": "query",
                        "generator": "search",
                        "gsrsearch": query,
                        "gsrlimit": 12,
                        "prop": "extracts|pageimages|coordinates",
                        "exintro": 1,
                        "explaintext": 1,
                        "exsentences": 2,
                        "pithumbsize": 600,
                        "format": "json",
                    },
                    headers=HEADERS,
                    timeout=10,
                )
                res.raise_for_status()
                pages = res.json().get("query", {}).get("pages", {})
                for page in pages.values():
                    title = page.get("title", "")
                    if title.lower() in (place_name.lower(), f"tourism in {place_name.lower()}"):
                        continue
                    coords = (page.get("coordinates") or [{}])[0]
                    p_lat = coords.get("lat")
                    p_lon = coords.get("lon")
                    if p_lat is None or p_lon is None:
                        continue
                    # Only include attractions reasonably close to destination (< 120 km)
                    if haversine_km(lat, lon, float(p_lat), float(p_lon)) > 120:
                        continue
                    thumb = (page.get("thumbnail") or {}).get("source", "")
                    _add_place(title, float(p_lat), float(p_lon), page.get("extract", ""), thumb)
            except Exception:
                pass

    # 2. Wikipedia Geosearch around center (filtering out stations/villages/constituencies)
    try:
        geo_res = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "geosearch",
                "gscoord": f"{round(lat, 4)}|{round(lon, 4)}",
                "gsradius": 10000,
                "gslimit": 24,
                "format": "json",
            },
            headers=HEADERS,
            timeout=10,
        )
        geo_res.raise_for_status()
        geo_items = geo_res.json().get("query", {}).get("geosearch", [])
        if geo_items:
            page_ids = [str(item["pageid"]) for item in geo_items[:20]]
            info_res = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "pageids": "|".join(page_ids),
                    "prop": "extracts|pageimages",
                    "exintro": 1,
                    "explaintext": 1,
                    "exsentences": 2,
                    "pithumbsize": 600,
                    "format": "json",
                },
                headers=HEADERS,
                timeout=10,
            )
            info_res.raise_for_status()
            pages = info_res.json().get("query", {}).get("pages", {})
            for item in geo_items:
                pid = str(item["pageid"])
                page = pages.get(pid, {})
                thumb = (page.get("thumbnail") or {}).get("source", "")
                _add_place(
                    item.get("title", ""),
                    float(item["lat"]),
                    float(item["lon"]),
                    page.get("extract", ""),
                    thumb,
                )
    except Exception:
        pass

    # Sort so entries with real photos appear first
    places.sort(key=lambda p: (0 if p["image"] else 1, p["dist_km"]))
    return places[:limit]


@lru_cache(maxsize=256)
def fetch_place_info(place_name: str):
    """Fetch Wikipedia summary, coordinates, and proxied photo for a specific landmark or city."""
    place_name = str(place_name or "").strip()
    if not place_name:
        return None
    try:
        res = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": place_name,
                "gsrlimit": 1,
                "prop": "extracts|pageimages|coordinates",
                "exintro": 1,
                "explaintext": 1,
                "exsentences": 4,
                "pithumbsize": 800,
                "format": "json",
            },
            headers=HEADERS,
            timeout=10,
        )
        res.raise_for_status()
        pages = res.json().get("query", {}).get("pages", {})
        if not pages:
            return None
        page = next(iter(pages.values()))
        coords = (page.get("coordinates") or [{}])[0]
        raw_thumb = (page.get("thumbnail") or {}).get("source", "")
        if raw_thumb.lower().endswith(".svg"):
            raw_thumb = ""
        return {
            "title": page.get("title", place_name),
            "summary": (page.get("extract") or "").strip(),
            "image": proxy_image_url(raw_thumb),
            "lat": coords.get("lat"),
            "lon": coords.get("lon"),
            "wiki_url": f"https://en.wikipedia.org/wiki/{quote(page.get('title', place_name).replace(' ', '_'))}",
        }
    except Exception:
        return None


def get_weather_forecast(lat: float, lon: float):
    """Fetch live weather and 7-day daily forecast from Open-Meteo."""
    try:
        res = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days": 7,
                "timezone": "auto",
            },
            timeout=10,
        )
        res.raise_for_status()
        data = res.json()
        cur = data.get("current", {})
        cur_wmo = describe_wmo(int(cur.get("weather_code", 1)))
        current = {
            "temperature": cur.get("temperature_2m"),
            "feels_like": cur.get("apparent_temperature"),
            "humidity": cur.get("relative_humidity_2m"),
            "wind_speed": cur.get("wind_speed_10m"),
            "condition": cur_wmo["label"],
            "icon": cur_wmo["icon"],
        }

        daily_raw = data.get("daily", {})
        dates = daily_raw.get("time", [])
        codes = daily_raw.get("weather_code", [])
        max_t = daily_raw.get("temperature_2m_max", [])
        min_t = daily_raw.get("temperature_2m_min", [])
        rain = daily_raw.get("precipitation_probability_max", [])

        forecast = []
        for idx, d_str in enumerate(dates):
            wmo = describe_wmo(int(codes[idx])) if idx < len(codes) else {"label": "Clear", "icon": "sun"}
            forecast.append(
                {
                    "date": d_str,
                    "temp_max": max_t[idx] if idx < len(max_t) else None,
                    "temp_min": min_t[idx] if idx < len(min_t) else None,
                    "rain_prob": rain[idx] if idx < len(rain) else 0,
                    "condition": wmo["label"],
                    "icon": wmo["icon"],
                }
            )
        return {"current": current, "forecast": forecast}
    except Exception:
        return None
