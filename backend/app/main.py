from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.harness import CheckpointStore, CopilotChat, DagExecutor, Planner
from app.schemas import Workspace

app = FastAPI(title="Amber Procurement Backend", version="0.1.0")

checkpoints = CheckpointStore()
planner = Planner()
executor = DagExecutor(checkpoints)
copilot = CopilotChat()


class CreateWorkspaceRequest(BaseModel):
    name: str
    project_type: str = "commercial_construction"


class IngestFileRequest(BaseModel):
    file_path: str


class ChatRequest(BaseModel):
    message: str


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/workspaces", response_model=Workspace)
async def create_workspace(req: CreateWorkspaceRequest) -> Workspace:
    ws = Workspace(name=req.name, project_type=req.project_type)
    await checkpoints.save(ws)
    return ws


@app.get("/workspaces/{workspace_id}", response_model=Workspace)
async def get_workspace(workspace_id: str) -> Workspace:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    return ws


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


@app.post("/workspaces/{workspace_id}/run")
async def run_plan(workspace_id: str) -> dict[str, Any]:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")
    planner.decompose(ws)
    report = await executor.execute(ws)
    return report.model_dump(mode="json")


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
        raise HTTPException(status_code=404, detail="Workspace not found")
    report = await executor.execute(ws)
    return report.model_dump(mode="json")


@app.post("/workspaces/{workspace_id}/chat/stream")
async def stream_chat(workspace_id: str, req: ChatRequest) -> EventSourceResponse:
    ws = await checkpoints.load(workspace_id)
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")

    async def generator():
        async for chunk in copilot.stream_response(ws, req.message):
            yield chunk
        await checkpoints.save(ws)

    return EventSourceResponse(generator())

