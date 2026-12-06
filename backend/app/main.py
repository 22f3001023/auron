from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.harness import CheckpointStore, DagExecutor, OrchestratorChat, Planner
from app.sample_loader import get_or_seed_sample_workspace, workspace_to_ui_payload
from app.schemas import NodeStatus, Workspace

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
        async for chunk in orchestrator.stream_response(ws, req.prompt):
            yield chunk
        await checkpoints.save(ws)

    return EventSourceResponse(generator())
