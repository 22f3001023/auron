from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from app.schemas import KnowledgeBase


class KnowledgeBaseStore:
    """Persists KnowledgeBase objects to PostgreSQL JSONB (`auron_knowledge_bases`)
    when DATABASE_URL is set, or to `.amber_checkpoints/kb_*.json` locally.
    """

    def __init__(self, base_dir: Optional[str] = None, database_url: Optional[str] = None) -> None:
        self.database_url = database_url or os.getenv("DATABASE_URL")
        self.base_dir = Path(base_dir or ".amber_checkpoints")
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self._memory: dict[str, KnowledgeBase] = {}

    async def save_kb(self, kb: KnowledgeBase) -> None:
        self._memory[kb.kb_id] = kb
        path = self.base_dir / f"{kb.kb_id}.json"
        path.write_text(kb.model_dump_json(indent=2), encoding="utf-8")

        if self.database_url:
            try:
                import asyncpg

                conn = await asyncpg.connect(self.database_url, timeout=2.0)
                try:
                    await conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS auron_knowledge_bases (
                            kb_id TEXT PRIMARY KEY,
                            payload JSONB NOT NULL,
                            updated_at TIMESTAMPTZ DEFAULT NOW()
                        )
                        """
                    )
                    await conn.execute(
                        """
                        INSERT INTO auron_knowledge_bases (kb_id, payload, updated_at)
                        VALUES ($1, $2::jsonb, NOW())
                        ON CONFLICT (kb_id)
                        DO UPDATE SET payload = EXCLUDED.payload, updated_at = NOW()
                        """,
                        kb.kb_id,
                        kb.model_dump_json(),
                    )
                finally:
                    await conn.close()
            except Exception:
                pass

    async def get_kb(self, kb_id: str) -> Optional[KnowledgeBase]:
        if kb_id in self._memory:
            return self._memory[kb_id]
        path = self.base_dir / f"{kb_id}.json"
        if path.exists():
            kb = KnowledgeBase.model_validate_json(path.read_text(encoding="utf-8"))
            self._memory[kb_id] = kb
            return kb
        return None

    async def list_kbs(self) -> list[KnowledgeBase]:
        kbs: dict[str, KnowledgeBase] = dict(self._memory)
        for path in sorted(self.base_dir.glob("kb_*.json")):
            try:
                kb = KnowledgeBase.model_validate_json(path.read_text(encoding="utf-8"))
                self._memory[kb.kb_id] = kb
                kbs[kb.kb_id] = kb
            except Exception:
                continue
        return sorted(kbs.values(), key=lambda k: k.updated_at, reverse=True)

    async def delete_kb(self, kb_id: str) -> bool:
        existed = kb_id in self._memory
        self._memory.pop(kb_id, None)
        path = self.base_dir / f"{kb_id}.json"
        if path.exists():
            path.unlink()
            existed = True

        if self.database_url:
            try:
                import asyncpg

                conn = await asyncpg.connect(self.database_url, timeout=2.0)
                try:
                    await conn.execute(
                        "DELETE FROM auron_knowledge_bases WHERE kb_id = $1",
                        kb_id,
                    )
                finally:
                    await conn.close()
            except Exception:
                pass
        return existed
