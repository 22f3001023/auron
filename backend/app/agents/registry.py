from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from app.schemas import AgentCapability, VerticalAgent, utc_now


def _default_starter_agents() -> list[VerticalAgent]:
    return [
        VerticalAgent(
            agent_id="agt_bid_auditor",
            name="Bid Auditor",
            slug="bid-auditor",
            vertical="commercial_construction",
            description="Track 3 specialist for bid leveling, trap auditing, and deterministic quote verification.",
            system_prompt=(
                "You are the Bid Auditor vertical specialist. Analyze vendor quotes, unit mismatches, "
                "hidden exclusions, and site constraints with exact numbers and citations."
            ),
            capabilities=[
                AgentCapability.BID_LEVELER,
                AgentCapability.TRAP_AUDITOR,
                AgentCapability.OPENSANDBOX_VERIFY,
                AgentCapability.PDF_REPORT,
                AgentCapability.KB_SEARCH,
            ],
        ),
        VerticalAgent(
            agent_id="agt_dag_orchestrator",
            name="DAG Orchestrator",
            slug="dag-orchestrator",
            vertical="general",
            description="Track 1 specialist for durable Plan DAG execution, knowledge retrieval, and MCP tools.",
            system_prompt=(
                "You are the DAG Orchestrator specialist. Help the user plan, inspect, and execute "
                "multi-step Plan DAG workflows grounded in attached knowledge bases."
            ),
            capabilities=[
                AgentCapability.DAG_PLANNER,
                AgentCapability.KB_SEARCH,
                AgentCapability.MCP_TOOLS,
            ],
        ),
    ]


class AgentRegistry:
    """Persists VerticalAgent definitions to PostgreSQL (`auron_vertical_agents`)
    when DATABASE_URL is set, or to `.amber_checkpoints/agents/*.json` locally.
    """

    def __init__(self, base_dir: Optional[str] = None, database_url: Optional[str] = None) -> None:
        self.database_url = database_url or os.getenv("DATABASE_URL")
        root = Path(base_dir or ".amber_checkpoints")
        self.agents_dir = root / "agents"
        self.agents_dir.mkdir(parents=True, exist_ok=True)
        self._memory: dict[str, VerticalAgent] = {}
        self._seeded = False

    def _ensure_seeded_sync(self) -> None:
        if self._seeded:
            return
        self._seeded = True
        existing = list(self.agents_dir.glob("*.json"))
        if not existing and not self._memory:
            for agent in _default_starter_agents():
                self._memory[agent.agent_id] = agent
                path = self.agents_dir / f"{agent.agent_id}.json"
                path.write_text(agent.model_dump_json(indent=2), encoding="utf-8")

    async def save_agent(self, agent: VerticalAgent) -> VerticalAgent:
        agent.updated_at = utc_now()
        self._memory[agent.agent_id] = agent
        path = self.agents_dir / f"{agent.agent_id}.json"
        path.write_text(agent.model_dump_json(indent=2), encoding="utf-8")

        if self.database_url:
            try:
                import asyncpg

                conn = await asyncpg.connect(self.database_url, timeout=2.0)
                try:
                    await conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS auron_vertical_agents (
                            agent_id TEXT PRIMARY KEY,
                            payload JSONB NOT NULL,
                            updated_at TIMESTAMPTZ DEFAULT NOW()
                        )
                        """
                    )
                    await conn.execute(
                        """
                        INSERT INTO auron_vertical_agents (agent_id, payload, updated_at)
                        VALUES ($1, $2::jsonb, NOW())
                        ON CONFLICT (agent_id)
                        DO UPDATE SET payload = EXCLUDED.payload, updated_at = NOW()
                        """,
                        agent.agent_id,
                        agent.model_dump_json(),
                    )
                finally:
                    await conn.close()
            except Exception:
                pass
        return agent

    async def list_agents(self) -> list[VerticalAgent]:
        self._ensure_seeded_sync()
        agents: dict[str, VerticalAgent] = dict(self._memory)
        for path in sorted(self.agents_dir.glob("*.json")):
            try:
                agent = VerticalAgent.model_validate_json(path.read_text(encoding="utf-8"))
                self._memory[agent.agent_id] = agent
                agents[agent.agent_id] = agent
            except Exception:
                continue
        return sorted(agents.values(), key=lambda a: a.created_at)

    async def get_by_id(self, agent_id: str) -> Optional[VerticalAgent]:
        self._ensure_seeded_sync()
        if agent_id in self._memory:
            return self._memory[agent_id]
        path = self.agents_dir / f"{agent_id}.json"
        if path.exists():
            agent = VerticalAgent.model_validate_json(path.read_text(encoding="utf-8"))
            self._memory[agent_id] = agent
            return agent
        return None

    async def get_by_slug(self, slug: str) -> Optional[VerticalAgent]:
        normalized = slug.lstrip("@").strip().lower()
        for agent in await self.list_agents():
            if agent.slug.lower() == normalized:
                return agent
        return None

    async def delete_agent(self, agent_id: str) -> bool:
        existed = agent_id in self._memory
        self._memory.pop(agent_id, None)
        path = self.agents_dir / f"{agent_id}.json"
        if path.exists():
            path.unlink()
            existed = True

        if self.database_url:
            try:
                import asyncpg

                conn = await asyncpg.connect(self.database_url, timeout=2.0)
                try:
                    await conn.execute(
                        "DELETE FROM auron_vertical_agents WHERE agent_id = $1",
                        agent_id,
                    )
                finally:
                    await conn.close()
            except Exception:
                pass
        return existed
