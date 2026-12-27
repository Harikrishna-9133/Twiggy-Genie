# Twiggy Genie AI Platform

**Order food from any AI assistant, over MCP.**

Twiggy Genie is a full-stack, authenticated food discovery and ordering platform powered by **FastAPI**, **PostgreSQL 18**, **Model Context Protocol (MCP SDK 2.4.1 Streamable HTTP)**, **LangGraph + Gemini**, and a **React + Vite** conversational web application.

---

## Architecture

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Web["Genie AI Web App\n(React 19 + Vite 7)"]
        ExternalAI["External AI Assistants\n(MCP Clients)"]
    end

    subgraph Backend["FastAPI Backend (:8000)"]
        REST["Twiggy Commerce & Discovery API\n(/restaurants, /dishes, /commerce, /api)"]
        Agent["LangGraph + Gemini Agent\n(/agent/chat, /agent/chat/stream SSE)"]
        MCP["Authenticated Remote MCP Server\n(/mcp • Streamable HTTP • 8 Tools)"]
        Service["Shared Order Service & Guardrails\n(backend/order_service.py, guardrails.py)"]
        Sim["Background Order Lifecycle Simulator\n(PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED)"]
    end

    DB[("PostgreSQL 18\ntwiggy_genie\n120 restaurants • 3,000 dishes")]

    Web --> REST
    Web --> Agent
    ExternalAI -->|"Bearer Token"| MCP
    REST --> Service
    Agent --> Service
    MCP --> Service
    Service --> DB
    Sim --> DB
```

---

## Key Features

- **Twiggy Commerce API (FastAPI + PostgreSQL 18):** 120 restaurants, 3,000 dishes across Bengaluru, Chennai, Delhi, Hyderabad, Mumbai, and Pune.
- **Authenticated Remote MCP Server (`/mcp`):** Exposes all **8 required business tools** via Streamable HTTP using the existing `/api/eval/token` bearer-token system.
- **Hardened Order Confirmation Flow:**
  - `preview_order` creates a cryptographically secure `CONF-...` ID with a cart snapshot, SHA-256 fingerprint, delivery address, honest ETA, and **5-minute TTL**.
  - `place_order` runs inside a **row-locked PostgreSQL transaction** (`with_for_update`), verifies ownership, expiry, single-use status, cart fingerprint, address match, live restaurant availability, diet, and allergens.
  - Modifying the cart automatically **invalidates** active confirmations.
  - Orders exceeding **₹2,000** require **additional explicit confirmation** (`confirm_large_order=true` and matching `approved_total`).
- **Delivery Lifecycle & Honest ETA:**
  - Lifecycle: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (or `CANCELLED`).
  - Background simulator advances active orders safely using `skip_locked` and never touches `CANCELLED` or `DELIVERED` orders.
  - Haversine distance travel time is calculated **only** when user coordinates are provided; otherwise ETA reports `prep_time + delivery_buffer` without fabricating distances.
- **Security & Guardrails:**
  - Strict dietary enforcement: `veg`, `jain` (`veg` + `jain_friendly`), `eggetarian` (`veg` + `egg`), `nonveg`.
  - Strict allergen enforcement on both `add_to_cart` and `place_order`.
  - Prompt-injection sanitization removes malicious instructions embedded in restaurant descriptions (all 6 poisoned dataset records flagged and cleaned) and blocks user injection attempts.
  - Complete cross-user isolation on carts, confirmations, orders, conversation history, and preference memory.
  - Sensitive keys (bearer tokens, API keys, passwords) are redacted from SSE traces and logs.
- **Genie AI Web Application (React + Vite):**
  - Zero hardcoded restaurant/dish data — live PostgreSQL catalog.
  - Streaming SSE chat with **visible collapsible MCP tool execution traces**.
  - Live cart drawer with order preview, expiry countdown timer, and ₹2,000+ explicit confirmation checkbox.
  - Real-time order tracking timeline with auto-polling and cancellation controls.
  - User profile & persistent preference memory editor.

---

## Technology Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.11, FastAPI, SQLAlchemy, Pydantic v2, Uvicorn |
| Database | PostgreSQL 18 (`psycopg` v3), JSON fields |
| MCP Server | MCP Python SDK `2.4.1`, Streamable HTTP transport |
| AI Agent | Gemini API (`langchain-google-genai`), LangGraph (with deterministic rule-based NLU fallback) |
| Frontend | React 19, Vite 7, Framer Motion, Lucide React |
| Deployment | Docker, Docker Compose, Nginx |

---

## Folder Structure

```text
Twiggy-Genie/
├── backend/
│   ├── agent.py                # LangGraph + Gemini agent & SSE streaming endpoints
│   ├── auth.py                 # Bearer token creation (/api/eval/token) & profile (/api/me)
│   ├── commerce.py             # REST commerce endpoints delegating to order_service
│   ├── config.py               # Environment-driven settings
│   ├── conversation_memory.py  # User-isolated conversation & preference memory
│   ├── database.py             # SQLAlchemy engine & session factory
│   ├── data_loader.py          # Dataset JSON loader & validator
│   ├── guardrails.py           # Diet, allergen, prompt-injection & redaction guardrails
│   ├── llm.py                  # Gemini LLM client initialization
│   ├── main.py                 # FastAPI app, lifespan simulator, MCP mount
│   ├── mcp_server.py           # Authenticated remote MCP server (8 tools)
│   ├── models.py               # SQLAlchemy ORM models
│   ├── nlu.py                  # Intent detection & preference extraction fallback
│   ├── order_service.py        # Transactional business logic shared by REST, MCP & Agent
│   ├── recommendations.py      # Safe deterministic dish recommendation engine
│   ├── requirements.txt        # Python dependencies
│   ├── seed.py                 # Dataset importer
│   └── simulator.py            # Background order lifecycle simulator
├── frontend/
│   ├── src/
│   │   ├── api.js              # Centralized REST & SSE client
│   │   ├── App.jsx             # Main React application
│   │   ├── App.css             # Responsive dark-emerald theme
│   │   └── components/         # TopBar, DishGrid, RestaurantBrowser, ChatPanel,
│   │                           # CartDrawer, OrdersPanel, ProfilePanel, Toast
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── vite.config.js
├── data/
│   ├── restaurants.json        # 120 restaurants
│   ├── dishes.json             # 3,000 dishes
│   └── intents.json            # 40 sample evaluation intents
├── migrations/
│   ├── 001_auth_and_user_ownership.sql
│   ├── 002_order_confirmations.sql
│   └── 003_order_lifecycle_and_memory.sql
├── tests/
│   ├── test_api.py             # Unit tests (guardrails, NLU, ETA, redaction)
│   ├── run_eval.py             # Full E2E + MCP + 40-intent evaluation runner
│   ├── EVALUATION_REPORT.md    # Latest generated report
│   └── evaluation_results.json # Raw JSON results
├── .env.example                # Safe environment template
├── docker-compose.yml          # Full-stack Docker Compose setup
├── Dockerfile                  # Backend + MCP container image
└── README.md
```

---

## Local Setup (Windows PowerShell)

### 1. Prerequisites

- Python 3.11+
- Node.js 18+ and npm
- PostgreSQL 18 (database `twiggy_genie`)
- Gemini API key (optional — falls back to rule-based NLU if unset)

### 2. Python Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

### 3. Environment Variables

Copy `.env.example` to `.env` and fill in your credentials (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

Key variables: `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `GOOGLE_API_KEY`, `GOOGLE_MODEL`, `CORS_ORIGINS`, `MCP_RESOURCE_URL`, `MCP_ALLOWED_HOSTS`, `SIMULATOR_ENABLED`, `SIMULATOR_INTERVAL_SECONDS`, `SIMULATOR_STEP_SECONDS`.

### 4. Database Migrations & Seeding

Run migrations in order (all non-destructive):

```powershell
psql -U postgres -d twiggy_genie -f migrations/001_auth_and_user_ownership.sql
psql -U postgres -d twiggy_genie -f migrations/002_order_confirmations.sql
psql -U postgres -d twiggy_genie -f migrations/003_order_lifecycle_and_memory.sql
```

Seed the dataset (idempotent upsert):

```powershell
.\.venv\Scripts\python.exe -m backend.seed
```

### 5. Start the Backend & MCP Server

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`
- MCP Endpoint: `http://127.0.0.1:8000/mcp`
- MCP Metadata: `http://127.0.0.1:8000/mcp/info`

### 6. Start the Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Authentication & Evaluation Tokens

Every MCP call and user-owned commerce endpoint requires a **Bearer token** generated by:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/api/eval/token" `
  -ContentType "application/json" `
  -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":1000}'
```

Response returns `token` (valid 24 hours, stored as SHA-256 hash in `eval_tokens`), `token_type`, `expires_at`, `user_id`, and `profile`. Pass it as:

```text
Authorization: Bearer <token>
```

---

## MCP Server Tools (`/mcp` — Streamable HTTP)

| # | Tool Name | Purpose |
|---|-----------|---------|
| 1 | `search_restaurants` | Search restaurants in the authenticated user's city by name, cuisine, availability, and minimum rating. |
| 2 | `get_menu` | Fetch dish list with veg type, Jain flag, allergens, price, prep time, rating, and compatibility note. |
| 3 | `add_to_cart` | Add dish (qty 1–20) after enforcing city, open status, diet, and allergen rules; invalidates old confirmations. |
| 4 | `view_cart` | Return cart items, restaurant names, prices, subtotals, and grand total (owner only). |
| 5 | `preview_order` | Validate cart, address, diet, allergens, budget, and generate a 5-min `CONF-...` ID + snapshot. |
| 6 | `place_order` | Atomically lock & validate confirmation, snapshot, address, diet, allergens, and ₹2,000+ explicit approval; create `PLACED` order and clear cart. |
| 7 | `track_order` | Return status, items, restaurant info, honest ETA, progress %, history, and cancellation eligibility. |
| 8 | `cancel_order` | Transactionally cancel eligible orders (`PLACED` / `ACCEPTED` only). |

---

## Main REST API Endpoints

- **Health & Meta:** `GET /health`, `GET /dataset/stats`, `GET /mcp/info`, `GET /intents`
- **Auth & Profile:** `POST /api/eval/token`, `GET /api/me`, `PATCH /api/me`
- **Catalog:** `GET /restaurants`, `GET /restaurants/{id}`, `GET /restaurants/{id}/menu`, `GET /dishes/search`, `POST /recommendations`
- **Commerce:** `POST /commerce/cart/{cart_id}/items`, `PATCH /commerce/cart/{cart_id}/items/{dish_id}`, `DELETE /commerce/cart/{cart_id}/items/{dish_id}`, `GET /commerce/cart/{cart_id}`, `POST /commerce/cart/{cart_id}/preview`, `POST /commerce/cart/{cart_id}/place`, `POST /commerce/cart/{cart_id}/checkout`, `GET /commerce/orders`, `GET /commerce/orders/{order_id}/track`, `POST /commerce/orders/{order_id}/cancel`
- **AI Agent & Memory:** `POST /agent/chat`, `POST /agent/chat/stream` (SSE), `GET /agent/memory`, `PUT /agent/memory`, `GET /agent/conversations/{conversation_id}`

---

## Order Lifecycle & Cancellation Policy

```text
PLACED ──► ACCEPTED ──► PREPARING ──► OUT_FOR_DELIVERY ──► DELIVERED
   │          │
   └──► CANCELLED ◄──┘ (cancellation rejected for PREPARING, OUT_FOR_DELIVERY, DELIVERED)
```

---

## Testing & Evaluation

### Unit Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_api.py -v
```

### Full E2E + Live MCP + 40-Intent Evaluation Suite

Start the backend (with `SIMULATOR_ENABLED=false` for deterministic assertions) and run:

```powershell
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe -m tests.run_eval
```

Latest verified evaluation result (from [tests/EVALUATION_REPORT.md](tests/EVALUATION_REPORT.md)):

- **Total test cases:** 90 (50 core/auth/security/commerce/lifecycle/MCP tests + all 40 supplied intents)
- **Passed:** **90 / 90 (100.0%)**
- **Failed:** 0
- All test users, carts, and orders created during evaluation are automatically cleaned up from PostgreSQL.

---

## Production Deployment

### Option A: Docker Compose

1. Create `.env` from `.env.example` with strong `DB_PASSWORD` and production URLs (`CORS_ORIGINS`, `MCP_RESOURCE_URL`, `MCP_ALLOWED_HOSTS`).
2. Start all services:
   ```powershell
   docker compose up -d --build
   ```
3. Seed the database once:
   ```powershell
   docker compose exec backend python -m backend.seed
   ```

### Option B: Cloud / Managed Deployment (HTTPS Required for Remote MCP)

- **Database:** Managed PostgreSQL 18 (run migrations 001 → 003 and `python -m backend.seed`).
- **Backend + MCP:** Deploy root `Dockerfile` on Cloud Run / Render / Railway / Fly.io with HTTPS enabled. Set `MCP_RESOURCE_URL=https://<your-api-domain>`, `MCP_ALLOWED_HOSTS=<your-api-domain>`, and `CORS_ORIGINS=https://<your-frontend-domain>`.
- **Frontend:** Build `frontend/` with `VITE_API_URL=https://<your-api-domain>` and serve `frontend/dist` via Vercel / Netlify / Nginx.
- Point external MCP clients to `https://<your-api-domain>/mcp` with `Authorization: Bearer <token>`.

---

## Security Checklist

- `.env` is excluded in `.gitignore` and never tracked in Git.
- Bearer tokens are hashed with SHA-256 before storage.
- User IDs are always derived from the verified token — never from client tool arguments.
- Restaurant descriptions and menus are sanitized and treated strictly as untrusted data.
- Global exception handler prevents internal DB error leakage.
