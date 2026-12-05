from __future__ import annotations

from typing import AsyncIterator

from app.schemas import ChatMessage, Citation, Workspace


class CopilotChat:
    """Grounded SSE token-streaming chat grounded strictly in workspace citations & memory."""

    async def stream_response(
        self, workspace: Workspace, user_message: str
    ) -> AsyncIterator[dict[str, str]]:
        workspace.chat_history.append(
            ChatMessage(workspace_id=workspace.workspace_id, role="user", content=user_message)
        )

        citations: list[Citation] = []
        for c in workspace.site_constraints:
            citations.extend(c.citations)
        for q in workspace.vendor_quotes:
            citations.extend(q.citations)

        if workspace.audit_report is None:
            reply = (
                f"Workspace '{workspace.name}' has {len(workspace.site_constraints)} site constraint(s) "
                f"and {len(workspace.vendor_quotes)} vendor quote(s), but no AuditReport yet. "
                "Run the agent plan to level bids and detect procurement traps."
            )
        else:
            rep = workspace.audit_report
            cit_refs = ", ".join(f"[{c.source_file}:{c.page_or_sheet or c.cell_ref or 'ref'}]" for c in citations[:4])
            reply = (
                f"Audit summary ({rep.gate_decision.value}, confidence={rep.confidence_score}): "
                f"{rep.summary} Traps: {rep.traps_summary or 'none'}. "
                f"Grounded in: {cit_refs or 'workspace memory'}."
            )

        workspace.chat_history.append(
            ChatMessage(
                workspace_id=workspace.workspace_id,
                role="assistant",
                content=reply,
                citations=citations[:5],
            )
        )

        for token in reply.split(" "):
            yield {"event": "token", "data": token + " "}
        yield {"event": "done", "data": "[DONE]"}

