<p align="center">
  <img src="docs/assets/auron-logo.png" alt="Auron Chip Logo" width="96" />
</p>

<h1 align="center">Auron (AURAON) — Site-to-Bid AI Command Center</h1>

<p align="center">
  <strong>Unified 3-track AI procurement &amp; site-intelligence agent</strong> for the <strong>Kaya AI Grand Challenge</strong> (integrating with <strong>Amber</strong> via <strong>MCP</strong>).
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Frontend-Next.js%2016-0F172A?style=flat-square" alt="Next.js" />
  <img src="https://img.shields.io/badge/Backend-FastAPI%20%2B%20FastMCP-059669?style=flat-square" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Core%20Engine-Rust%20%2F%20Axum-3730A3?style=flat-square" alt="Rust" />
  <img src="https://img.shields.io/badge/Database-PostgreSQL%2016-336791?style=flat-square" alt="PostgreSQL 16" />
  <img src="https://img.shields.io/badge/LLM%20Gateway-Portkey-D97706?style=flat-square" alt="Portkey" />
  <img src="https://img.shields.io/badge/Verification-OpenSandbox-B45309?style=flat-square" alt="OpenSandbox" />
</p>

---

## Table of Contents

- [Overview &amp; 3-Track Architecture](#overview--3-track-architecture)
- [Live UI Showcase](#live-ui-showcase)
- [System Architecture](#system-architecture)
- [Hackathon Pitch Deck](#hackathon-pitch-deck)
- [Prerequisites &amp; Environment Variables](#prerequisites--environment-variables)
- [Quickstart: Containers (Podman / Docker Compose)](#quickstart-containers-podman--docker-compose)
- [Local Development Setup](#local-development-setup)
- [Amber MCP Server &amp; Sample Packages](#amber-mcp-server--sample-packages)
- [Running Tests](#running-tests)

---

## Overview &amp; 3-Track Architecture

Auron bridges messy construction field evidence with audit-grade, fixed-point bid leveling:

| Track | Focus | Implementation in Auron |
| --- | --- | --- |
| **Track 1** | General Agent + Durable Memory | Agent Harness (`Planner.decompose`, `DagExecutor` branch/chain/merge/resume) backed by `auron-core` (Rust + PostgreSQL) for crash recovery and multi-day vendor/site memory. |
| **Track 2** | Contextual Site Intelligence | Multimodal site evidence ingestion from photos (Vision), voice memos (Whisper), and field logs via **Portkey**, preserving file/coordinate citations. |
| **Track 3** | Vertical Bid Specialist | Fixed-point `rust_decimal` bid leveling, unit/GST/freight normalization, 6-trap auditing, **OpenSandbox** verification, clarification RFQs, and PDF Audit Reports. |

---

## Live UI Showcase

### Animated Walkthroughs

| Command Center Walkthrough | Durable Crash &amp; Resume (Plan DAG) |
| --- | --- |
| ![Command Center Walkthrough](docs/gifs/01-command-center-walkthrough.gif) | ![Crash and Resume Plan DAG](docs/gifs/02-crash-and-resume.gif) |
| *Switch across `dc_mep` and `civil_structural` packages and inspect Matrix, Citations, Site Evidence, and Telemetry tabs.* | *Simulate a mid-execution worker crash on `ckpt_03` and watch idempotent recovery from the backend checkpoint.* |

| Knowledge Base, `@bid-auditor` Agent &amp; Streaming Audit |
| --- |
| ![Knowledge Base, Vertical Agents, and Streaming Chat](docs/gifs/03-kb-agents-chat.gif) |
| *Explore Knowledge Bases &amp; Vertical Agents (`@bid-auditor`), then stream a Track 3 rank-flip &amp; trap audit with live token usage.* |

### Interface Gallery

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>1. 3-Pane Command Center (<code>dc_mep</code>)</strong><br />
      <a href="docs/screenshots/01-command-center.png">
        <img src="docs/screenshots/01-command-center.png" alt="Full 3-pane Command Center on dc_mep" width="100%" />
      </a>
      <br /><sub>Sidebar navigation, checkpointed 10-stage Plan DAG, and Leveled Bid Matrix with Raw → Landed ranks.</sub>
    </td>
    <td width="50%" valign="top">
      <strong>2. Traps, Site Constraints &amp; Clarification RFQs</strong><br />
      <a href="docs/screenshots/02-inspector-traps-rfq.png">
        <img src="docs/screenshots/02-inspector-traps-rfq.png" alt="InspectorDrawer showing site constraints and @bid-auditor Traps &amp; RFQs" width="100%" />
      </a>
      <br /><sub>Multimodal site evidence constraints (IP65, 3.2m gate, no crane access) paired with <code>@bid-auditor</code> clarification RFQs.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>3. Knowledge Bases (Optional RAG)</strong><br />
      <a href="docs/screenshots/03-knowledge-base-modal.png">
        <img src="docs/screenshots/03-knowledge-base-modal.png" alt="Knowledge Base Modal" width="100%" />
      </a>
      <br /><sub>Create procurement Knowledge Bases and ingest PDF, XLSX, CSV, MD, or TXT reference specs.</sub>
    </td>
    <td width="50%" valign="top">
      <strong>4. Custom Vertical Agents &amp; Capabilities</strong><br />
      <a href="docs/screenshots/04-vertical-agents-modal.png">
        <img src="docs/screenshots/04-vertical-agents-modal.png" alt="Vertical Agents Modal" width="100%" />
      </a>
      <br /><sub>Configure domain specialists like <code>@bid-auditor</code> with Track 1 &amp; Track 3 capability bindings.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <strong>5. Project Settings &amp; Instructions</strong><br />
      <a href="docs/screenshots/05-project-settings-modal.png">
        <img src="docs/screenshots/05-project-settings-modal.png" alt="Project Settings Modal" width="100%" />
      </a>
      <br /><sub>Customize project scope, system-level compliance instructions, default vertical agent, and attached KBs.</sub>
    </td>
    <td width="50%" valign="top">
      <em>All captures taken directly from the live Next.js + FastAPI + Rust Core stack at <code>1440×900</code>.</em>
    </td>
  </tr>
</table>

---

## System Architecture

<p align="center">
  <a href="docs/architecture/auron-architecture.png">
    <img src="docs/architecture/auron-architecture.png" alt="Auron System Architecture" width="100%" />
  </a>
</p>

- Full architecture breakdown &amp; Mermaid diagrams: [ARCHITECTURE.md](ARCHITECTURE.md)
- Vector diagram: [auron-architecture.svg](docs/architecture/auron-architecture.svg)
- Regenerate diagrams: `/opt/homebrew/bin/python3.14 scripts/generate_architecture_diagram.py`

---

## Hackathon Pitch Deck

- **9-Slide Submission PDF (16:9):** [auron-hackathon-deck.pdf](docs/hackathon/auron-hackathon-deck.pdf)
- **Speaker Notes &amp; Slide Copy:** [HACKATHON_DECK.md](docs/hackathon/HACKATHON_DECK.md)

---

## Prerequisites &amp; Environment Variables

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

## Quickstart: Containers (Podman / Docker Compose)

Services started:
- `postgres` (`5432`) — PostgreSQL 16 database
- `rust-core` (`8080`) — `auron-core` durable Plan DAG &amp; `rust_decimal` leveler
- `backend` (`8000`) — FastAPI SSE gateway, Agent Harness, and FastMCP server
- `frontend` (`3000`) — Next.js Command Center UI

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

## Local Development Setup

<details>
<summary>Expand step-by-step local services setup (PostgreSQL, Rust Core, FastAPI, Next.js)</summary>

### 1. Start PostgreSQL
Ensure PostgreSQL 16 is running locally and `DATABASE_URL` in `.env` points to it (e.g., `postgresql://auron:auron@localhost:5432/auron`).

### 2. Start Rust Core (`rust-core/`)

**macOS / Linux / Windows (PowerShell):**
```bash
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

### 4. Start Next.js Frontend (`frontend/`)

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:3000** in your browser.

</details>

---

## Amber MCP Server &amp; Sample Packages

To run the **Amber MCP server** (`amber-procurement`) over stdio (with `.venv` activated):
```bash
cd backend
python -m app.mcp_server
```

**Included Sample Packages (`samples/`):**
- `samples/dc_mep` — Data Center MEP (`BOQ.xlsx`, `Vendor_A_v1.pdf`, `Vendor_A_v2_revised.pdf`, `Vendor_B_v1.pdf`, `Vendor_C_v1.xlsx`, `site_photo.png`, `site_voice_memo.wav`, `site_field_log.txt`)
- `samples/civil_structural` — Civil &amp; Structural (`BOQ.xlsx`, `Vendor_A_v1.pdf`, `Vendor_B_v1.xlsx`)
- `samples/mixed_gc` — Mixed General Contracting (`BOQ.xlsx`, `Vendor_A_v1.pdf`, `Vendor_B_v1.xlsx`)

Regenerate sample packages:
```bash
python samples/generate_samples.py
```

---

## Running Tests

- **Backend unit &amp; adversarial tests (offline, mocked LLM):**
  ```bash
  python -m pytest backend/tests
  ```
- **Frontend typecheck:**
  ```bash
  cd frontend && npx tsc --noEmit
  ```
