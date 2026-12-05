from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from app.schemas import (
    AuditReport,
    Citation,
    GateDecision,
    LeveledRow,
    NodeStatus,
    PlanDAGNode,
    SiteConstraint,
    TrapType,
    VendorQuote,
    Workspace,
)
from app.specialists import Track2SiteSpecialist, Track3QuoteSpecialist

from .checkpoint import CheckpointStore

ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]


class DagExecutor:
    """Executes PlanDAGNode graphs with parallel branching, 6-trap bid leveling,
    confidence/escalation gates, and checkpoint-based crash recovery.
    """

    def __init__(
        self,
        checkpoint_store: CheckpointStore,
        track2: Optional[Track2SiteSpecialist] = None,
        track3: Optional[Track3QuoteSpecialist] = None,
    ) -> None:
        self.checkpoints = checkpoint_store
        self.track2 = track2 or Track2SiteSpecialist()
        self.track3 = track3 or Track3QuoteSpecialist()

    async def execute(
        self,
        workspace: Workspace,
        on_progress: Optional[ProgressCallback] = None,
    ) -> AuditReport:
        nodes = workspace.dag_nodes
        if not nodes:
            raise ValueError("Workspace has no DAG nodes. Run Planner.decompose first.")

        while True:
            ready = [
                n
                for n in nodes.values()
                if n.status == NodeStatus.PENDING
                and all(nodes[dep].status == NodeStatus.COMPLETED for dep in n.depends_on)
            ]
            if not ready:
                break

            await asyncio.gather(*(self._run_node(workspace, node, on_progress) for node in ready))
            workspace.updated_at = datetime.now(timezone.utc)
            await self.checkpoints.save(workspace)

        if workspace.audit_report is None:
            raise RuntimeError("DAG finished without producing an AuditReport.")
        return workspace.audit_report

    async def _run_node(
        self,
        workspace: Workspace,
        node: PlanDAGNode,
        on_progress: Optional[ProgressCallback],
    ) -> None:
        if node.status == NodeStatus.COMPLETED:
            return

        node.status = NodeStatus.RUNNING
        node.started_at = datetime.now(timezone.utc)
        if on_progress:
            await on_progress({"event": "node_started", "node_id": node.node_id, "name": node.name})

        try:
            if node.worker_type == "track2_site":
                constraints = await self.track2.process_evidence(node.input_payload["file_path"])
                workspace.site_constraints.extend(constraints)
                node.output_payload = {"constraints_count": len(constraints)}

            elif node.worker_type == "track3_quote":
                quote = await self.track3.parse_quote(node.input_payload["file_path"])
                workspace.vendor_quotes.append(quote)
                node.output_payload = {"vendor_name": quote.vendor_name, "items": len(quote.line_items)}

            elif node.worker_type == "leveler":
                leveled = self._level_and_detect_traps(workspace.site_constraints, workspace.vendor_quotes)
                node.output_payload = {"leveled_rows": [r.model_dump(mode="json") for r in leveled]}

            elif node.worker_type == "clarifier":
                leveled_dicts = workspace.dag_nodes["leveler"].output_payload.get("leveled_rows", [])
                leveled_rows = [LeveledRow.model_validate(d) for d in leveled_dicts]
                rfqs = self._build_clarifications(leveled_rows, workspace.vendor_quotes)
                node.output_payload = {"rfqs": rfqs}

            elif node.worker_type == "auditor":
                leveled_dicts = workspace.dag_nodes["leveler"].output_payload.get("leveled_rows", [])
                leveled_rows = [LeveledRow.model_validate(d) for d in leveled_dicts]
                rfqs = workspace.dag_nodes["clarifier"].output_payload.get("rfqs", [])
                report = self._build_audit_report(workspace, leveled_rows, rfqs)
                workspace.audit_report = report
                node.output_payload = {"report_id": report.report_id, "gate": report.gate_decision.value}

            node.status = NodeStatus.COMPLETED
            node.completed_at = datetime.now(timezone.utc)
            if on_progress:
                await on_progress({"event": "node_completed", "node_id": node.node_id, "name": node.name})

        except Exception as exc:
            node.status = NodeStatus.FAILED
            node.error = str(exc)
            node.completed_at = datetime.now(timezone.utc)
            if on_progress:
                await on_progress({"event": "node_failed", "node_id": node.node_id, "error": str(exc)})
            raise

    def _level_and_detect_traps(
        self,
        constraints: list[SiteConstraint],
        quotes: list[VendorQuote],
    ) -> list[LeveledRow]:
        by_scope: dict[str, list[tuple[VendorQuote, Any]]] = defaultdict(list)
        all_vendors = [q.vendor_name for q in quotes]

        for q in quotes:
            for item in q.line_items:
                key = item.description.strip().lower()
                by_scope[key].append((q, item))

        max_lead_days = min(
            (c.metric_value for c in constraints if c.category == "schedule" and c.metric_unit == "days" and c.metric_value is not None),
            default=None,
        )
        has_access_constraint = any(c.category == "access" for c in constraints)

        rows: list[LeveledRow] = []
        for scope_key, entries in by_scope.items():
            units = {item.unit.lower() for _, item in entries}
            traps: list[TrapType] = []
            details: list[str] = []
            vendor_prices: dict[str, Optional[float]] = {v: None for v in all_vendors}
            vendor_unit_prices: dict[str, Optional[float]] = {v: None for v in all_vendors}
            citations: list[Citation] = []

            if len(units) > 1:
                traps.append(TrapType.UNIT_MISMATCH)
                details.append(f"Mixed units across vendors: {sorted(units)}")

            present_vendors = {q.vendor_name for q, _ in entries}
            missing_vendors = [v for v in all_vendors if v not in present_vendors]
            if missing_vendors and len(all_vendors) > 1:
                traps.append(TrapType.SCOPE_GAP)
                details.append(f"Missing from vendors: {missing_vendors}")

            for q, item in entries:
                vendor_prices[q.vendor_name] = item.total_price
                vendor_unit_prices[q.vendor_name] = item.unit_price
                if item.citation:
                    citations.append(item.citation)

                # Math discrepancy check
                expected = round(item.quantity * item.unit_price, 2)
                if abs(expected - round(item.total_price, 2)) > 0.01:
                    if TrapType.MATH_DISCREPANCY not in traps:
                        traps.append(TrapType.MATH_DISCREPANCY)
                    details.append(f"{q.vendor_name}: {item.quantity}*{item.unit_price}={expected} != {item.total_price}")

                # Lead time violation
                if max_lead_days is not None and item.lead_time_days is not None and item.lead_time_days > max_lead_days:
                    if TrapType.LEAD_TIME_VIOLATION not in traps:
                        traps.append(TrapType.LEAD_TIME_VIOLATION)
                    details.append(f"{q.vendor_name} lead time {item.lead_time_days}d > {max_lead_days}d")

                # Hidden exclusions
                if item.exclusions or q.exclusions:
                    if TrapType.HIDDEN_EXCLUSION not in traps:
                        traps.append(TrapType.HIDDEN_EXCLUSION)
                    excl = item.exclusions or q.exclusions
                    details.append(f"{q.vendor_name} exclusions: {excl}")

                # Site access conflict
                if has_access_constraint and any(kw in item.description.lower() for kw in ("crane", "truck", "oversize", "modular")):
                    if TrapType.SITE_ACCESS_CONFLICT not in traps:
                        traps.append(TrapType.SITE_ACCESS_CONFLICT)
                    details.append(f"{q.vendor_name} '{item.description}' may conflict with site access constraint")

            valid_prices = {v: p for v, p in vendor_prices.items() if p is not None}
            recommended = min(valid_prices, key=valid_prices.get) if valid_prices else None

            rows.append(
                LeveledRow(
                    scope_item=entries[0][1].description,
                    normalized_unit=entries[0][1].unit,
                    vendor_prices=vendor_prices,
                    vendor_normalized_unit_prices=vendor_unit_prices,
                    traps_detected=traps,
                    trap_details=details,
                    recommended_vendor=recommended,
                    citations=citations,
                )
            )
        return rows

    def _build_clarifications(
        self, leveled_rows: list[LeveledRow], quotes: list[VendorQuote]
    ) -> list[dict[str, Any]]:
        vendor_issues: dict[str, list[str]] = defaultdict(list)
        vendor_cits: dict[str, list[Citation]] = defaultdict(list)

        for row in leveled_rows:
            if not row.traps_detected:
                continue
            for q in quotes:
                if row.vendor_prices.get(q.vendor_name) is None or row.trap_details:
                    vendor_issues[q.vendor_name].extend(row.trap_details)
                    vendor_cits[q.vendor_name].extend(row.citations)

        rfqs: list[dict[str, Any]] = []
        for vendor, issues in vendor_issues.items():
            unique_issues = list(dict.fromkeys(issues))
            rfqs.append(self.track3.draft_clarification_rfq(vendor, unique_issues, vendor_cits[vendor]))
        return rfqs

    def _build_audit_report(
        self,
        workspace: Workspace,
        leveled_rows: list[LeveledRow],
        rfqs: list[dict[str, Any]],
    ) -> AuditReport:
        trap_counts: dict[str, int] = defaultdict(int)
        all_citations: list[Citation] = []
        for c in workspace.site_constraints:
            all_citations.extend(c.citations)
        for q in workspace.vendor_quotes:
            all_citations.extend(q.citations)
        for r in leveled_rows:
            for t in r.traps_detected:
                trap_counts[t.value] += 1

        total_traps = sum(trap_counts.values())
        confidence = max(0.3, round(1.0 - 0.1 * total_traps, 2))
        reasons: list[str] = []

        if total_traps >= 3 or confidence < 0.6:
            gate = GateDecision.ESCALATE
            reasons.append(f"High trap count ({total_traps}) requires executive escalation.")
        elif total_traps > 0:
            gate = GateDecision.HUMAN_REVIEW
            reasons.append(f"{total_traps} procurement trap(s) detected; human review required.")
        else:
            gate = GateDecision.AUTO_APPROVE
            reasons.append("No procurement traps detected; all quotes leveled cleanly.")

        return AuditReport(
            workspace_id=workspace.workspace_id,
            summary=f"Leveled {len(leveled_rows)} scope items across {len(workspace.vendor_quotes)} vendor(s) with {total_traps} trap(s) detected.",
            confidence_score=confidence,
            gate_decision=gate,
            gate_reasons=reasons,
            site_constraints=workspace.site_constraints,
            vendor_quotes=workspace.vendor_quotes,
            leveled_rows=leveled_rows,
            traps_summary=dict(trap_counts),
            clarification_rfqs=rfqs,
            citations=all_citations[:30],
        )

