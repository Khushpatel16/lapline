# Lapline

**Read the race before it happens.**

Lapline is a live-ready, replayable race-decision system for Formula racing fans. It turns public timing and telemetry into explainable strategy windows: what changed, which decision matters next, where a car would rejoin after a stop, and what the alternate branch looks like.

**Live demo:** [https://lapline-three.vercel.app](https://lapline-three.vercel.app)  
**API:** [https://api-production-8ac6.up.railway.app](https://api-production-8ac6.up.railway.app) · [docs](https://api-production-8ac6.up.railway.app/docs)

It is unofficial and is not affiliated with Formula 1, the FIA, or any team.

## Why this exists

Most motorsport dashboards answer “what happened?” Lapline is built around the harder decision loop:

1. **Detect** an undercut, tyre-cliff, battle, weather, or race-control window.
2. **Explain** the evidence, confidence, assumptions, and source freshness.
3. **Branch** the state: pit now, extend, or change compound.
4. **Lock** the fan’s call with its timestamp and model version.
5. **Audit** the decision later without introducing information that was not available at the time.

The live-data transport is ready for a paid OpenF1 key. Historical and delayed sessions keep the product demonstrable every day.

## Product surfaces

- **Race Center** — normalized timing tower, source freshness, race control, weather, battle detection, tyre-cliff alerts, pit-rejoin projections, and lightweight gap traces.
- **Broadcast Sync** — buffer the decision feed to match a delayed TV stream and avoid spoilers.
- **Zero-glance mode** — a full-screen race view that keeps only the most important decision window visible.
- **Live branch** — choose a driver, pit timing, and compound to calculate a transparent rejoin scenario.
- **Strategy call ledger** — signed-in users can lock an insight with the exact source timestamp, evidence, and model version.
- **Telemetry Lab** — two-driver speed, throttle, brake, gear, DRS, cumulative delta, and track-dominance comparison.
- **Weekend analysis** — session results, sector leaderboard, stint timelines, degradation trends, empirical pit loss, and undercut review.
- **Monte Carlo Strategy Lab** — seeded, reproducible 1/2/3-stop comparisons fitted from real race stints.
- **Accounts and saved workspaces** — secure revocable sessions, cross-device race state, profiles, and favorites.
- **Admin console** — account counts, active sessions, saved product state, and user access controls.

## Architecture

```text
React + TypeScript + Vite (Vercel)
        │
        ├── REST
        ├── WebSocket
        └── SSE / polling fallback
        │
FastAPI + Pydantic (Railway)
        │
        ├── shared live snapshot cache
        ├── explainable decision-window engine
        ├── tyre / pit-loss / Monte Carlo models
        ├── revocable cookie sessions + CSRF protection
        └── user workspaces + role-based admin
        │
FastF1 · OpenF1 · Jolpica · SQLite volume · optional Redis
```

The frontend keeps a cartesian-only Plotly bundle in lazy analytical chunks; the race-day Race Center uses lightweight native rendering. Connected viewers share a coalesced upstream snapshot window instead of each browser independently multiplying OpenF1 traffic.

## Local development

Prerequisites: Python 3.10+ and Node 18+.

```bash
make install
```

Run in two terminals:

```bash
make dev-backend   # http://localhost:8000
make dev-frontend  # http://localhost:5173
```

The frontend proxies `/api` and WebSockets to the backend. If port 8000 is occupied:

```bash
cd backend
LAPLINE_PREWARM_ENABLED=false .venv/bin/uvicorn app.main:app --port 8001

cd ../frontend
VITE_DEV_BACKEND=http://127.0.0.1:8001 npm run dev
```

### Local accounts

Copy [`backend/.env.example`](./backend/.env.example) to `backend/.env`. Set `LAPLINE_ADMIN_EMAIL` and `LAPLINE_ADMIN_PASSWORD` to bootstrap an admin on first startup. The local workspace already has an ignored development `.env`; never commit it.

SQLite stores accounts and workspaces under `backend/.data/` by default. FastF1 and response caches live under `backend/.cache/`. Both are ignored.

## Quality checks

```bash
make test       # backend pytest + frontend Vitest + TypeScript
make build      # production frontend build
```

Current suite:

- account registration, login, revocable sessions, CSRF, workspace ownership, and RBAC;
- decision-window detection and explainable rejoin branches;
- health, CORS, live API contracts, strategy math, pit loss, degradation, and request validation;
- frontend API, session URL state, hooks, formatting, and status behavior.

## Deployment

The intended split is:

- **Frontend:** Vercel, root directory `frontend`
- **Backend:** Railway, root directory `backend`
- **Persistent volume:** mount Railway `/data`

Production backend variables:

```text
LAPLINE_CACHE_DIR=/data/cache
LAPLINE_DATABASE_PATH=/data/lapline.db
LAPLINE_CORS_ORIGINS=https://<your-vercel-origin>
LAPLINE_COOKIE_SECURE=true
LAPLINE_COOKIE_SAMESITE=none
LAPLINE_ADMIN_EMAIL=<secret>
LAPLINE_ADMIN_PASSWORD=<long-random-secret>
LAPLINE_OPENF1_API_KEY=<optional-paid-live-key>
```

Set the Vercel variable:

```text
VITE_API_BASE_URL=https://<your-railway-service>
```

For the strongest cookie behavior, use sibling custom domains such as `app.example.com` and `api.example.com`. See [the deployment guide](./docs/DEPLOY.md).

## Data and model boundaries

- OpenF1 historical data is available for replay; genuine live access requires its paid entitlement.
- FastF1 is used for historical calibration and can take 30–120 minutes to publish a completed session.
- Public feeds do not expose true fuel load, tyre temperature/pressure, energy deployment, or team strategy.
- Decision Window v1 is an explainable baseline, not team-grade prediction. Every signal exposes its evidence and assumptions.
- The existing Monte Carlo model covers linear degradation, fuel effect, pit loss, and lap noise. Traffic, reliability, rain transitions, and safety-car probability remain future model dimensions.

## Stack

Python · FastAPI · Pydantic · FastF1 · OpenF1 · pandas · NumPy · SciPy · SQLite · Redis-ready caching · React · TypeScript · Vite · Plotly · Vitest · pytest · Docker

## License and attribution

MIT licensed. Data sources: [FastF1](https://docs.fastf1.dev/), [OpenF1](https://openf1.org/), and [Jolpica-F1](https://github.com/jolpica/jolpica-f1).

Formula 1 and related marks belong to their respective owners.
