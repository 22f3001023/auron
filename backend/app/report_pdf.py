from __future__ import annotations

import pymupdf as fitz  # PyMuPDF

from app.schemas import Workspace


def generate_audit_pdf(workspace: Workspace) -> bytes:
    """Render the workspace AuditReport into a clean, downloadable PDF via PyMuPDF."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)  # US Letter
    margin_x = 48
    y = 52
    line_height = 15

    def write_line(text: str, fontsize: int = 10, bold: bool = False, color: tuple[float, float, float] = (0.1, 0.1, 0.12)) -> None:
        nonlocal page, y
        if y > 740:
            page = doc.new_page(width=612, height=792)
            y = 52
        fontname = "helv" if not bold else "hebo"
        page.insert_text((margin_x, y), text, fontsize=fontsize, fontname=fontname, color=color)
        y += max(line_height, fontsize + 5)

    write_line(f"Auron Audit Report — {workspace.name}", fontsize=16, bold=True, color=(0.08, 0.2, 0.45))
    write_line(f"Workspace ID: {workspace.workspace_id} | Project Type: {workspace.project_type}", fontsize=9, color=(0.4, 0.4, 0.45))
    y += 8

    rep = workspace.audit_report
    if rep is None:
        write_line("No AuditReport has been generated for this workspace yet.", fontsize=11)
        pdf_bytes = doc.tobytes()
        doc.close()
        return pdf_bytes

    # Gate Decision & Summary
    write_line("1. Gate Decision & Summary", fontsize=12, bold=True, color=(0.08, 0.2, 0.45))
    write_line(f"Gate Decision: {rep.gate_decision.value}   |   Confidence Score: {rep.confidence_score:.2f}", fontsize=10, bold=True)
    for chunk_start in range(0, len(rep.summary), 90):
        write_line(rep.summary[chunk_start : chunk_start + 90], fontsize=10)
    y += 8

    # Traps Summary
    write_line("2. Procurement Traps Detected", fontsize=12, bold=True, color=(0.08, 0.2, 0.45))
    if rep.traps_summary:
        for trap_name, count in rep.traps_summary.items():
            write_line(f"- {trap_name}: {count} occurrence(s)", fontsize=10)
    else:
        write_line("- None detected.", fontsize=10)
    y += 8

    # Leveled Bid Matrix
    write_line("3. Leveled Bid Matrix", fontsize=12, bold=True, color=(0.08, 0.2, 0.45))
    if rep.leveled_rows:
        for row in rep.leveled_rows:
            prices_str = (
                ", ".join(
                    f"{v}: {p:,.2f}" if p is not None else f"{v}: N/A"
                    for v, p in row.vendor_prices.items()
                )
                or "N/A"
            )
            traps_str = ", ".join(t.value for t in row.traps_detected) or "none"
            write_line(f"* {row.scope_item} (Rec: {row.recommended_vendor or 'N/A'})", fontsize=10, bold=True)
            write_line(f"  Prices: {prices_str} | Traps: {traps_str}", fontsize=9, color=(0.25, 0.25, 0.3))
    else:
        write_line("- No leveled bid rows available.", fontsize=10)
    y += 8

    # Clarification RFQs
    write_line("4. Clarification RFQs", fontsize=12, bold=True, color=(0.08, 0.2, 0.45))
    if rep.clarification_rfqs:
        for rfq in rep.clarification_rfqs:
            if isinstance(rfq, dict):
                v_name = rfq.get("vendor_name", "Vendor")
                subj = rfq.get("subject", "Clarification RFQ")
                prio = rfq.get("priority", "normal")
                questions = rfq.get("questions") or [
                    line.lstrip("- ").strip()
                    for line in str(rfq.get("body", "")).splitlines()
                    if line.strip().startswith("- ")
                ]
            else:
                v_name = getattr(rfq, "vendor_name", "Vendor")
                subj = getattr(rfq, "subject", "Clarification RFQ")
                prio = getattr(rfq, "priority", "normal")
                questions = getattr(rfq, "questions", [])
            write_line(f"* [{v_name}] {subj} (Priority: {prio})", fontsize=10, bold=True)
            for q in questions[:4]:
                write_line(f"  - {str(q)[:95]}", fontsize=9)
    else:
        write_line("- No clarification RFQs required.", fontsize=10)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
