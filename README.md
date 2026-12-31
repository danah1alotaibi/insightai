# InsightAI

AI-powered business intelligence and decision support platform.

> **Status: Phase 1 of 6.** Accounts, database and the bilingual workspace work.
> Data upload, analytics, ML and the AI assistant are **not built yet**.
> See [PROJECT_STATUS.md](PROJECT_STATUS.md).

## Problem and proposed solution

Managers have business data but often lack the skills to analyse it. InsightAI aims to turn
uploaded files into KPIs, anomaly alerts, forecasts and grounded recommendations, in Arabic
and English.

## Working today

- Register, sign in, sign out, edit profile, change password
- Argon2id password hashing, short-lived JWT access tokens, rotating refresh tokens
- Per-user dataset isolation (metadata endpoints)
- Arabic (RTL) and English (LTR), light and dark, desktop and mobile layouts

![Overview](docs/screenshots/overview.png)

## Stack

React, TypeScript, Vite, Tailwind CSS, shadcn-style components, Lucide · FastAPI,
SQLAlchemy, Pydantic, Alembic · PostgreSQL 16 · Pytest, Playwright, GitHub Actions, Docker.

Architecture and diagrams: [docs/architecture.md](docs/architecture.md)

## Run with Docker

```bash
cp .env.example .env      # fill POSTGRES_PASSWORD and JWT_SECRET
docker compose up --build
```

App: http://localhost:5173 · API docs: http://localhost:8000/docs

## Run without Docker

Needs Python 3.13, Node 22 and PostgreSQL 16.

```bash
# database (once)
psql -U postgres -c "CREATE USER insightai WITH PASSWORD 'choose-one' CREATEDB"
psql -U postgres -c "CREATE DATABASE insightai OWNER insightai"
psql -U postgres -c "CREATE DATABASE insightai_test OWNER insightai"

# terminal 1
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
# create backend/.env with DATABASE_URL and JWT_SECRET (see .env.example)
alembic upgrade head
uvicorn app.main:app --reload

# terminal 2
cd frontend
npm ci
npm run dev
```

## Test

```bash
cd backend
# set TEST_DATABASE_URL if your password differs; this database is WIPED by tests
pytest

cd ../frontend          # with the API running
npx playwright install chromium
npm run build && npm run e2e
```

End-to-end tests create accounts in the development database. Set
`LOGIN_ATTEMPTS_PER_MINUTE=100` on the API if you run them repeatedly.

## API

| Method | Path (under `/api/v1`) | Auth | Purpose |
|---|---|---|---|
| GET | `/health` | none | API and database check |
| POST | `/auth/register`, `/auth/login` | none | Start a session |
| POST | `/auth/refresh`, `/auth/logout` | cookie | Rotate or end a session |
| GET, PATCH | `/users/me` | bearer | Profile |
| POST | `/users/me/password` | bearer | Change password |
| GET | `/datasets`, `/datasets/{id}` | bearer | Own datasets only |

## Security

- Access token is kept in memory; refresh token is `httpOnly`, `SameSite=Strict`.
- Reusing a rotated refresh token ends all of that user's sessions.
- Another user's dataset returns 404.
- Validation errors never echo the submitted values.
- Secrets come from environment variables. Set `COOKIE_SECURE=true` behind HTTPS.

## Known limitations

- Signing out revokes the refresh token; an issued access token lives up to 15 minutes.
- Rate limiting is in memory and per client IP. Behind a proxy (including the Vite dev
  server) all users share one IP, so it needs trusted proxy headers before deployment.
- Registration reveals whether an email exists. No email verification or password reset.
- Docker setup is for development only.

## Roadmap

2. Upload, cleaning, exploration, dashboard · 3. Anomaly detection, forecasting ·
4. Bilingual agent, recommendations · 5. PDF reports, n8n, UI polish ·
6. Security review, deployment, demo
