# Deploy Lapline on Vercel and Railway

This is the production path the repository is prepared for. Deploy the backend first, then point the frontend at it.

## 1. Railway backend

1. Create a Railway project from the Git repository.
2. Set the service **Root Directory** to `backend`.
3. Railway reads `backend/railway.json` and builds `backend/Dockerfile`.
4. Attach a persistent volume mounted at `/data`.
5. Add:

| Variable | Value |
| --- | --- |
| `LAPLINE_CACHE_DIR` | `/data/cache` |
| `LAPLINE_DATABASE_PATH` | `/data/lapline.db` |
| `LAPLINE_PREWARM_ENABLED` | `true` |
| `LAPLINE_PREWARM_RECENT_RACES` | `2` |
| `LAPLINE_CORS_ORIGINS` | Exact Vercel origin, no trailing slash |
| `LAPLINE_COOKIE_SECURE` | `true` |
| `LAPLINE_COOKIE_SAMESITE` | `none` for separate default domains |
| `LAPLINE_ADMIN_EMAIL` | Your private admin email |
| `LAPLINE_ADMIN_PASSWORD` | A long generated secret |
| `LAPLINE_ADMIN_NAME` | Your display name |
| `LAPLINE_OPENF1_API_KEY` | Optional; required for genuine live entitlement |

6. Generate a public Railway domain.
7. Verify:

```bash
curl https://<railway-domain>/api/health
curl https://<railway-domain>/
```

Both should identify `Lapline API`; health should report `status: ok`.

### Cookie recommendation

Vercel and Railway default domains are cross-site. `SameSite=None; Secure` works where third-party cookies are permitted, but sibling custom domains are more robust:

```text
app.your-domain.com  → Vercel
api.your-domain.com  → Railway
```

Then set:

```text
LAPLINE_COOKIE_DOMAIN=.your-domain.com
LAPLINE_COOKIE_SAMESITE=lax
LAPLINE_CORS_ORIGINS=https://app.your-domain.com
```

## 2. Vercel frontend

1. Import the same repository into Vercel.
2. Set **Root Directory** to `frontend`.
3. Add:

```text
VITE_API_BASE_URL=https://<railway-domain>
```

4. Deploy.
5. Update Railway `LAPLINE_CORS_ORIGINS` to the exact production Vercel URL and redeploy the backend.

The included `frontend/vercel.json` performs the Vite build and preserves client-side routes.

## 3. Acceptance checks

- [ ] `/api/health` reports a writable cache and database-backed startup succeeds.
- [ ] Create an account, refresh, sign out, and sign back in.
- [ ] The configured admin can open `/admin`; a normal account cannot.
- [ ] Save a race workspace, refresh, and reopen it from `/saved`.
- [ ] Race Center distinguishes upcoming/live/delayed/replay and displays source age.
- [ ] WebSocket connects; blocking it falls back to SSE and then REST polling.
- [ ] A historical session renders decision windows and a pit rejoin branch.
- [ ] Telemetry comparison and Strategy Lab load after a FastF1 cold request.
- [ ] `og.png` appears in a deployed link preview.

## 4. Live-data reality

OpenF1 historical data is suitable for replay. True race-day access requires a paid OpenF1 plan and its key. Do not market a free deployment as guaranteed live timing without that entitlement.

FastF1 is a historical calibration source, not the live transport. A completed session can take 30–120 minutes to appear.

## 5. Scale path

The current service coalesces snapshot requests within one process, which is appropriate for a portfolio launch. For a larger audience:

1. run one Railway ingestion worker per active session;
2. store event watermarks and normalized state;
3. publish through Redis;
4. fan out from stateless WebSocket API instances;
5. migrate the repository adapter from SQLite to Postgres;
6. retain FastF1 cache on a worker-owned volume.
