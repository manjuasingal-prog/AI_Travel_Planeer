import json
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import requests
from openai import OpenAI

from backend.config import Config
from backend.geo_weather import fetch_place_info, haversine_km
from backend.recommender import build_hotel_links, build_transport_links


def _extract_json_object(raw_text: str):
    if not raw_text:
        return None
    text = raw_text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
    return None


def _try_ollama_chat(messages: list, expect_json: bool = False, timeout: int = 75):
    payload = {
        "model": Config.OLLAMA_MODEL,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.35},
    }
    if expect_json:
        payload["format"] = "json"
    res = requests.post(
        f"{Config.OLLAMA_URL}/api/chat",
        json=payload,
        timeout=timeout,
    )
    res.raise_for_status()
    content = (res.json().get("message") or {}).get("content", "").strip()
    if not content:
        raise ValueError("Empty response from Ollama")
    return content, f"Ollama ({Config.OLLAMA_MODEL})"


def _try_openai_compatible(
    base_url: str,
    api_key: str,
    model: str,
    provider_label: str,
    messages: list,
    expect_json: bool = False,
    timeout: int = 45,
):
    client_kwargs = {"api_key": api_key, "timeout": timeout}
    if base_url:
        client_kwargs["base_url"] = base_url
    client = OpenAI(**client_kwargs)
    req_kwargs = {
        "model": model,
        "messages": messages,
        "temperature": 0.4,
    }
    if expect_json:
        req_kwargs["response_format"] = {"type": "json_object"}
    try:
        res = client.chat.completions.create(**req_kwargs)
    except Exception:
        if "response_format" in req_kwargs:
            req_kwargs.pop("response_format", None)
            res = client.chat.completions.create(**req_kwargs)
        else:
            raise
    content = (res.choices[0].message.content or "").strip()
    if not content:
        raise ValueError(f"Empty response from {provider_label}")
    return content, f"{provider_label} ({model})"


def _call_llm(messages: list, expect_json: bool = False, timeout: int = 75):
    """Call configured LLM provider with automatic fallback chain."""
    provider = Config.LLM_PROVIDER
    attempts = []

    if provider == "groq" or (provider == "auto" and Config.GROQ_API_KEY):
        attempts.append(
            lambda: _try_openai_compatible(
                "https://api.groq.com/openai/v1",
                Config.GROQ_API_KEY,
                Config.GROQ_MODEL,
                "Groq",
                messages,
                expect_json,
                timeout=35,
            )
        )
    if provider == "custom" or (provider == "auto" and Config.LLM_API_KEY and Config.LLM_BASE_URL):
        attempts.append(
            lambda: _try_openai_compatible(
                Config.LLM_BASE_URL,
                Config.LLM_API_KEY,
                Config.LLM_MODEL or "gpt-4o-mini",
                "Custom LLM",
                messages,
                expect_json,
                timeout=40,
            )
        )
    if provider == "gemini" or (provider == "auto" and Config.GEMINI_API_KEY):
        attempts.append(
            lambda: _try_openai_compatible(
                "https://generativelanguage.googleapis.com/v1beta/openai/",
                Config.GEMINI_API_KEY,
                Config.GEMINI_MODEL,
                "Gemini",
                messages,
                expect_json,
                timeout=35,
            )
        )
    if provider in ("auto", "ollama"):
        attempts.append(lambda: _try_ollama_chat(messages, expect_json, timeout=timeout))
    if provider == "openai" or (provider == "auto" and Config.OPENAI_API_KEY):
        attempts.append(
            lambda: _try_openai_compatible(
                "",
                Config.OPENAI_API_KEY,
                Config.OPENAI_MODEL,
                "OpenAI",
                messages,
                expect_json,
                timeout=35,
            )
        )

    last_error = None
    for fn in attempts:
        try:
            return fn()
        except Exception as exc:
            last_error = exc
            continue
    raise RuntimeError(str(last_error) if last_error else "No LLM provider available")


def _compute_budget_allocation(budget: float, travel_style: str, days: int, travelers: int):
    style = (travel_style or "Balanced").lower()
    if "budget" in style or "backpacker" in style:
        ratios = {"accommodation": 0.32, "food": 0.25, "transport": 0.20, "activities": 0.15, "buffer": 0.08}
    elif "luxury" in style:
        ratios = {"accommodation": 0.48, "food": 0.22, "transport": 0.12, "activities": 0.12, "buffer": 0.06}
    elif "adventure" in style or "packed" in style:
        ratios = {"accommodation": 0.33, "food": 0.20, "transport": 0.17, "activities": 0.22, "buffer": 0.08}
    else:
        ratios = {"accommodation": 0.40, "food": 0.22, "transport": 0.15, "activities": 0.15, "buffer": 0.08}

    allocation = {k: round(budget * v) for k, v in ratios.items()}
    return {
        "total": round(budget),
        "per_person": round(budget / max(1, travelers)),
        "per_day": round(budget / max(1, days)),
        "categories": [
            {"key": "accommodation", "label": "Stays & Hotels", "amount": allocation["accommodation"], "pct": int(ratios["accommodation"] * 100)},
            {"key": "food", "label": "Dining & Cafes", "amount": allocation["food"], "pct": int(ratios["food"] * 100)},
            {"key": "transport", "label": "Flights & Transit", "amount": allocation["transport"], "pct": int(ratios["transport"] * 100)},
            {"key": "activities", "label": "Tours & Tickets", "amount": allocation["activities"], "pct": int(ratios["activities"] * 100)},
            {"key": "buffer", "label": "Shopping & Buffer", "amount": allocation["buffer"], "pct": int(ratios["buffer"] * 100)},
        ],
    }


def _match_poi(place_name: str, title: str, nearby_places: list, fallback_lat: float, fallback_lon: float, idx: int):
    target = f"{place_name} {title}".lower()
    for poi in nearby_places:
        poi_title = poi["title"].lower()
        words = [w for w in poi_title.split() if len(w) > 3]
        if poi_title in target or (words and any(w in target for w in words)):
            return poi["lat"], poi["lon"], poi.get("image", ""), poi.get("wiki_url", "")
    angle = (idx * 137.5) * math.pi / 180.0
    radius = 0.012 + (idx % 4) * 0.006
    return (
        round(fallback_lat + radius * math.cos(angle), 5),
        round(fallback_lon + radius * math.sin(angle), 5),
        "",
        "",
    )


def _enrich_missing_activity_media(plan: dict, dest_name: str):
    """Fetch real Wikipedia photos & coordinates concurrently for itinerary stops missing an image."""
    missing = []
    for day in plan.get("days", []):
        for act in day.get("activities", []):
            if not act.get("image") and act.get("place"):
                missing.append(act)
    if not missing:
        return

    def _lookup(act):
        info = fetch_place_info(f"{act['place']} {dest_name}".strip()) or fetch_place_info(act["place"])
        return act, info

    with ThreadPoolExecutor(max_workers=5) as pool:
        for act, info in pool.map(_lookup, missing[:12]):
            if not info:
                continue
            if info.get("image"):
                act["image"] = info["image"]
            if info.get("wiki_url") and not act.get("wiki_url"):
                act["wiki_url"] = info["wiki_url"]
            if isinstance(info.get("lat"), (int, float)) and isinstance(info.get("lon"), (int, float)):
                act["lat"] = float(info["lat"])
                act["lon"] = float(info["lon"])


def _date_for_day(start_date_str: str, day_num: int) -> str:
    try:
        dt = datetime.strptime(start_date_str, "%Y-%m-%d") + timedelta(days=day_num - 1)
        return dt.strftime("%a, %d %b %Y")
    except Exception:
        return f"Day {day_num}"


def _build_weather_packing(weather_data: dict, interests: list, days: int):
    items = [
        {"item": "Passport / Govt ID & digital copies", "category": "Essentials", "packed": False},
        {"item": "Power bank, universal adapter & charging cables", "category": "Tech", "packed": False},
        {"item": "Comfortable walking shoes", "category": "Footwear", "packed": False},
        {"item": "Basic first-aid & personal medications", "category": "Health", "packed": False},
        {"item": f"Daypack for {days}-day sightseeing", "category": "Gear", "packed": False},
    ]
    cur = (weather_data or {}).get("current") or {}
    temp = cur.get("temperature")
    cond = (cur.get("condition") or "").lower()
    forecast = (weather_data or {}).get("forecast") or []
    rain_expected = any((d.get("rain_prob") or 0) >= 40 for d in forecast) or "rain" in cond or "drizzle" in cond

    if temp is not None and temp >= 26:
        items.append({"item": "Breathable cotton/linen outfits & sunglasses", "category": "Clothing", "packed": False})
        items.append({"item": "High-SPF sunscreen & reusable water bottle", "category": "Essentials", "packed": False})
    elif temp is not None and temp <= 14:
        items.append({"item": "Layered warm jacket, thermal innerwear & scarf", "category": "Clothing", "packed": False})
    else:
        items.append({"item": "Light layers & evening jacket", "category": "Clothing", "packed": False})

    if rain_expected:
        items.append({"item": "Compact travel umbrella & waterproof pouch", "category": "Weather", "packed": False})

    interest_lower = " ".join(interests).lower()
    if "beach" in interest_lower:
        items.append({"item": "Swimwear, flip-flops & quick-dry towel", "category": "Activities", "packed": False})
    if "adventure" in interest_lower or "nature" in interest_lower:
        items.append({"item": "Grip shoes, insect repellent & light windbreaker", "category": "Activities", "packed": False})
    if "nightlife" in interest_lower:
        items.append({"item": "Smart-casual evening outfit", "category": "Clothing", "packed": False})

    return items


def _build_curated_fallback_plan(
    destination: str,
    verified_location: dict,
    start_date: str,
    days: int,
    travelers: int,
    budget: float,
    currency: str,
    travel_style: str,
    interests: list,
    nearby_places: list,
    weather_data: dict,
):
    """Build a complete, high-quality itinerary from real Wikipedia POIs and trip parameters."""
    loc_name = verified_location.get("display_name", destination)
    lat = verified_location["latitude"]
    lon = verified_location["longitude"]
    symbol = "₹" if currency == "INR" else "$"
    per_day_act = round((budget * 0.15) / max(1, days * travelers))
    per_day_food = round((budget * 0.22) / max(1, days * travelers))

    interest_str = ", ".join(interests) if interests else "Sightseeing, Food, Culture"
    pool = list(nearby_places)
    used_idx = 0

    day_themes = [
        "Iconic Landmarks & Local Flavors",
        "Culture, Neighborhoods & Hidden Gems",
        "Nature, Scenic Views & Sunset Spots",
        "Markets, Heritage & Culinary Walk",
        "Relaxed Discovery & Signature Experiences",
    ]

    itinerary_days = []
    for d in range(1, days + 1):
        slots = []
        slot_defs = [
            ("Morning", "09:00 AM", "2.5 hrs", "Sightseeing"),
            ("Afternoon", "01:30 PM", "3 hrs", interests[0] if interests else "Culture"),
            ("Evening", "06:00 PM", "2.5 hrs", "Food & Leisure"),
        ]
        for slot_name, time_str, dur, cat in slot_defs:
            if pool:
                poi = pool[used_idx % len(pool)]
                used_idx += 1
                place = poi["title"]
                desc = poi["summary"]
                p_lat, p_lon = poi["lat"], poi["lon"]
                p_img, p_wiki = poi.get("image", ""), poi.get("wiki_url", "")
            else:
                place = f"{verified_location['name']} {slot_name} District"
                desc = f"Explore {verified_location['name']} tailored to {interest_str}."
                p_lat, p_lon, p_img, p_wiki = _match_poi(place, place, [], lat, lon, used_idx)
                used_idx += 1

            cost_est = per_day_food if slot_name == "Evening" else per_day_act
            slots.append(
                {
                    "period": slot_name,
                    "time": time_str,
                    "title": f"Explore {place}" if slot_name != "Evening" else f"Evening stroll & dining near {place}",
                    "place": place,
                    "description": desc,
                    "duration": dur,
                    "estimated_cost": f"{symbol}{cost_est:,} / person",
                    "category": cat,
                    "tip": "Arrive slightly early to beat crowds and take photos in softer light." if slot_name == "Morning" else "Keep local transit options or a cab app handy for easy return.",
                    "lat": p_lat,
                    "lon": p_lon,
                    "image": p_img,
                    "wiki_url": p_wiki,
                }
            )
        itinerary_days.append(
            {
                "day_number": d,
                "date": _date_for_day(start_date, d),
                "theme": day_themes[(d - 1) % len(day_themes)],
                "activities": slots,
            }
        )

    nightly_budget = round((budget * 0.40) / max(1, days))
    return {
        "overview": (
            f"A {days}-day {travel_style.lower()} itinerary for {loc_name} designed for {travelers} traveler(s), "
            f"focusing on {interest_str}. Each day balances iconic local landmarks discovered around {verified_location['name']} "
            f"with food stops, scenic walks, and practical pacing within your {symbol}{budget:,.0f} budget."
        ),
        "highlights": [
            f"Curated {days}-day route covering real landmarks around {verified_location['name']}",
            f"Tailored around your interests: {interest_str}",
            f"Smart {symbol}{budget:,.0f} budget plan ({symbol}{round(budget/max(1, days)):,}/day)",
        ],
        "days": itinerary_days,
        "stay_areas": [
            {
                "tier": "Budget-Friendly",
                "area": f"Central / Transit Hub in {verified_location['name']}",
                "price_range": f"{symbol}{round(nightly_budget * 0.6):,} – {symbol}{round(nightly_budget * 0.85):,} / night",
                "why": "Easy access to public transport, affordable eateries, and walking routes.",
            },
            {
                "tier": "Mid-Range (Best Value)",
                "area": f"Historic / Popular Quarter of {verified_location['name']}",
                "price_range": f"{symbol}{round(nightly_budget * 0.9):,} – {symbol}{round(nightly_budget * 1.2):,} / night",
                "why": "Close to top attractions, cafes, and vibrant evening spots.",
            },
            {
                "tier": "Boutique & Luxury",
                "area": f"Scenic / Waterfront Zone near {verified_location['name']}",
                "price_range": f"{symbol}{round(nightly_budget * 1.4):,}+ / night",
                "why": "Quiet upscale stays with views, concierge support, and resort amenities.",
            },
        ],
        "local_foods": [
            {"name": f"Traditional {verified_location['name']} Platter", "note": "Ask locals for a family-run spot away from the busiest tourist strip."},
            {"name": "Regional Street Snacks & Market Bites", "note": "Best sampled in the late afternoon or evening market hours."},
            {"name": "Local Coffee / Tea & Bakery Specialties", "note": "Great way to start Day 1 or take a mid-afternoon break."},
        ],
        "transport_tips": [
            f"Use metro, local buses, or ride-hailing apps to hop efficiently between stops in {verified_location['name']}.",
            "Group attractions by neighborhood (Morning -> Afternoon) to minimize cross-city transit time.",
            "Download offline maps for the area before heading out.",
        ],
        "safety_and_customs": [
            "Keep digital backups of IDs, hotel bookings, and emergency contacts.",
            "Carry a small amount of local cash for street food, tips, and small shops.",
            "Check local opening hours and dress etiquette before visiting heritage or religious sites.",
        ],
        "best_time_to_visit": "Check the live 7-day forecast tab to adjust outdoor vs indoor stops if rain is expected.",
    }


def generate_travel_plan(
    origin: str,
    destination: str,
    verified_location: dict,
    start_date: str,
    days: int,
    travelers: int,
    budget: float,
    currency: str,
    travel_style: str,
    interests: list,
    nearby_places: list,
    weather_data: dict,
):
    """Generate a complete structured travel plan using AI + real POI & weather grounding."""
    days = max(1, min(int(days), 14))
    travelers = max(1, int(travelers))
    budget = max(100.0, float(budget))
    currency = "USD" if str(currency).upper() == "USD" else "INR"
    symbol = "₹" if currency == "INR" else "$"
    interest_text = ", ".join(interests) if interests else "Sightseeing, Food, Culture"
    loc_display = verified_location.get("display_name", destination)

    poi_lines = "\n".join(
        f"- {p['title']} ({p['dist_km']} km from center): {p['summary'][:120]}"
        for p in nearby_places[:16]
    )
    if not poi_lines:
        poi_lines = f"- Famous landmarks and neighborhoods in {loc_display}"

    weather_note = "Unavailable"
    if weather_data and weather_data.get("current"):
        c = weather_data["current"]
        weather_note = f"{c.get('temperature')}°C, {c.get('condition')}, humidity {c.get('humidity')}%"

    system_msg = (
        "You are an expert travel concierge. Output ONLY valid JSON (no markdown, no commentary) "
        "creating a realistic, inspiring, geographically accurate travel itinerary."
    )
    user_msg = f"""Create a {days}-day travel plan for {loc_display}.
Trip details:
- Origin: {origin or 'Not specified'}
- Verified Destination: {loc_display}
- Start Date: {start_date}
- Days: {days}
- Travelers: {travelers}
- Total Budget: {symbol}{budget:,.0f} ({currency})
- Travel Style: {travel_style}
- Interests: {interest_text}
- Current Weather: {weather_note}

Real nearby landmarks & attractions (use these exact names when relevant, plus other well-known real spots in {loc_display}):
{poi_lines}

Return a JSON object with this exact schema:
{{
  "overview": "2-3 sentence engaging summary of the trip tailored to {loc_display} and interests.",
  "highlights": ["3-4 concise trip highlights"],
  "days": [
    {{
      "day_number": 1,
      "theme": "Short inspiring day theme",
      "activities": [
        {{
          "period": "Morning",
          "time": "09:00 AM",
          "title": "Specific activity title",
          "place": "Real place or landmark name in {loc_display}",
          "description": "2 vivid sentences explaining what to do and why it fits the traveler.",
          "duration": "2.5 hrs",
          "estimated_cost": "{symbol}500 / person",
          "category": "Matching interest tag",
          "tip": "Practical insider tip"
        }},
        {{"period": "Afternoon", "time": "01:30 PM", "title": "...", "place": "...", "description": "...", "duration": "...", "estimated_cost": "...", "category": "...", "tip": "..."}},
        {{"period": "Evening", "time": "06:30 PM", "title": "...", "place": "...", "description": "...", "duration": "...", "estimated_cost": "...", "category": "...", "tip": "..."}}
      ]
    }}
  ],
  "stay_areas": [
    {{"tier": "Budget-Friendly", "area": "Real neighborhood name", "price_range": "{symbol}X - {symbol}Y / night", "why": "Why stay here"}},
    {{"tier": "Mid-Range", "area": "Real neighborhood name", "price_range": "{symbol}X - {symbol}Y / night", "why": "Why stay here"}},
    {{"tier": "Luxury", "area": "Real neighborhood name", "price_range": "{symbol}X+ / night", "why": "Why stay here"}}
  ],
  "local_foods": [
    {{"name": "Specific real local dish", "note": "Where/how to enjoy it"}}
  ],
  "transport_tips": ["3 practical arrival & local getting-around tips"],
  "safety_and_customs": ["3 practical local etiquette & safety tips"],
  "best_time_to_visit": "1-2 sentences on seasonality and weather."
}}
Create EXACTLY {days} items in "days", each with 3 activities (Morning, Afternoon, Evening). Never invent attractions from other cities."""

    provider_used = "Smart Curated Engine"
    parsed = None
    try:
        raw_reply, provider_used = _call_llm(
            [{"role": "system", "content": system_msg}, {"role": "user", "content": user_msg}],
            expect_json=True,
            timeout=90,
        )
        parsed = _extract_json_object(raw_reply)
    except Exception:
        parsed = None

    fallback = _build_curated_fallback_plan(
        destination, verified_location, start_date, days, travelers, budget,
        currency, travel_style, interests, nearby_places, weather_data
    )

    if not isinstance(parsed, dict) or not isinstance(parsed.get("days"), list) or len(parsed["days"]) == 0:
        plan = fallback
        provider_used = "Smart Curated Engine (Wikipedia + Geo)"
    else:
        plan = {
            "overview": parsed.get("overview") or fallback["overview"],
            "highlights": parsed.get("highlights") if isinstance(parsed.get("highlights"), list) and parsed["highlights"] else fallback["highlights"],
            "days": [],
            "stay_areas": parsed.get("stay_areas") if isinstance(parsed.get("stay_areas"), list) and parsed["stay_areas"] else fallback["stay_areas"],
            "local_foods": parsed.get("local_foods") if isinstance(parsed.get("local_foods"), list) and parsed["local_foods"] else fallback["local_foods"],
            "transport_tips": parsed.get("transport_tips") if isinstance(parsed.get("transport_tips"), list) and parsed["transport_tips"] else fallback["transport_tips"],
            "safety_and_customs": parsed.get("safety_and_customs") if isinstance(parsed.get("safety_and_customs"), list) and parsed["safety_and_customs"] else fallback["safety_and_customs"],
            "best_time_to_visit": parsed.get("best_time_to_visit") or fallback["best_time_to_visit"],
        }

        lat = verified_location["latitude"]
        lon = verified_location["longitude"]
        pin_idx = 0
        raw_days = parsed["days"]
        for d_num in range(1, days + 1):
            src_day = raw_days[d_num - 1] if d_num - 1 < len(raw_days) and isinstance(raw_days[d_num - 1], dict) else {}
            fb_day = fallback["days"][d_num - 1]
            src_acts = src_day.get("activities") if isinstance(src_day.get("activities"), list) else []
            norm_acts = []
            for p_idx, period_name in enumerate(["Morning", "Afternoon", "Evening"]):
                act = src_acts[p_idx] if p_idx < len(src_acts) and isinstance(src_acts[p_idx], dict) else {}
                fb_act = fb_day["activities"][p_idx]
                place = str(act.get("place") or fb_act["place"]).strip()
                title = str(act.get("title") or fb_act["title"]).strip()
                p_lat, p_lon, p_img, p_wiki = _match_poi(place, title, nearby_places, lat, lon, pin_idx)
                pin_idx += 1
                norm_acts.append(
                    {
                        "period": act.get("period") or period_name,
                        "time": act.get("time") or fb_act["time"],
                        "title": title,
                        "place": place,
                        "description": act.get("description") or fb_act["description"],
                        "duration": act.get("duration") or fb_act["duration"],
                        "estimated_cost": act.get("estimated_cost") or fb_act["estimated_cost"],
                        "category": act.get("category") or fb_act["category"],
                        "tip": act.get("tip") or fb_act["tip"],
                        "lat": p_lat,
                        "lon": p_lon,
                        "image": p_img,
                        "wiki_url": p_wiki,
                    }
                )
            plan["days"].append(
                {
                    "day_number": d_num,
                    "date": _date_for_day(start_date, d_num),
                    "theme": src_day.get("theme") or fb_day["theme"],
                    "activities": norm_acts,
                }
            )

    _enrich_missing_activity_media(plan, verified_location["name"])

    # Resolve a real hero image for the destination
    dest_info = fetch_place_info(f"{verified_location['name']} {verified_location.get('country', '')}".strip())
    hero_image = (dest_info or {}).get("image", "")
    if not hero_image:
        hero_image = next((p["image"] for p in nearby_places if p.get("image")), "")

    # Enrich with deterministic live data (weather, budget, links, packing, nearby POIs, distance)
    origin_loc = None
    distance_km = None
    if origin and origin.strip():
        from backend.geo_weather import find_location
        origin_loc = find_location(origin.strip())
        if origin_loc:
            distance_km = haversine_km(
                origin_loc["latitude"],
                origin_loc["longitude"],
                verified_location["latitude"],
                verified_location["longitude"],
            )

    plan["meta"] = {
        "origin": origin.strip() if origin else "",
        "destination": destination.strip(),
        "verified_location": verified_location,
        "hero_image": hero_image,
        "distance_km": distance_km,
        "start_date": start_date,
        "days": days,
        "travelers": travelers,
        "budget": budget,
        "currency": currency,
        "currency_symbol": symbol,
        "travel_style": travel_style,
        "interests": interests,
        "provider_used": provider_used,
    }
    plan["budget_breakdown"] = _compute_budget_allocation(budget, travel_style, days, travelers)
    plan["weather"] = weather_data
    plan["packing_list"] = _build_weather_packing(weather_data, interests, days)
    plan["nearby_places"] = nearby_places[:12]
    plan["hotel_links"] = build_hotel_links(loc_display, start_date, days, travelers)
    plan["transport_links"] = build_transport_links(origin, loc_display, start_date, travelers)
    return plan


def generate_tour_guide(place: str, destination: str = "", interests: list = None):
    """Fetch real landmark info from Wikipedia and enrich with AI Tour Guide insights."""
    place = str(place or "").strip()
    interests_str = ", ".join(interests or []) or "Sightseeing, Culture"
    wiki = fetch_place_info(f"{place} {destination}".strip()) or fetch_place_info(place)

    prompt = f"""You are a knowledgeable local tour guide.
Place: {place}
Destination context: {destination or 'Worldwide'}
Traveler interests: {interests_str}
Background fact: {(wiki or {}).get('summary', 'No extra summary')}

Return ONLY valid JSON with keys:
{{
  "about": "3-4 engaging sentences explaining history, appeal, and what makes it special.",
  "best_time": "Best time of day / season to visit.",
  "duration": "Recommended visit duration (e.g. 2-3 hours).",
  "highlights": ["3 specific things not to miss there"],
  "tips": ["4 practical visitor tips"]
}}"""

    guide = None
    provider_used = "Wikipedia + Smart Guide"
    try:
        raw, provider_used = _call_llm(
            [{"role": "user", "content": prompt}],
            expect_json=True,
            timeout=45,
        )
        guide = _extract_json_object(raw)
    except Exception:
        guide = None

    return {
        "name": (wiki or {}).get("title") or place,
        "image": (wiki or {}).get("image", ""),
        "wiki_url": (wiki or {}).get("wiki_url", ""),
        "lat": (wiki or {}).get("lat"),
        "lon": (wiki or {}).get("lon"),
        "about": (guide or {}).get("about") or (wiki or {}).get("summary") or f"{place} is a notable attraction worth exploring in {destination or 'your destination'}.",
        "best_time": (guide or {}).get("best_time") or "Early morning or late afternoon for pleasant lighting and fewer crowds.",
        "duration": (guide or {}).get("duration") or "2 to 3 hours",
        "highlights": (guide or {}).get("highlights") or [f"Main viewpoint & architecture of {place}", "Surrounding neighborhood walk", "Local photo spots"],
        "tips": (guide or {}).get("tips") or [
            "Check opening hours on the day of visit.",
            "Wear comfortable walking shoes and carry water.",
            "Arrive early during weekends and peak travel seasons.",
            "Keep valuables secure in crowded areas.",
        ],
        "provider_used": provider_used,
    }


def chat_travel_assistant(question: str, trip_context: dict = None, history: list = None):
    """Conversational AI travel assistant grounded in the user's active trip."""
    ctx = trip_context or {}
    dest = ctx.get("destination") or "Worldwide"
    budget = ctx.get("budget") or "Not specified"
    currency = ctx.get("currency") or "INR"
    days = ctx.get("days") or "Not specified"
    interests = ctx.get("interests") or []
    interest_str = ", ".join(interests) if isinstance(interests, list) else str(interests)

    system_prompt = (
        f"You are AI Travel Planner's helpful, practical travel concierge.\n"
        f"Active Trip Context — Destination: {dest}, Days: {days}, Budget: {currency} {budget}, Interests: {interest_str or 'General'}.\n"
        f"Give clear, structured, actionable travel advice tailored to this destination and budget. "
        f"Do not invent live hotel prices or flight availability."
    )

    messages = [{"role": "system", "content": system_prompt}]
    for msg in (history or [])[-6:]:
        role = msg.get("role")
        content = msg.get("content")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": question})

    try:
        answer, provider_used = _call_llm(messages, expect_json=False, timeout=60)
        return {"answer": answer, "provider_used": provider_used}
    except Exception as exc:
        return {
            "answer": (
                f"Here are quick practical tips for **{dest}** regarding *\"{question}\"*:\n\n"
                f"- Focus on attractions matching **{interest_str or 'your interests'}** grouped by neighborhood to save transit time.\n"
                f"- With a budget of **{currency} {budget}**, prioritize local eateries for lunch and book key tickets ahead.\n"
                f"- Check the **Weather & Packing** and **Stays & Transport** tabs for live conditions and booking links.\n\n"
                f"*(Live AI model was unreachable: {exc})*"
            ),
            "provider_used": "Fallback Guide",
        }
