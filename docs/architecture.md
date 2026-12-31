# Architecture

## Target system

Dashed boxes are not built yet.

```mermaid
flowchart LR
  U[Browser: React] -->|REST /api/v1| API[FastAPI]
  API --> S[Services]
  S --> DB[(PostgreSQL)]
  S -.-> ML[ML: anomalies, forecasting]
  S -.-> AG[LangGraph agent]
  AG -.->|fixed tools only| ML
  AG -.->|with user consent| LLM[LLM provider]
  N8N[n8n] -.->|API calls| API
  classDef planned stroke-dasharray: 5 5
  class ML,AG,LLM,N8N planned
```

One backend application with clear internal layers (a modular monolith). It is simpler to
run and debug than microservices, and the layers allow splitting later.

## Layers

| Folder | Responsibility | May depend on |
|---|---|---|
| `backend/app/api` | HTTP: routes, status codes, cookies | services, schemas |
| `backend/app/services` | Business rules | models, core |
| `backend/app/models` | Database tables | SQLAlchemy |
| `backend/app/schemas` | Request and response validation | Pydantic |
| `backend/app/core` | Config, security, logging, rate limit | nothing in the app |
| `frontend/src/lib` | HTTP client and helpers | nothing in the UI |
| `frontend/src/features` | Feature state (auth) | lib |
| `frontend/src/pages`, `components` | Screens and UI | features, lib, i18n |

Later phases add `backend/app/ml`, `backend/app/agent`, `data/` and `n8n/`.

## Database

```mermaid
erDiagram
  users ||--o{ refresh_tokens : has
  users ||--o{ datasets : owns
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
  datasets {
    uuid id PK
    uuid owner_id FK
    string name
    int row_count
  }
```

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

## Assumptions

- Single-user ownership of datasets; no teams or roles yet.
- Web and API are served from one origin (Vite proxy in development).
- Plotly.js is added in Phase 2, when there is data to chart.
- UI components follow the shadcn/ui pattern and were added by hand.
  `components.json` lets the shadcn CLI add more.
- Translations are a small typed dictionary. Switch to i18next if plural rules or lazy
  loading are needed.
