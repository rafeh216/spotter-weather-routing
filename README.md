# Spotter — Safer Route Planning

> **Plan your journey. Check the weather. Travel safer.**

Spotter is a full-stack, weather-aware truck routing application that helps commercial drivers and dispatchers compare driving route alternatives, inspect weather hazards along the way, evaluate cargo-weight wind risks, and preview 0–48 hour corridor forecasts.

## Technology Stack

- **Frontend**: React 19, Vite, JavaScript, Tailwind CSS v4, Axios, React Leaflet, Leaflet, Lucide React, React Router
- **Backend**: Python 3.14, Django, Django REST Framework, `django-cors-headers`, `python-dotenv`, `requests`, Gunicorn, WhiteNoise
- **External APIs**: Mapbox Geocoding API v5, Mapbox Directions API v5 (`mapbox/driving`), WeatherAPI.com Forecast API (with Open-Meteo fallback support)

## Project Architecture

```text
spotter-weather-routing/
├── backend/
│   ├── config/                 # Django settings, root URLs, WSGI/ASGI
│   ├── routing/
│   │   ├── services/
│   │   │   ├── checkpoints.py  # Haversine geodesic checkpoint generator
│   │   │   ├── directions.py   # Mapbox Directions client (up to 3 distinct routes)
│   │   │   ├── eta.py          # Linear ETA interpolation
│   │   │   ├── exceptions.py   # Structured service error types
│   │   │   ├── geocoding.py    # Mapbox location autocomplete & geocoding
│   │   │   ├── recommendation.py # Deterministic route selector
│   │   │   ├── risk.py         # Weather thresholds, load overrides, route aggregation
│   │   │   └── weather.py      # Batched Open-Meteo forecast & unit conversions
│   │   ├── serializers.py
│   │   ├── tests.py            # Automated unit tests
│   │   ├── urls.py
│   │   └── views.py
│   ├── .env.example
│   ├── manage.py
│   └── requirements.txt
├── frontend/
│   ├── public/favicon.svg      # Custom Spotter icon
│   ├── src/
│   │   ├── components/
│   │   │   ├── layout/         # Navbar
│   │   │   ├── map/            # RouteMap (Leaflet + corridor heatmap + popups)
│   │   │   ├── routes/         # LocationAutocomplete, RouteForm, RouteList, RouteCard, RecommendedRouteCard, CheckpointList, CheckpointCard
│   │   │   └── weather/        # ForecastControls (0-48h slider & legend), WeatherSummary
│   │   ├── pages/Dashboard.jsx
│   │   └── services/api.js     # Axios client (VITE_API_BASE_URL)
│   ├── .env.example
│   ├── package.json
│   ├── vercel.json             # Vercel SPA rewrite configuration
│   └── vite.config.js
├── .gitignore
├── render.yaml                 # Render backend deployment blueprint
└── README.md
```

## Local Setup (Windows PowerShell)

### 1. Backend Setup

```powershell
cd backend
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set your environment variables:

```env
DJANGO_SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
MAPBOX_ACCESS_TOKEN=your_mapbox_access_token
```

Run migrations and start the backend:

```powershell
python manage.py migrate
python manage.py runserver
```

Backend API runs at `http://localhost:8000`.

### 2. Frontend Setup

Open a second PowerShell terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Frontend runs at `http://localhost:5173`.

## Required Environment Variables

### Backend (`backend/.env`)

- `DJANGO_SECRET_KEY`: Django secret key (auto-generated on Render if using `render.yaml`)
- `DEBUG`: `True` locally, `False` in production
- `ALLOWED_HOSTS`: Comma-separated allowed hostnames
- `CORS_ALLOWED_ORIGINS`: Comma-separated allowed frontend origins
- `MAPBOX_ACCESS_TOKEN`: Server-side Mapbox token (never exposed to the frontend)
- `WEATHER_API_PROVIDER`: Weather provider selector (`weatherapi` default, or `open_meteo`)
- `WEATHER_API_BASE_URL`: Weather forecast API endpoint (defaults to `https://api.weatherapi.com/v1/forecast.json`)
- `WEATHER_API_KEY`: Server-side WeatherAPI.com API key (never exposed to the frontend or logs)

### Frontend (`frontend/.env`)

- `VITE_API_BASE_URL`: Backend API base URL (e.g. `http://localhost:8000/api` locally, or `https://<your-render-service>.onrender.com/api` in production)

## API Endpoints

- `GET /api/health/` — Health check returning `{"status": "success", "message": "Spotter Weather Routing API is running"}`.
- `GET /api/locations/?q=<query>` — Location autocomplete returning structured Mapbox suggestions (`id`, `name`, `place_name`, `context`, `coordinates`).
- `POST /api/routes/` — Accepts `origin_location` / `destination_location` (or `origin` / `destination` strings) and returns up to 3 distinct Mapbox driving routes.
- `POST /api/analyze-routes/` — Accepts `origin_location`, `destination_location`, future `departure_datetime` (ISO-8601), `checkpoint_interval_miles` (`10`, `25`, or `50`), and `load_weight_lb` (`> 0`). Returns routes with checkpoints, ETAs, ETA-based weather & risk, 0–48h checkpoint forecast series, route risk summaries, and the recommended route.

## Weather Risk Thresholds & Load Overrides

| Category | Wind (mph) | Rain (in/hr) | Snow (in/hr) | Score |
|---|---:|---:|---:|---:|
| Low (`Good Conditions`) | `< 25` | `< 0.10` | `< 0.5` | 1 |
| Moderate (`Drive with Caution`) | `25–34` | `0.10–0.25` | `0.5–1.0` | 2 |
| High (`High Risk`) | `35–44` | `0.25–0.50` | `1.0–2.0` | 3 |
| Severe (`Severe Conditions`) | `45–54` | `0.50–1.00` | `2.0–3.0` | 4 |
| No Travel (`Do Not Travel`) | `>= 55` | `> 1.00` | `> 3.0` | 5 |

At shared boundaries, the higher risk category applies. Base risk is the highest severity across wind, rain, and snow. Unavailable weather is always marked `unavailable` and never treated as safe.

**Load-Weight Overrides** (applied after base classification without ever reducing existing risk):
1. Wind `>= 55 mph` → `no_travel` for all load weights.
2. Wind `45–54 mph` and `load_weight_lb > 30,000` → `no_travel`.
3. Wind `35–44 mph` and `load_weight_lb > 40,000` → `severe`.

## Route Aggregation & Recommendation Priority

- **Route Aggregation**: Each checkpoint represents the midpoint-to-midpoint distance interval around its position so segment distances sum to total route distance and handle non-uniform final segments accurately.
- **Recommendation Priority**: Routes with any `no_travel` segment or zero weather coverage are disqualified. Remaining routes are ranked deterministically by:
  1. Fewest Severe-risk miles
  2. Fewest High-risk miles
  3. Lowest distance-weighted average risk score
  4. Shortest travel duration

## 0–48 Hour Forecast & Interactive Heatmap

- Open-Meteo hourly forecasts (`wind_speed_10m`, `precipitation`, `rain`, `snowfall`) are batch-fetched per unique checkpoint coordinate and converted to `mph` and `in/hr`.
- Each checkpoint includes a 49-entry `weather_forecast` array (`0` to `+48` hours) alongside its separate ETA-based weather and risk fields.
- Scrubbing the 0–48 hour slider or switching between **Overall Conditions**, **Wind**, **Rain**, and **Snow** updates the Leaflet corridor heatmap instantaneously from cached forecast data without altering ETA-based route recommendations.

## Production Deployment (Render + Vercel)

### Backend on Render (`render.yaml`)

- Root directory: `backend`
- Build command: `pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate`
- Start command: `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT`
- Environment variables: `DJANGO_SECRET_KEY`, `DEBUG=False`, `MAPBOX_ACCESS_TOKEN`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `WEATHER_API_PROVIDER=weatherapi`, `WEATHER_API_BASE_URL=https://api.weatherapi.com/v1/forecast.json`, `WEATHER_API_KEY`

### Shared-IP Rate Limiting & Cloudflare Worker Proxy Option

Free shared hosting IPs (such as Render's shared outbound IPs) can hit Open-Meteo's daily IP quota (`HTTP 429`). Beyond persistent server-side file caching (`FileBasedCache`), two zero-code-change options are supported via environment variables:

1. **Open-Meteo Customer API**: Set `WEATHER_API_BASE_URL=https://customer-api.open-meteo.com/v1/forecast` and `WEATHER_API_KEY=<your_key>` in Render.
2. **Cloudflare Worker Proxy**: Deploy a lightweight Cloudflare Worker that accepts only `GET` requests from your Render backend (optionally gated by a shared header or allowed query parameter whitelist), forwards `latitude`, `longitude`, `hourly`, `timezone`, and `forecast_days` to `https://api.open-meteo.com/v1/forecast`, caches responses at Cloudflare's edge, and returns the JSON to Django. Set `WEATHER_API_BASE_URL=https://<your-worker>.workers.dev` in Render. Keep all proxy URLs and keys strictly in Render backend environment variables—never in frontend code.

### Frontend on Vercel (`frontend/vercel.json`)

- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Environment variable: `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api`

## Known Limitations

1. **Truck-Routing Limitation**: Mapbox `mapbox/driving` models standard passenger-vehicle routing and does not enforce commercial truck height, weight, axle, or hazmat restrictions.
2. **ETA Interpolation**: Checkpoint ETAs use linear interpolation over total route duration and distance rather than per-segment traffic speeds.
3. **Route Alternatives**: The backend requests up to 3 distinct routes (`alternatives=true` with `exclude=toll` / `exclude=motorway` fallbacks when fewer than 3 are returned), depending on the routing provider—3 routes are not guaranteed for every corridor.
4. **Forecast Horizon**: Open-Meteo provides hourly forecasts up to ~16 days ahead; requests outside that window return `unavailable` status with `null` weather values.
