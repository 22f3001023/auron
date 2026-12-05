from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from app.schemas import Citation, QuoteLineItem, VendorQuote


class Track3QuoteSpecialist:
    """Track 3 Specialist: Coordinate-preserving PDF/Excel parser + Portkey Structured Outputs
    + Clarification RFQ drafter.
    """

    def __init__(self, portkey_client: Optional[Any] = None) -> None:
        self.client = portkey_client or self._build_portkey_client()

    @staticmethod
    def _build_portkey_client() -> Optional[Any]:
        api_key = os.getenv("PORTKEY_API_KEY")
        virtual_key = os.getenv("PORTKEY_OPENAI_VIRTUAL_KEY")
        if not api_key:
            return None
        try:
            from portkey_ai import Portkey

            return Portkey(api_key=api_key, virtual_key=virtual_key)
        except Exception:
            return None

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
        import fitz  # pymupdf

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
            joined = "\n".join(raw_blocks[:40])
            resp = self.client.beta.chat.completions.parse(
                model="gpt-4o-mini",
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

        return VendorQuote(
            vendor_name=vendor_name,
            source_file=path.name,
            citations=citations[:10],
            notes=["Parsed PDF blocks with bounding-box coordinates"],
        )

    async def _parse_excel(self, path: Path, vendor_name: str) -> VendorQuote:
        import openpyxl

        wb = openpyxl.load_workbook(str(path), data_only=True)
        line_items: list[QuoteLineItem] = []
        citations: list[Citation] = []
        subtotal = 0.0

        for sheet in wb.worksheets:
            for row_idx, row in enumerate(sheet.iter_rows(min_row=2, values_only=False), start=2):
                vals = [c.value for c in row]
                if not vals or vals[0] is None:
                    continue
                desc = str(vals[0])
                qty = float(vals[1]) if len(vals) > 1 and isinstance(vals[1], (int, float)) else 1.0
                unit = str(vals[2]) if len(vals) > 2 and vals[2] is not None else "ea"
                unit_price = float(vals[3]) if len(vals) > 3 and isinstance(vals[3], (int, float)) else 0.0
                total_price = float(vals[4]) if len(vals) > 4 and isinstance(vals[4], (int, float)) else qty * unit_price
                cell_ref = row[0].coordinate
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

