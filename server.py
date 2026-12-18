import os
from functools import wraps
from urllib.parse import urlparse

import requests
from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS

from backend.ai_engine import (
    chat_travel_assistant,
    generate_tour_guide,
    generate_travel_plan,
)
from backend.config import Config
from backend.db import (
    authenticate_user,
    delete_trip,
    get_user_trips,
    init_databases,
    register_user,
    save_trip,
    sign_token,
    verify_token,
)
from backend.geo_weather import (
    fetch_nearby_places,
    find_location,
    get_weather_forecast,
)

app = Flask(__name__, static_folder=None)
app.config["SECRET_KEY"] = Config.SECRET_KEY
CORS(app, resources={r"/api/*": {"origins": "*"}})

init_databases()


def _get_current_user():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        return verify_token(token)
    return None


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = _get_current_user()
        if not user:
            return jsonify({"error": "Authentication required."}), 401
        return fn(user, *args, **kwargs)

    return wrapper


@app.get("/api/health")
def health():
    ollama_online = False
    try:
        r = requests.get(f"{Config.OLLAMA_URL}/api/tags", timeout=1.5)
        ollama_online = r.status_code == 200
    except Exception:
        ollama_online = False

    provider_hint = Config.LLM_PROVIDER
    if provider_hint == "auto":
        if Config.GROQ_API_KEY:
            provider_hint = f"Groq ({Config.GROQ_MODEL})"
        elif Config.GEMINI_API_KEY:
            provider_hint = f"Gemini ({Config.GEMINI_MODEL})"
        elif ollama_online:
            provider_hint = f"Ollama ({Config.OLLAMA_MODEL})"
        elif Config.OPENAI_API_KEY:
            provider_hint = f"OpenAI ({Config.OPENAI_MODEL})"
        else:
            provider_hint = "Smart Curated Engine"

    return jsonify(
        {
            "status": "ok",
            "ollama_online": ollama_online,
            "provider_hint": provider_hint,
        }
    )


@app.post("/api/auth/register")
def api_register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    user = register_user(username, password)
    if not user:
        return jsonify({"error": "Username already exists."}), 409

    token = sign_token(user["id"], user["username"])
    return jsonify({"token": token, "user": user}), 201


@app.post("/api/auth/login")
def api_login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    if not username or not password:
        return jsonify({"error": "Username and password are required."}), 400

    user = authenticate_user(username, password)
    if not user:
        return jsonify({"error": "Invalid username or password."}), 401

    token = sign_token(user["id"], user["username"])
    return jsonify({"token": token, "user": user})


@app.post("/api/auth/demo")
def api_demo_login():
    """Instant demo login for quick previewing and testing."""
    demo_user = authenticate_user("demo_traveler", "travel2026")
    if not demo_user:
        demo_user = register_user("demo_traveler", "travel2026")
    if not demo_user:
        return jsonify({"error": "Could not initialize demo user."}), 500
    token = sign_token(demo_user["id"], demo_user["username"])
    return jsonify({"token": token, "user": demo_user})


@app.get("/api/auth/me")
def api_me():
    user = _get_current_user()
    if not user:
        return jsonify({"error": "Invalid or expired session."}), 401
    return jsonify({"user": user})


@app.post("/api/plan/generate")
def api_generate_plan():
    data = request.get_json(silent=True) or {}
    destination = str(data.get("destination", "")).strip()
    if not destination:
        return jsonify({"error": "Please enter a destination."}), 400

    location = find_location(destination)
    if not location:
        return (
            jsonify(
                {
                    "error": f"Could not locate '{destination}'. Try adding the country (e.g. 'Goa, India' or 'Paris, France')."
                }
            ),
            404,
        )

    nearby = fetch_nearby_places(
        location["latitude"],
        location["longitude"],
        place_name=location["name"],
    )
    weather = get_weather_forecast(location["latitude"], location["longitude"])

    plan = generate_travel_plan(
        origin=str(data.get("origin", "")),
        destination=destination,
        verified_location=location,
        start_date=str(data.get("start_date", "")),
        days=int(data.get("days", 3)),
        travelers=int(data.get("travelers", 2)),
        budget=float(data.get("budget", 50000)),
        currency=str(data.get("currency", "INR")),
        travel_style=str(data.get("travel_style", "Balanced")),
        interests=data.get("interests") or ["Sightseeing", "Food"],
        nearby_places=nearby,
        weather_data=weather,
    )
    return jsonify({"plan": plan})


@app.get("/api/image-proxy")
def api_image_proxy():
    url = request.args.get("url", "").strip()
    if not url:
        return jsonify({"error": "Missing url"}), 400
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    allowed = ("wikimedia.org", "wikipedia.org", "unsplash.com")
    if parsed.scheme not in ("http", "https") or not any(
        host == d or host.endswith("." + d) for d in allowed
    ):
        return jsonify({"error": "Host not allowed"}), 403
    try:
        r = requests.get(
            url,
            headers={"User-Agent": "RoamCraft-TravelPlanner/2.0 (https://localhost)"},
            timeout=10,
        )
        r.raise_for_status()
        content_type = r.headers.get("Content-Type", "image/jpeg")
        resp = Response(r.content, status=200, content_type=content_type)
        resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp
    except Exception:
        return jsonify({"error": "Image unavailable"}), 404


@app.post("/api/guide")
def api_tour_guide():
    data = request.get_json(silent=True) or {}
    place = str(data.get("place", "")).strip()
    if not place:
        return jsonify({"error": "Please enter a landmark or place name."}), 400
    guide = generate_tour_guide(
        place=place,
        destination=str(data.get("destination", "")),
        interests=data.get("interests") or [],
    )
    return jsonify({"guide": guide})


@app.post("/api/chat")
def api_chat():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question", "")).strip()
    if not question:
        return jsonify({"error": "Please enter a question."}), 400
    result = chat_travel_assistant(
        question=question,
        trip_context=data.get("trip_context") or {},
        history=data.get("history") or [],
    )
    return jsonify(result)


@app.get("/api/trips")
@require_auth
def api_list_trips(user):
    trips = get_user_trips(user["username"])
    return jsonify({"trips": trips})


@app.post("/api/trips")
@require_auth
def api_save_trip(user):
    data = request.get_json(silent=True) or {}
    if not str(data.get("destination", "")).strip():
        return jsonify({"error": "Destination is required."}), 400
    trip_id = save_trip(user["username"], data)
    return jsonify({"id": trip_id, "message": "Trip saved successfully!"}), 201


@app.delete("/api/trips/<int:trip_id>")
@require_auth
def api_delete_trip(user, trip_id):
    deleted = delete_trip(user["username"], trip_id)
    if not deleted:
        return jsonify({"error": "Trip not found."}), 404
    return jsonify({"message": "Trip deleted."})


@app.post("/api/route")
def api_route():
    data = request.get_json(silent=True) or {}
    points = data.get("points") or []
    if len(points) < 2:
        return jsonify({"coords": [], "distance_km": 0, "duration_min": 0})
    try:
        coord_str = ";".join(f"{float(p[1])},{float(p[0])}" for p in points[:20])
        r = requests.get(
            f"https://router.project-osrm.org/route/v1/driving/{coord_str}",
            params={"overview": "full", "geometries": "geojson"},
            timeout=6,
        )
        r.raise_for_status()
        routes = r.json().get("routes") or []
        if routes:
            route = routes[0]
            coords = [[c[1], c[0]] for c in route["geometry"]["coordinates"]]
            return jsonify(
                {
                    "coords": coords,
                    "distance_km": round(route.get("distance", 0) / 1000.0, 1),
                    "duration_min": round(route.get("duration", 0) / 60.0),
                }
            )
    except Exception:
        pass
    return jsonify({"coords": points, "distance_km": None, "duration_min": None})


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    dist_dir = Config.FRONTEND_DIST_DIR
    if not os.path.isdir(dist_dir):
        return (
            jsonify(
                {
                    "message": "RoamCraft API is running. Build frontend with 'cd frontend && npm run build' to serve the web UI."
                }
            ),
            200,
        )
    full_path = os.path.join(dist_dir, path)
    if path and os.path.isfile(full_path):
        return send_from_directory(dist_dir, path)
    resp = send_from_directory(dist_dir, "index.html")
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    return resp


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
