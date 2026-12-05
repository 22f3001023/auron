mod db;
mod diff;
mod leveler;

use axum::{
    extract::{Path, Query, State},
    http::StatusCode,
    response::IntoResponse,
    routing::{get, post},
    Json, Router,
};
use db::{DagNodeKind, Database, DbError, NodeStatus};
use diff::{compute_revision_diff, ClarificationInput, RevisionLine};
use leveler::{level_quote_line, QuoteLineInput};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::net::SocketAddr;
use tracing_subscriber::EnvFilter;
use uuid::Uuid;

#[derive(Clone)]
struct AppState {
    db: Database,
}

#[derive(Debug)]
struct ApiError(StatusCode, String);

impl IntoResponse for ApiError {
    fn into_response(self) -> axum::response::Response {
        (self.0, Json(json!({ "error": self.1 }))).into_response()
    }
}

impl From<DbError> for ApiError {
    fn from(err: DbError) -> Self {
        match err {
            DbError::NotFound(msg) => ApiError(StatusCode::NOT_FOUND, msg),
            other => ApiError(StatusCode::INTERNAL_SERVER_ERROR, other.to_string()),
        }
    }
}

#[derive(Deserialize)]
struct CreateWorkspaceReq {
    name: String,
    project_code: String,
    #[serde(default = "default_currency")]
    currency: String,
    #[serde(default)]
    metadata: Value,
}

fn default_currency() -> String {
    "INR".to_string()
}

#[derive(Deserialize)]
struct UpsertPlanNodeReq {
    node_key: String,
    kind: DagNodeKind,
    status: NodeStatus,
    #[serde(default)]
    parent_ids: Vec<Uuid>,
    #[serde(default)]
    checkpoint_payload: Value,
}

#[derive(Deserialize)]
struct CheckpointReq {
    node_key: String,
    kind: DagNodeKind,
    status: NodeStatus,
    #[serde(default)]
    parent_ids: Vec<Uuid>,
    idempotency_key: String,
    #[serde(default)]
    checkpoint_payload: Value,
}

#[derive(Serialize)]
struct CheckpointResp {
    created: bool,
    node: db::PlanNode,
}

#[derive(Deserialize)]
struct LevelReq {
    lines: Vec<QuoteLineInput>,
}

#[derive(Deserialize)]
struct DiffReq {
    vendor_id: String,
    v1_lines: Vec<RevisionLine>,
    v2_lines: Vec<RevisionLine>,
    #[serde(default)]
    clarifications: Vec<ClarificationInput>,
}

#[derive(Deserialize)]
struct UpsertMemoryReq {
    vendor_id: String,
    memory_key: String,
    memory_value: Value,
    #[serde(default = "default_confidence")]
    confidence: f64,
}

fn default_confidence() -> f64 {
    1.0
}

#[derive(Deserialize)]
struct MemoryQuery {
    vendor_id: Option<String>,
}

async fn health() -> impl IntoResponse {
    Json(json!({ "status": "ok", "service": "auron-core" }))
}

async fn create_workspace(
    State(state): State<AppState>,
    Json(req): Json<CreateWorkspaceReq>,
) -> Result<impl IntoResponse, ApiError> {
    let ws = state
        .db
        .create_workspace(&req.name, &req.project_code, &req.currency, req.metadata)
        .await?;
    Ok((StatusCode::CREATED, Json(ws)))
}

async fn get_workspace(
    State(state): State<AppState>,
    Path(id): Path<Uuid>,
) -> Result<impl IntoResponse, ApiError> {
    let ws = state.db.get_workspace(id).await?;
    Ok(Json(ws))
}

async fn upsert_plan(
    State(state): State<AppState>,
    Path(workspace_id): Path<Uuid>,
    Json(req): Json<UpsertPlanNodeReq>,
) -> Result<impl IntoResponse, ApiError> {
    let node = state
        .db
        .upsert_plan_node(
            workspace_id,
            &req.node_key,
            req.kind,
            req.status,
            &req.parent_ids,
            req.checkpoint_payload,
        )
        .await?;
    Ok(Json(node))
}

async fn get_plan(
    State(state): State<AppState>,
    Path(workspace_id): Path<Uuid>,
) -> Result<impl IntoResponse, ApiError> {
    let nodes = state.db.list_plan_nodes(workspace_id).await?;
    Ok(Json(nodes))
}

async fn save_checkpoint(
    State(state): State<AppState>,
    Path(workspace_id): Path<Uuid>,
    Json(req): Json<CheckpointReq>,
) -> Result<impl IntoResponse, ApiError> {
    let (node, created) = state
        .db
        .save_checkpoint_idempotent(
            workspace_id,
            &req.node_key,
            req.kind,
            req.status,
            &req.parent_ids,
            &req.idempotency_key,
            req.checkpoint_payload,
        )
        .await?;
    Ok(Json(CheckpointResp { created, node }))
}

async fn level_quotes(
    Path(_workspace_id): Path<Uuid>,
    Json(req): Json<LevelReq>,
) -> impl IntoResponse {
    let results: Vec<_> = req.lines.iter().map(level_quote_line).collect();
    Json(json!({ "results": results }))
}

async fn diff_revisions(
    Path(_workspace_id): Path<Uuid>,
    Json(req): Json<DiffReq>,
) -> impl IntoResponse {
    let report = compute_revision_diff(
        &req.vendor_id,
        &req.v1_lines,
        &req.v2_lines,
        &req.clarifications,
    );
    Json(report)
}

async fn upsert_memory(
    State(state): State<AppState>,
    Path(workspace_id): Path<Uuid>,
    Json(req): Json<UpsertMemoryReq>,
) -> Result<impl IntoResponse, ApiError> {
    let mem = state
        .db
        .upsert_vendor_memory(
            workspace_id,
            &req.vendor_id,
            &req.memory_key,
            req.memory_value,
            req.confidence,
        )
        .await?;
    Ok(Json(mem))
}

async fn list_memory(
    State(state): State<AppState>,
    Path(workspace_id): Path<Uuid>,
    Query(query): Query<MemoryQuery>,
) -> Result<impl IntoResponse, ApiError> {
    let items = state
        .db
        .list_vendor_memory(workspace_id, query.vendor_id.as_deref())
        .await?;
    Ok(Json(items))
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt()
        .with_env_filter(EnvFilter::from_default_env())
        .init();

    let db = Database::from_env()?;
    if let Err(err) = db.init_schema().await {
        tracing::warn!("database schema init skipped or failed: {err}");
    }

    let state = AppState { db };

    let app = Router::new()
        .route("/health", get(health))
        .route("/workspaces", post(create_workspace))
        .route("/workspaces/:id", get(get_workspace))
        .route("/workspaces/:id/plan", post(upsert_plan).get(get_plan))
        .route("/workspaces/:id/checkpoint", post(save_checkpoint))
        .route("/workspaces/:id/level", post(level_quotes))
        .route("/workspaces/:id/diff", post(diff_revisions))
        .route("/workspaces/:id/memory", post(upsert_memory).get(list_memory))
        .with_state(state);

    let addr: SocketAddr = std::env::var("AURON_CORE_ADDR")
        .unwrap_or_else(|_| "0.0.0.0:8080".to_string())
        .parse()?;
    tracing::info!("auron-core listening on {addr}");

    let listener = tokio::net::TcpListener::bind(addr).await?;
    axum::serve(listener, app).await?;
    Ok(())
}
