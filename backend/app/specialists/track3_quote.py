from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from app.portkey_client import build_portkey_client
from app.schemas import Citation, QuoteLineItem, VendorQuote


class Track3QuoteSpecialist:
    """Track 3 Specialist: Coordinate-preserving PDF/Excel parser + Portkey Structured Outputs
    + Clarification RFQ drafter.
    """

    def __init__(self, portkey_client: Optional[Any] = None) -> None:
        self.client = portkey_client or build_portkey_client()

    async def parse_quote(self, file_path: str, vendor_name: Optional[str] = None) -> VendorQuote:
        path = Path(file_path)
        ext = path.suffix.lower()
        inferred_vendor = vendor_name or path.stem.replace("_", " ").title()

        if ext == ".pdf" and path.exists():
            return await self._parse_pdf(path, inferred_vendor)
        if ext in {".xlsx", ".xlsm"} and path.exists():
            return await self._parse_excel(path, inferred_vendor)

        return VendorQuote(
            vendor_name=inferred_vendor,
            source_file=path.name,
            line_items=[],
            notes=[f"Fallback empty quote for {path.name}"],
        )

    async def _parse_pdf(self, path: Path, vendor_name: str) -> VendorQuote:
        import pymupdf as fitz  # pymupdf

        doc = fitz.open(str(path))
        citations: list[Citation] = []
        raw_blocks: list[str] = []

        for page_idx, page in enumerate(doc, start=1):
            blocks = page.get_text("blocks")
            for b in blocks:
                x0, y0, x1, y1, text, *_ = b
                cleaned = " ".join(text.split())
                if not cleaned:
                    continue
                raw_blocks.append(cleaned)
                citations.append(
                    Citation(
                        source_file=path.name,
                        source_type="pdf",
                        page_or_sheet=f"page_{page_idx}",
                        bbox=[round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)],
                        snippet=cleaned[:200],
                        confidence=0.95,
                    )
                )
        doc.close()

        if self.client and raw_blocks:
            try:
                joined = "\n".join(raw_blocks[:40])
                resp = self.client.beta.chat.completions.parse(
                    model=os.getenv(
                        "PORTKEY_MODEL",
                        "@vertexai-aifoundry-global-001/gemini-4-hydrogen",
                    ),
                    messages=[
                        {
                            "role": "system",
                            "content": "Extract structured VendorQuote line items, exclusions, and totals.",
                        },
                        {"role": "user", "content": joined},
                    ],
                    response_format=VendorQuote,
                )
                parsed: VendorQuote = resp.choices[0].message.parsed
                parsed.source_file = path.name
                parsed.citations.extend(citations[:10])
                return parsed
            except Exception:
                pass

        # Deterministic PyMuPDF line-item parser fallback when Portkey is unavailable
        line_items, terms_notes, subtotal = self._parse_pdf_lines_deterministic(path, raw_blocks)
        notes = ["Parsed PDF blocks with deterministic line-item fallback"]
        notes.extend(terms_notes)
        return VendorQuote(
            vendor_name=vendor_name,
            source_file=path.name,
            subtotal=round(subtotal, 2),
            total_amount=round(subtotal, 2),
            line_items=line_items,
            citations=citations[:10],
            notes=notes,
        )

    @staticmethod
    def _parse_number(val: Any, default: float = 0.0) -> float:
        if isinstance(val, (int, float)):
            return float(val)
        if isinstance(val, str):
            cleaned = val.replace(",", "").replace("₹", "").replace("$", "").replace("INR", "").strip()
            try:
                return float(cleaned)
            except ValueError:
                return default
        return default

    def _parse_pdf_lines_deterministic(
        self, path: Path, raw_blocks: list[str]
    ) -> tuple[list[QuoteLineItem], list[str], float]:
        import pymupdf as fitz  # pymupdf

        doc = fitz.open(str(path))
        full_text = "\n".join(page.get_text("text") for page in doc)
        doc.close()

        line_items: list[QuoteLineItem] = []
        terms_notes: list[str] = []
        subtotal = 0.0

        for raw_line in full_text.splitlines():
            line = " ".join(raw_line.split())
            if not line:
                continue
            low = line.lower()
            if any(k in low for k in ("ex-works", "ex works", "for site", "gst", "freight")):
                if line not in terms_notes:
                    terms_notes.append(line)

            if "|" not in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 5:
                continue
            # Skip header or summary rows
            if any(h in low for h in ("description", "item no", "subtotal", "grand total", "terms")):
                continue

            if len(parts) >= 7:
                desc, qty_s, unit, rate_s, amt_s = parts[1], parts[3], parts[4], parts[5], parts[6]
            elif len(parts) == 6:
                desc, qty_s, unit, rate_s, amt_s = parts[1], parts[2], parts[3], parts[4], parts[5]
            else:
                desc, qty_s, unit, rate_s, amt_s = parts[0], parts[1], parts[2], parts[3], parts[4]

            qty = self._parse_number(qty_s, 0.0)
            unit_price = self._parse_number(rate_s, 0.0)
            total_price = self._parse_number(amt_s, qty * unit_price)
            if not desc or (qty == 0.0 and unit_price == 0.0 and total_price == 0.0):
                continue

            cit = Citation(
                source_file=path.name,
                source_type="pdf",
                page_or_sheet="page_1",
                snippet=line[:200],
                confidence=0.9,
            )
            line_items.append(
                QuoteLineItem(
                    description=desc,
                    quantity=qty or 1.0,
                    unit=unit or "ea",
                    unit_price=unit_price,
                    total_price=total_price,
                    citation=cit,
                )
            )
            subtotal += total_price

        return line_items, terms_notes, subtotal

    async def _parse_excel(self, path: Path, vendor_name: str) -> VendorQuote:
        import openpyxl

        wb = openpyxl.load_workbook(str(path), data_only=True)
        line_items: list[QuoteLineItem] = []
        citations: list[Citation] = []
        subtotal = 0.0
        found_valid_header = False

        for sheet in wb.worksheets:
            header_row_idx: Optional[int] = None
            col_map: dict[str, int] = {}

            for r_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                if not row:
                    continue
                norm = [str(c).strip().lower() if c is not None else "" for c in row]
                candidate: dict[str, int] = {}
                for c_idx, cell_text in enumerate(norm):
                    if not cell_text:
                        continue
                    if "description" in cell_text or ("item" in cell_text and "no" not in cell_text):
                        candidate.setdefault("desc", c_idx)
                    elif "qty" in cell_text or "quantity" in cell_text:
                        candidate.setdefault("qty", c_idx)
                    elif cell_text in {"unit", "uom"} or "unit" in cell_text:
                        candidate.setdefault("unit", c_idx)
                    elif "rate" in cell_text or "unit price" in cell_text or "price" in cell_text:
                        candidate.setdefault("rate", c_idx)
                    elif "amount" in cell_text or "total" in cell_text:
                        candidate.setdefault("amount", c_idx)

                if "desc" in candidate and any(k in candidate for k in ("qty", "rate", "amount")):
                    header_row_idx = r_idx
                    col_map = candidate
                    found_valid_header = True
                    break

            if header_row_idx is None:
                continue

            for row in sheet.iter_rows(min_row=header_row_idx + 1, values_only=False):
                vals = [c.value for c in row]
                if not vals or all(v is None or str(v).strip() == "" for v in vals):
                    continue

                desc_val = vals[col_map["desc"]] if col_map["desc"] < len(vals) else None
                if desc_val is None:
                    continue
                desc = str(desc_val).strip()
                desc_low = desc.lower()
                if not desc or desc_low.startswith(("item no", "terms", "subtotal", "sub-total", "grand total", "note:", "notes:")):
                    continue
                if desc_low in {"total", "subtotal", "grand total"}:
                    continue

                qty_raw = vals[col_map["qty"]] if "qty" in col_map and col_map["qty"] < len(vals) else None
                rate_raw = vals[col_map["rate"]] if "rate" in col_map and col_map["rate"] < len(vals) else None
                amt_raw = vals[col_map["amount"]] if "amount" in col_map and col_map["amount"] < len(vals) else None
                unit_raw = vals[col_map["unit"]] if "unit" in col_map and col_map["unit"] < len(vals) else None

                qty = self._parse_number(qty_raw, 0.0)
                unit_price = self._parse_number(rate_raw, 0.0)
                total_price = self._parse_number(amt_raw, qty * unit_price)
                if qty == 0.0 and unit_price == 0.0 and total_price == 0.0:
                    continue
                if qty == 0.0:
                    qty = 1.0
                unit = str(unit_raw).strip() if unit_raw is not None and str(unit_raw).strip() else "ea"

                cell_ref = row[col_map["desc"]].coordinate
                cit = Citation(
                    source_file=path.name,
                    source_type="excel",
                    page_or_sheet=sheet.title,
                    cell_ref=cell_ref,
                    snippet=f"{desc} | {qty} {unit} @ {unit_price} = {total_price}",
                    confidence=0.98,
                )
                citations.append(cit)
                line_items.append(
                    QuoteLineItem(
                        description=desc,
                        quantity=qty,
                        unit=unit,
                        unit_price=unit_price,
                        total_price=total_price,
                        citation=cit,
                    )
                )
                subtotal += total_price

        if not found_valid_header:
            raise ValueError(f"Unrelated workbook: {path.name} lacks BOQ/quote columns")

        return VendorQuote(
            vendor_name=vendor_name,
            source_file=path.name,
            subtotal=round(subtotal, 2),
            total_amount=round(subtotal, 2),
            line_items=line_items,
            citations=citations,
        )

    def draft_clarification_rfq(
        self, vendor_name: str, issues: list[str], citations: list[Citation]
    ) -> dict[str, Any]:
        bullet_list = "\n".join(f"- {issue}" for issue in issues)
        return {
            "vendor_name": vendor_name,
            "subject": f"Clarification RFQ: Scope & Pricing Discrepancies ({vendor_name})",
            "body": (
                f"Dear {vendor_name} Estimating Team,\n\n"
                "During our bid leveling review, we identified the following items requiring clarification:\n"
                f"{bullet_list}\n\n"
                "Please confirm revised unit pricing, lead times, and inclusions within 48 hours.\n"
            ),
            "citations": [c.model_dump(mode="json") for c in citations[:5]],
        }

