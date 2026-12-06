from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from app.schemas import Workspace


class CheckpointStore:
    """Persists Workspace & DAG node checkpoints to PostgreSQL when DATABASE_URL is set,
    or to local JSON files in `.amber_checkpoints/` for local dev & tests.
    """

    def __init__(self, base_dir: Optional[str] = None, database_url: Optional[str] = None) -> None:
        self.database_url = database_url or os.getenv("DATABASE_URL")
        self.base_dir = Path(base_dir or ".amber_checkpoints")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._memory: dict[str, Workspace] = {}

    async def save(self, workspace: Workspace) -> None:
        self._memory[workspace.workspace_id] = workspace
        path = self.base_dir / f"{workspace.workspace_id}.json"
        path.write_text(workspace.model_dump_json(indent=2), encoding="utf-8")

        if self.database_url:
            try:
                import asyncpg

                conn = await asyncpg.connect(self.database_url, timeout=2.0)
                try:
                    await conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS amber_checkpoints (
                            workspace_id TEXT PRIMARY KEY,
                            payload JSONB NOT NULL,
                            updated_at TIMESTAMPTZ DEFAULT NOW()
                        )
                        """
                    )
                    await conn.execute(
                        """
                        INSERT INTO amber_checkpoints (workspace_id, payload, updated_at)
                        VALUES ($1, $2::jsonb, NOW())
                        ON CONFLICT (workspace_id)
                        DO UPDATE SET payload = EXCLUDED.payload, updated_at = NOW()
                        """,
                        workspace.workspace_id,
                        workspace.model_dump_json(),
                    )
                finally:
                    await conn.close()
            except Exception:
                # Keep local JSON checkpoint as resilient fallback
                pass

    async def load(self, workspace_id: str) -> Optional[Workspace]:
        if workspace_id in self._memory:
            return self._memory[workspace_id]
        path = self.base_dir / f"{workspace_id}.json"
        if path.exists():
            ws = Workspace.model_validate_json(path.read_text(encoding="utf-8"))
            self._memory[workspace_id] = ws
            return ws
        return None

    async def list_all(self) -> list[Workspace]:
        """List all persisted workspaces from memory and local JSON checkpoints."""
        workspaces: dict[str, Workspace] = dict(self._memory)
        for path in sorted(self.base_dir.glob("*.json")):
            if path.name.startswith("kb_"):
                continue
            try:
                ws = Workspace.model_validate_json(path.read_text(encoding="utf-8"))
                self._memory[ws.workspace_id] = ws
                workspaces[ws.workspace_id] = ws
            except Exception:
                continue
        return sorted(workspaces.values(), key=lambda w: w.updated_at, reverse=True)

    async def delete(self, workspace_id: str) -> bool:
        """Delete a workspace from memory, local JSON, and PostgreSQL if configured."""
        existed = workspace_id in self._memory
        self._memory.pop(workspace_id, None)
        path = self.base_dir / f"{workspace_id}.json"
        if path.exists():
            path.unlink()
            existed = True

        if self.database_url:
            try:
                import asyncpg

                conn = await asyncpg.connect(self.database_url, timeout=2.0)
                try:
                    await conn.execute(
                        "DELETE FROM amber_checkpoints WHERE workspace_id = $1",
                        workspace_id,
                    )
                finally:
                    await conn.close()
            except Exception:
                pass
        return existed
