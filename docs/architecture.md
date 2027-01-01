# Architecture

## System

```mermaid
flowchart LR
  U[Browser: React] -->|REST /api/v1| API[FastAPI]
  N8N[n8n] -->|API key| API
  API --> S[Services: analytics, reports, recommendations]
  API --> AG[LangGraph agent]
  S --> ML[ML: anomalies, forecasting]
  AG -->|fixed read-only tools| S
  AG -.->|only with user consent| LLM[Language model]
  S --> DB[(PostgreSQL)]
```

One backend application with clear internal layers (a modular monolith). It is simpler to
run and debug than microservices, and the layers allow splitting later.

## Layers

| Folder | Responsibility | May depend on |
|---|---|---|
| `backend/app/api` | HTTP: routes, status codes, cookies | services, schemas |
| `backend/app/services` | Business rules | models, core |
| `backend/app/ml` | Anomaly detection, forecasting, evaluation | pandas, scikit-learn only |
| `backend/app/agent` | Assistant: rules, tools, graph, number check | services |
| `backend/app/models` | Database tables | SQLAlchemy |
| `backend/app/schemas` | Request and response validation | Pydantic |
| `backend/app/core` | Config, security, logging, rate limit | nothing in the app |
| `frontend/src/lib` | HTTP client and helpers | nothing in the UI |
| `frontend/src/features` | Feature state (auth) | lib |
| `frontend/src/pages`, `components` | Screens and UI | features, lib, i18n |

## Database

```mermaid
erDiagram
  users ||--o{ refresh_tokens : has
  users ||--o{ datasets : owns
  users ||--o{ api_keys : creates
  datasets ||--|| dataset_files : stores
  users {
    uuid id PK
    string email UK
    string password_hash
    int token_version
  }
  refresh_tokens {
    uuid id PK
    uuid user_id FK
    string token_hash UK
    timestamp expires_at
    timestamp revoked_at
  }
  api_keys {
    uuid id PK
    uuid user_id FK
    string key_hash UK
    timestamp last_used_at
  }
  datasets {
    uuid id PK
    uuid owner_id FK
    string name
    int row_count
    json columns
    json mapping
    json cleaning
  }
  dataset_files {
    uuid dataset_id PK
    bytes content
  }
```

## From file to dashboard

```mermaid
flowchart LR
  F[CSV / XLSX] --> I[ingest.py: read as text, detect types]
  I --> M[mapping.py: suggest column meaning]
  I --> P[(Parquet in dataset_files)]
  P --> C[profiling.py: apply cleaning recipe]
  C --> Q[Quality page]
  C --> A[analytics.py: KPIs, trend, breakdowns]
  M --> A
  A --> D[Dashboard]
```

The stored rows never change. Cleaning is a small recipe in `datasets.cleaning` that is applied
on every read, so it can be undone. Mapping turns the user's column names into fixed roles, so
`analytics.py` never sees a real column name.

## Session flow

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant D as Database
  B->>A: POST /auth/login
  A->>D: find user, verify Argon2 hash
  A->>D: store hash of new refresh token
  A-->>B: access token (JSON) + refresh cookie (httpOnly)
  B->>A: GET /users/me (Bearer access token)
  A-->>B: user
  Note over B,A: access token expires or page reloads
  B->>A: POST /auth/refresh (cookie)
  A->>D: revoke old token, store new one
  A-->>B: new access token + new cookie
```

## How a forecast is validated

```mermaid
flowchart LR
  A[Older history] --> B[Validation 1] --> C[Validation 2] --> D[Validation 3] --> E[Final test] --> F[Future]
```

Models are compared on the three validation periods. The winner is scored once on the final test,
then retrained on everything. Features are calendar facts known in advance (weekday, trend,
Ramadan, Eid, Hajj), so later sales cannot leak into a prediction. A test changes the final days
and checks that the predictions for them stay the same.

## Assumptions

- Single-user ownership of datasets; no teams or roles yet.
- Web and API are served from one origin (Vite proxy in development).
- Plotly.js uses its basic bundle and loads only when a chart is shown.
- UI components follow the shadcn/ui pattern and were added by hand.
  `components.json` lets the shadcn CLI add more.
- Translations are a small typed dictionary. Switch to i18next if plural rules or lazy
  loading are needed.
