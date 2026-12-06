# Auron — Site-to-Bid Command Center

Unified 3-track AI procurement & site-intelligence agent for the **Kaya AI Grand Challenge** (integrating with **Amber** via **MCP**).

- **Track 1 (General Agent + Durable Memory):** Agent Harness (`decompose`, `decide`, `branch`, `chain`, `merge`, `resume`) backed by `auron-core` (Rust + PostgreSQL) for crash recovery and multi-day vendor/site memory.
- **Track 2 (Contextual Intelligence):** Multimodal site evidence ingestion (photos + voice/text field logs via OpenAI Vision & Whisper through Portkey).
- **Track 3 (Vertical Specialist):** Fixed-point `rust_decimal` bid leveling, unit/GST/freight normalization, hidden-exclusion & spec-deviation auditing, OpenSandbox verification, and clarification RFQs.

---

## Prerequisites & Environment Variables

Copy `.env.example` to `.env` and fill in your values:

- **macOS / Linux:**
  ```bash
  cp .env.example .env
  ```
- **Windows (PowerShell):**
  ```powershell
  Copy-Item .env.example .env
  ```

Key `.env` variables:
- `OPENAI_API_KEY` — OpenAI API key (required)
- `PORTKEY_API_KEY` — Portkey API key (when routing LLM/Vision/Whisper calls via Portkey)
- `PORTKEY_BASE_URL` — Portkey gateway base URL (optional override)
- `PORTKEY_REDIRECT_URL` — Portkey redirect URL (optional)
- `OPENSANDBOX_ENDPOINT` — OpenSandbox endpoint for Track 3 verification
- `DATABASE_URL` — PostgreSQL connection string (e.g., `postgresql://auron:auron@localhost:5432/auron` for local dev; Compose sets this automatically for containers)

---

## Option A: Run with Containers (Podman Compose & Docker Compose)

Services started:
- `postgres` (`5432`) — PostgreSQL 16 database
- `rust-core` (`8080`) — `auron-core` durable Plan DAG & `rust_decimal` leveler
- `backend` (`8000`) — FastAPI SSE gateway, Agent Harness, and FastMCP server
- `frontend` (`3000`) — Next.js ChatGPT-style Command Center UI

### macOS (Podman Compose / Docker Compose)

If using Podman on macOS, initialize and start the Podman machine first:
```bash
podman machine init
podman machine start
```

Then start the stack:
```bash
podman compose up --build
# or with Docker:
docker compose up --build
```

### Windows (Podman Desktop / Docker Desktop Compose)

Ensure **Podman Desktop** (with its Podman machine running) or **Docker Desktop** is running, then run in PowerShell:
```powershell
podman compose up --build
# or with Docker:
docker compose up --build
```

Once running, open **http://localhost:3000** in your browser.

---

## Option B: Run Normally (Local Development)

### 1. Start PostgreSQL
Ensure PostgreSQL 16 is running locally and `DATABASE_URL` in `.env` points to it (e.g., `postgresql://auron:auron@localhost:5432/auron`).

### 2. Start Rust Core (`rust-core/`)

**macOS / Linux:**
```bash
cd rust-core
cargo run --release
```

**Windows (PowerShell):**
```powershell
cd rust-core
cargo run --release
```

### 3. Start Python Backend (`backend/`)

**macOS / Linux:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Windows (PowerShell):**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

To run the **Amber MCP server** over stdio (with `.venv` activated):
```bash
cd backend
python -m app.mcp_server
```

### 4. Start Next.js Frontend (`frontend/`)

**macOS / Linux / Windows (PowerShell):**
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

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
