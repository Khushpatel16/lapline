.PHONY: install install-backend install-frontend test test-backend test-frontend typecheck build dev-backend dev-frontend

install: install-backend install-frontend

install-backend:
	cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

install-frontend:
	cd frontend && npm install

test: test-backend test-frontend

test-backend:
	cd backend && (test -d .venv && . .venv/bin/activate; LAPLINE_PREWARM_ENABLED=false pytest -q)

test-frontend:
	cd frontend && npm test && npm run typecheck

typecheck:
	cd frontend && npm run typecheck

build:
	cd frontend && npm run build

dev-backend:
	cd backend && . .venv/bin/activate && uvicorn app.main:app --reload

dev-frontend:
	cd frontend && npm run dev
