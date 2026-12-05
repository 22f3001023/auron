from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from app.harness import CheckpointStore, CopilotChat, DagExecutor, Planner
from app.sandbox import SandboxRunner
from app.schemas import (
    GateDecision,
    NodeStatus,
    QuoteLineItem,
    SiteConstraint,
    TrapType,
    VendorQuote,
    Workspace,
)
from app.specialists import Track2SiteSpecialist, Track3QuoteSpecialist


def test_harness_parallel_branching_and_resume(tmp_path: Path) -> None:
    asyncio.run(_test_harness_parallel_branching_and_resume(tmp_path))


async def _test_harness_parallel_branching_and_resume(tmp_path: Path) -> None:
    store = CheckpointStore(base_dir=str(tmp_path))
    ws = Workspace(
        name="Tower A",
        site_evidence_files=["gate.jpg", "voice.mp3"],
        vendor_quote_files=["vendor_a.pdf", "vendor_b.xlsx"],
    )
    Planner().decompose(ws)

    track2 = Track2SiteSpecialist()
    track2.process_evidence = AsyncMock(
        return_value=[SiteConstraint(category="access", description="Narrow gate 3.2m")]
    )
    track3 = Track3QuoteSpecialist()
    track3.parse_quote = AsyncMock(
        side_effect=[
            VendorQuote(
                vendor_name="Vendor A",
                source_file="vendor_a.pdf",
                line_items=[
                    QuoteLineItem(description="Structural Steel", quantity=10, unit="ton", unit_price=1000, total_price=10000)
                ],
            ),
            VendorQuote(
                vendor_name="Vendor B",
                source_file="vendor_b.xlsx",
                line_items=[
                    QuoteLineItem(description="Structural Steel", quantity=10, unit="ton", unit_price=950, total_price=9500)
                ],
            ),
        ]
    )

    executor = DagExecutor(store, track2=track2, track3=track3)
    report = await executor.execute(ws)

    assert report.gate_decision == GateDecision.AUTO_APPROVE
    assert all(n.status == NodeStatus.COMPLETED for n in ws.dag_nodes.values())
    assert track2.process_evidence.await_count == 2
    assert track3.parse_quote.await_count == 2

    # Simulate crash recovery: mark auditor pending, keep others completed, and resume
    ws.dag_nodes["auditor"].status = NodeStatus.PENDING
    ws.audit_report = None
    await store.save(ws)

    loaded = await store.load(ws.workspace_id)
    assert loaded is not None
    resumed_report = await executor.execute(loaded)
    assert resumed_report.gate_decision == GateDecision.AUTO_APPROVE
    # Completed Track 2 & 3 nodes must NOT be re-run
    assert track2.process_evidence.await_count == 2
    assert track3.parse_quote.await_count == 2


def test_all_six_procurement_traps_detected(tmp_path: Path) -> None:
    asyncio.run(_test_all_six_procurement_traps_detected(tmp_path))


async def _test_all_six_procurement_traps_detected(tmp_path: Path) -> None:
    store = CheckpointStore(base_dir=str(tmp_path))
    ws = Workspace(
        name="Trap Detection Site",
        site_evidence_files=["site_log.txt"],
        vendor_quote_files=["v1.pdf", "v2.pdf"],
    )
    Planner().decompose(ws)

    track2 = Track2SiteSpecialist()
    track2.process_evidence = AsyncMock(
        return_value=[
            SiteConstraint(category="access", description="Low bridge 3.0m", metric_value=3.0, metric_unit="m"),
            SiteConstraint(category="schedule", description="Max lead time 10 days", metric_value=10.0, metric_unit="days"),
        ]
    )
    track3 = Track3QuoteSpecialist()
    track3.parse_quote = AsyncMock(
        side_effect=[
            VendorQuote(
                vendor_name="Alpha Steel",
                source_file="v1.pdf",
                exclusions=["Excludes rigging"],
                line_items=[
                    # Triggers UNIT_MISMATCH (ton vs kg), SITE_ACCESS_CONFLICT (crane), LEAD_TIME_VIOLATION (21 > 10), HIDDEN_EXCLUSION, MATH_DISCREPANCY (2*500 != 1200)
                    QuoteLineItem(
                        description="Tower Crane",
                        quantity=2,
                        unit="ton",
                        unit_price=500,
                        total_price=1200,
                        lead_time_days=21,
                    ),
                ],
            ),
            VendorQuote(
                vendor_name="Beta Steel",
                source_file="v2.pdf",
                line_items=[
                    QuoteLineItem(
                        description="Tower Crane",
                        quantity=2000,
                        unit="kg",
                        unit_price=0.5,
                        total_price=1000,
                    ),
                    # Triggers SCOPE_GAP (missing from Alpha Steel)
                    QuoteLineItem(
                        description="Anchor Bolts",
                        quantity=100,
                        unit="ea",
                        unit_price=5,
                        total_price=500,
                    ),
                ],
            ),
        ]
    )

    executor = DagExecutor(store, track2=track2, track3=track3)
    report = await executor.execute(ws)

    detected = set(report.traps_summary.keys())
    assert TrapType.UNIT_MISMATCH.value in detected
    assert TrapType.SCOPE_GAP.value in detected
    assert TrapType.SITE_ACCESS_CONFLICT.value in detected
    assert TrapType.LEAD_TIME_VIOLATION.value in detected
    assert TrapType.HIDDEN_EXCLUSION.value in detected
    assert TrapType.MATH_DISCREPANCY.value in detected
    assert report.gate_decision == GateDecision.ESCALATE
    assert len(report.clarification_rfqs) >= 1


def test_sandbox_runner_local_fallback() -> None:
    asyncio.run(_test_sandbox_runner_local_fallback())


async def _test_sandbox_runner_local_fallback() -> None:
    runner = SandboxRunner(endpoint=None, timeout_sec=10)
    res = await runner.run_python("print(6 * 7)")
    assert res.exit_code == 0
    assert res.stdout.strip() == "42"
    assert res.mode == "local_subprocess"


def test_copilot_chat_grounded() -> None:
    asyncio.run(_test_copilot_chat_grounded())


async def _test_copilot_chat_grounded() -> None:
    ws = Workspace(name="Grounded Chat")
    copilot = CopilotChat()
    tokens = []
    async for chunk in copilot.stream_response(ws, "What is the status?"):
        if chunk["event"] == "token":
            tokens.append(chunk["data"])
    reply = "".join(tokens).strip()
    assert "Grounded Chat" in reply
    assert len(ws.chat_history) == 2
