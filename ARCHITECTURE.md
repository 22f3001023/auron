# Auron (`AURAON`) — System Architecture & Scalability Blueprint

![Auron Architecture Diagram](docs/architecture/auron-architecture.png)

> Vector version: [auron-architecture.svg](docs/architecture/auron-architecture.svg) · Generator script: [generate_architecture_diagram.py](scripts/generate_architecture_diagram.py)

This document describes both **Auron's implemented core** in this repository and its **cloud-agnostic enterprise scaling path** for workplace suites (**Microsoft 365**, **Google Workspace**) and analytical data warehouses (**Databricks**, **Snowflake**, **Microsoft Fabric**, **Amazon Redshift**, **Google BigQuery**).

---

## 1. End-to-End Architecture Overview

```mermaid
flowchart TB
    %% Entry & Identity
    User["Interactive User (Browser)"]
    SSO["OAuth2 / OIDC SSO\n(Entra ID / Google Identity)\n[Future: UI-delegated tokens]"]
    MCPClient["Amber / External MCP & A2A Clients\n(Service Auth - No Delegated User Tokens)"]

    %% UI & Ingress
    UI["Auron Command Center UI\nNext.js (:3000)"]
    Ingress["TLS Ingress / API Gateway (:443)\nHTTPS / SSE · Rate Limits · AuthN/Z\n[Scale Layer]"]

    %% Core Services
    Backend["Auron Backend & FastMCP (:8000)\nFastAPI SSE · amber-procurement MCP"]
    RustCore["auron-core Engine (:8080)\nRust / Axum · rust_decimal Leveler\nRevision Diff · Durable DAG"]

    %% Runtime Modules
    Harness["Agent Harness\nPlanner · DagExecutor · OrchestratorChat · CheckpointStore"]
    Specialists["Vertical Agents & Specialists\nAgentRegistry · Track 2 (Vision/Whisper)\nTrack 3 (Trap Auditor, Bid Leveler, PDF)"]
    KB["Own KB Creation & RAG\nExtract (PDF/XLSX/CSV/MD) -> Chunk (500c)\nBM25/TF-IDF + Cosine Retriever"]
    Sandbox["Sandbox Runner\nOpenSandbox + Local Subprocess Fallback"]

    %% Future Adapters
    WorkplaceAdapters["Delegated Workplace Adapters\n[Future - UI Users Only, No KB Copy]"]
    DataGateway["Unified MCP / Data Connector Gateway\n[Future - Governed Read-Only SQL & NL2SQL]"]

    %% Persistence
    subgraph PG["PostgreSQL 16 (:5432) — Primary System of Record"]
        PG_KB["Own KB Store\nauron_knowledge_bases (JSONB + BM25)\n[Scale: kb_chunks + pgvector HNSW + GIN FTS]"]
        PG_State["Backend JSONB State\namber_checkpoints · auron_vertical_agents\n(+ .amber_checkpoints/*.json fallback)"]
        PG_Rust["auron-core Relational Tables\nworkspaces · plan_nodes · site_constraints\nvendor_memory · quote_revisions · clarifications"]
    end

    ObjStore["Object / Blob Storage\nRaw PDFs, Photos, Voice, Reports\n[Scale Path]"]
    Redis["Redis Cache\nSSE Fanout & SQL Cache\n[Scale Path]"]

    %% External Providers
    Portkey["Portkey LLM Gateway\nChat · Vision · Whisper"]
    OpenSandbox["OpenSandbox Runtime\nIsolated Verification"]
    M365["Microsoft 365 (MS Graph)\nSharePoint · OneDrive · Mail · Calendar · Teams · Planner\n[Future]"]
    GWS["Google Workspace APIs\nDrive · Docs · Sheets · Gmail · Calendar\n[Future]"]

    subgraph DW["Enterprise Data Warehouses [Future - Live Query Only]"]
        Databricks["Databricks\nSQL API / Genie"]
        Snowflake["Snowflake\nSQL API / Cortex"]
        Fabric["Microsoft Fabric\nWarehouse / OneLake SQL"]
        Redshift["Amazon Redshift\nData API"]
        BigQuery["Google BigQuery\nSQL / Storage Read API"]
    end

    User --> UI
    User -.-> SSO
    SSO -.-> Ingress
    UI <-->|HTTPS / SSE| Ingress
    MCPClient <-->|MCP / A2A| Ingress
    Ingress --> UI
    Ingress --> Backend
    Backend <--> RustCore

    Backend --> Harness
    Backend --> Specialists
    Backend --> KB
    Backend --> Sandbox
    Backend -.-> WorkplaceAdapters
    Backend -.-> DataGateway

    Harness <--> PG_State
    KB <--> PG_KB
    RustCore <--> PG_Rust
    Backend -.-> ObjStore
    DataGateway -.-> Redis

    Specialists <--> Portkey
    Harness <--> Portkey
    Sandbox <--> OpenSandbox

    WorkplaceAdapters -.->|Delegated OAuth2| M365
    WorkplaceAdapters -.->|Delegated OAuth2| GWS

    DataGateway -.-> Databricks
    DataGateway -.-> Snowflake
    DataGateway -.-> Fabric
    DataGateway -.-> Redshift
    DataGateway -.-> BigQuery
```

---

## 2. Implemented Core Components (Today)

| Component | Location in Repo | Port / Protocol | Responsibility |
| --- | --- | --- | --- |
| **Auron Command Center UI** | `frontend/` | `:3000` (HTTP / SSE) | Next.js App Router UI: streaming chat, Plan DAG card, Inspector Drawer, KB modal, Vertical Agents modal, file upload dropzone. |
| **FastAPI Backend & SSE Gateway** | `backend/app/main.py` | `:8000` (REST / SSE) | Workspace/project lifecycle, file upload, `plan-goal` & `resume`, PDF audit report (`report_pdf.py`), KB & Agent CRUD, SSE streaming. |
| **FastMCP Server** | `backend/app/mcp_server.py` | `stdio` (`amber-procurement`) | Exposes workspace creation, ingestion, `run_agent_plan`, and `resume_workspace` as MCP tools for Amber and external MCP clients. |
| **Agent Harness** | `backend/app/harness/` | In-process Python | `Planner` (`decompose`), `DagExecutor` (`branch`, `chain`, `merge`, `resume`), `OrchestratorChat` (grounded SSE), and `CheckpointStore`. |
| **Vertical Agents & Specialists** | `backend/app/agents/`, `backend/app/specialists/` | In-process Python | `AgentRegistry` (`Bid Auditor`, `DAG Orchestrator`, custom agents), Track 2 multimodal site ingestion (Vision/Whisper), Track 3 trap auditing & leveling. |
| **Own KB Creation & Retrieval** | `backend/app/knowledge/` | In-process Python → Postgres | Extracts `.pdf`, `.xlsx`, `.csv`, `.md`, `.txt`, chunks text (`500` chars, `80` overlap), persists to `auron_knowledge_bases`, retrieves via BM25 + optional cosine similarity. |
| **Sandbox Runner** | `backend/app/sandbox/runner.py` | OpenSandbox / Subprocess | Executes deterministic verification scripts remotely via `OPENSANDBOX_ENDPOINT` or falls back to an isolated temporary Python subprocess. |
| **`auron-core` Rust Service** | `rust-core/src/` | `:8080` (HTTP / Axum) | Fixed-point `rust_decimal` bid leveler (`leveler.rs`), revision diffing (`diff.rs`), and durable PostgreSQL persistence (`db.rs` via `deadpool_postgres`). |
| **PostgreSQL 16** | `docker-compose.yml` (`postgres`) | `:5432` | System of record for KBs (`auron_knowledge_bases`), JSONB checkpoints/agents (`amber_checkpoints`, `auron_vertical_agents`), and `auron-core` relational tables. |
| **Portkey LLM Gateway** | `backend/app/portkey_client.py` | HTTPS | Routes LLM chat, OpenAI Vision, and Whisper transcription calls with virtual-key / redirect flexibility. |

---

## 3. System-Owned KB on PostgreSQL (Current & Scale Path)

Auron owns its knowledge base creation and retrieval lifecycle inside PostgreSQL rather than delegating it to an external vector database:

1. **Ingestion (`chunker.py`):** Uploaded files (`.pdf`, `.xlsx`, `.xls`, `.csv`, `.md`, `.txt`, `.json`) are parsed to plain text and split into sliding-window chunks (~500 characters, 80-character overlap).
2. **Persistence (`store.py`):** Saved as structured JSONB payloads in PostgreSQL table `auron_knowledge_bases` (with `.amber_checkpoints/kb_*.json` local fallback for offline development).
3. **Retrieval (`retriever.py`):** Scoped to `agent.knowledge_base_ids + workspace.knowledge_base_ids`, scored via BM25/TF-IDF plus optional cosine similarity when embeddings are present.
4. **Scale-Out Path (Same PostgreSQL Cluster):**
   - Normalize chunks into a dedicated `kb_chunks` table with **`pgvector` (HNSW)** + **GIN `tsvector`** full-text search for hybrid SQL-side ranking.
   - Offload raw binary files (PDFs, photos, voice logs, generated PDF reports) to **Object / Blob Storage**, keeping PostgreSQL lean for metadata, chunks, and vectors.

---

## 4. Future Scalability Boundaries

### A. Microsoft 365 & Google Workspace (Live User-Delegated OAuth2 Only)
- **Interactive UI Users Only:** Authenticated through **OIDC / OAuth2** (Microsoft Entra ID / Google Identity) via the TLS Ingress / UI layer.
- **Runtime API Access Only (No KB Copy):** Agents call **MS Graph** (SharePoint, OneDrive, Outlook Email, Calendar, Teams, Planner) and **Google Workspace APIs** (Drive, Docs, Sheets, Gmail, Calendar) on the signed-in user's behalf.
- **No Confused Deputy:** Headless **MCP / A2A callers** use service-scoped auth and **cannot** invoke user-delegated M365 or Google Workspace tools.

### B. Enterprise Data Warehouses (Governed Live SQL via Unified MCP Gateway)
- **Connected Sources:** **Databricks** (SQL Statement API / Genie), **Snowflake** (SQL API / Cortex), **Microsoft Fabric** (Warehouse / OneLake SQL Endpoint), **Amazon Redshift** (Data API), and **Google BigQuery** (SQL / Storage Read API).
- **Unified MCP / Data Connector Gateway:** Provides schema introspection, read-only service principal / RBAC governance, query guardrails, and short-lived **Redis** result caching.
- **No Warehouse ETL into Postgres:** Analytical datasets remain in their native warehouses and are queried live at runtime.

---

## 5. Regenerating the Diagram

To regenerate `docs/architecture/auron-architecture.svg` and `docs/architecture/auron-architecture.png`:

```bash
python3 scripts/generate_architecture_diagram.py
```
