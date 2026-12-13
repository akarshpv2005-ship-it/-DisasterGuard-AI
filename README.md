# DisasterGuard AI

DisasterGuard is a local-first hazard monitoring and emergency response dashboard for six hazard types:
cyclone, earthquake, flood, wildfire, landslide, and tsunami. It combines public
event catalogs with local weather forecasts and displays the evidence behind
each signal.

## Run locally

From the project directory, create and activate a Python environment, then run:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python -m uvicorn backend.app:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) to sign in. The dashboard
is available after authentication. New accounts must verify their email and
then sign in; registration does not create an authenticated session.

The session is maintained in a signed, HTTP-only cookie and is checked by the
backend on dashboard and data routes. “Remember me” extends a session to 30
days; otherwise it expires after 12 hours and uses a browser-session cookie.
Set `DG_COOKIE_SECURE=true` (or `DG_ENV=production`) when serving over HTTPS in
production. The cookie is `SameSite=Lax`; do not disable HTTPS in production.

Open
[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the API.

### Password recovery

Configure SMTP in `backend\.env` before starting the server. Copy
`backend\.env.example` and fill in the values; for Gmail, use a Google App
Password rather than your account password. New accounts verify their email
during sign-up. Existing users can sign in once and verify a recovery email
when prompted.

```powershell
if (!(Test-Path backend\.env) -or (Get-Item backend\.env).Length -eq 0) {
    Copy-Item backend\.env.example backend\.env -Force
}
notepad backend\.env
# Set SMTP_HOST, SMTP_PORT, SMTP_EMAIL, and SMTP_PASSWORD, then save the file.
python -m pip install -r backend\requirements.txt
python -m uvicorn backend.app:app --reload
```

Forgot password sends a one-time code to the account's verified email without
revealing whether an address is registered. Codes expire after 5 minutes, allow
up to five attempts, and have a 60-second resend cooldown and five-request hourly limit. The new password requires at least eight
characters with uppercase, lowercase, numeric, and special characters. Never
commit `backend\.env` or share its SMTP password.

## Geographical dashboard

The dashboard uses Leaflet with selectable dark street (CARTO/OpenStreetMap),
Esri satellite imagery, and OpenTopoMap terrain layers. Tile-provider attribution
is displayed on the map. No map API key is configured or required for these
layers, but the browser needs internet access to load the map library and tiles.
Geolocated event markers use coordinates returned by the USGS and GDACS feeds;
events without coordinates are not placed on the map.

### Response tools

Use the grouped dashboard sidebar to open the monitoring, emergency response,
intelligence, and personal tools. On mobile, use the topbar menu to open the
navigation drawer. The map and risk cards use the selected monitoring
coordinates. Risk cards include forecast evidence, event
signals, source attribution and safety precautions. The rainfall ML endpoint is
an existing screening indicator. Historical classification models and the
rainfall indicator do not establish the probability of a future disaster.

| Tool | Available workflow |
| --- | --- |
| Emergency Resources | Look up mapped hospitals, clinics, police, fire and ambulance stations, explicitly tagged emergency shelters, disaster response facilities and assembly points. Search a selected map point using 2, 5, 10 or 20 km, filter map markers by category, and open directions. Facility availability and official shelter status require local verification. |
| Impact Analysis | Select an event to see a rule-based incident summary, source details and precautions. Download a text report or request nearby mapped hospitals and current weather. |
| Disaster Analytics | Filter bundled USGS earthquakes and North Indian Ocean NOAA IBTrACS cyclone records by dates, search, category and distance. Inspect counts by year, month, category and earthquake magnitude, then select a record to display on the map. A cyclone marker represents its first available track point. |
| Community Reports | Submit a dated incident with a selected map point or optional GPS fix. Attach a PNG, JPEG or WebP photo while the report is pending. Photos are re-encoded without metadata. Verified and resolved reports appear as dashed purple markers when the module loads. |
| Location Watchlist | Save multiple coordinates, choose a GDACS notification threshold, and fetch the selected location's latest weather, source reports and screening assessment. |
| Notifications | Refresh explicitly to check recent GDACS reports within 100 km of saved locations. The inbox deduplicates by watch location, source event and severity. Browser permission enables a notification about new records when the page is open. |
| Family Safety | Exchange a private single-use invite, share a status and unlink accounts. GPS is optional and visible to linked accounts for one hour. |
| Emergency SOS | Save trusted contacts to your account, optionally include a one-time GPS fix after confirmation, and open the device's phone or messaging app. The dashboard also links to India's 112 emergency number. |
| Satellite Analysis | Compare aligned PNG, JPEG or WebP images locally with a before/after slider and experimental RGB change highlighting. Overlay the mask using known WGS84 corners of a north-up Web Mercator export. Images stay in the browser. |
| Weather Map Layers | Display point conditions for precipitation, wind, temperature or cloud cover with adjustable marker opacity. |
| AI Safety Assistant | Use existing safety Q&A, read the selected event summary or screening context, and use English voice input and read-aloud when supported by the browser. |

Configure review access by setting `DG_REPORT_ADMINS` in `backend\.env` to
comma-separated exact usernames, then restart the server. SQLite creates the
additive `dg_*` tables on the first response API request, including in an
existing authentication database. Back up `backend\database\users.db` before
upgrading a deployed instance.

Resource lookups use a five-minute per-process cache. If upstream providers
fail, the service can show the last successful response for the same search
for up to 24 hours, labelled with its retrieval time. Refresh can reuse a
fresh cached response. Configure the primary and fallback interpreters with
`DG_OVERPASS_URL` and `DG_OVERPASS_FALLBACK_URL`. Use an approved or self-hosted
provider for sustained traffic. Defaults use VK Maps first, with the Dresel
Asia extract for South Asian fallback queries and Private.coffee elsewhere.
Directions are provided by OSRM through
OpenStreetMap and may be unsafe during an active disaster.
[Overpass usage guidelines](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) ·
[OpenStreetMap ODbL and attribution](https://www.openstreetmap.org/copyright) ·
[OpenStreetMap directions](https://www.openstreetmap.org/directions)

### Data and integration gaps

- Official shelters, relief camps, road closures, hazard boundaries,
  infrastructure impacts and population exposure require authoritative
  datasets matched to the incident location and time.
- Operational flood and wildfire segmentation, remotely sourced imagery and
  automatic GeoTIFF placement require suitable products and validated
  processing. RGB differences also capture unrelated changes such as shadows
  and seasonal vegetation.
- Gridded and animated weather, flood extent, wildfire hotspots and cyclone
  tracks need additional feeds. Current map weather markers are point values.
- Community video uploads, Malayalam guidance, watchlist email, background
  scanning and browser push while the page is closed are pending.

### Project layout

```text
backend/
  app.py                   FastAPI entry point
  auth.py                  Existing sessions, accounts and recovery
  database/                SQLite database
  models/trained/          Existing model artifacts
  routes/                  Chatbot, intelligence and response endpoints
  services/                Hazard feeds, model and intelligence logic
  test_*.py                Backend regression and integration tests
frontend/                  Dashboard, Leaflet, login and response tools
datasets/                  Bundled historical and training data
ml_training/               Model training scripts
docs/                      Project documentation
```

From the project directory, run the tests using the activated environment.

```powershell
python -m unittest discover -s backend -p 'test_*.py'
node --check frontend/app.js
node --check frontend/chatbot.js
node --check frontend/response.js
```

## API

- `GET /api/health` — public service health
- `POST /api/auth/register` and `POST /api/auth/verify-registration` — create an
  account (name, email, username, and password) and verify its email. Then sign
  in at `/login`.
- `POST /api/auth/login` — accepts an email address or username, a password,
  and optional `remember_me: true`; sets the signed HTTP-only session cookie.
- `GET /api/auth/me` and `POST /api/auth/logout` — inspect and revoke the
  current session.
- `GET /api/monitor?latitude=28.6139&longitude=77.2090&radius_km=250` — live
  weather, nearby earthquake and GDACS reports, source status, and six hazard
  screening cards. Requires a valid login session.
- `POST /api/chat` — general safety guidance for the six monitored hazards and
  emergency preparedness. Requires a valid login session. Send JSON such as
  `{"message":"What should I do during a tsunami?"}`.
- `GET /api/events` and `GET /api/predict/flood` — dashboard data endpoints;
  require a valid login session.
- `/api/intelligence` contains resource discovery, history and incident summaries.
- `/api/response` contains report, photo, family, watchlist, notification and
  SOS contact endpoints. These modules use the existing signed-in session.
- `GET /api/public/events` — public GDACS event summary used on the login
  screen; it contains no account or dashboard-specific data.
- `POST /api/auth/forgot-password` and `POST /api/auth/resend-otp` — request a
  password-reset code by registered email.
- `POST /api/auth/verify-otp` — exchange a valid email OTP for a short-lived,
  single-use reset token.
- `POST /api/auth/reset-password` — set a strong password with that reset token.

Coordinates must be valid latitude/longitude values. Radius must be between
25 km and 1,000 km. The dashboard refreshes every five minutes.

## Data sources and limitations

- **USGS** earthquake catalog, scoped to the prior 24 hours and selected radius.
- **GDACS** public RSS reports, filtered to geolocated events within the radius.
- **Open-Meteo** current conditions and 24-hour forecast.
- Nearby GDACS alerts and USGS earthquake reports are shown with distance,
  timestamp, source, and a link to the original event report. Current weather
  includes the reported condition, temperature, feels-like temperature, wind,
  humidity, and precipitation.

Use the dashboard's location button to allow browser geolocation, or enter
coordinates yourself. Monitoring coordinates are used to query nearby weather
and events. The app stores coordinates when you explicitly save a watch
location, submit a report or include coordinates with a family check-in.
The nearby feed panel shows reports from GDACS and USGS.

The **Run rainfall screening** control calls the existing rainfall-only ML
endpoint and displays its screening category and source date. The historical
flood classifiers expect catchment and event features. The six hazard cards
use weather screening, observed earthquakes, and source event flags. Feeds
can be delayed, incomplete, or unavailable. Follow local emergency authorities.

No API keys are required for these public sources. An internet connection is
required for live data.

## Disaster safety assistant

The dashboard's floating **DisasterGuard Safety Assistant** provides local,
rule-based safety guidance for cyclones, earthquakes, floods, wildfires,
landslides, tsunamis, and general emergency preparedness. It does not use a
third-party AI service, require an API key, or verify live alerts. Chat messages
are sent only to this app's `POST /api/chat` endpoint. Always follow official
local emergency instructions; the assistant is not an emergency service.

Run the focused chatbot and API tests from the project directory:

```powershell
python -m unittest backend.test_auth backend.test_api backend.test_chatbot backend.test_hazards
```
API / Service	Purpose
USGS API	Live earthquake information
GDACS RSS Feed	Global disaster event information
Open-Meteo API	Current weather and weather forecasting
Overpass API	Finding nearby hospitals, police stations and fire stations
OpenStreetMap	Geographical and emergency resource data
OSRM	Route calculation and directions
NOAA IBTrACS	Historical cyclone data

python -m uvicorn backend.app:app --reload