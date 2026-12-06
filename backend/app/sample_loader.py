from __future__ import annotations

from pathlib import Path
from typing import Any

from app.harness import CheckpointStore, DagExecutor, Planner
from app.schemas import GateDecision, NodeStatus, TrapType, Workspace

SAMPLE_CONFIGS: dict[str, dict[str, Any]] = {
    "dc_mep": {
        "name": "Hyperscale DC — MEP Package",
        "subtitle": "15 BOQ Items • 3 Vendors • Day 1 → Day 3 v2",
        "project_type": "data_center_mep",
        "evidence": ["site_photo.png", "site_voice_memo.txt", "site_field_log.txt"],
        "quotes": ["Vendor_A_v1.pdf", "Vendor_B_v1.pdf", "Vendor_C_v1.xlsx", "Vendor_A_v2_revised.pdf"],
    },
    "civil_structural": {
        "name": "Commercial Tower — Civil & Structural",
        "subtitle": "5 BOQ Items • 2 Vendors • v1",
        "project_type": "civil_structural",
        "evidence": [],
        "quotes": ["Vendor_A_v1.pdf", "Vendor_B_v1.xlsx"],
    },
    "mixed_gc": {
        "name": "Mixed GC Fit-Out Package",
        "subtitle": "5 BOQ Items • 2 Vendors • v1",
        "project_type": "mixed_gc",
        "evidence": [],
        "quotes": ["Vendor_A_v1.pdf", "Vendor_B_v1.xlsx"],
    },
}


def find_samples_dir() -> Path:
    for candidate in (Path("/app/samples"), Path("samples"), Path("../samples")):
        if candidate.exists():
            return candidate
    return Path("samples")


async def get_or_seed_sample_workspace(
    sample_id: str,
    checkpoints: CheckpointStore,
    planner: Planner,
    executor: DagExecutor,
) -> Workspace | None:
    if sample_id not in SAMPLE_CONFIGS:
        return None

    existing = await checkpoints.load(sample_id)
    if existing is not None:
        return existing

    cfg = SAMPLE_CONFIGS[sample_id]
    samples_dir = find_samples_dir() / sample_id
    ws = Workspace(
        workspace_id=sample_id,
        sample_id=sample_id,
        name=cfg["name"],
        project_type=cfg["project_type"],
        site_evidence_files=[str(samples_dir / f) for f in cfg["evidence"] if (samples_dir / f).exists()],
        vendor_quote_files=[str(samples_dir / f) for f in cfg["quotes"] if (samples_dir / f).exists()],
    )
    planner.decompose(ws)
    await executor.execute(ws)
    await checkpoints.save(ws)
    return ws


def _map_status(traps: list[TrapType], gate: GateDecision | None) -> str:
    if any(t in (TrapType.MATH_DISCREPANCY, TrapType.SITE_ACCESS_CONFLICT) for t in traps):
        return "NEEDS_HUMAN_REVIEW"
    if traps:
        return "WARNING"
    if gate == GateDecision.AUTO_APPROVE:
        return "VERIFIED"
    return "NORMALIZED"


def workspace_to_ui_payload(ws: Workspace) -> dict[str, Any]:
    sample_id = ws.sample_id or (ws.workspace_id if ws.workspace_id in SAMPLE_CONFIGS else "dc_mep")
    cfg = SAMPLE_CONFIGS.get(sample_id, {})

    dag_nodes: list[dict[str, Any]] = []
    for idx, node in enumerate(ws.dag_nodes.values(), start=1):
        kind = "decompose" if idx == 1 else "branch" if node.worker_type in ("track2_site", "track3_quote") else "chain" if node.worker_type in ("leveler", "clarifier") else "merge"
        state = "completed" if node.status == NodeStatus.COMPLETED else "crashed" if node.status == NodeStatus.FAILED else "running" if node.status == NodeStatus.RUNNING else "pending"
        dag_nodes.append(
            {
                "id": node.node_id,
                "label": node.name,
                "kind": kind,
                "state": state,
                "detail": node.error or f"{node.worker_type} ({node.status.value})",
                "checkpointId": f"ckpt_{idx:02d}",
            }
        )

    bid_matrix: list[dict[str, Any]] = []
    if ws.audit_report:
        for r_idx, row in enumerate(ws.audit_report.leveled_rows, start=1):
            ranked = sorted(
                [(v, p) for v, p in row.vendor_prices.items() if p is not None],
                key=lambda x: x[1],
            )
            rank_map = {v: i + 1 for i, (v, _) in enumerate(ranked)}
            for v_name, price in row.vendor_prices.items():
                if price is None:
                    continue
                unit_p = row.vendor_normalized_unit_prices.get(v_name) or 0.0
                bid_matrix.append(
                    {
                        "id": f"{row.row_id}-{v_name}",
                        "boqCode": f"ITEM-{r_idx:02d}",
                        "description": row.scope_item,
                        "boqQty": row.normalized_unit,
                        "vendorName": v_name,
                        "rawUnitRate": f"{unit_p:,.2f} / {row.normalized_unit}",
                        "rawTotal": price,
                        "landedTotal": price,
                        "rawRank": rank_map.get(v_name, 1),
                        "landedRank": rank_map.get(v_name, 1),
                        "status": _map_status(row.traps_detected, ws.audit_report.gate_decision),
                        "reason": "; ".join(row.trap_details) if row.trap_details else "Verified in Auron backend",
                    }
                )

    citations: list[dict[str, Any]] = []
    cit_sources = ws.audit_report.citations if ws.audit_report else []
    for c_idx, cit in enumerate(cit_sources, start=1):
        citations.append(
            {
                "id": cit.citation_id,
                "vendor": cit.source_file,
                "file": cit.source_file,
                "location": cit.page_or_sheet or (f"bbox {cit.bbox}" if cit.bbox else "document"),
                "rowRef": cit.cell_ref or f"ref-{c_idx}",
                "verbatimSnippet": cit.snippet,
                "status": "VERIFIED" if cit.confidence >= 0.9 else "WARNING",
            }
        )

    site_evidence: list[dict[str, Any]] = []
    for sc in ws.site_constraints:
        src_file = sc.citations[0].source_file if sc.citations else "field_log.txt"
        src_type = sc.citations[0].source_type if sc.citations else "field_log"
        ev_type = "photo" if src_type == "photo" else "audio" if src_type == "voice" else "field_log"
        site_evidence.append(
            {
                "id": sc.constraint_id,
                "type": ev_type,
                "filename": src_file,
                "timestamp": ws.updated_at.strftime("%Y-%m-%d %H:%M"),
                "summary": sc.description,
                "extractedConstraint": f"{sc.category} ({sc.severity})",
                "impactedBoqItems": ["ALL"],
            }
        )

    if sample_id == "dc_mep":
        v1_quotes = [q for q in ws.vendor_quotes if "v1" in q.source_file.lower()]
        v2_quotes = [q for q in ws.vendor_quotes if "v2" in q.source_file.lower()]
        leveler_node = ws.dag_nodes.get("leveler")
        version_diffs = leveler_node.output_payload.get("version_diffs", []) if leveler_node else []
        runs = [
            {
                "id": f"run-{ws.workspace_id}-day1",
                "dayLabel": "Day 1",
                "title": f"Initial v1 Quotes ({len(v1_quotes)} vendors)",
                "revision": "v1",
                "timestamp": ws.created_at.strftime("%Y-%m-%d %H:%M"),
                "status": "completed",
                "quotes": [q.source_file for q in v1_quotes],
            },
            {
                "id": f"run-{ws.workspace_id}-day2",
                "dayLabel": "Day 2",
                "title": f"Site Constraints Ingested ({len(ws.site_constraints)} constraints)",
                "revision": "v1+site",
                "timestamp": ws.updated_at.strftime("%Y-%m-%d %H:%M"),
                "status": "completed",
                "constraintsCount": len(ws.site_constraints),
            },
            {
                "id": f"run-{ws.workspace_id}-day3",
                "dayLabel": "Day 3",
                "title": f"Revised Quote ({', '.join(q.source_file for q in v2_quotes) or 'Vendor_A_v2_revised.pdf'}) & v1->v2 Delta ({len(version_diffs)} changes)",
                "revision": "v2",
                "timestamp": ws.updated_at.strftime("%Y-%m-%d %H:%M"),
                "status": "completed" if ws.audit_report else "checkpointed",
                "versionDiffs": version_diffs,
            },
        ]
    else:
        runs = [
            {
                "id": f"run-{ws.workspace_id}-latest",
                "dayLabel": "Live Run",
                "title": f"{ws.name} ({len(ws.vendor_quotes)} quotes, {len(ws.site_constraints)} site constraints)",
                "revision": "v1",
                "timestamp": ws.updated_at.strftime("%Y-%m-%d %H:%M"),
                "status": "completed" if ws.audit_report else "checkpointed",
            }
        ]

    chat_history = [
        {
            "id": m.message_id,
            "role": m.role,
            "content": m.content,
            "timestamp": m.created_at.strftime("%H:%M"),
        }
        for m in ws.chat_history
        if m.role in ("user", "assistant")
    ]

    return {
        "id": ws.workspace_id,
        "sampleId": sample_id,
        "name": ws.name,
        "subtitle": cfg.get("subtitle", ws.project_type),
        "runs": runs,
        "dagNodes": dag_nodes,
        "bidMatrix": bid_matrix,
        "citations": citations,
        "siteEvidence": site_evidence,
        "telemetry": ws.telemetry_logs,
        "chatHistory": chat_history,
    }
