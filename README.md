# InsightAI

Business intelligence and decision support in Arabic and English. Upload a sales file and get
KPIs, anomaly alerts, forecasts, recommendations, an assistant and a PDF report.

![Anomaly detection](docs/screenshots/anomalies.png)

[Analytics](docs/screenshots/analytics.png) · [Forecasting](docs/screenshots/forecasting.png) ·
[Assistant](docs/screenshots/assistant.png) · [Recommendations](docs/screenshots/recommendations.png) ·
[Data quality](docs/screenshots/quality.png) · [Arabic on a phone](docs/screenshots/analytics-ar-mobile.png)

## Problem and solution

Managers have business data but often lack the time or skills to analyse it. Averages also hide
problems: in the demo data, two bad weeks in one city disappear inside a normal-looking month.
InsightAI finds them, says what was observed, and keeps that apart from what is only a guess.

## Features

- **Upload** CSV or Excel with any column names. Types are detected, including Arabic headers and digits
- **Data quality**: missing values, duplicates, statistics, correlation, reversible cleaning
- **Dashboard**: revenue, expenses, profit, margin, growth, filters, period comparison
- **Anomaly detection**: Isolation Forest plus robust statistics on transactions, weeks and locations
- **Forecasting** for 30, 60 and 90 days, always compared with a simple baseline
- **Assistant** built with LangGraph. Works without any API key in a labelled demo mode
- **Recommendations** that separate finding, recommendation and assumption
- **Reports**: PDF in English or Arabic, CSV export, n8n workflows
- Accounts, per-user isolation, light and dark mode, right-to-left layout

## Run it

Needs Docker. In GitHub Codespaces it is already installed.

```bash
cp .env.example .env      # fill POSTGRES_PASSWORD and JWT_SECRET
docker compose up --build
```

App: http://localhost:5173 · API documentation: http://localhost:8000/docs

Create an account, then choose **Datasets → Load demo data**. That data is synthetic.

Production: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) · Automation: [n8n/README.md](n8n/README.md)

### Optional language model

Set `LLM_BASE_URL` and `LLM_MODEL` (and `LLM_API_KEY` if needed) in `.env`. Any
OpenAI-compatible API works, including a free local model through Ollama. Each user must then
agree under Settings before anything is sent.

## Stack

React, TypeScript, Vite, Tailwind CSS, shadcn-style components, Plotly.js · FastAPI, SQLAlchemy,
Pydantic, Alembic · PostgreSQL · pandas, NumPy, scikit-learn, LangGraph, WeasyPrint · n8n ·
Docker, Caddy, GitHub Actions, Pytest, Playwright

Diagrams and design decisions: [docs/architecture.md](docs/architecture.md)

## Machine learning

| Task | Method | Measured on synthetic data |
|---|---|---|
| Unusual transactions | Isolation Forest, confirmed by a robust z-score | 91% found, 79% of flags correct (10 fresh datasets) |
| Unusual weeks | Each region against its previous eight weeks | Cost spike 10 of 10, sales drop 7 of 10 |
| Forecast | Ridge or gradient boosting with Hijri seasons, chosen on earlier periods | Beats the baseline in 10 of 15 tests, by 2 to 5% on average |

The forecast gain is modest and is reported as it is. Details: [docs/ML_EVALUATION.md](docs/ML_EVALUATION.md)

## Assistant

```mermaid
flowchart LR
  Q[Question] --> P[plan]
  P -->|tool calls| A[act: 8 read-only tools]
  A --> P
  P -->|done| W[answer]
  W --> V[verify: every number must come from a tool]
  V --> R[Reply]
```

The tools have validated arguments. There is no generated SQL or Python. If a language model
writes a number that no tool returned, its answer is replaced by a calculated one.

## Test

```bash
cd backend && pip install -r requirements-dev.txt && pytest     # needs PostgreSQL, see below
cd frontend && npm ci && npx playwright install chromium && npm run e2e   # needs the API on :8000
scripts/smoke_test.sh http://localhost:5173                     # checks a running installation
```

`pytest` uses the database in `TEST_DATABASE_URL` and **wipes it**. Its name must end in `_test`.
PDF tests need Pango (`apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`).
Set `LOGIN_ATTEMPTS_PER_MINUTE=100` on the API before running the browser tests repeatedly.

## Security

See [SECURITY.md](SECURITY.md) for the review, and how uploaded files are kept from steering the
assistant.

## How numbers are calculated

- Profit is the mapped profit column, or revenue − expenses where profit is missing.
- Margin uses only records that have both revenue and profit.
- Growth compares equal periods and is hidden when earlier data does not cover the whole period.
- Missing amounts are left out of totals, and the app says so.

## Known limitations

- All measurements use synthetic data. Real data will be harder.
- The daily forecast range aims to contain 80% of days and contained 67 to 74% in tests.
- Anomalies need 100 records, and weekly checks need about 8 records a week per region.
- Demo mode understands common questions only, and does not remember earlier ones.
- Number checking catches invented figures, not wrong wording around a correct figure.
- Dates such as 03/04/2025 are read as day/month when the file gives no clue.
- Decimal commas, Hijri dates in files, old `.xls` files and several currencies are not supported.
- No email verification, password reset, teams or roles. Registration reveals whether an email exists.
- Rate limits are kept in memory, so the API should run as one process.

## Possible next steps

Password reset by email · teams and roles · background jobs for larger files · external factors
such as promotions in the forecast · a correction button that lets users mark false alarms

Status and test results: [PROJECT_STATUS.md](PROJECT_STATUS.md)
