import math
import time
from functools import lru_cache
from urllib.parse import quote

import requests

HEADERS = {
    "User-Agent": "AITravelPlanner/2.0 (https://github.com/manjuasingal-prog/AI_Travel_Planeer)"
}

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


_GEO_CACHE = {}

_PLACE_TYPE_RANK = {
    "country": 1,
    "state": 2,
    "province": 2,
    "region": 2,
    "city": 3,
    "town": 4,
    "island": 5,
    "municipality": 6,
    "administrative": 7,
    "village": 9,
    "hamlet": 10,
}


def _dedup_display(parts):
    dedup = []
    for p in parts:
        p_clean = str(p or "").strip()
        if p_clean and (not dedup or dedup[-1].lower() != p_clean.lower()):
            dedup.append(p_clean)
    return ", ".join(dedup)


def find_location(place: str):
    """Geocode any city, state, or landmark worldwide using Photon, Nominatim, and Open-Meteo."""
    place = str(place or "").strip()
    if not place:
        return None
    cache_key = place.lower()
    if cache_key in _GEO_CACHE:
        return _GEO_CACHE[cache_key]

    # Normalize common country abbreviations for Photon/OSM search
    search_q = place
    for abbr, full in ((", UAE", ", United Arab Emirates"), (", UK", ", United Kingdom"), (", USA", ", United States")):
        if search_q.upper().endswith(abbr):
            search_q = search_q[:-len(abbr)] + full

    # 1. Photon (Komoot OSM geocoder — reliable on cloud hosts without Nominatim IP blocks)
    try:
        res = requests.get(
            "https://photon.komoot.io/api/",
            params={"q": search_q, "limit": 8, "lang": "en"},
            headers=HEADERS,
            timeout=10,
        )
        res.raise_for_status()
        features = [
            f for f in res.json().get("features", [])
            if (f.get("properties") or {}).get("osm_key") in ("place", "boundary")
        ]
        if features:
            query_city = place.split(",")[0].strip().lower()

            def _photon_score(feat):
                props = feat.get("properties", {})
                val = str(props.get("osm_value", "")).lower()
                ptype = str(props.get("type", "")).lower()
                osm_key = str(props.get("osm_key", "")).lower()
                name_l = str(props.get("name", "")).lower()
                rank = min(_PLACE_TYPE_RANK.get(val, 8), _PLACE_TYPE_RANK.get(ptype, 8))
                not_place_penalty = 0 if osm_key in ("place", "boundary") else 5
                airport_penalty = 8 if ("airport" in name_l or "station" in name_l) and "airport" not in query_city else 0
                name_match = 0 if name_l == query_city else 1
                return (not_place_penalty + airport_penalty, rank, name_match)

            chosen = min(features, key=_photon_score)
            props = chosen.get("properties", {})
            coords = (chosen.get("geometry") or {}).get("coordinates", [])
            if len(coords) >= 2:
                name = props.get("name") or props.get("city") or props.get("state") or place
                state = props.get("state", "")
                country = props.get("country", "")
                loc = {
                    "name": name,
                    "state": state,
                    "country": country,
                    "latitude": float(coords[1]),
                    "longitude": float(coords[0]),
                    "display_name": _dedup_display([name, state, country]) or place,
                }
                _GEO_CACHE[cache_key] = loc
                return loc
    except Exception:
        pass

    # 2. OpenStreetMap Nominatim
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
            def _nom_score(item):
                t = str(item.get("type") or item.get("addresstype") or "").lower()
                rank = _PLACE_TYPE_RANK.get(t, 8)
                imp = -float(item.get("importance") or 0)
                return (rank, imp)

            chosen = min(results, key=_nom_score)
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
            loc = {
                "name": name,
                "state": state,
                "country": country,
                "latitude": float(chosen["lat"]),
                "longitude": float(chosen["lon"]),
                "display_name": _dedup_display([name, state, country]) or chosen.get("display_name", place),
            }
            _GEO_CACHE[cache_key] = loc
            return loc
    except Exception:
        pass

    # 3. Open-Meteo fallback (ranked by administrative/capital status & population, never raw hamlet order)
    try:
        parts_q = [p.strip() for p in place.split(",") if p.strip()]
        city_q = parts_q[0] if parts_q else place
        country_hint = parts_q[-1].lower() if len(parts_q) > 1 else ""

        res = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city_q, "count": 15, "language": "en", "format": "json"},
            headers=HEADERS,
            timeout=10,
        )
        res.raise_for_status()
        results = res.json().get("results", [])
        if results:
            if country_hint:
                filtered = [r for r in results if country_hint in str(r.get("country", "")).lower()]
                if filtered:
                    results = filtered

            fc_rank = {"ADM1": 1, "PPLC": 2, "PPLA": 3, "PPLA2": 4, "ISL": 4, "ADM2": 5, "PPL": 8}
            chosen = min(
                results,
                key=lambda r: (
                    fc_rank.get(r.get("feature_code", ""), 7),
                    -(int(r.get("population") or 0)),
                ),
            )
            name = chosen.get("name", place)
            state = chosen.get("admin1", "")
            country = chosen.get("country", "")
            loc = {
                "name": name,
                "state": state,
                "country": country,
                "latitude": float(chosen["latitude"]),
                "longitude": float(chosen["longitude"]),
                "display_name": _dedup_display([name, state, country]) or place,
            }
            _GEO_CACHE[cache_key] = loc
            return loc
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


_WEATHER_CACHE = {}


def _describe_metno_symbol(symbol: str):
    s = (symbol or "").lower()
    if "thunder" in s:
        return "Thunderstorm", "cloud-lightning"
    if "snow" in s or "sleet" in s:
        return "Snow", "snowflake"
    if "rain" in s or "drizzle" in s:
        return "Rain", "cloud-rain"
    if "fog" in s:
        return "Foggy", "cloud-fog"
    if "clearsky" in s or "fair" in s:
        return "Clear Sky", "sun"
    if "partlycloudy" in s:
        return "Partly Cloudy", "cloud-sun"
    if "cloudy" in s:
        return "Cloudy", "cloud"
    return "Partly Cloudy", "cloud-sun"


def _weather_from_open_meteo(lat: float, lon: float):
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
        headers=HEADERS,
        timeout=10,
    )
    res.raise_for_status()
    data = res.json()
    cur = data.get("current", {})
    if cur.get("temperature_2m") is None:
        raise ValueError("Missing temperature")
    cur_wmo = describe_wmo(int(cur.get("weather_code") if cur.get("weather_code") is not None else 1))
    current = {
        "temperature": cur.get("temperature_2m"),
        "feels_like": cur.get("apparent_temperature") or cur.get("temperature_2m"),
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


def _weather_from_metno(lat: float, lon: float):
    res = requests.get(
        "https://api.met.no/weatherapi/locationforecast/2.0/compact",
        params={"lat": round(lat, 3), "lon": round(lon, 3)},
        headers=HEADERS,
        timeout=10,
    )
    res.raise_for_status()
    ts = res.json().get("properties", {}).get("timeseries", [])
    if not ts:
        raise ValueError("Empty MET Norway timeseries")

    first = ts[0]["data"]
    det = first["instant"]["details"]
    sym = (
        (first.get("next_1_hours") or {}).get("summary", {}).get("symbol_code")
        or (first.get("next_6_hours") or {}).get("summary", {}).get("symbol_code")
        or "partlycloudy_day"
    )
    cond, icon = _describe_metno_symbol(sym)
    temp = round(float(det.get("air_temperature", 25)), 1)
    wind_kmh = round(float(det.get("wind_speed", 0)) * 3.6, 1)
    current = {
        "temperature": temp,
        "feels_like": temp,
        "humidity": round(float(det.get("relative_humidity", 50))),
        "wind_speed": wind_kmh,
        "condition": cond,
        "icon": icon,
    }

    by_day = {}
    for entry in ts:
        day_str = entry.get("time", "")[:10]
        if not day_str:
            continue
        edet = entry["data"]["instant"]["details"]
        t = edet.get("air_temperature")
        esym = (
            (entry["data"].get("next_6_hours") or {}).get("summary", {}).get("symbol_code")
            or (entry["data"].get("next_1_hours") or {}).get("summary", {}).get("symbol_code")
            or ""
        )
        precip = (
            (entry["data"].get("next_6_hours") or {}).get("details", {}).get("precipitation_amount")
            or (entry["data"].get("next_1_hours") or {}).get("details", {}).get("precipitation_amount")
            or 0.0
        )
        bucket = by_day.setdefault(day_str, {"temps": [], "precip": 0.0, "syms": []})
        if t is not None:
            bucket["temps"].append(float(t))
        bucket["precip"] += float(precip or 0.0)
        if esym:
            bucket["syms"].append(esym)

    forecast = []
    for day_str in sorted(by_day.keys())[:7]:
        b = by_day[day_str]
        if not b["temps"]:
            continue
        d_cond, d_icon = _describe_metno_symbol(b["syms"][len(b["syms"]) // 2] if b["syms"] else "")
        rain_prob = min(95, round(b["precip"] * 18)) if b["precip"] > 0.1 else 5
        forecast.append(
            {
                "date": day_str,
                "temp_max": round(max(b["temps"]), 1),
                "temp_min": round(min(b["temps"]), 1),
                "rain_prob": rain_prob,
                "condition": d_cond,
                "icon": d_icon,
            }
        )
    return {"current": current, "forecast": forecast}


def _weather_from_wttr(lat: float, lon: float):
    res = requests.get(
        f"https://wttr.in/{round(lat, 3)},{round(lon, 3)}?format=j1",
        headers=HEADERS,
        timeout=10,
    )
    res.raise_for_status()
    data = res.json()
    cur = (data.get("current_condition") or [{}])[0]
    if not cur:
        raise ValueError("Empty wttr.in current condition")
    desc = ((cur.get("weatherDesc") or [{}])[0].get("value") or "Partly Cloudy").strip()
    current = {
        "temperature": float(cur.get("temp_C", 25)),
        "feels_like": float(cur.get("FeelsLikeC", cur.get("temp_C", 25))),
        "humidity": int(cur.get("humidity", 50)),
        "wind_speed": float(cur.get("windspeedKmph", 5)),
        "condition": desc,
        "icon": "sun" if "sun" in desc.lower() or "clear" in desc.lower() else "cloud-sun",
    }
    forecast = []
    for day in (data.get("weather") or [])[:7]:
        hourly = day.get("hourly") or []
        max_rain = max((int(h.get("chanceofrain", 0) or 0) for h in hourly), default=0)
        mid_desc = ((hourly[len(hourly) // 2].get("weatherDesc") or [{}])[0].get("value") if hourly else desc) or desc
        forecast.append(
            {
                "date": day.get("date", ""),
                "temp_max": float(day.get("maxtempC", current["temperature"])),
                "temp_min": float(day.get("mintempC", current["temperature"] - 6)),
                "rain_prob": max_rain,
                "condition": mid_desc.strip(),
                "icon": current["icon"],
            }
        )
    return {"current": current, "forecast": forecast}


def get_weather_forecast(lat: float, lon: float):
    """Fetch live weather and multi-day forecast using Open-Meteo, MET Norway, and wttr.in fallbacks."""
    cache_key = (round(float(lat), 2), round(float(lon), 2))
    cached = _WEATHER_CACHE.get(cache_key)
    if cached and (time.time() - cached[0]) < 1800:
        return cached[1]

    for provider_fn in (_weather_from_open_meteo, _weather_from_metno, _weather_from_wttr):
        try:
            result = provider_fn(float(lat), float(lon))
            if result and result.get("current"):
                _WEATHER_CACHE[cache_key] = (time.time(), result)
                return result
        except Exception:
            continue
    return None
