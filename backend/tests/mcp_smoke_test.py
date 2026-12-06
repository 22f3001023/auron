from __future__ import annotations

import asyncio

from app.mcp_server import create_workspace, get_audit_report, run_agent_plan


def test_mcp_tools_return_structured_json() -> None:
    asyncio.run(_test_mcp_tools_return_structured_json())


async def _test_mcp_tools_return_structured_json() -> None:
    created = await create_workspace(name="MCP Smoke Test")
    ws_id = created["workspace_id"]

    plan_data = await run_agent_plan(workspace_id=ws_id)
    assert isinstance(plan_data, dict)
    for key in ("gate_decision", "confidence_score", "citations", "model", "latency_ms", "estimated_cost_usd"):
        assert key in plan_data, f"Missing {key} in run_agent_plan output"

    report_data = await get_audit_report(workspace_id=ws_id)
    assert isinstance(report_data, dict)
    for key in ("gate_decision", "confidence_score", "citations", "model", "latency_ms", "estimated_cost_usd"):
        assert key in report_data, f"Missing {key} in get_audit_report output"
