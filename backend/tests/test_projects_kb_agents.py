from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.agents import AgentRegistry, execute_mapped_capabilities
from app.harness.checkpoint import CheckpointStore
from app.harness.copilot import OrchestratorChat
from app.knowledge import KnowledgeBaseStore, chunk_text, extract_text_from_bytes, retrieve_chunks
from app.schemas import (
    AgentCapability,
    ChatThread,
    KnowledgeBase,
    KnowledgeDocument,
    VerticalAgent,
    Workspace,
)


@pytest.mark.asyncio
async def test_project_crud_and_instructions_persistence(tmp_path):
    store = CheckpointStore(base_dir=str(tmp_path), database_url=None)
    thread = ChatThread(title="Initial Thread")
    ws = Workspace(
        name="Hospital MEP Upgrade",
        instructions="Always highlight crane access constraints.",
        threads=[thread],
        active_thread_id=thread.thread_id,
    )
    await store.save(ws)

    loaded = await store.load(ws.workspace_id)
    assert loaded is not None
    assert loaded.name == "Hospital MEP Upgrade"
    assert loaded.instructions == "Always highlight crane access constraints."
    assert len(loaded.threads) == 1

    all_projects = await store.list_all()
    assert any(p.workspace_id == ws.workspace_id for p in all_projects)

    deleted = await store.delete(ws.workspace_id)
    assert deleted is True
    assert await store.load(ws.workspace_id) is None


@pytest.mark.asyncio
async def test_knowledge_base_chunking_bm25_and_optional_empty(tmp_path):
    kb_store = KnowledgeBaseStore(base_dir=str(tmp_path), database_url=None)

    # Optional-KB behavior: empty kb_ids returns [] cleanly
    empty_hits = await retrieve_chunks("chiller crane", [], kb_store)
    assert empty_hits == []

    kb = KnowledgeBase(name="MEP Specs", description="Project specs")
    raw_csv = b"Item,Spec,Limit\nChiller,Rigging Weight,12000 lbs\nSwitchgear,Lead Time,18 weeks\n"
    text = extract_text_from_bytes("specs.csv", raw_csv)
    doc = KnowledgeDocument(filename="specs.csv", char_count=len(text))
    chunks = chunk_text(text, doc_id=doc.doc_id, kb_id=kb.kb_id, source_file="specs.csv")
    doc.chunk_count = len(chunks)
    kb.documents.append(doc)
    kb.chunks.extend(chunks)
    await kb_store.save_kb(kb)

    hits = await retrieve_chunks("chiller rigging weight", [kb.kb_id], kb_store, top_k=3)
    assert len(hits) >= 1
    assert "Chiller" in hits[0].content

    assert await kb_store.delete_kb(kb.kb_id) is True
    assert await kb_store.get_kb(kb.kb_id) is None


@pytest.mark.asyncio
async def test_vertical_agent_crud_capabilities_and_slug_invocation(tmp_path):
    registry = AgentRegistry(base_dir=str(tmp_path), database_url=None)
    starter = await registry.list_agents()
    assert any(a.slug == "bid-auditor" for a in starter)

    chat_only = VerticalAgent(
        name="Executive Briefer",
        slug="exec-briefer",
        system_prompt="Summarize concisely for executives.",
        capabilities=[],
    )
    await registry.save_agent(chat_only)

    ws = Workspace(name="Test Project")
    cap_text, cap_cits = await execute_mapped_capabilities(chat_only, ws, "hello")
    assert cap_text == ""
    assert cap_cits == []

    auditor = await registry.get_by_slug("@bid-auditor")
    assert auditor is not None
    cap_text2, _ = await execute_mapped_capabilities(auditor, ws, "check bids")
    assert "[Capability: bid_leveler]" in cap_text2
    assert "[Capability: trap_auditor]" in cap_text2

    assert await registry.delete_agent(chat_only.agent_id) is True


@pytest.mark.asyncio
async def test_token_usage_live_mock_and_offline_fallback(tmp_path):
    registry = AgentRegistry(base_dir=str(tmp_path), database_url=None)
    kb_store = KnowledgeBaseStore(base_dir=str(tmp_path), database_url=None)
    ws = Workspace(name="Token Test", instructions="Be concise.")

    # 1. Offline fallback mode (estimated=True)
    offline_chat = OrchestratorChat(portkey_client=None)
    offline_chat.client = None
    events = []
    async for ev in offline_chat.stream_response(
        ws, "@bid-auditor summarize status", kb_store=kb_store, agent_registry=registry
    ):
        events.append(ev)

    usage_events = [e for e in events if e["event"] == "usage"]
    assert len(usage_events) == 1
    usage_payload = json.loads(usage_events[0]["data"])
    assert usage_payload["estimated"] is True
    assert usage_payload["total_tokens"] > 0
    assert usage_payload["total_k"] == round(usage_payload["total_tokens"] / 1000, 2)
    assert events[-1]["event"] == "done"
    assert ws.chat_history[-1].agent_name == "Bid Auditor"
    assert ws.chat_history[-1].usage is not None

    # 2. Live-mocked Portkey usage (estimated=False)
    class _FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content="Grounded live reply."))],
                usage=SimpleNamespace(prompt_tokens=900, completion_tokens=500, total_tokens=1400),
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions()))
    live_chat = OrchestratorChat(portkey_client=fake_client)
    live_events = []
    async for ev in live_chat.stream_response(ws, "status", kb_store=kb_store, agent_registry=registry):
        live_events.append(ev)

    live_usage = json.loads([e for e in live_events if e["event"] == "usage"][0]["data"])
    assert live_usage["estimated"] is False
    assert live_usage["prompt_k"] == 0.9
    assert live_usage["completion_k"] == 0.5
    assert live_usage["total_k"] == 1.4
