# Contributing to Lapline

Thanks for taking an interest. This project is a portfolio-quality F1 analytics demo — small, focused PRs are welcome.

## Development setup

**Prerequisites:** Python 3.10+ and Node 18+.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Or from the repo root: `make install` then `make dev` (two terminals / `make` targets as documented in the Makefile).

## Tests

```bash
make test
# or separately:
cd backend && pytest
cd frontend && npm test && npm run typecheck
```

Please keep new logic covered by unit tests when it is pure or HTTP-level (routers with mocks). Avoid tests that hit FastF1/OpenF1 over the network in CI.

## Pull requests

1. Keep changes focused — one concern per PR when possible.
2. Run `make test` before opening the PR.
3. Update the README if you change setup, env vars, or user-facing behaviour.
4. Do not commit `.env`, cache directories, or API keys.

## Code style

- **Backend:** typed Python, Pydantic models for API I/O, keep strategy math in `app/strategy/`.
- **Frontend:** TypeScript, match existing CSS variables / motorsport theme, avoid new UI libraries unless necessary.
