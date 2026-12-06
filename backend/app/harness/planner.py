from __future__ import annotations

from app.schemas import NodeStatus, PlanDAGNode, Workspace


class Planner:
    """Decomposes a Workspace into a parallel-branching PlanDAGNode graph."""

    def decompose(self, workspace: Workspace) -> dict[str, PlanDAGNode]:
        nodes: dict[str, PlanDAGNode] = {}
        track_node_ids: list[str] = []

        for idx, ev_file in enumerate(workspace.site_evidence_files):
            nid = f"track2_site_{idx}"
            nodes[nid] = PlanDAGNode(
                node_id=nid,
                name=f"Site Evidence ({ev_file})",
                worker_type="track2_site",
                depends_on=[],
                status=NodeStatus.PENDING,
                input_payload={"file_path": ev_file},
            )
            track_node_ids.append(nid)

        for idx, q_file in enumerate(workspace.vendor_quote_files):
            nid = f"track3_quote_{idx}"
            nodes[nid] = PlanDAGNode(
                node_id=nid,
                name=f"Vendor Quote ({q_file})",
                worker_type="track3_quote",
                depends_on=[],
                status=NodeStatus.PENDING,
                input_payload={"file_path": q_file},
            )
            track_node_ids.append(nid)

        nodes["leveler"] = PlanDAGNode(
            node_id="leveler",
            name="Bid Leveling & 6-Trap Detection",
            worker_type="leveler",
            depends_on=list(track_node_ids),
            status=NodeStatus.PENDING,
        )
        nodes["clarifier"] = PlanDAGNode(
            node_id="clarifier",
            name="Clarification RFQ Drafter",
            worker_type="clarifier",
            depends_on=["leveler"],
            status=NodeStatus.PENDING,
        )
        nodes["auditor"] = PlanDAGNode(
            node_id="auditor",
            name="AuditReport & Confidence Gate",
            worker_type="auditor",
            depends_on=["clarifier"],
            status=NodeStatus.PENDING,
        )

        workspace.dag_nodes = nodes
        return nodes

    def decompose_goal(self, workspace: Workspace, goal_text: str) -> dict[str, PlanDAGNode]:
        """Track 1 plain-English dynamic DAG generation from a user goal."""
        lower = goal_text.lower()
        nodes: dict[str, PlanDAGNode] = {}
        upstream_ids: list[str] = []

        include_site = any(
            k in lower
            for k in ("site", "safety", "crane", "gate", "readiness", "evidence", "field", "photo", "voice")
        )
        include_quotes = any(
            k in lower
            for k in ("bid", "quote", "vendor", "level", "price", "cost", "rfq", "procurement", "audit")
        )
        if not include_site and not include_quotes:
            include_site = True
            include_quotes = True

        nodes["goal_intake"] = PlanDAGNode(
            node_id="goal_intake",
            name=f"Goal Scope: {goal_text[:48]}",
            worker_type="track1_goal",
            depends_on=[],
            status=NodeStatus.PENDING,
            input_payload={"goal_text": goal_text},
        )
        upstream_ids.append("goal_intake")

        if include_site:
            if workspace.site_evidence_files:
                for idx, ev_file in enumerate(workspace.site_evidence_files):
                    nid = f"track2_site_{idx}"
                    nodes[nid] = PlanDAGNode(
                        node_id=nid,
                        name=f"Site Evidence ({ev_file})",
                        worker_type="track2_site",
                        depends_on=["goal_intake"],
                        status=NodeStatus.PENDING,
                        input_payload={"file_path": ev_file, "goal_text": goal_text},
                    )
                    upstream_ids.append(nid)
            else:
                nodes["track2_site_0"] = PlanDAGNode(
                    node_id="track2_site_0",
                    name="Site Safety & Readiness Check",
                    worker_type="track2_site",
                    depends_on=["goal_intake"],
                    status=NodeStatus.PENDING,
                    input_payload={"file_path": "", "goal_text": goal_text},
                )
                upstream_ids.append("track2_site_0")

        if include_quotes:
            for idx, q_file in enumerate(workspace.vendor_quote_files):
                nid = f"track3_quote_{idx}"
                nodes[nid] = PlanDAGNode(
                    node_id=nid,
                    name=f"Vendor Quote ({q_file})",
                    worker_type="track3_quote",
                    depends_on=["goal_intake"],
                    status=NodeStatus.PENDING,
                    input_payload={"file_path": q_file, "goal_text": goal_text},
                )
                upstream_ids.append(nid)

        nodes["leveler"] = PlanDAGNode(
            node_id="leveler",
            name="Bid Leveling & 6-Trap Detection",
            worker_type="leveler",
            depends_on=list(upstream_ids),
            status=NodeStatus.PENDING,
            input_payload={"goal_text": goal_text},
        )
        nodes["clarifier"] = PlanDAGNode(
            node_id="clarifier",
            name="Clarification RFQ Drafter",
            worker_type="clarifier",
            depends_on=["leveler"],
            status=NodeStatus.PENDING,
        )
        nodes["auditor"] = PlanDAGNode(
            node_id="auditor",
            name="AuditReport & Confidence Gate",
            worker_type="auditor",
            depends_on=["clarifier"],
            status=NodeStatus.PENDING,
            input_payload={"goal_text": goal_text},
        )

        workspace.dag_nodes = nodes
        return nodes

