from __future__ import annotations

import csv
import io
from pathlib import Path

from app.schemas import KnowledgeChunk


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    """Extract plain text from .txt, .md, .csv, .xlsx/.xls, or .pdf bytes."""
    ext = Path(filename).suffix.lower()

    if ext in {".txt", ".md", ".markdown", ".json", ".log"}:
        return data.decode("utf-8", errors="replace")

    if ext == ".csv":
        text = data.decode("utf-8", errors="replace")
        reader = csv.reader(io.StringIO(text))
        rows = [" | ".join(cell.strip() for cell in row) for row in reader if any(row)]
        return "\n".join(rows)

    if ext in {".xlsx", ".xls"}:
        try:
            import openpyxl

            wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
            lines: list[str] = []
            for sheet in wb.sheetnames:
                ws = wb[sheet]
                lines.append(f"## Sheet: {sheet}")
                for row in ws.iter_rows(values_only=True):
                    vals = [str(c).strip() for c in row if c is not None and str(c).strip()]
                    if vals:
                        lines.append(" | ".join(vals))
            return "\n".join(lines)
        except Exception:
            return data.decode("utf-8", errors="replace")

    if ext == ".pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            pages = [page.extract_text() or "" for page in reader.pages]
            extracted = "\n\n".join(p.strip() for p in pages if p.strip())
            if extracted:
                return extracted
        except Exception:
            pass
        return data.decode("utf-8", errors="replace")

    return data.decode("utf-8", errors="replace")


def chunk_text(
    text: str,
    doc_id: str,
    kb_id: str,
    source_file: str,
    chunk_size: int = 500,
    overlap: int = 80,
) -> list[KnowledgeChunk]:
    """Split text into sliding-window chunks (~500 chars with 80-char overlap)."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []

    chunks: list[KnowledgeChunk] = []
    step = max(1, chunk_size - overlap)
    start = 0
    idx = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        snippet = cleaned[start:end].strip()
        if snippet:
            chunks.append(
                KnowledgeChunk(
                    doc_id=doc_id,
                    kb_id=kb_id,
                    source_file=source_file,
                    chunk_index=idx,
                    content=snippet,
                )
            )
            idx += 1
        if end >= len(cleaned):
            break
        start += step

    return chunks
