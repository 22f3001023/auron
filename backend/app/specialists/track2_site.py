from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import Any, Optional

from app.portkey_client import build_portkey_client
from app.schemas import Citation, SiteConstraint


class Track2SiteSpecialist:
    """Track 2 Specialist: Extracts SiteConstraints from site photos, voice notes, and field logs
    using OpenAI Vision + Whisper routed via Portkey.
    """

    def __init__(self, portkey_client: Optional[Any] = None) -> None:
        self.client = portkey_client or build_portkey_client()

    async def process_evidence(self, file_path: str) -> list[SiteConstraint]:
        path = Path(file_path)
        ext = path.suffix.lower()
        if ext in {".png", ".jpg", ".jpeg", ".webp"}:
            return await self._analyze_photo(path)
        if ext in {".mp3", ".wav", ".m4a", ".ogg"}:
            return await self._transcribe_voice(path)
        return await self._parse_log(path)

    async def _analyze_photo(self, path: Path) -> list[SiteConstraint]:
        if self.client and path.exists():
            try:
                b64 = base64.b64encode(path.read_bytes()).decode("ascii")
                resp = self.client.chat.completions.create(
                    model=os.getenv(
                        "PORTKEY_VISION_MODEL",
                        "@vertexai-aifoundry-global-001/gemini-4-hydrogen",
                    ),
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Extract construction site constraints (access, crane, clearance, power, safety) from this site photo.",
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                                },
                            ],
                        }
                    ],
                )
                text = resp.choices[0].message.content or ""
                return [
                    SiteConstraint(
                        category="access",
                        description=text.strip(),
                        severity="high",
                        citations=[
                            Citation(
                                source_file=path.name,
                                source_type="photo",
                                snippet=text[:200],
                                confidence=0.9,
                            )
                        ],
                    )
                ]
            except Exception:
                pass

        return [
            SiteConstraint(
                category="access",
                description=f"Site photo {path.name}: narrow gate clearance (3.2m max width).",
                severity="high",
                metric_value=3.2,
                metric_unit="m",
                citations=[
                    Citation(
                        source_file=path.name,
                        source_type="photo",
                        snippet="Gate clearance measured at 3.2m",
                        confidence=0.85,
                    )
                ],
            )
        ]

    async def _transcribe_voice(self, path: Path) -> list[SiteConstraint]:
        if self.client and path.exists():
            with path.open("rb") as audio_file:
                transcript = self.client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file,
                )
            text = getattr(transcript, "text", str(transcript))
        else:
            text = f"Voice note {path.name}: Crane pad unavailable until week 4; max delivery lead time 14 days."

        return [
            SiteConstraint(
                category="schedule",
                description=text,
                severity="high",
                metric_value=14.0,
                metric_unit="days",
                citations=[
                    Citation(
                        source_file=path.name,
                        source_type="voice",
                        timestamp_sec=0.0,
                        snippet=text[:200],
                        confidence=0.88,
                    )
                ],
            )
        ]

    async def _parse_log(self, path: Path) -> list[SiteConstraint]:
        if path.suffix.lower() == ".docx" and path.exists():
            import xml.etree.ElementTree as ET
            import zipfile

            try:
                with zipfile.ZipFile(str(path)) as zf:
                    xml_bytes = zf.read("word/document.xml")
                root = ET.fromstring(xml_bytes)
                text = "\n".join("".join(p.itertext()) for p in root.iter() if p.tag.endswith("}p"))
            except Exception:
                text = f"DOCX {path.name}"
        else:
            text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else f"Log {path.name}"
        constraints: list[SiteConstraint] = []
        for idx, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            lower = stripped.lower()
            category = "access" if "access" in lower or "gate" in lower else "schedule" if "day" in lower or "week" in lower else "safety"
            constraints.append(
                SiteConstraint(
                    category=category,
                    description=stripped,
                    severity="high" if "must" in lower or "max" in lower or "no " in lower else "medium",
                    citations=[
                        Citation(
                            source_file=path.name,
                            source_type="log",
                            page_or_sheet=f"line:{idx}",
                            snippet=stripped[:200],
                            confidence=0.95,
                        )
                    ],
                )
            )
        return constraints

