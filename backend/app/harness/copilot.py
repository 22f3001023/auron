from __future__ import annotations

import asyncio
import json
import os
import re
import time
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Optional

from app.agents.capabilities import execute_mapped_capabilities
from app.agents.registry import AgentRegistry
from app.knowledge.retriever import retrieve_chunks
from app.knowledge.store import KnowledgeBaseStore
from app.portkey_client import build_portkey_client
from app.schemas import ChatMessage, Citation, TokenUsage, VerticalAgent, Workspace


class OrchestratorChat:
    """Grounded SSE token-streaming Orchestrator powered by Portkey and workspace memory."""

    def __init__(self, portkey_client: Optional[Any] = None) -> None:
        self.client = portkey_client or build_portkey_client()

    def _build_grounding_context(self, workspace: Workspace) -> str:
        lines = [
            f"Workspace: {workspace.name} (id={workspace.workspace_id}, project_type={workspace.project_type})",
            f"Site evidence files: {workspace.site_evidence_files}",
            f"Vendor quote files: {workspace.vendor_quote_files}",
        ]
        if workspace.site_constraints:
            lines.append("Site constraints:")
            for c in workspace.site_constraints[:10]:
                lines.append(f"- [{c.category}/{c.severity}] {c.description}")
        if workspace.vendor_quotes:
            lines.append("Vendor quotes:")
            for q in workspace.vendor_quotes[:10]:
                lines.append(
                    f"- {q.vendor_name} ({q.source_file}): {len(q.line_items)} items, total={q.total_amount} {q.currency}"
                )
        if workspace.audit_report:
            rep = workspace.audit_report
            lines.append(
                f"AuditReport: gate={rep.gate_decision.value}, confidence={rep.confidence_score}, "
                f"summary={rep.summary}, traps={rep.traps_summary}"
            )
            for row in rep.leveled_rows[:12]:
                lines.append(
                    f"  * {row.scope_item}: prices={row.vendor_prices}, traps={[t.value for t in row.traps_detected]}, rec={row.recommended_vendor}"
                )
        return "\n".join(lines)

    def _build_grounded_fallback(
        self, workspace: Workspace, user_message: str, citations: list[Citation]
    ) -> str:
        if workspace.audit_report is None and not workspace.site_constraints:
            return (
                f"**{workspace.name}**\n\n"
                f"- **Site constraints:** {len(workspace.site_constraints)}\n"
                f"- **Vendor quotes:** {len(workspace.vendor_quotes)}\n"
                "- **Status:** No `AuditReport` yet. Run the agent plan to level bids and detect procurement traps."
            )

        lower = user_message.lower()
        rep = workspace.audit_report

        # 1. Unknown vendor / PO check: never fabricate missing evidence
        po_match = re.search(r"\bpo[-\s#]*\d+\b", lower)
        if po_match:
            po_ref = po_match.group(0).upper()
            known_text = " ".join(
                [q.source_file + " " + q.vendor_name for q in workspace.vendor_quotes]
                + workspace.site_evidence_files
            ).lower()
            if po_ref.lower() not in known_text:
                return (
                    f"**Missing Evidence — {workspace.name}**\n\n"
                    f"- No evidence or quote found for `{po_ref}` in the current workspace.\n"
                    f"- Loaded vendor quotes: {', '.join(q.vendor_name for q in workspace.vendor_quotes) or 'none'}."
                )

        if any(k in lower for k in ("award", "approve", "sign off", "winner", "select vendor")):
            if rep is None:
                return f"Workspace **{workspace.name}** has no `AuditReport` yet; cannot advise on award."
            gate = rep.gate_decision.value
            if gate in ("HUMAN_REVIEW", "ESCALATE"):
                traps_str = ", ".join(f"`{k}`: {v}" for k, v in rep.traps_summary.items()) or "none"
                return (
                    f"**Award Hold ({gate}) — {workspace.name}**\n\n"
                    f"- **Gate Decision:** `{gate}` (confidence `{rep.confidence_score}`)\n"
                    f"- **Award Advice:** Do **not** issue an unconditional award. Resolve open traps/clarifications first.\n"
                    f"- **Traps Detected:** {traps_str}\n"
                    f"- **Clarification RFQs:** {len(rep.clarification_rfqs)} pending."
                )

        if any(k in lower for k in ("site", "constraint", "evidence", "photo", "voice", "track 2")):
            items = [
                f"- **[{c.category.upper()} / {c.severity}]** {c.description}"
                for c in workspace.site_constraints[:6]
            ]
            body = "\n".join(items) if items else "- No site constraints extracted yet."
            return (
                f"**Track 2 Site Constraints — {workspace.name}**\n\n"
                f"{body}\n\n"
                f"*Grounded in {len(workspace.site_constraints)} extracted constraint(s).*"
            )

        if any(k in lower for k in ("rank", "flip", "delta", "v1", "v2", "level", "vendor", "price", "bid")):
            quote_lines = [
                f"- **{q.vendor_name}** (`{q.source_file}`): {len(q.line_items)} line item(s), total `{q.total_amount:,.2f} {q.currency}`"
                for q in workspace.vendor_quotes[:6]
            ]
            top_rows = []
            if rep:
                for row in rep.leveled_rows[:6]:
                    traps = ", ".join(t.value for t in row.traps_detected) or "none"
                    top_rows.append(
                        f"- **{row.scope_item}**: prices={row.vendor_prices}, recommended `{row.recommended_vendor or 'N/A'}` (traps: `{traps}`)"
                    )
            gate_note = (
                f"\n\n**Gate:** `{rep.gate_decision.value}` (confidence `{rep.confidence_score}`)"
                if rep
                else ""
            )
            return (
                f"**Bid Leveling, Rank-Flip & Delta Analysis — {workspace.name}**\n\n"
                + ("\n".join(quote_lines) if quote_lines else "- No vendor quotes loaded.")
                + ("\n\n**Key Leveled Items:**\n" + "\n".join(top_rows) if top_rows else "")
                + gate_note
            )

        if rep is None:
            return f"Workspace **{workspace.name}** is ready; run the DAG to generate an AuditReport."

        traps_str = ", ".join(f"`{k}`: {v}" for k, v in rep.traps_summary.items()) or "none"
        cit_refs = ", ".join(
            f"`{c.source_file}:{c.page_or_sheet or c.cell_ref or 'ref'}`"
            for c in citations[:4]
        )
        return (
            f"**Audit Summary — {workspace.name}**\n\n"
            f"- **Gate Decision:** `{rep.gate_decision.value}` (confidence `{rep.confidence_score}`)\n"
            f"- **Scope:** {rep.summary}\n"
            f"- **Traps Detected:** {traps_str}\n"
            f"- **Grounded In:** {cit_refs or 'workspace memory'}"
        )

    def _build_token_usage(
        self,
        prompt_text: str,
        completion_text: str,
        model_name: str,
        raw_usage: Optional[Any] = None,
    ) -> TokenUsage:
        if raw_usage is not None:
            p = int(getattr(raw_usage, "prompt_tokens", 0) or 0)
            c = int(getattr(raw_usage, "completion_tokens", 0) or 0)
            t = int(getattr(raw_usage, "total_tokens", p + c) or (p + c))
            if t > 0:
                return TokenUsage(
                    prompt_tokens=p,
                    completion_tokens=c,
                    total_tokens=t,
                    prompt_k=round(p / 1000, 2),
                    completion_k=round(c / 1000, 2),
                    total_k=round(t / 1000, 2),
                    estimated=False,
                    model=model_name,
                )

        p = max(1, len(prompt_text) // 4)
        c = max(1, len(completion_text) // 4)
        t = p + c
        return TokenUsage(
            prompt_tokens=p,
            completion_tokens=c,
            total_tokens=t,
            prompt_k=round(p / 1000, 2),
            completion_k=round(c / 1000, 2),
            total_k=round(t / 1000, 2),
            estimated=True,
            model=model_name,
        )

    async def _resolve_agent(
        self,
        workspace: Workspace,
        user_message: str,
        agent_id: Optional[str],
        agent_registry: Optional[AgentRegistry],
    ) -> Optional[VerticalAgent]:
        if agent_registry is None:
            return None
        mention = re.search(r"@([a-zA-Z0-9_-]+)", user_message)
        if mention:
            by_slug = await agent_registry.get_by_slug(mention.group(1))
            if by_slug is not None:
                return by_slug
        target_id = agent_id or workspace.default_agent_id
        if target_id:
            return await agent_registry.get_by_id(target_id)
        return None

    async def stream_response(
        self,
        workspace: Workspace,
        user_message: str,
        agent_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        kb_store: Optional[KnowledgeBaseStore] = None,
        agent_registry: Optional[AgentRegistry] = None,
    ) -> AsyncIterator[dict[str, str]]:
        active_thread_id = thread_id or workspace.active_thread_id
        agent = await self._resolve_agent(workspace, user_message, agent_id, agent_registry)

        user_msg = ChatMessage(
            workspace_id=workspace.workspace_id,
            role="user",
            content=user_message,
            agent_id=agent.agent_id if agent else None,
            agent_name=agent.name if agent else None,
            thread_id=active_thread_id,
        )
        workspace.chat_history.append(user_msg)
        if active_thread_id:
            for thr in workspace.threads:
                if thr.thread_id == active_thread_id:
                    thr.messages.append(user_msg)
                    break

        citations: list[Citation] = []
        for c in workspace.site_constraints:
            citations.extend(c.citations)
        for q in workspace.vendor_quotes:
            citations.extend(q.citations)

        cap_context = ""
        if agent is not None:
            cap_context, cap_citations = await execute_mapped_capabilities(
                agent, workspace, user_message, kb_store=kb_store
            )
            citations.extend(cap_citations)

        kb_context = ""
        if kb_store is not None and workspace.knowledge_base_ids and not cap_context:
            chunks = await retrieve_chunks(user_message, workspace.knowledge_base_ids, kb_store, top_k=5)
            if chunks:
                kb_lines = ["[Project Knowledge Base Context]"]
                for ch in chunks:
                    kb_lines.append(f"- ({ch.source_file}#{ch.chunk_index}): {ch.content}")
                    citations.append(
                        Citation(
                            source_file=ch.source_file,
                            source_type="kb",
                            snippet=ch.content[:220],
                            confidence=0.9,
                        )
                    )
                kb_context = "\n".join(kb_lines)

        reply = ""
        raw_usage: Optional[Any] = None
        model_name = (
            (agent.model if agent and agent.model else None)
            or os.getenv("PORTKEY_MODEL", "@vertexai-aifoundry-global-001/gemini-4-hydrogen")
        )
        t0 = time.perf_counter()

        context = self._build_grounding_context(workspace)
        system_parts = [
            "You are Auron Orchestrator, a construction procurement & site-intelligence AI agent. "
            "Answer strictly using the grounded workspace context below. "
            "Never fabricate vendors, PO numbers, or prices: if evidence is missing, explicitly state that it is missing. "
            "If gate_decision is HUMAN_REVIEW or ESCALATE, do not recommend unconditional award. "
            "Use clean Markdown bullet points, cite source files and specific numbers when available, and be concise.",
        ]
        if workspace.instructions.strip():
            system_parts.append(f"Project Instructions:\n{workspace.instructions.strip()}")
        if agent is not None and agent.system_prompt.strip():
            system_parts.append(f"Agent Persona (@{agent.slug} — {agent.name}):\n{agent.system_prompt.strip()}")
        if cap_context:
            system_parts.append(cap_context)
        if kb_context:
            system_parts.append(kb_context)
        system_parts.append(context)
        system_prompt = "\n\n".join(system_parts)

        if self.client is not None:
            history_msgs = [
                {"role": m.role, "content": m.content}
                for m in workspace.chat_history[-8:-1]
                if m.role in ("user", "assistant")
            ]
            messages = [
                {"role": "system", "content": system_prompt},
                *history_msgs,
                {"role": "user", "content": user_message},
            ]
            try:
                resp = await asyncio.to_thread(
                    self.client.chat.completions.create,
                    model=model_name,
                    messages=messages,
                )
                reply = (resp.choices[0].message.content or "").strip()
                raw_usage = getattr(resp, "usage", None)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                workspace.telemetry_logs.insert(
                    0,
                    {
                        "id": f"tel-{int(time.time() * 1000)}",
                        "source": "Portkey",
                        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                        "level": "info",
                        "message": f"Orchestrator completion via Portkey ({model_name})",
                        "latencyMs": latency_ms,
                        "model": model_name,
                    },
                )
            except Exception as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                workspace.telemetry_logs.insert(
                    0,
                    {
                        "id": f"tel-{int(time.time() * 1000)}",
                        "source": "Portkey",
                        "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                        "level": "warn",
                        "message": f"Portkey call failed ({type(exc).__name__}); used grounded fallback",
                        "latencyMs": latency_ms,
                        "model": model_name,
                    },
                )
                reply = ""

        if not reply:
            fallback_parts: list[str] = []
            if agent is not None:
                fallback_parts.append(f"**@{agent.slug} ({agent.name})**")
            if cap_context:
                fallback_parts.append(cap_context)
            elif kb_context:
                fallback_parts.append(kb_context)
            fallback_parts.append(self._build_grounded_fallback(workspace, user_message, citations))
            reply = "\n\n".join(fallback_parts)

        usage = self._build_token_usage(
            prompt_text=system_prompt + "\n" + user_message,
            completion_text=reply,
            model_name=model_name,
            raw_usage=raw_usage,
        )

        assistant_msg = ChatMessage(
            workspace_id=workspace.workspace_id,
            role="assistant",
            content=reply,
            citations=citations[:5],
            usage=usage,
            agent_id=agent.agent_id if agent else None,
            agent_name=agent.name if agent else None,
            thread_id=active_thread_id,
        )
        workspace.chat_history.append(assistant_msg)
        if active_thread_id:
            for thr in workspace.threads:
                if thr.thread_id == active_thread_id:
                    thr.messages.append(assistant_msg)
                    break

        for token in re.split(r"(\s+)", reply):
            if token:
                yield {"event": "token", "data": json.dumps({"token": token})}
        yield {"event": "usage", "data": json.dumps(usage.model_dump())}
        yield {"event": "done", "data": "[DONE]"}


# Backwards-compatible alias
CopilotChat = OrchestratorChat
