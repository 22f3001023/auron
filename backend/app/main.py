from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.agents import AgentRegistry, CAPABILITY_CATALOG
from app.harness import CheckpointStore, DagExecutor, OrchestratorChat, Planner
from app.knowledge import KnowledgeBaseStore, chunk_text, extract_text_from_bytes, retrieve_chunks
from app.sample_loader import get_or_seed_sample_workspace, workspace_to_ui_payload
from app.schemas import (
    AgentCapability,
    ChatThread,
    KnowledgeBase,
    KnowledgeDocument,
    NodeStatus,
    VerticalAgent,
    Workspace,
    utc_now,
)

app = FastAPI(title="Auron Procurement Backend", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

checkpoints = CheckpointStore()
planner = Planner()
executor = DagExecutor(checkpoints)
orchestrator = OrchestratorChat()
kb_store = KnowledgeBaseStore()
agent_registry = AgentRegistry()


class CreateWorkspaceRequest(BaseModel):
    name: str
    project_type: str = "commercial_construction"


class IngestFileRequest(BaseModel):
    file_path: str


class ChatRequest(BaseModel):
    message: str


class UiChatRequest(BaseModel):
    workspace_id: Optional[str] = None
    sample_id: Optional[str] = None
    prompt: str
    agent_id: Optional[str] = None
    thread_id: Optional[str] = None


class CreateProjectRequest(BaseModel):
    name: str
    project_type: str = "commercial_construction"
    instructions: str = ""
    knowledge_base_ids: list[str] = []
    default_agent_id: Optional[str] = None


class UpdateProjectRequest(BaseModel):
    name: Optional[str] = None
    instructions: Optional[str] = None
    knowledge_base_ids: Optional[list[str]] = None
    default_agent_id: Optional[str] = None
    active_thread_id: Optional[str] = None


class CreateThreadRequest(BaseModel):
    title: str = "New Thread"


class CreateKnowledgeBaseRequest(BaseModel):
    name: str
    description: str = ""


class QueryKnowledgeBaseRequest(BaseModel):
    query: str
    top_k: int = 5


class CreateAgentRequest(BaseModel):
    name: str
    slug: str
    vertical: str = "general"
    description: str = ""
    system_prompt: str = ""
    model: Optional[str] = None
    capabilities: list[AgentCapability] = []
    knowledge_base_ids: list[str] = []


class UpdateAgentRequest(BaseModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    vertical: Optional[str] = None
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    model: Optional[str] = None
    capabilities: Optional[list[AgentCapability]] = None
    knowledge_base_ids: Optional[list[str]] = None


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/workspaces", response_model=Workspace)
async def create_workspace(req: CreateWorkspaceRequest) -> Workspace:
    ws = Workspace(name=req.name, project_type=req.project_type)
    await checkpoints.save(ws)
    return ws


@app.get("/workspaces/{workspace_id}")
async def get_workspace(workspace_id: str) -> dict[str, Any]:
    ws = await get_or_seed_sample_workspace(workspace_id, checkpoints, planner, executor)
    if ws is not None:
        return workspace_to_ui_payload(ws)

    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return ws.model_dump(mode="json")


@app.post("/workspaces/{workspace_id}/evidence")
async def ingest_evidence(workspace_id: str, req: IngestFileRequest) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if req.file_path not in ws.site_evidence_files:
        ws.site_evidence_files.append(req.file_path)
    await checkpoints.save(ws)
    return {"workspace_id": workspace_id, "site_evidence_files": ws.site_evidence_files}


@app.post("/workspaces/{workspace_id}/quotes")
async def ingest_quote(workspace_id: str, req: IngestFileRequest) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if req.file_path not in ws.vendor_quote_files:
        ws.vendor_quote_files.append(req.file_path)
    await checkpoints.save(ws)
    return {"workspace_id": workspace_id, "vendor_quote_files": ws.vendor_quote_files}


@app.post("/workspaces/{workspace_id}/upload")
async def upload_files(
    workspace_id: str, files: list[UploadFile] = File(...)
) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        ws = await get_or_seed_sample_workspace(workspace_id, checkpoints, planner, executor)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    upload_dir = Path(".amber_uploads") / ws.workspace_id
    upload_dir.mkdir(parents=True, exist_ok=True)

    for uf in files:
        dest = upload_dir / (uf.filename or "upload.bin")
        dest.write_bytes(await uf.read())
        ext = dest.suffix.lower()
        path_str = str(dest)
        if ext in {".png", ".jpg", ".jpeg", ".webp", ".wav", ".mp3", ".m4a", ".ogg", ".txt", ".md", ".json", ".docx", ".doc"}:
            if path_str not in ws.site_evidence_files:
                ws.site_evidence_files.append(path_str)
        else:
            if path_str not in ws.vendor_quote_files:
                ws.vendor_quote_files.append(path_str)

    ws.site_constraints.clear()
    ws.vendor_quotes.clear()
    planner.decompose(ws)
    await executor.execute(ws)
    await checkpoints.save(ws)
    return workspace_to_ui_payload(ws)


@app.post("/workspaces/{workspace_id}/run")
async def run_plan(workspace_id: str) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    planner.decompose(ws)
    report = await executor.execute(ws)
    return report.model_dump(mode="json")


class PlanGoalRequest(BaseModel):
    goal: Optional[str] = None
    goal_text: Optional[str] = None


@app.post("/workspaces/{workspace_id}/plan-goal")
async def plan_goal(workspace_id: str, req: PlanGoalRequest) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        ws = await get_or_seed_sample_workspace(workspace_id, checkpoints, planner, executor)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    goal = (req.goal_text or req.goal or "").strip()
    if not goal:
        raise HTTPException(status_code=400, detail="goal or goal_text is required")
    planner.decompose_goal(ws, goal)
    await executor.execute(ws)
    await checkpoints.save(ws)
    return workspace_to_ui_payload(ws)


@app.get("/workspaces/{workspace_id}/report.pdf")
async def download_report_pdf(workspace_id: str) -> Response:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        ws = await get_or_seed_sample_workspace(workspace_id, checkpoints, planner, executor)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    from app.report_pdf import generate_audit_pdf

    pdf_bytes = generate_audit_pdf(ws)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{workspace_id}-audit-report.pdf"'},
    )


@app.get("/workspaces/{workspace_id}/run/stream")
async def stream_plan_progress(workspace_id: str) -> EventSourceResponse:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()

    async def on_progress(event: dict[str, Any]) -> None:
        await queue.put(event)

    async def event_generator():
        planner.decompose(ws)
        task = asyncio.create_task(executor.execute(ws, on_progress=on_progress))
        while not task.done() or not queue.empty():
            try:
                ev = await asyncio.wait_for(queue.get(), timeout=0.1)
                yield {"event": ev.get("event", "progress"), "data": json.dumps(ev)}
            except asyncio.TimeoutError:
                continue
        report = await task
        yield {"event": "audit_report", "data": report.model_dump_json()}

    return EventSourceResponse(event_generator())


@app.post("/workspaces/{workspace_id}/resume")
async def resume_workspace(workspace_id: str) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        ws = await get_or_seed_sample_workspace(workspace_id, checkpoints, planner, executor)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # Mark auditor pending to demonstrate idempotent checkpoint resume without re-running completed Track 2/3 nodes
    if "auditor" in ws.dag_nodes:
        ws.dag_nodes["auditor"].status = NodeStatus.PENDING
        ws.audit_report = None
        await checkpoints.save(ws)

    await executor.execute(ws)
    await checkpoints.save(ws)
    return workspace_to_ui_payload(ws)


@app.post("/workspaces/{workspace_id}/chat/stream")
async def stream_chat(workspace_id: str, req: ChatRequest) -> EventSourceResponse:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    async def generator():
        async for chunk in orchestrator.stream_response(ws, req.message):
            yield chunk
        await checkpoints.save(ws)

    return EventSourceResponse(generator())


@app.post("/chat/stream")
async def stream_ui_chat(req: UiChatRequest) -> EventSourceResponse:
    target_id = req.sample_id or req.workspace_id or "dc_mep"
    ws = await checkpoints.load(target_id)
    if ws is None:
        ws = await get_or_seed_sample_workspace(target_id, checkpoints, planner, executor)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    async def generator():
        async for chunk in orchestrator.stream_response(
            ws,
            req.prompt,
            agent_id=req.agent_id,
            thread_id=req.thread_id,
            kb_store=kb_store,
            agent_registry=agent_registry,
        ):
            yield chunk
        await checkpoints.save(ws)

    return EventSourceResponse(generator())


# ---------------------------------------------------------------------------
# Projects (upgraded Workspaces)
# ---------------------------------------------------------------------------


@app.get("/projects")
async def list_projects() -> list[dict[str, Any]]:
    projects = await checkpoints.list_all()
    return [
        {
            "workspace_id": p.workspace_id,
            "sample_id": p.sample_id,
            "name": p.name,
            "project_type": p.project_type,
            "instructions": p.instructions,
            "knowledge_base_ids": p.knowledge_base_ids,
            "default_agent_id": p.default_agent_id,
            "active_thread_id": p.active_thread_id,
            "threads": [t.model_dump(mode="json") for t in p.threads],
            "is_sample": p.is_sample,
            "updated_at": p.updated_at.isoformat(),
        }
        for p in projects
    ]


@app.post("/projects")
async def create_project(req: CreateProjectRequest) -> dict[str, Any]:
    thread = ChatThread(title="Main Thread")
    ws = Workspace(
        name=req.name,
        project_type=req.project_type,
        instructions=req.instructions,
        knowledge_base_ids=req.knowledge_base_ids,
        default_agent_id=req.default_agent_id,
        threads=[thread],
        active_thread_id=thread.thread_id,
        is_sample=False,
    )
    await checkpoints.save(ws)
    return workspace_to_ui_payload(ws)


@app.patch("/projects/{workspace_id}")
async def update_project(workspace_id: str, req: UpdateProjectRequest) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Project not found")
    if req.name is not None:
        ws.name = req.name
    if req.instructions is not None:
        ws.instructions = req.instructions
    if req.knowledge_base_ids is not None:
        ws.knowledge_base_ids = req.knowledge_base_ids
    if req.default_agent_id is not None:
        ws.default_agent_id = req.default_agent_id or None
    if req.active_thread_id is not None:
        ws.active_thread_id = req.active_thread_id
    ws.updated_at = utc_now()
    await checkpoints.save(ws)
    return workspace_to_ui_payload(ws)


@app.delete("/projects/{workspace_id}")
async def delete_project(workspace_id: str) -> dict[str, bool]:
    deleted = await checkpoints.delete(workspace_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True}


@app.post("/projects/{workspace_id}/threads")
async def create_project_thread(workspace_id: str, req: CreateThreadRequest) -> ChatThread:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Project not found")
    thread = ChatThread(title=req.title)
    ws.threads.append(thread)
    ws.active_thread_id = thread.thread_id
    ws.updated_at = utc_now()
    await checkpoints.save(ws)
    return thread


# ---------------------------------------------------------------------------
# Knowledge Bases
# ---------------------------------------------------------------------------


@app.get("/knowledge-bases", response_model=list[KnowledgeBase])
async def list_knowledge_bases() -> list[KnowledgeBase]:
    return await kb_store.list_kbs()


@app.post("/knowledge-bases", response_model=KnowledgeBase)
async def create_knowledge_base(req: CreateKnowledgeBaseRequest) -> KnowledgeBase:
    kb = KnowledgeBase(name=req.name, description=req.description)
    await kb_store.save_kb(kb)
    return kb


@app.delete("/knowledge-bases/{kb_id}")
async def delete_knowledge_base(kb_id: str) -> dict[str, bool]:
    deleted = await kb_store.delete_kb(kb_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    return {"deleted": True}


@app.post("/knowledge-bases/{kb_id}/documents", response_model=KnowledgeBase)
async def upload_knowledge_document(
    kb_id: str, file: UploadFile = File(...)
) -> KnowledgeBase:
    kb = await kb_store.get_kb(kb_id)
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    data = await file.read()
    filename = file.filename or "document.txt"
    text = extract_text_from_bytes(filename, data)
    doc = KnowledgeDocument(
        filename=filename,
        content_type=file.content_type or "text/plain",
        char_count=len(text),
    )
    chunks = chunk_text(text, doc_id=doc.doc_id, kb_id=kb.kb_id, source_file=filename)
    doc.chunk_count = len(chunks)
    kb.documents.append(doc)
    kb.chunks.extend(chunks)
    kb.updated_at = utc_now()
    await kb_store.save_kb(kb)
    return kb


@app.delete("/knowledge-bases/{kb_id}/documents/{doc_id}", response_model=KnowledgeBase)
async def delete_knowledge_document(kb_id: str, doc_id: str) -> KnowledgeBase:
    kb = await kb_store.get_kb(kb_id)
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    kb.documents = [d for d in kb.documents if d.doc_id != doc_id]
    kb.chunks = [c for c in kb.chunks if c.doc_id != doc_id]
    kb.updated_at = utc_now()
    await kb_store.save_kb(kb)
    return kb


@app.post("/knowledge-bases/{kb_id}/query")
async def query_knowledge_base(kb_id: str, req: QueryKnowledgeBaseRequest) -> dict[str, Any]:
    kb = await kb_store.get_kb(kb_id)
    if kb is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    chunks = await retrieve_chunks(req.query, [kb_id], kb_store, top_k=req.top_k)
    return {"kb_id": kb_id, "chunks": [c.model_dump(mode="json") for c in chunks]}


# ---------------------------------------------------------------------------
# Vertical Agents & Capabilities
# ---------------------------------------------------------------------------


@app.get("/capabilities")
async def list_capabilities() -> list[dict[str, str]]:
    return CAPABILITY_CATALOG


@app.get("/agents", response_model=list[VerticalAgent])
async def list_agents() -> list[VerticalAgent]:
    return await agent_registry.list_agents()


@app.post("/agents", response_model=VerticalAgent)
async def create_agent(req: CreateAgentRequest) -> VerticalAgent:
    slug = req.slug.lstrip("@").strip().lower()
    agent = VerticalAgent(
        name=req.name,
        slug=slug,
        vertical=req.vertical,
        description=req.description,
        system_prompt=req.system_prompt,
        model=req.model,
        capabilities=req.capabilities,
        knowledge_base_ids=req.knowledge_base_ids,
    )
    return await agent_registry.save_agent(agent)


@app.patch("/agents/{agent_id}", response_model=VerticalAgent)
async def update_agent(agent_id: str, req: UpdateAgentRequest) -> VerticalAgent:
    agent = await agent_registry.get_by_id(agent_id)
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found")
    if req.name is not None:
        agent.name = req.name
    if req.slug is not None:
        agent.slug = req.slug.lstrip("@").strip().lower()
    if req.vertical is not None:
        agent.vertical = req.vertical
    if req.description is not None:
        agent.description = req.description
    if req.system_prompt is not None:
        agent.system_prompt = req.system_prompt
    if req.model is not None:
        agent.model = req.model or None
    if req.capabilities is not None:
        agent.capabilities = req.capabilities
    if req.knowledge_base_ids is not None:
        agent.knowledge_base_ids = req.knowledge_base_ids
    return await agent_registry.save_agent(agent)


@app.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str) -> dict[str, bool]:
    deleted = await agent_registry.delete_agent(agent_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Agent not found")
    return {"deleted": True}
