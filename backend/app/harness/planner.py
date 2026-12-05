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

