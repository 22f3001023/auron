# Auron — Site-to-Bid Command Center

Unified 3-track AI procurement & site-intelligence agent for the **Kaya AI Grand Challenge** (integrating with **Amber** via **MCP**).

- **Track 1 (General Agent + Durable Memory):** Agent Harness (`decompose`, `decide`, `branch`, `chain`, `merge`, `resume`) backed by `auron-core` (Rust + PostgreSQL) for crash recovery and multi-day vendor/site memory.
- **Track 2 (Contextual Intelligence):** Multimodal site evidence ingestion (photos + voice/text field logs via OpenAI Vision & Whisper through Portkey).
- **Track 3 (Vertical Specialist):** Fixed-point `rust_decimal` bid leveling, unit/GST/freight normalization, hidden-exclusion & spec-deviation auditing, OpenSandbox verification, and clarification RFQs.

---

## Prerequisites

- **Environment variables:** Copy `.env.example` to `.env` and fill in your keys:
  ```bash
  cp .env.example .env
  ```
  Required: `OPENAI_API_KEY` (and `PORTKEY_API_KEY` if routing via Portkey), plus `OPENSANDBOX_ENDPOINT` when using OpenSandbox.

---

## Option A: Run with Podman (or Docker) Compose

```bash
podman compose up --build
# or: docker compose up --build
```

Services started:
- `postgres` (`5432`) — PostgreSQL 16 database
- `rust-core` (`8080`) — `auron-core` durable Plan DAG & `rust_decimal` leveler
- `backend` (`8000`) — FastAPI SSE gateway, Agent Harness, and FastMCP server
- `frontend` (`3000`) — Next.js ChatGPT-style Command Center UI

Open **http://localhost:3000** in your browser.

---

## Option B: Run Normally (Local Development)

### 1. Start PostgreSQL
Ensure PostgreSQL is running and `DATABASE_URL` in `.env` points to it (e.g., `postgresql://auron:auron@localhost:5432/auron`).

### 2. Start Rust Core (`rust-core/`)
```bash
cd rust-core
cargo run --release
```

### 3. Start Python Backend (`backend/`)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

To run the **Amber MCP server** over stdio:
```bash
cd backend
python -m app.mcp_server
```

### 4. Start Next.js Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000**.

---

## Running Tests & Sample Data

- **Backend unit & adversarial tests (offline, mocked LLM):**
  ```bash
  python -m pytest backend/tests
  ```
- **Frontend typecheck:**
  ```bash
  cd frontend && npx tsc --noEmit
  ```
- **Regenerate sample packages (`samples/dc_mep`, `samples/civil_structural`, `samples/mixed_gc`):**
  ```bash
  python samples/generate_samples.py
  ```
