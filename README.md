# AI Travel Planner — Full-Stack Travel Planning Web App

A full-stack travel planning web application with a separate **React + Vite** frontend (`frontend/`) and a **Python Flask** backend (`server.py`, `backend/`).

## Key Features
- **Complete Day-by-Day Itinerary**: Generates Morning, Afternoon, and Evening plans grounded with real nearby landmarks from Wikipedia Geosearch and verified worldwide geocoding (OpenStreetMap Nominatim + Open-Meteo).
- **Interactive Route Map**: Leaflet map plotting numbered color-coded day pins, route polylines, and click-to-focus popups.
- **Live Weather & 7-Day Forecast**: Real-time weather and 7-day forecast plus an interactive weather-aware packing checklist.
- **Stays & Transport Hub**: Budget-tiered neighborhood recommendations with date- and guest-prefilled Booking.com, Google Hotels, Airbnb, Rome2Rio, Google Flights, and Google Maps links.
- **Interactive Budget Planner**: Visual donut chart and adjustable category sliders (`Stays`, `Dining`, `Transport`, `Activities`, `Buffer`) with per-person and per-day calculations.
- **AI Tour Guide & Context-Aware Travel Assistant**: Dedicated landmark deep-dives (Wikipedia photo + summary + tips) and multi-turn travel chat.
- **Account Auth & Trip Library**: Save full trips (including itineraries and packing lists), reload them anytime, or print/export to PDF.

---

## Project Structure
- `server.py` — Flask REST API + static SPA server
- `backend/` — `config.py`, `db.py`, `geo_weather.py`, `recommender.py`, `ai_engine.py`
- `frontend/` — Separate React + Vite + Leaflet web application
- `Dockerfile` & `render.yaml` — Ready-to-deploy production configs

---

## Running Locally

### Option 1: Single Server (Production Build)
```bash
pip install -r requirements.txt
cd frontend
npm install
npm run build
cd ..
python server.py
```
Open **http://localhost:5000**.

### Option 2: Separate Frontend & Backend Dev Mode
Terminal 1 (Backend on port 5000):
```bash
python server.py
```
Terminal 2 (React Vite HMR on port 5173, proxies `/api` to `5000`):
```bash
cd frontend
npm run dev
```

---

## Deploying to Cloud (Render / Railway / Docker)
1. Set environment variables (see `.env.example`):
   - Set `SECRET_KEY` to a strong random value.
   - Because local Ollama is not available on cloud hosts, set **`GROQ_API_KEY`** (recommended free tier) or **`GEMINI_API_KEY`** or **`OPENAI_API_KEY`**. Even without a cloud key, the built-in **Smart Curated Engine** still builds full itineraries using live Wikipedia POIs and Open-Meteo weather.
2. **Render**: Push to GitHub and connect using `render.yaml`.
3. **Docker / Railway / Fly.io**: Deploy directly using the included `Dockerfile`.
