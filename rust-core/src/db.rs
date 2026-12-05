use chrono::{DateTime, Utc};
use deadpool_postgres::{Config, Pool, Runtime};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use thiserror::Error;
use tokio_postgres::NoTls;
use uuid::Uuid;

#[derive(Debug, Error)]
pub enum DbError {
    #[error("database pool error: {0}")]
    Pool(#[from] deadpool_postgres::PoolError),
    #[error("postgres error: {0}")]
    Postgres(#[from] tokio_postgres::Error),
    #[error("configuration error: {0}")]
    Config(String),
    #[error("not found: {0}")]
    NotFound(String),
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DagNodeKind {
    Decompose,
    Branch,
    Chain,
    Merge,
}

impl DagNodeKind {
    pub fn as_str(&self) -> &'static str {
        match self {
            DagNodeKind::Decompose => "decompose",
            DagNodeKind::Branch => "branch",
            DagNodeKind::Chain => "chain",
            DagNodeKind::Merge => "merge",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s {
            "decompose" => DagNodeKind::Decompose,
            "branch" => DagNodeKind::Branch,
            "chain" => DagNodeKind::Chain,
            "merge" => DagNodeKind::Merge,
            _ => DagNodeKind::Chain,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum NodeStatus {
    Pending,
    Running,
    Completed,
    Failed,
    Blocked,
}

impl NodeStatus {
    pub fn as_str(&self) -> &'static str {
        match self {
            NodeStatus::Pending => "pending",
            NodeStatus::Running => "running",
            NodeStatus::Completed => "completed",
            NodeStatus::Failed => "failed",
            NodeStatus::Blocked => "blocked",
        }
    }

    pub fn from_str(s: &str) -> Self {
        match s {
            "pending" => NodeStatus::Pending,
            "running" => NodeStatus::Running,
            "completed" => NodeStatus::Completed,
            "failed" => NodeStatus::Failed,
            "blocked" => NodeStatus::Blocked,
            _ => NodeStatus::Pending,
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Workspace {
    pub id: Uuid,
    pub name: String,
    pub project_code: String,
    pub currency: String,
    pub metadata: Value,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PlanNode {
    pub id: Uuid,
    pub workspace_id: Uuid,
    pub node_key: String,
    pub kind: DagNodeKind,
    pub status: NodeStatus,
    pub parent_ids: Vec<Uuid>,
    pub idempotency_key: Option<String>,
    pub checkpoint_payload: Value,
    pub created_at: DateTime<Utc>,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SiteConstraint {
    pub id: Uuid,
    pub workspace_id: Uuid,
    pub constraint_key: String,
    pub constraint_value: Value,
    pub mandatory: bool,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VendorMemory {
    pub id: Uuid,
    pub workspace_id: Uuid,
    pub vendor_id: String,
    pub memory_key: String,
    pub memory_value: Value,
    pub confidence: f64,
    pub updated_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct QuoteRevision {
    pub id: Uuid,
    pub workspace_id: Uuid,
    pub vendor_id: String,
    pub revision_number: i32,
    pub payload: Value,
    pub created_at: DateTime<Utc>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Clarification {
    pub id: Uuid,
    pub workspace_id: Uuid,
    pub vendor_id: String,
    pub item_code: String,
    pub question: String,
    pub answer: Option<String>,
    pub status: String,
    pub resolved_at: Option<DateTime<Utc>>,
    pub created_at: DateTime<Utc>,
}

#[derive(Clone)]
pub struct Database {
    pool: Pool,
}

impl Database {
    pub fn from_env() -> Result<Self, DbError> {
        let database_url = std::env::var("DATABASE_URL")
            .unwrap_or_else(|_| "postgres://postgres:postgres@localhost:5432/auron".to_string());
        let mut cfg = Config::new();
        cfg.url = Some(database_url);
        let pool = cfg
            .create_pool(Some(Runtime::Tokio1), NoTls)
            .map_err(|e| DbError::Config(e.to_string()))?;
        Ok(Self { pool })
    }

    pub async fn init_schema(&self) -> Result<(), DbError> {
        let client = self.pool.get().await?;
        client
            .batch_execute(
                r#"
                CREATE TABLE IF NOT EXISTS workspaces (
                    id UUID PRIMARY KEY,
                    name TEXT NOT NULL,
                    project_code TEXT NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS plan_nodes (
                    id UUID PRIMARY KEY,
                    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                    node_key TEXT NOT NULL,
                    kind TEXT NOT NULL CHECK (kind IN ('decompose', 'branch', 'chain', 'merge')),
                    status TEXT NOT NULL CHECK (status IN ('pending', 'running', 'completed', 'failed', 'blocked')),
                    parent_ids UUID[] NOT NULL DEFAULT '{}',
                    idempotency_key TEXT UNIQUE,
                    checkpoint_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (workspace_id, node_key)
                );

                CREATE TABLE IF NOT EXISTS site_constraints (
                    id UUID PRIMARY KEY,
                    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                    constraint_key TEXT NOT NULL,
                    constraint_value JSONB NOT NULL,
                    mandatory BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (workspace_id, constraint_key)
                );

                CREATE TABLE IF NOT EXISTS vendor_memory (
                    id UUID PRIMARY KEY,
                    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                    vendor_id TEXT NOT NULL,
                    memory_key TEXT NOT NULL,
                    memory_value JSONB NOT NULL,
                    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (workspace_id, vendor_id, memory_key)
                );

                CREATE TABLE IF NOT EXISTS quote_revisions (
                    id UUID PRIMARY KEY,
                    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                    vendor_id TEXT NOT NULL,
                    revision_number INTEGER NOT NULL,
                    payload JSONB NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    UNIQUE (workspace_id, vendor_id, revision_number)
                );

                CREATE TABLE IF NOT EXISTS clarifications (
                    id UUID PRIMARY KEY,
                    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                    vendor_id TEXT NOT NULL,
                    item_code TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT,
                    status TEXT NOT NULL DEFAULT 'open',
                    resolved_at TIMESTAMPTZ,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                "#,
            )
            .await?;
        Ok(())
    }

    pub async fn create_workspace(
        &self,
        name: &str,
        project_code: &str,
        currency: &str,
        metadata: Value,
    ) -> Result<Workspace, DbError> {
        let client = self.pool.get().await?;
        let id = Uuid::new_v4();
        let row = client
            .query_one(
                r#"
                INSERT INTO workspaces (id, name, project_code, currency, metadata)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING id, name, project_code, currency, metadata, created_at, updated_at
                "#,
                &[&id, &name, &project_code, &currency, &metadata],
            )
            .await?;

        Ok(Workspace {
            id: row.get("id"),
            name: row.get("name"),
            project_code: row.get("project_code"),
            currency: row.get("currency"),
            metadata: row.get("metadata"),
            created_at: row.get("created_at"),
            updated_at: row.get("updated_at"),
        })
    }

    pub async fn get_workspace(&self, id: Uuid) -> Result<Workspace, DbError> {
        let client = self.pool.get().await?;
        let row = client
            .query_opt(
                "SELECT id, name, project_code, currency, metadata, created_at, updated_at FROM workspaces WHERE id = $1",
                &[&id],
            )
            .await?
            .ok_or_else(|| DbError::NotFound(format!("workspace {id}")))?;

        Ok(Workspace {
            id: row.get("id"),
            name: row.get("name"),
            project_code: row.get("project_code"),
            currency: row.get("currency"),
            metadata: row.get("metadata"),
            created_at: row.get("created_at"),
            updated_at: row.get("updated_at"),
        })
    }

    pub async fn upsert_plan_node(
        &self,
        workspace_id: Uuid,
        node_key: &str,
        kind: DagNodeKind,
        status: NodeStatus,
        parent_ids: &[Uuid],
        checkpoint_payload: Value,
    ) -> Result<PlanNode, DbError> {
        let client = self.pool.get().await?;
        let id = Uuid::new_v4();
        let kind_str = kind.as_str();
        let status_str = status.as_str();
        let row = client
            .query_one(
                r#"
                INSERT INTO plan_nodes (id, workspace_id, node_key, kind, status, parent_ids, checkpoint_payload)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (workspace_id, node_key) DO UPDATE
                SET kind = EXCLUDED.kind,
                    status = EXCLUDED.status,
                    parent_ids = EXCLUDED.parent_ids,
                    checkpoint_payload = EXCLUDED.checkpoint_payload,
                    updated_at = NOW()
                RETURNING id, workspace_id, node_key, kind, status, parent_ids, idempotency_key, checkpoint_payload, created_at, updated_at
                "#,
                &[
                    &id,
                    &workspace_id,
                    &node_key,
                    &kind_str,
                    &status_str,
                    &parent_ids,
                    &checkpoint_payload,
                ],
            )
            .await?;

        Ok(Self::row_to_plan_node(row))
    }

    /// Idempotent crash-recovery checkpoint: if `idempotency_key` was already recorded,
    /// returns the existing checkpointed node without re-applying side effects.
    pub async fn save_checkpoint_idempotent(
        &self,
        workspace_id: Uuid,
        node_key: &str,
        kind: DagNodeKind,
        status: NodeStatus,
        parent_ids: &[Uuid],
        idempotency_key: &str,
        checkpoint_payload: Value,
    ) -> Result<(PlanNode, bool), DbError> {
        let client = self.pool.get().await?;
        if let Some(existing) = client
            .query_opt(
                "SELECT id, workspace_id, node_key, kind, status, parent_ids, idempotency_key, checkpoint_payload, created_at, updated_at FROM plan_nodes WHERE idempotency_key = $1",
                &[&idempotency_key],
            )
            .await?
        {
            return Ok((Self::row_to_plan_node(existing), false));
        }

        let id = Uuid::new_v4();
        let kind_str = kind.as_str();
        let status_str = status.as_str();
        let row = client
            .query_one(
                r#"
                INSERT INTO plan_nodes (id, workspace_id, node_key, kind, status, parent_ids, idempotency_key, checkpoint_payload)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                ON CONFLICT (workspace_id, node_key) DO UPDATE
                SET status = EXCLUDED.status,
                    idempotency_key = EXCLUDED.idempotency_key,
                    checkpoint_payload = EXCLUDED.checkpoint_payload,
                    updated_at = NOW()
                RETURNING id, workspace_id, node_key, kind, status, parent_ids, idempotency_key, checkpoint_payload, created_at, updated_at
                "#,
                &[
                    &id,
                    &workspace_id,
                    &node_key,
                    &kind_str,
                    &status_str,
                    &parent_ids,
                    &idempotency_key,
                    &checkpoint_payload,
                ],
            )
            .await?;

        Ok((Self::row_to_plan_node(row), true))
    }

    pub async fn list_plan_nodes(&self, workspace_id: Uuid) -> Result<Vec<PlanNode>, DbError> {
        let client = self.pool.get().await?;
        let rows = client
            .query(
                "SELECT id, workspace_id, node_key, kind, status, parent_ids, idempotency_key, checkpoint_payload, created_at, updated_at FROM plan_nodes WHERE workspace_id = $1 ORDER BY created_at ASC",
                &[&workspace_id],
            )
            .await?;
        Ok(rows.into_iter().map(Self::row_to_plan_node).collect())
    }

    pub async fn upsert_vendor_memory(
        &self,
        workspace_id: Uuid,
        vendor_id: &str,
        memory_key: &str,
        memory_value: Value,
        confidence: f64,
    ) -> Result<VendorMemory, DbError> {
        let client = self.pool.get().await?;
        let id = Uuid::new_v4();
        let row = client
            .query_one(
                r#"
                INSERT INTO vendor_memory (id, workspace_id, vendor_id, memory_key, memory_value, confidence)
                VALUES ($1, $2, $3, $4, $5, $6)
                ON CONFLICT (workspace_id, vendor_id, memory_key) DO UPDATE
                SET memory_value = EXCLUDED.memory_value,
                    confidence = EXCLUDED.confidence,
                    updated_at = NOW()
                RETURNING id, workspace_id, vendor_id, memory_key, memory_value, confidence, updated_at
                "#,
                &[&id, &workspace_id, &vendor_id, &memory_key, &memory_value, &confidence],
            )
            .await?;

        Ok(VendorMemory {
            id: row.get("id"),
            workspace_id: row.get("workspace_id"),
            vendor_id: row.get("vendor_id"),
            memory_key: row.get("memory_key"),
            memory_value: row.get("memory_value"),
            confidence: row.get("confidence"),
            updated_at: row.get("updated_at"),
        })
    }

    pub async fn list_vendor_memory(
        &self,
        workspace_id: Uuid,
        vendor_id: Option<&str>,
    ) -> Result<Vec<VendorMemory>, DbError> {
        let client = self.pool.get().await?;
        let rows = match vendor_id {
            Some(vid) => {
                client
                    .query(
                        "SELECT id, workspace_id, vendor_id, memory_key, memory_value, confidence, updated_at FROM vendor_memory WHERE workspace_id = $1 AND vendor_id = $2 ORDER BY updated_at DESC",
                        &[&workspace_id, &vid],
                    )
                    .await?
            }
            None => {
                client
                    .query(
                        "SELECT id, workspace_id, vendor_id, memory_key, memory_value, confidence, updated_at FROM vendor_memory WHERE workspace_id = $1 ORDER BY updated_at DESC",
                        &[&workspace_id],
                    )
                    .await?
            }
        };

        Ok(rows
            .into_iter()
            .map(|row| VendorMemory {
                id: row.get("id"),
                workspace_id: row.get("workspace_id"),
                vendor_id: row.get("vendor_id"),
                memory_key: row.get("memory_key"),
                memory_value: row.get("memory_value"),
                confidence: row.get("confidence"),
                updated_at: row.get("updated_at"),
            })
            .collect())
    }

    fn row_to_plan_node(row: tokio_postgres::Row) -> PlanNode {
        let kind_str: String = row.get("kind");
        let status_str: String = row.get("status");
        PlanNode {
            id: row.get("id"),
            workspace_id: row.get("workspace_id"),
            node_key: row.get("node_key"),
            kind: DagNodeKind::from_str(&kind_str),
            status: NodeStatus::from_str(&status_str),
            parent_ids: row.get("parent_ids"),
            idempotency_key: row.get("idempotency_key"),
            checkpoint_payload: row.get("checkpoint_payload"),
            created_at: row.get("created_at"),
            updated_at: row.get("updated_at"),
        }
    }
}
