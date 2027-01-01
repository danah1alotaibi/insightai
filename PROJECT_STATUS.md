# Project status

Last updated: 2027-01-01

| Phase | Scope | State |
|---|---|---|
| 1 | Architecture, database, authentication, frontend foundation | Done |
| 2 | Upload, data quality, cleaning, dashboard, demo data | Done |
| 3 | Anomaly detection, forecasting | Done |
| 4 | Bilingual assistant, recommendations | Done |
| 5 | PDF and CSV reports, n8n workflows | Done |
| 6 | Security review, production setup, CI, documentation, demo script | Done, see "Not verified" |

## Test results (2027-01-01, Python 3.13, Node 22, PostgreSQL 16)

| Check | Result |
|---|---|
| `pytest` | 63 passed |
| Playwright, Chromium | 5 passed, repeated twice |
| `ruff`, TypeScript build, `alembic check` | clean |
| ML evaluation on 11 generated datasets | [docs/ML_EVALUATION.md](docs/ML_EVALUATION.md) |
| Demo KPIs recalculated with a separate script | match |
| Smoke test, and the production security headers through a stand-in web server | passed |
| n8n 2.50.23: all three workflows imported and run against the API | worked, email steps excluded |
| `npm audit` / `pip-audit` | 0 / 1 known issue that does not affect the app, see SECURITY.md |

## Not verified

- **Docker images of this version** were not built here, because the build environment has no Docker
  daemon. The `docker` job in GitHub Actions builds and checks both setups.
- **Caddy** itself was not run here. The same CI job covers it.
- **A real language model** was not connected. The model path was tested with scripted replies.
- Email steps in n8n, other browsers, a real phone, a screen reader, and real company data.

## Fixed along the way

- The API container could not read its own code when host folders were private (Phase 1).
- Reloading a page twice quickly could sign the user out (found by a browser test).
- CI raised the sign-in limit for browser tests, which made the rate-limit test fail.

## Known limitations

See the README.
