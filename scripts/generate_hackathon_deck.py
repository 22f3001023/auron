#!/usr/bin/env python3
"""Generate a 9-slide 16:9 Hackathon Submission Deck for Auron (AURAON).

Outputs:
  - docs/hackathon/slides/slide_01.png .. slide_09.png (1920x1080)
  - docs/hackathon/auron-hackathon-deck.pdf (9-page submission PDF)
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# Import the shared vector logo renderer from generate_architecture_diagram
from generate_architecture_diagram import DualCanvas as LogoHelper

W = 1920
H = 1080

FONT_REGULAR = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_MONO = "/System/Library/Fonts/SFNSMono.ttf"

_BOLD_RE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")


def rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return tuple(int(hx[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


class Slide:
    """Clean 16:9 slide builder with typography, cards, badges, and vector logos."""

    def __init__(self, num: int, total: int = 9, dark: bool = False) -> None:
        self.num = num
        self.total = total
        self.dark = dark
        self.bg = "#0B1220" if dark else "#F8FAFC"
        self.img = Image.new("RGB", (W, H), rgb(self.bg))
        self.draw = ImageDraw.Draw(self.img)
        self._fonts: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def font(self, path: str, size: int) -> ImageFont.FreeTypeFont:
        key = (path, size)
        if key not in self._fonts:
            self._fonts[key] = ImageFont.truetype(path, size)
        return self._fonts[key]

    def tw(self, text: str, path: str, size: int) -> float:
        bbox = self.draw.textbbox((0, 0), text, font=self.font(path, size))
        return float(bbox[2] - bbox[0])

    def text(
        self,
        x: float,
        y: float,
        txt: str,
        size: int = 22,
        color: str = "#0F172A",
        bold: bool = False,
        mono: bool = False,
        anchor: str = "left",
    ) -> None:
        path = FONT_MONO if mono else (FONT_BOLD if bold else FONT_REGULAR)
        f = self.font(path, size)
        w = self.tw(txt, path, size)
        px = x
        if anchor == "center":
            px = x - w / 2.0
        elif anchor == "right":
            px = x - w
        self.draw.text((px, y), txt, font=f, fill=rgb(color))

    def wrap_rich(self, txt: str, max_w: float, size: int) -> list[list[tuple[str, str]]]:
        """Return lines of (word, style) where style is 'regular' | 'bold' | 'mono'."""
        tokens: list[tuple[str, str]] = []
        for part in _BOLD_RE.split(txt):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**") and len(part) > 4:
                style = "bold"
                clean = part[2:-2]
            elif part.startswith("`") and part.endswith("`") and len(part) > 2:
                style = "mono"
                clean = part[1:-1]
            else:
                style = "regular"
                clean = part
            for w in clean.split(" "):
                if w:
                    tokens.append((w, style))
        if not tokens:
            return [[]]
        lines: list[list[tuple[str, str]]] = []
        cur: list[tuple[str, str]] = []
        cur_w = 0.0
        sp = self.tw(" ", FONT_REGULAR, size)
        for word, style in tokens:
            fpath = FONT_MONO if style == "mono" else (FONT_BOLD if style == "bold" else FONT_REGULAR)
            fsize = size - 1 if style == "mono" else size
            ww = self.tw(word, fpath, fsize)
            add = ww if not cur else sp + ww
            if cur and cur_w + add > max_w:
                lines.append(cur)
                cur = [(word, style)]
                cur_w = ww
            else:
                cur.append((word, style))
                cur_w += add
        if cur:
            lines.append(cur)
        return lines

    def rich_text_block(
        self,
        x: float,
        y: float,
        lines: list[str],
        max_w: float,
        size: int = 20,
        color: str = "#334155",
        line_gap: int = 10,
        para_gap: int = 10,
    ) -> float:
        cur_y = y
        sp = self.tw(" ", FONT_REGULAR, size)
        for raw in lines:
            if not raw.strip():
                cur_y += para_gap
                continue
            for wrapped in self.wrap_rich(raw, max_w, size):
                cx = x
                for idx, (word, style) in enumerate(wrapped):
                    if idx > 0:
                        cx += sp
                    is_b = style == "bold"
                    is_m = style == "mono"
                    fsize = size - 1 if is_m else size
                    fpath = FONT_MONO if is_m else (FONT_BOLD if is_b else FONT_REGULAR)
                    self.text(cx, cur_y + (1 if is_m else 0), word, size=fsize, color=color, bold=is_b, mono=is_m)
                    cx += self.tw(word, fpath, fsize)
                cur_y += size + line_gap
            cur_y += para_gap
        return cur_y

    def card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str = "#FFFFFF",
        stroke: str = "#CBD5E1",
        radius: int = 16,
        stroke_w: int = 2,
        accent_top: str | None = None,
    ) -> None:
        self.draw.rounded_rectangle(
            [x, y, x + w, y + h],
            radius=radius,
            fill=rgb(fill),
            outline=rgb(stroke),
            width=stroke_w,
        )
        if accent_top:
            self.draw.rounded_rectangle(
                [x, y, x + w, y + 10],
                radius=min(radius, 8),
                fill=rgb(accent_top),
            )
            self.draw.rectangle([x, y + 6, x + w, y + 12], fill=rgb(accent_top))

    def pill(
        self,
        x: float,
        y: float,
        label: str,
        bg: str,
        fg: str,
        size: int = 15,
        anchor: str = "left",
    ) -> float:
        pad_x = 16
        h = size + 16
        tw = self.tw(label, FONT_BOLD, size)
        w = tw + pad_x * 2
        rx = x - w if anchor == "right" else x
        self.draw.rounded_rectangle([rx, y, rx + w, y + h], radius=h // 2, fill=rgb(bg))
        self.text(rx + pad_x, y + 7, label, size=size, color=fg, bold=True)
        return w

    def logo(self, kind: str, x: float, y: float, size: int) -> None:
        """Render one of the crisp vector logos at exact pixel coordinates."""
        helper = LogoHelper(size + 8, size + 8, scale=1)
        helper.img = self.img
        helper.draw = self.draw
        helper.draw_logo(kind, x, y, size=float(size))

    def header(self, kicker: str, title: str, subtitle: str | None = None) -> None:
        # Subtle top bar accent
        self.draw.rectangle([0, 0, W, 8], fill=rgb("#059669"))
        self.logo("auron_chip", 64, 34, 44)
        self.pill(124, 38, kicker.upper(), bg="#DCFCE7", fg="#166534", size=14)
        self.text(64, 94, title, size=40, color="#0F172A", bold=True)
        if subtitle:
            self.text(64, 146, subtitle, size=20, color="#475569")
        # Divider
        div_y = 184 if subtitle else 156
        self.draw.line([(64, div_y), (W - 64, div_y)], fill=rgb("#E2E8F0"), width=2)
        # Footer
        self.footer()

    def footer(self) -> None:
        fg = "#94A3B8" if self.dark else "#64748B"
        line_col = "#1E293B" if self.dark else "#E2E8F0"
        self.draw.line([(64, H - 58), (W - 64, H - 58)], fill=rgb(line_col), width=2)
        self.text(
            64,
            H - 42,
            "Auron (AURAON)  •  Site-to-Bid AI Command Center  •  Kaya AI Grand Challenge",
            size=16,
            color=fg,
        )
        self.text(
            W - 64,
            H - 42,
            f"{self.num:02d} / {self.total:02d}",
            size=16,
            color=fg,
            bold=True,
            anchor="right",
        )


def slide_01_title() -> Slide:
    s = Slide(1, dark=True)
    # Decorative subtle grid/glow accents
    s.draw.rectangle([0, 0, W, 10], fill=rgb("#10B981"))
    s.draw.rounded_rectangle([1300, -120, 2060, 620], radius=320, fill=rgb("#0F1D32"), outline=rgb("#134E4A"), width=2)
    s.draw.rounded_rectangle([1440, 640, 2040, 1140], radius=220, fill=rgb("#0F172A"), outline=rgb("#1E3A8A"), width=2)

    # Auron Hero Chip Logo
    s.logo("auron_chip", 96, 118, 96)
    s.pill(216, 142, "KAYA AI GRAND CHALLENGE  •  AMBER MCP INTEGRATION", bg="#064E3B", fg="#6EE7B7", size=17)

    s.text(96, 258, "Auron (AURAON)", size=76, color="#FFFFFF", bold=True)
    s.text(96, 352, "Site-to-Bid AI Command Center", size=46, color="#34D399", bold=True)
    s.rich_text_block(
        96,
        432,
        [
            "Unified 3-track procurement & site-intelligence agent that bridges messy field evidence with deterministic, audit-grade bid leveling.",
        ],
        max_w=1120,
        size=26,
        color="#CBD5E1",
        line_gap=10,
    )

    # 3 Track Hero Cards
    tracks = [
        ("Track 1 · General Agent + Durable Memory", "#10B981", "Plan DAG (decompose -> branch -> merge -> resume) backed by Rust & PostgreSQL for crash recovery."),
        ("Track 2 · Contextual Site Intelligence", "#38BDF8", "Multimodal extraction from site photos (Vision), voice memos (Whisper), and field logs via Portkey."),
        ("Track 3 · Vertical Bid Specialist", "#A78BFA", "Fixed-point rust_decimal bid leveling, 6-trap auditing, OpenSandbox verification & PDF RFQs."),
    ]
    cx = 96
    for title, col, desc in tracks:
        s.card(cx, 560, 556, 240, fill="#111C33", stroke="#1E293B", radius=16, stroke_w=2, accent_top=col)
        s.text(cx + 26, 594, title, size=22, color="#FFFFFF", bold=True)
        s.rich_text_block(cx + 26, 642, [desc], max_w=504, size=19, color="#CBD5E1", line_gap=8)
        cx += 584

    # Tech stack pills row
    stack = [
        ("nextjs", "Next.js UI"),
        ("fastapi", "FastAPI + FastMCP"),
        ("rust", "auron-core (Rust)"),
        ("postgres", "PostgreSQL 16 + KB"),
        ("portkey", "Portkey Gateway"),
        ("sandbox", "OpenSandbox"),
    ]
    px = 96
    for icon, label in stack:
        s.card(px, 856, 272, 68, fill="#111C33", stroke="#334155", radius=12, stroke_w=2)
        s.logo(icon, px + 14, 870, 38)
        s.text(px + 64, 878, label, size=18, color="#F8FAFC", bold=True)
        px += 290

    s.footer()
    return s


def slide_02_problem() -> Slide:
    s = Slide(2)
    s.header(
        "01 · The Problem",
        "Why Construction & MEP Procurement Bids Fail",
        "Teams lose margin and schedule in the gap between field reality and messy vendor quotes.",
    )

    # Left: Pain points
    s.card(64, 212, 820, 770, fill="#FFFFFF", stroke="#CBD5E1", accent_top="#E11D48")
    s.text(94, 242, "Three Structural Failures in Current Workflows", size=26, color="#0F172A", bold=True)
    pains = [
        ("1. Disconnected Multimodal Field Evidence", "Critical site limits live in photos (3.2m gate clearance), voice memos (crane pad delays), and field logs—never linked to quote line items."),
        ("2. Non-Comparable Vendor Quotes", "Vendors submit PDFs and Excels with mixed units (MT vs kg, m vs ft, sqm vs sqft), missing GST/freight, and hidden exclusions."),
        ("3. Naive LLMs Hallucinate Numbers & Lose State", "Standard chat agents use floating-point guesses, drop provenance coordinates, and lose multi-day RFQ progress if a run interrupts."),
    ]
    py = 308
    for heading, body in pains:
        s.card(94, py, 760, 194, fill="#FFF1F2", stroke="#FECDD3", radius=12, stroke_w=2)
        s.text(118, py + 22, heading, size=22, color="#9F1239", bold=True)
        s.rich_text_block(118, py + 64, [body], max_w=712, size=19, color="#334155", line_gap=8)
        py += 216

    # Right: 6 Procurement Traps (from backend TrapType)
    s.card(916, 212, 940, 770, fill="#FFFFFF", stroke="#CBD5E1", accent_top="#D97706")
    s.text(946, 242, "The 6 Hidden Bid Traps Auron Audits Automatically", size=26, color="#0F172A", bold=True)
    s.text(946, 282, "Modeled directly in Auron's TrapType schema & Rust leveler:", size=18, color="#64748B")

    traps = [
        ("UNIT_MISMATCH", "Vendor quotes in kg or ft while BOQ expects MT or meters — silently skewing unit rates by 3.28x to 1000x.", "#FEF3C7", "#92400E"),
        ("HIDDEN_EXCLUSION", "Base price omits civil works, testing, craneage, or GST/freight, inflating true landed cost.", "#FFEDD5", "#9A3412"),
        ("SITE_ACCESS_CONFLICT", "Quoted equipment exceeds site gate clearance (e.g., 3.2m) or crane pad schedule constraints.", "#FEE2E2", "#991B1B"),
        ("LEAD_TIME_VIOLATION", "Vendor delivery lead time breaches field-logged milestone deadlines (e.g., > 14 days).", "#FCE7F3", "#9D174D"),
        ("SCOPE_GAP", "Required BOQ items omitted from a bidder's quote, making a partial bid look artificially cheapest.", "#EDE9FE", "#5B21B6"),
        ("MATH_DISCREPANCY", "quantity x unit_rate != quoted_line_total — caught deterministically via rust_decimal.", "#E0E7FF", "#3730A3"),
    ]
    ty = 326
    for idx, (code, desc, bg, fg) in enumerate(traps):
        col_x = 946 if idx % 2 == 0 else 1404
        row_y = ty + (idx // 2) * 212
        s.card(col_x, row_y, 426, 192, fill="#F8FAFC", stroke="#CBD5E1", radius=12, stroke_w=2)
        s.pill(col_x + 18, row_y + 18, code, bg=bg, fg=fg, size=14)
        s.rich_text_block(col_x + 18, row_y + 64, [desc], max_w=390, size=18, color="#334155", line_gap=7)

    return s


def slide_03_solution() -> Slide:
    s = Slide(3)
    s.header(
        "02 · The Solution",
        "Auron: 3-Track Command Center + Refuse-to-Guess Gates",
        "Combines LLM reasoning for unstructured evidence with deterministic Rust & sandbox math for zero hallucination.",
    )

    cols = [
        (
            "Track 1: Durable Agent Harness",
            "#059669",
            "#ECFDF5",
            "auron_chip",
            [
                "**Decompose:** Planner converts plain-English goals & files into an explicit Plan DAG.",
                "**Branch / Chain / Merge:** Parallel Track 2 & Track 3 workers feed leveler -> clarifier -> auditor.",
                "**Resume Anywhere:** Every node checkpoints to PostgreSQL (`amber_checkpoints` + `plan_nodes`) for instant crash recovery.",
                "**Amber MCP:** Exposed via FastMCP (`amber-procurement`) for external agent workflows.",
            ],
        ),
        (
            "Track 2: Multimodal Site Intelligence",
            "#2563EB",
            "#EFF6FF",
            "portkey",
            [
                "**Site Photos:** Vision model via Portkey extracts access, crane, clearance, power & safety constraints.",
                "**Voice Memos:** Whisper (`whisper-1`) transcribes field audio into structured `SiteConstraint` items.",
                "**Field Logs:** Parses `.txt`/`.md` logs with confidence scores and exact file/snippet citations.",
                "**Citation Provenance:** Every constraint carries file, type, metric value, and snippet.",
            ],
        ),
        (
            "Track 3: Deterministic Bid Specialist",
            "#4F46E5",
            "#EEF2FF",
            "rust",
            [
                "**Coordinate PDF + Excel Parsing:** PyMuPDF block `bbox` + OpenPyXL sheet/cell citations.",
                "**Fixed-Point Rust Leveler:** `rust_decimal` normalizes units, GST, and freight without float drift.",
                "**OpenSandbox Verification:** Runs isolated Python verification checks over quote math & thresholds.",
                "**Refuse-to-Guess Gates:** Outputs `AUTO_APPROVE`, `HUMAN_REVIEW`, or `ESCALATE` + Clarification RFQs & PDF.",
            ],
        ),
    ]

    cx = 64
    for title, stroke, fill, icon, bullets in cols:
        s.card(cx, 212, 576, 610, fill="#FFFFFF", stroke=stroke, radius=16, stroke_w=2, accent_top=stroke)
        s.logo(icon, cx + 24, 240, 42)
        s.text(cx + 80, 248, title, size=22, color="#0F172A", bold=True)
        s.card(cx + 24, 304, 528, 492, fill=fill, stroke="#E2E8F0", radius=12, stroke_w=1)
        s.rich_text_block(cx + 42, 326, bullets, max_w=492, size=19, color="#1E293B", line_gap=8, para_gap=16)
        cx += 608

    # Bottom banner: Refuse-to-Guess Gate Principle
    s.card(64, 846, 1792, 144, fill="#0F172A", stroke="#334155", radius=14, stroke_w=2)
    s.pill(92, 868, "CORE GUARANTEE", bg="#10B981", fg="#052E16", size=14)
    s.text(286, 868, "Refuse-to-Guess Escalation Policy", size=24, color="#FFFFFF", bold=True)
    s.rich_text_block(
        92,
        916,
        [
            "If supporting evidence is missing, units are incompatible, or exclusions affect scope, Auron refuses to guess — flagging NEEDS_HUMAN_REVIEW / MISSING_EVIDENCE and drafting vendor Clarification RFQs.",
        ],
        max_w=1720,
        size=19,
        color="#CBD5E1",
        line_gap=7,
    )
    return s


def slide_04_architecture(arch_png: Path) -> Slide:
    s = Slide(4)
    s.header(
        "03 · System Architecture",
        "Current Containerized Core + Scalable Enterprise Blueprint",
        "Cloud-agnostic stack with PostgreSQL as the unified system of record for DAG state, vendor memory, and Knowledge Bases.",
    )

    # Embed our generated architecture diagram cleanly on the left/center
    s.card(64, 206, 1280, 790, fill="#FFFFFF", stroke="#CBD5E1", radius=14, stroke_w=2)
    if arch_png.exists():
        arch = Image.open(arch_png).convert("RGB")
        arch.thumbnail((1252, 764), Image.Resampling.LANCZOS)
        ax = 64 + (1280 - arch.width) // 2
        ay = 206 + (790 - arch.height) // 2
        s.img.paste(arch, (ax, ay))

    # Right side: 4 crisp architectural takeaways
    notes = [
        ("4-Service Core Stack", "#2563EB", "Next.js (`:3000`) -> FastAPI + FastMCP (`:8000`) <-> `auron-core` Rust (`:8080`) -> PostgreSQL 16 (`:5432`)."),
        ("Deterministic Boundary", "#4F46E5", "LLMs parse & synthesize; Rust (`rust_decimal`) + OpenSandbox own all arithmetic, unit math, and diffing."),
        ("System-Owned Postgres KB", "#E11D48", "Built-in ingestion & BM25/cosine retrieval in `auron_knowledge_bases`, scaling cleanly to `pgvector` HNSW + GIN FTS."),
        ("Enterprise Scale Connectors", "#7C3AED", "Live OAuth2 for M365 & Google Workspace (UI only, no KB copy) + Unified MCP Gateway for 5 Data Warehouses."),
    ]
    ny = 206
    for heading, col, body in notes:
        s.card(1368, ny, 488, 182, fill="#FFFFFF", stroke="#CBD5E1", radius=14, stroke_w=2, accent_top=col)
        s.text(1390, ny + 24, heading, size=21, color="#0F172A", bold=True)
        s.rich_text_block(1390, ny + 62, [body], max_w=444, size=17, color="#334155", line_gap=7)
        ny += 202

    return s


def slide_05_dag() -> Slide:
    s = Slide(5)
    s.header(
        "04 · Track 1 Deep Dive",
        "Durable Plan DAG Orchestration & Crash Recovery",
        "Multi-stage execution graph with parallel evidence/quote branches, idempotency keys, and instant checkpoint resume.",
    )

    # Visual DAG Flow Diagram inside a crisp container
    s.card(64, 210, 1792, 410, fill="#FFFFFF", stroke="#CBD5E1", radius=16, stroke_w=2, accent_top="#059669")
    s.text(94, 240, "Execution Graph (Planner.decompose -> DagExecutor.execute)", size=24, color="#0F172A", bold=True)

    # Draw DAG nodes cleanly
    def dag_node(x: int, y: int, w: int, h: int, title: str, sub: str, fill: str, stroke: str) -> None:
        s.card(x, y, w, h, fill=fill, stroke=stroke, radius=12, stroke_w=2)
        s.text(x + w / 2, y + 20, title, size=19, color="#0F172A", bold=True, anchor="center")
        s.text(x + w / 2, y + 54, sub, size=15, color="#475569", anchor="center")

    def arrow(x1: int, y1: int, x2: int, y2: int) -> None:
        s.draw.line([(x1, y1), (x2, y2)], fill=rgb("#334155"), width=3)
        ang = math.atan2(y2 - y1, x2 - x1)
        p1 = (x2 - 12 * math.cos(ang - 0.45), y2 - 12 * math.sin(ang - 0.45))
        p2 = (x2 - 12 * math.cos(ang + 0.45), y2 - 12 * math.sin(ang + 0.45))
        s.draw.polygon([(x2, y2), p1, p2], fill=rgb("#334155"))

    dag_node(100, 366, 230, 96, "1. Decompose", "Goal + Files -> DAG", "#ECFDF5", "#059669")
    dag_node(410, 294, 290, 92, "2a. Track 2 Branch", "Photos, Voice & Logs", "#EFF6FF", "#2563EB")
    dag_node(410, 442, 290, 92, "2b. Track 3 Branch", "PDF & Excel Quotes", "#EFF6FF", "#2563EB")
    dag_node(790, 366, 260, 96, "3. Rust Leveler", "Units, GST, Diffs", "#EEF2FF", "#4F46E5")
    dag_node(1130, 366, 260, 96, "4. Clarifier", "Draft Vendor RFQs", "#FFFBEB", "#D97706")
    dag_node(1470, 366, 330, 96, "5. Auditor & Gate", "AuditReport + PDF", "#FFF1F2", "#E11D48")

    arrow(330, 414, 410, 340)
    arrow(330, 414, 410, 488)
    arrow(700, 340, 790, 414)
    arrow(700, 488, 790, 414)
    arrow(1050, 414, 1130, 414)
    arrow(1390, 414, 1470, 414)

    s.pill(410, 560, "PARALLEL ASYNCIO EXECUTION", bg="#DBEAFE", fg="#1E40AF", size=14)
    s.pill(790, 560, "FIXED-POINT RUST_DECIMAL", bg="#E0E7FF", fg="#3730A3", size=14)
    s.pill(1470, 560, "AUTO_APPROVE / HUMAN_REVIEW / ESCALATE", bg="#FFE4E6", fg="#9F1239", size=14)

    # Bottom 3 durability pillars
    pillars = [
        ("Idempotent Checkpointing", "#059669", "Each node persists status & payload to `amber_checkpoints` (PostgreSQL JSONB) and `plan_nodes` (`auron-core`), plus `.amber_checkpoints/*.json` fallback."),
        ("Zero-Duplicate Resume", "#2563EB", "`POST /workspaces/{id}/resume` & MCP `resume_workspace` skip `COMPLETED` nodes and re-run only `PENDING`/`FAILED` stages."),
        ("Long-Term Vendor Memory", "#4F46E5", "`auron-core` persists `vendor_memory`, `site_constraints`, `quote_revisions`, and `clarifications` across multi-day procurement cycles."),
    ]
    px = 64
    for heading, col, body in pillars:
        s.card(px, 650, 576, 334, fill="#FFFFFF", stroke="#CBD5E1", radius=16, stroke_w=2, accent_top=col)
        s.text(px + 28, 686, heading, size=24, color="#0F172A", bold=True)
        s.rich_text_block(px + 28, 740, [body], max_w=520, size=20, color="#334155", line_gap=9)
        px += 608

    return s


def slide_06_math() -> Slide:
    s = Slide(6)
    s.header(
        "05 · Track 2 & Track 3 Deep Dive",
        "Multimodal Site Evidence -> Deterministic Rust Math",
        "Unstructured field media meets strict fixed-point arithmetic and isolated OpenSandbox verification.",
    )

    # Left Card: Track 2
    s.card(64, 212, 876, 772, fill="#FFFFFF", stroke="#2563EB", radius=16, stroke_w=2, accent_top="#2563EB")
    s.logo("portkey", 94, 240, 42)
    s.text(152, 248, "Track 2 · Contextual Site Intelligence", size=26, color="#0F172A", bold=True)
    t2_items = [
        ("Site Photos (`site_photo.png`)", "Vision model via Portkey detects gate widths (e.g., 3.2m), crane access limits, and MEP clearance hazards."),
        ("Voice Memos (`site_voice_memo.wav`)", "Whisper (`whisper-1`) transcribes audio notes into structured constraints (e.g., crane pad delay until week 4, 14-day max lead time)."),
        ("Field Logs (`site_field_log.txt`)", "Extracts power, safety & schedule constraints with severity tags and source citations."),
        ("Quote Coordinate Citations", "PyMuPDF captures exact `[x0, y0, x1, y1]` PDF bounding boxes; OpenPyXL captures sheet & cell refs."),
    ]
    iy = 318
    for title, desc in t2_items:
        s.card(94, iy, 816, 148, fill="#EFF6FF", stroke="#BFDBFE", radius=12, stroke_w=1)
        s.text(116, iy + 18, title.replace("`", ""), size=20, color="#1E3A8A", bold=True)
        s.rich_text_block(116, iy + 54, [desc], max_w=772, size=18, color="#334155", line_gap=7)
        iy += 164

    # Right Card: Track 3 Rust + OpenSandbox
    s.card(980, 212, 876, 772, fill="#FFFFFF", stroke="#4F46E5", radius=16, stroke_w=2, accent_top="#4F46E5")
    s.logo("rust", 1010, 240, 42)
    s.text(1068, 248, "Track 3 · auron-core (rust_decimal) + OpenSandbox", size=25, color="#0F172A", bold=True)

    s.card(1010, 318, 816, 224, fill="#EEF2FF", stroke="#C7D2FE", radius=12, stroke_w=1)
    s.text(1034, 338, "Exact Fixed-Point Unit & Landed-Cost Normalization", size=20, color="#3730A3", bold=True)
    s.rich_text_block(
        1034,
        378,
        [
            "• **Mass:** `MT <-> kg` (x1000 / x0.001)   • **Area:** `sqm <-> sqft` (x10.7639104 / x0.09290304)",
            "• **Length:** `m <-> ft` (x3.280839895 / x0.3048)   • `mm <-> m` (x0.001 / x1000)",
            "• **Landed Cost:** `base_amount + gst_amount + freight_amount` + `arithmetic_delta` audit",
        ],
        max_w=768,
        size=18,
        color="#1E293B",
        line_gap=7,
        para_gap=8,
    )

    s.card(1010, 562, 816, 198, fill="#FFFBEB", stroke="#FDE68A", radius=12, stroke_w=1)
    s.logo("sandbox", 1034, 580, 36)
    s.text(1084, 586, "OpenSandbox Verification + Revision Diff Engine", size=20, color="#92400E", bold=True)
    s.rich_text_block(
        1034,
        632,
        [
            "• `SandboxRunner` executes deterministic Python checks via `OPENSANDBOX_ENDPOINT` (with isolated subprocess fallback).",
            "• `diff.rs` compares vendor revisions (`v1` vs `v2`) to detect price shifts, scope drops, and unresolved clarifications.",
        ],
        max_w=768,
        size=18,
        color="#334155",
        line_gap=7,
        para_gap=8,
    )

    s.card(1010, 780, 816, 178, fill="#0F172A", stroke="#334155", radius=12, stroke_w=1)
    s.text(1034, 800, "5 Deterministic Line-Level Gate Statuses (leveler.rs)", size=20, color="#FFFFFF", bold=True)
    statuses = [
        ("VERIFIED", "#166534", "#DCFCE7"),
        ("NORMALIZED_WITH_ASSUMPTION", "#1E40AF", "#DBEAFE"),
        ("WARNING_EXCLUSION_OR_DEVIATION", "#9A3412", "#FFEDD5"),
        ("NEEDS_HUMAN_REVIEW", "#9F1239", "#FFE4E6"),
        ("MISSING_EVIDENCE", "#5B21B6", "#EDE9FE"),
    ]
    sx, sy = 1034, 846
    for idx, (st, fg, bg) in enumerate(statuses):
        if idx == 3:
            sx = 1034
            sy = 900
        pw = s.pill(sx, sy, st, bg=bg, fg=fg, size=13)
        sx += int(pw) + 12

    return s


def slide_07_kb_agents() -> Slide:
    s = Slide(7)
    s.header(
        "06 · Knowledge & Extensibility",
        "System-Owned Postgres KB & Vertical Agent Studio",
        "Projects and agents stay grounded in user-uploaded specs maintained natively on PostgreSQL.",
    )

    # Left: Own KB on Postgres
    s.card(64, 212, 876, 772, fill="#FFFFFF", stroke="#E11D48", radius=16, stroke_w=2, accent_top="#E11D48")
    s.logo("postgres", 94, 240, 42)
    s.text(152, 248, "Own KB Creation & Retrieval on PostgreSQL", size=25, color="#0F172A", bold=True)

    kb_steps = [
        ("1. Multi-Format Extraction (`chunker.py`)", "Ingests `.pdf`, `.xlsx`, `.xls`, `.csv`, `.md`, `.txt`, `.json` into clean text."),
        ("2. Sliding-Window Chunking", "Splits into ~500-char chunks with 80-char overlap, preserving `source_file` and `chunk_index`."),
        ("3. PostgreSQL Persistence (`store.py`)", "Persisted in `auron_knowledge_bases` JSONB (plus `.amber_checkpoints/kb_*.json` offline fallback)."),
        ("4. Hybrid Scoring & Scale Path (`retriever.py`)", "BM25/TF-IDF + cosine similarity today; ready to scale to normalized `kb_chunks` + `pgvector` HNSW + GIN `tsvector` inside the same Postgres cluster."),
    ]
    ky = 318
    for title, desc in kb_steps:
        s.card(94, ky, 816, 148, fill="#FFF1F2", stroke="#FECDD3", radius=12, stroke_w=1)
        s.text(116, ky + 18, title.replace("`", ""), size=20, color="#9F1239", bold=True)
        s.rich_text_block(116, ky + 54, [desc], max_w=772, size=18, color="#334155", line_gap=7)
        ky += 164

    # Right: Vertical Agent Studio
    s.card(980, 212, 876, 772, fill="#FFFFFF", stroke="#059669", radius=16, stroke_w=2, accent_top="#059669")
    s.logo("auron_chip", 1010, 240, 42)
    s.text(1068, 248, "Vertical Agent Registry & Capability Mapping", size=25, color="#0F172A", bold=True)

    s.card(1010, 318, 816, 232, fill="#ECFDF5", stroke="#A7F3D0", radius=12, stroke_w=1)
    s.text(1034, 336, "Starter & Custom Vertical Agents (auron_vertical_agents)", size=20, color="#065F46", bold=True)
    s.rich_text_block(
        1034,
        374,
        [
            "• **Bid Auditor (`@bid-auditor`):** Track 3 specialist with leveling, trap auditing, OpenSandbox verification, PDF report & KB search.",
            "• **DAG Orchestrator (`@dag-orchestrator`):** Track 1 specialist for Plan DAG execution, KB search & Amber MCP tools.",
            "• **Custom Agents:** Users create domain agents via UI modal with custom system prompts, models & attached KBs.",
        ],
        max_w=768,
        size=18,
        color="#1E293B",
        line_gap=7,
        para_gap=8,
    )

    s.card(1010, 568, 816, 392, fill="#F8FAFC", stroke="#CBD5E1", radius=12, stroke_w=1)
    s.text(1034, 588, "Composable CAPABILITY_CATALOG (7 Mapped Tools)", size=20, color="#0F172A", bold=True)
    caps = [
        ("bid_leveler", "Track 3", "Unit & pricing normalization"),
        ("trap_auditor", "Track 3", "Exclusions, math & site conflict audit"),
        ("opensandbox_verify", "Track 3", "Isolated Python quote verification"),
        ("pdf_report", "Track 3", "Executive PDF audit export"),
        ("kb_search", "Track 1", "Scoped project + agent KB retrieval"),
        ("dag_planner", "Track 1", "Plan DAG inspection & execution"),
        ("mcp_tools", "Track 1", "Amber MCP tool exposure"),
    ]
    cy = 634
    for cid, trk, cdesc in caps:
        s.pill(1034, cy, cid, bg="#E2E8F0", fg="#0F172A", size=14)
        s.pill(1258, cy, trk, bg="#DCFCE7" if trk == "Track 1" else "#E0E7FF", fg="#166534" if trk == "Track 1" else "#3730A3", size=13)
        s.text(1364, cy + 5, cdesc, size=17, color="#334155")
        cy += 44

    return s


def slide_08_demo() -> Slide:
    s = Slide(8)
    s.header(
        "07 · Demo & Sample Packages",
        "End-to-End Command Center Flow & Amber MCP",
        "Three realistic multi-vendor packages built in samples/ plus one-command Compose startup.",
    )

    # Top row: 4-step workflow
    steps = [
        ("Step 1 · Ingest", "Upload BOQ, vendor PDF/Excel quotes, site photos & voice memos via Dropzone or MCP."),
        ("Step 2 · Run Plan DAG", "Planner decomposes tasks; SSE streams live node progress & grounded citations in Chat."),
        ("Step 3 · Audit Traps", "Inspector Drawer shows leveled landed costs, `v1` vs `v2` diffs, trap badges & gate decisions."),
        ("Step 4 · Export & Act", "Download formatted Audit PDF (`/report.pdf`) & issue drafted vendor Clarification RFQs."),
    ]
    sx = 64
    for idx, (st_title, st_desc) in enumerate(steps, start=1):
        s.card(sx, 212, 424, 250, fill="#FFFFFF", stroke="#CBD5E1", radius=14, stroke_w=2, accent_top="#059669")
        s.pill(sx + 22, 238, f"STEP {idx}", bg="#DCFCE7", fg="#166534", size=13)
        s.text(sx + 22, 282, st_title.split("· ")[1], size=24, color="#0F172A", bold=True)
        s.rich_text_block(sx + 22, 326, [st_desc], max_w=380, size=18, color="#334155", line_gap=7)
        sx += 456

    # Bottom left: 3 Sample packages
    s.card(64, 492, 1080, 492, fill="#FFFFFF", stroke="#CBD5E1", radius=16, stroke_w=2, accent_top="#2563EB")
    s.text(94, 522, "Included Evaluation Packages (samples/)", size=24, color="#0F172A", bold=True)
    pkgs = [
        ("`dc_mep` — Data Center MEP Package", "BOQ.xlsx · Vendor_A_v1.pdf · Vendor_A_v2_revised.pdf · Vendor_B_v1.pdf · Vendor_C_v1.xlsx · site_photo.png · site_voice_memo.wav · site_field_log.txt"),
        ("`civil_structural` — Civil & Structural Package", "BOQ.xlsx · Vendor_A_v1.pdf · Vendor_B_v1.xlsx (mixed PDF/Excel trap validation)"),
        ("`mixed_gc` — Mixed General Contracting Package", "BOQ.xlsx · Vendor_A_v1.pdf · Vendor_B_v1.xlsx (multi-unit & exclusion auditing)"),
    ]
    py = 576
    for pname, pfiles in pkgs:
        s.card(94, py, 1020, 122, fill="#F8FAFC", stroke="#E2E8F0", radius=12, stroke_w=1)
        s.rich_text_block(116, py + 16, [f"**{pname}**", pfiles], max_w=976, size=17, color="#1E293B", line_gap=6, para_gap=6)
        py += 136

    # Bottom right: Amber MCP + One-command deploy
    s.card(1176, 492, 680, 492, fill="#0F172A", stroke="#334155", radius=16, stroke_w=2, accent_top="#10B981")
    s.logo("mcp", 1206, 522, 38)
    s.text(1258, 528, "Amber MCP + Container Quickstart", size=24, color="#FFFFFF", bold=True)

    s.rich_text_block(
        1206,
        590,
        [
            "**Exposed MCP Tools (`amber-procurement`):**",
            "• `create_workspace` · `ingest_site_evidence`",
            "• `ingest_vendor_quote` · `run_agent_plan`",
            "• `resume_workspace` (returns `gate_decision`, `confidence_score`, `citations`, `latency_ms`, `estimated_cost_usd`)",
        ],
        max_w=620,
        size=18,
        color="#CBD5E1",
        line_gap=7,
        para_gap=8,
    )

    s.card(1206, 828, 620, 128, fill="#1E293B", stroke="#475569", radius=12, stroke_w=1)
    s.text(1226, 846, "Run Full 4-Container Stack:", size=16, color="#34D399", bold=True)
    s.text(1226, 882, "docker compose up --build   # or podman compose", size=18, color="#F8FAFC", mono=True)
    s.text(1226, 916, "http://localhost:3000  (UI)  |  :8000  |  :8080  |  :5432", size=15, color="#94A3B8", mono=True)

    return s


def slide_09_roadmap() -> Slide:
    s = Slide(9)
    s.header(
        "08 · Enterprise Scalability & Roadmap",
        "From Hackathon Stack to Enterprise Workspace & Data Mesh",
        "Designed to plug into enterprise identity, productivity suites, and analytical data warehouses without rewriting the core.",
    )

    # Left: M365 & Google Workspace
    s.card(64, 212, 576, 592, fill="#FFFFFF", stroke="#0D9488", radius=16, stroke_w=2, accent_top="#0D9488")
    s.logo("microsoft", 92, 240, 38)
    s.logo("google", 138, 240, 38)
    s.text(192, 246, "Workplace Suites (Future)", size=23, color="#0F172A", bold=True)
    s.pill(92, 294, "LIVE USER-DELEGATED OAUTH2 • NO KB COPY", bg="#CCFBF1", fg="#115E59", size=13)
    s.rich_text_block(
        92,
        344,
        [
            "**Microsoft 365 (MS Graph):** Query SharePoint, OneDrive, Outlook Email, Calendar, Teams & Planner via Entra ID OAuth2.",
            "**Google Workspace APIs:** Query Google Drive, Docs, Sheets, Gmail & Calendar via Google OAuth2.",
            "**Security Boundary:** Delegated tokens run only for signed-in Command Center UI users—preserving source ACLs with zero silent KB replication.",
        ],
        max_w=520,
        size=18,
        color="#334155",
        line_gap=8,
        para_gap=14,
    )

    # Middle: 5 Data Warehouses
    s.card(672, 212, 624, 592, fill="#FFFFFF", stroke="#7C3AED", radius=16, stroke_w=2, accent_top="#7C3AED")
    s.logo("mcp", 700, 240, 38)
    s.text(754, 246, "Unified MCP Data Gateway (Future)", size=23, color="#0F172A", bold=True)
    s.pill(700, 294, "GOVERNED READ-ONLY SQL & NL2SQL • NO ETL", bg="#EDE9FE", fg="#5B21B6", size=13)

    wh_list = [
        ("databricks", "Databricks", "SQL Statement API · Genie · Unity Catalog"),
        ("snowflake", "Snowflake", "SQL REST API · Cortex · Role-scoped WH"),
        ("fabric", "Microsoft Fabric", "Warehouse & OneLake SQL Endpoint"),
        ("redshift", "Amazon Redshift", "Redshift Data API · Serverless / RA3"),
        ("bigquery", "Google BigQuery", "BigQuery SQL & Storage Read API"),
    ]
    wy = 348
    for icon, wname, wsub in wh_list:
        s.card(700, wy, 568, 82, fill="#F5F3FF", stroke="#DDD6FE", radius=10, stroke_w=1)
        s.logo(icon, 716, wy + 19, 44)
        s.text(776, wy + 16, wname, size=19, color="#4C1D95", bold=True)
        s.text(776, wy + 46, wsub, size=15, color="#475569")
        wy += 90

    # Right: Postgres & Production Hardening
    s.card(1328, 212, 528, 592, fill="#FFFFFF", stroke="#E11D48", radius=16, stroke_w=2, accent_top="#E11D48")
    s.logo("postgres", 1356, 240, 38)
    s.text(1410, 246, "Platform Scale Path", size=23, color="#0F172A", bold=True)
    s.pill(1356, 294, "POSTGRES-FIRST INFRASTRUCTURE", bg="#FFE4E6", fg="#9F1239", size=13)
    s.rich_text_block(
        1356,
        344,
        [
            "**Postgres-Native Hybrid RAG:** Evolve `auron_knowledge_bases` into normalized `kb_chunks` with `pgvector` HNSW + GIN `tsvector` FTS.",
            "**Binary Offload:** Move raw PDFs, photos & audio to Object Storage while Postgres holds metadata & chunks.",
            "**Redis + Ingress + Vault:** Add TLS Ingress (`:443`), Redis SSE/SQL caching, and OTel cost & latency observability.",
        ],
        max_w=472,
        size=18,
        color="#334155",
        line_gap=8,
        para_gap=14,
    )

    # Closing punchline banner
    s.card(64, 836, 1792, 148, fill="#0B1220", stroke="#10B981", radius=16, stroke_w=2)
    s.logo("auron_chip", 94, 868, 64)
    s.text(182, 868, "Auron (AURAON) — Ready for Real-World Procurement", size=28, color="#FFFFFF", bold=True)
    s.text(
        182,
        916,
        "Multimodal site intelligence  •  Deterministic Rust arithmetic  •  Crash-resilient Plan DAG  •  Amber MCP & Postgres-native KB",
        size=20,
        color="#6EE7B7",
    )

    return s


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    arch_png = repo_root / "docs" / "architecture" / "auron-architecture.png"
    slides_dir = repo_root / "docs" / "hackathon" / "slides"
    pdf_path = repo_root / "docs" / "hackathon" / "auron-hackathon-deck.pdf"
    slides_dir.mkdir(parents=True, exist_ok=True)

    slides = [
        slide_01_title(),
        slide_02_problem(),
        slide_03_solution(),
        slide_04_architecture(arch_png),
        slide_05_dag(),
        slide_06_math(),
        slide_07_kb_agents(),
        slide_08_demo(),
        slide_09_roadmap(),
    ]

    imgs: list[Image.Image] = []
    for s in slides:
        out_png = slides_dir / f"slide_{s.num:02d}.png"
        s.img.save(out_png, format="PNG", optimize=True)
        imgs.append(s.img)
        print(f"Saved {out_png}")

    imgs[0].save(
        pdf_path,
        format="PDF",
        resolution=150.0,
        save_all=True,
        append_images=imgs[1:],
    )
    print(f"Generated 9-page PDF deck: {pdf_path}")


if __name__ == "__main__":
    main()
