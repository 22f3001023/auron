from __future__ import annotations

import os
import time
from typing import Any

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    from mcp.server.mcpserver import MCPServer as FastMCP

from app.harness import CheckpointStore, CopilotChat, DagExecutor, Planner
from app.schemas import Workspace

mcp = FastMCP("amber-procurement")

_checkpoints = CheckpointStore()
_planner = Planner()
_executor = DagExecutor(_checkpoints)
_copilot = CopilotChat()


@mcp.tool()
async def create_workspace(name: str, project_type: str = "commercial_construction") -> dict[str, Any]:
    """Create a new Amber procurement workspace."""
    ws = Workspace(name=name, project_type=project_type)
    await _checkpoints.save(ws)
    return ws.model_dump(mode="json")


@mcp.tool()
async def ingest_site_evidence(workspace_id: str, file_path: str) -> dict[str, Any]:
    """Register a site evidence file (photo, voice note, or field log) in a workspace."""
    ws = await _checkpoints.load(workspace_id)
    if ws is None:
        return {"error": f"Workspace {workspace_id} not found"}
    if file_path not in ws.site_evidence_files:
        ws.site_evidence_files.append(file_path)
    await _checkpoints.save(ws)
    return {"workspace_id": workspace_id, "site_evidence_files": ws.site_evidence_files}


@mcp.tool()
async def ingest_vendor_quote(workspace_id: str, file_path: str) -> dict[str, Any]:
    """Register a vendor quote file (PDF or Excel) in a workspace."""
    ws = await _checkpoints.load(workspace_id)
    if ws is None:
        return {"error": f"Workspace {workspace_id} not found"}
    if file_path not in ws.vendor_quote_files:
        ws.vendor_quote_files.append(file_path)
    await _checkpoints.save(ws)
    return {"workspace_id": workspace_id, "vendor_quote_files": ws.vendor_quote_files}


def _format_audit_payload(ws: Workspace, latency_ms: int = 0) -> dict[str, Any]:
    """Return structured AuditReport JSON with gate_decision, confidence_score, citations, model, latency_ms, and estimated_cost_usd."""
    rep = ws.audit_report
    payload = rep.model_dump(mode="json")
    citations: list[dict[str, Any]] = []
    for c in ws.site_constraints:
        citations.extend(cit.model_dump(mode="json") for cit in c.citations)
    for q in ws.vendor_quotes:
        citations.extend(cit.model_dump(mode="json") for cit in q.citations)

    model_name = os.getenv("PORTKEY_MODEL", "gpt-4o-mini")
    payload.update(
        {
            "gate_decision": rep.gate_decision.value,
            "confidence_score": rep.confidence_score,
            "citations": citations,
            "model": model_name,
            "latency_ms": latency_ms,
            "estimated_cost_usd": round(0.0005 * max(1, len(ws.dag_nodes)), 6),
        }
    )
    return payload


@mcp.tool()
async def run_agent_plan(workspace_id: str) -> dict[str, Any]:
    """Decompose workspace into a DAG and execute parallel Track 2 & Track 3 workers."""
    ws = await _checkpoints.load(workspace_id)
    if ws is None:
        return {"error": f"Workspace {workspace_id} not found"}
    t0 = time.perf_counter()
    _planner.decompose(ws)
    await _executor.execute(ws)
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return _format_audit_payload(ws, latency_ms=latency_ms)


@mcp.tool()
async def resume_workspace(workspace_id: str) -> dict[str, Any]:
    """Resume a crashed or paused workspace from its last checkpoint without re-running completed nodes."""
    ws = await _checkpoints.load(workspace_id)
    if ws is None:
        return {"error": f"Workspace {workspace_id} not found"}
    report = await _executor.execute(ws)
    return report.model_dump(mode="json")


@mcp.tool()
async def agent_chat(workspace_id: str, message: str) -> dict[str, Any]:
    """Ask the grounded Amber Copilot a question about the workspace."""
    ws = await _checkpoints.load(workspace_id)
    if ws is None:
        return {"error": f"Workspace {workspace_id} not found"}
    import json

    tokens: list[str] = []
    async for chunk in _copilot.stream_response(ws, message):
        if chunk["event"] == "token":
            try:
                tokens.append(json.loads(chunk["data"])["token"])
            except Exception:
                tokens.append(chunk["data"])
    await _checkpoints.save(ws)
    return {"workspace_id": workspace_id, "reply": "".join(tokens).strip()}


@mcp.tool()
async def get_audit_report(workspace_id: str) -> dict[str, Any]:
    """Retrieve the latest AuditReport for a workspace."""
    ws = await _checkpoints.load(workspace_id)
    if ws is None:
        return {"error": f"Workspace {workspace_id} not found"}
    if ws.audit_report is None:
        return {"error": "AuditReport not yet generated"}
    return _format_audit_payload(ws, latency_ms=0)

