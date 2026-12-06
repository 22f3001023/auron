#!/usr/bin/env python3
"""Generate the Auron (AURAON) Architecture Diagram in both SVG and high-DPI PNG formats,
complete with an Auron Chip logo and vector brand logos for all platforms & core services.

Outputs:
  - docs/architecture/auron-architecture.svg
  - docs/architecture/auron-architecture.png
"""

from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# Logical canvas dimensions (rendered at 2x for ultra-crisp PNG)
WIDTH = 2120
HEIGHT = 1510
SCALE = 2

FONT_REGULAR = "/System/Library/Fonts/Supplemental/Arial.ttf"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_MONO = "/System/Library/Fonts/SFNSMono.ttf"

PALETTE = {
    "bg": "#F8FAFC",
    "text_dark": "#0F172A",
    "text_muted": "#475569",
    "text_subtle": "#64748B",
    "white": "#FFFFFF",
    # Zones & Cards
    "blue_fill": "#EFF6FF",
    "blue_stroke": "#2563EB",
    "blue_header": "#1D4ED8",
    "indigo_fill": "#EEF2FF",
    "indigo_stroke": "#4F46E5",
    "indigo_header": "#3730A3",
    "green_fill": "#ECFDF5",
    "green_stroke": "#059669",
    "green_header": "#047857",
    "teal_fill": "#F0FDFA",
    "teal_stroke": "#0D9488",
    "teal_header": "#0F766E",
    "purple_fill": "#F5F3FF",
    "purple_stroke": "#7C3AED",
    "purple_header": "#6D28D9",
    "amber_fill": "#FFFBEB",
    "amber_stroke": "#D97706",
    "amber_header": "#B45309",
    "rose_fill": "#FFF1F2",
    "rose_stroke": "#E11D48",
    "rose_header": "#BE123C",
    "sand_fill": "#FEFCE8",
    "sand_stroke": "#CA8A04",
    "sand_header": "#A16207",
    "slate_fill": "#F1F5F9",
    "slate_stroke": "#64748B",
    "slate_header": "#334155",
    # Badges
    "badge_current_bg": "#DCFCE7",
    "badge_current_fg": "#166534",
    "badge_future_bg": "#EDE9FE",
    "badge_future_fg": "#5B21B6",
    "badge_proto_bg": "#FEF3C7",
    "badge_proto_fg": "#92400E",
    # Arrows
    "arrow_solid": "#334155",
    "arrow_blue": "#2563EB",
    "arrow_indigo": "#4F46E5",
    "arrow_purple": "#7C3AED",
    "arrow_teal": "#0D9488",
    "arrow_amber": "#D97706",
    "arrow_rose": "#E11D48",
}

_BOLD_TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*)")


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = color.lstrip("#")
    return tuple(int(color[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


@dataclass
class Box:
    x: float
    y: float
    w: float
    h: float
    title: str
    lines: list[str] = field(default_factory=list)
    fill: str = "#FFFFFF"
    stroke: str = "#64748B"
    title_color: str = "#0F172A"
    body_color: str = "#334155"
    dashed: bool = False
    radius: float = 10.0
    stroke_width: float = 2.0
    badge: str | None = None
    badge_bg: str = "#DCFCE7"
    badge_fg: str = "#166534"
    icon: str | None = None
    icon_size: float = 26.0
    title_size: int = 15
    body_size: int = 12
    padding: float = 14.0


@dataclass
class Arrow:
    points: list[tuple[float, float]]
    color: str = "#334155"
    dashed: bool = False
    label: str | None = None
    label_pos: tuple[float, float] | None = None
    bidirectional: bool = False
    width: float = 2.2


class DualCanvas:
    """Renders identical geometry & vector logos to SVG and a 2x-resolution Pillow PNG."""

    def __init__(self, width: int, height: int, scale: int = 2) -> None:
        self.width = width
        self.height = height
        self.scale = scale
        self.svg_parts: list[str] = []
        self.img = Image.new("RGB", (width * scale, height * scale), hex_to_rgb(PALETTE["bg"]))
        self.draw = ImageDraw.Draw(self.img)
        self._font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def font(self, path: str, size: int) -> ImageFont.FreeTypeFont:
        key = (path, size)
        if key not in self._font_cache:
            self._font_cache[key] = ImageFont.truetype(path, round(size * self.scale))
        return self._font_cache[key]

    def text_width(self, text: str, path: str, size: float) -> float:
        f = self.font(path, round(size))
        bbox = self.draw.textbbox((0, 0), text, font=f)
        return (bbox[2] - bbox[0]) / self.scale

    def _tokenize_inline(self, text: str) -> list[tuple[str, bool]]:
        tokens: list[tuple[str, bool]] = []
        for part in _BOLD_TOKEN_RE.split(text):
            if not part:
                continue
            is_bold = part.startswith("**") and part.endswith("**") and len(part) > 4
            clean = part[2:-2] if is_bold else part
            for word in clean.split(" "):
                if word:
                    tokens.append((word, is_bold))
        return tokens

    def wrap_rich_line(self, text: str, max_w: float, size: int) -> list[list[tuple[str, bool]]]:
        if not text.strip():
            return [[]]
        tokens = self._tokenize_inline(text)
        if not tokens:
            return [[]]
        lines: list[list[tuple[str, bool]]] = []
        cur_line: list[tuple[str, bool]] = []
        cur_w = 0.0
        space_w = self.text_width(" ", FONT_REGULAR, size)

        for word, is_bold in tokens:
            font_path = FONT_BOLD if is_bold else FONT_REGULAR
            ww = self.text_width(word, font_path, size)
            add_w = ww if not cur_line else space_w + ww
            if cur_line and cur_w + add_w > max_w:
                lines.append(cur_line)
                cur_line = [(word, is_bold)]
                cur_w = ww
            else:
                cur_line.append((word, is_bold))
                cur_w += add_w
        if cur_line:
            lines.append(cur_line)
        return lines

    def wrap_plain(self, text: str, max_w: float, path: str, size: int) -> list[str]:
        words = text.split()
        if not words:
            return []
        lines: list[str] = []
        cur = words[0]
        for w in words[1:]:
            candidate = f"{cur} {w}"
            if self.text_width(candidate, path, size) <= max_w:
                cur = candidate
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
        return lines

    def _s(self, v: float) -> float:
        return v * self.scale

    def _draw_dashed_line_pil(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: tuple[int, int, int],
        width_px: int,
        dash: float,
        gap: float,
    ) -> None:
        dx = x2 - x1
        dy = y2 - y1
        dist = math.hypot(dx, dy)
        if dist == 0:
            return
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        while pos < dist:
            end = min(dist, pos + dash)
            self.draw.line(
                [(x1 + ux * pos, y1 + uy * pos), (x1 + ux * end, y1 + uy * end)],
                fill=color,
                width=width_px,
            )
            pos += dash + gap

    def _draw_dashed_rect_pil(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        radius: float,
        fill: str | None,
        stroke: str | None,
        stroke_width: float,
        dashed: bool,
    ) -> None:
        sx, sy, sw, sh = self._s(x), self._s(y), self._s(w), self._s(h)
        sr = self._s(radius)
        sw_px = max(1, round(self._s(stroke_width))) if stroke else 0
        self.draw.rounded_rectangle(
            [sx, sy, sx + sw, sy + sh],
            radius=sr,
            fill=hex_to_rgb(fill) if fill else None,
            outline=None if (dashed or not stroke) else hex_to_rgb(stroke),
            width=0 if (dashed or not stroke) else sw_px,
        )
        if dashed and stroke:
            dash = self._s(8)
            gap = self._s(5)
            col = hex_to_rgb(stroke)
            segments = [
                ((sx + sr, sy), (sx + sw - sr, sy)),
                ((sx + sw, sy + sr), (sx + sw, sy + sh - sr)),
                ((sx + sw - sr, sy + sh), (sx + sr, sy + sh)),
                ((sx, sy + sh - sr), (sx, sy + sr)),
            ]
            for (x1, y1), (x2, y2) in segments:
                self._draw_dashed_line_pil(x1, y1, x2, y2, col, sw_px, dash, gap)
            d = sr * 2
            if d > 0:
                self.draw.arc([sx, sy, sx + d, sy + d], 180, 270, fill=col, width=sw_px)
                self.draw.arc([sx + sw - d, sy, sx + sw, sy + d], 270, 360, fill=col, width=sw_px)
                self.draw.arc([sx + sw - d, sy + sh - d, sx + sw, sy + sh], 0, 90, fill=col, width=sw_px)
                self.draw.arc([sx, sy + sh - d, sx + d, sy + sh], 90, 180, fill=col, width=sw_px)

    def draw_rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        fill: str | None,
        stroke: str | None,
        radius: float = 10.0,
        stroke_width: float = 2.0,
        dashed: bool = False,
    ) -> None:
        self._draw_dashed_rect_pil(x, y, w, h, radius, fill, stroke, stroke_width, dashed)
        dash_attr = ' stroke-dasharray="8,5"' if dashed else ""
        fill_attr = fill if fill else "none"
        stroke_attr = stroke if stroke else "none"
        self.svg_parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{fill_attr}" stroke="{stroke_attr}" stroke-width="{stroke_width}"{dash_attr}/>'
        )

    def draw_circle(
        self,
        cx: float,
        cy: float,
        r: float,
        fill: str | None,
        stroke: str | None = None,
        stroke_width: float = 1.5,
    ) -> None:
        sx, sy, sr = self._s(cx), self._s(cy), self._s(r)
        sw_px = max(1, round(self._s(stroke_width))) if stroke else 0
        self.draw.ellipse(
            [sx - sr, sy - sr, sx + sr, sy + sr],
            fill=hex_to_rgb(fill) if fill else None,
            outline=hex_to_rgb(stroke) if stroke else None,
            width=sw_px,
        )
        fill_attr = fill if fill else "none"
        stroke_attr = stroke if stroke else "none"
        self.svg_parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill_attr}" '
            f'stroke="{stroke_attr}" stroke-width="{stroke_width}"/>'
        )

    def draw_polygon(
        self,
        pts: list[tuple[float, float]],
        fill: str | None,
        stroke: str | None = None,
        stroke_width: float = 1.0,
    ) -> None:
        spts = [(self._s(px), self._s(py)) for px, py in pts]
        self.draw.polygon(
            spts,
            fill=hex_to_rgb(fill) if fill else None,
            outline=hex_to_rgb(stroke) if stroke else None,
        )
        pts_str = " ".join(f"{px:.2f},{py:.2f}" for px, py in pts)
        fill_attr = fill if fill else "none"
        stroke_attr = stroke if stroke else "none"
        self.svg_parts.append(
            f'<polygon points="{pts_str}" fill="{fill_attr}" '
            f'stroke="{stroke_attr}" stroke-width="{stroke_width}" stroke-linejoin="round"/>'
        )

    def draw_line(
        self,
        p1: tuple[float, float],
        p2: tuple[float, float],
        color: str,
        width: float = 2.0,
    ) -> None:
        w_px = max(1, round(self._s(width)))
        self.draw.line(
            [(self._s(p1[0]), self._s(p1[1])), (self._s(p2[0]), self._s(p2[1]))],
            fill=hex_to_rgb(color),
            width=w_px,
        )
        self.svg_parts.append(
            f'<line x1="{p1[0]:.2f}" y1="{p1[1]:.2f}" x2="{p2[0]:.2f}" y2="{p2[1]:.2f}" '
            f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'
        )

    def draw_arc_ring(
        self,
        cx: float,
        cy: float,
        r_outer: float,
        r_inner: float,
        start_deg: float,
        end_deg: float,
        color: str,
        steps: int = 18,
    ) -> None:
        """Draw a clean annular sector polygon (used for Google 'G' ring)."""
        pts: list[tuple[float, float]] = []
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            pts.append((cx + r_outer * math.cos(a), cy + r_outer * math.sin(a)))
        for i in range(steps, -1, -1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            pts.append((cx + r_inner * math.cos(a), cy + r_inner * math.sin(a)))
        self.draw_polygon(pts, fill=color)

    def draw_text(
        self,
        x: float,
        y: float,
        text: str,
        size: float = 13,
        color: str = "#0F172A",
        bold: bool = False,
        mono: bool = False,
        anchor: str = "start",
    ) -> None:
        path = FONT_MONO if mono else (FONT_BOLD if bold else FONT_REGULAR)
        f = self.font(path, round(size))
        tw = self.text_width(text, path, size)
        px = x
        if anchor == "middle":
            px = x - tw / 2.0
        elif anchor == "end":
            px = x - tw
        self.draw.text((self._s(px), self._s(y - size * 0.85)), text, font=f, fill=hex_to_rgb(color))

        family = "'SFMono-Regular', Menlo, monospace" if mono else "'Arial', 'Helvetica Neue', sans-serif"
        weight = "700" if bold else "400"
        esc = html.escape(text)
        self.svg_parts.append(
            f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc}</text>'
        )

    def draw_rich_line(
        self,
        x: float,
        y: float,
        tokens: list[tuple[str, bool]],
        size: int,
        color: str,
    ) -> None:
        if not tokens:
            return
        cur_x = x
        space_w = self.text_width(" ", FONT_REGULAR, size)
        for idx, (word, is_bold) in enumerate(tokens):
            if idx > 0:
                cur_x += space_w
            self.draw_text(cur_x, y, word, size=size, color=color, bold=is_bold)
            cur_x += self.text_width(word, FONT_BOLD if is_bold else FONT_REGULAR, size)

    def draw_pill(
        self,
        x: float,
        y: float,
        label: str,
        bg: str,
        fg: str,
        size: int = 10,
        anchor: str = "start",
    ) -> float:
        pad_x = 8.0
        h = size + 9.0
        tw = self.text_width(label, FONT_BOLD, size)
        w = tw + pad_x * 2
        rx = x - w if anchor == "end" else x
        self.draw_rect(rx, y, w, h, fill=bg, stroke=bg, radius=h / 2.0, stroke_width=0.5)
        self.draw_text(rx + pad_x, y + size + 2.5, label, size=size, color=fg, bold=True)
        return w

    # ------------------------------------------------------------------
    # VECTOR BRAND & COMPONENT LOGOS
    # ------------------------------------------------------------------
    def draw_logo(self, kind: str, x: float, y: float, size: float = 26.0) -> None:
        """Render a crisp vector brand/component logo inside square [x, y, size, size]."""
        cx = x + size / 2.0
        cy = y + size / 2.0
        u = size / 24.0  # normalized 24x24 icon grid

        if kind == "auron_chip":
            # Signature Auron microchip logo: pins on all 4 sides + dark silicon die + glowing 'A' core
            pin_col = "#059669"
            for offset in (-5.5, 0.0, 5.5):
                # Top & Bottom pins
                self.draw_line((cx + offset * u, y + 1.0 * u), (cx + offset * u, y + 4.5 * u), pin_col, 2.0 * u)
                self.draw_line((cx + offset * u, y + 19.5 * u), (cx + offset * u, y + 23.0 * u), pin_col, 2.0 * u)
                # Left & Right pins
                self.draw_line((x + 1.0 * u, cy + offset * u), (x + 4.5 * u, cy + offset * u), pin_col, 2.0 * u)
                self.draw_line((x + 19.5 * u, cy + offset * u), (x + 23.0 * u, cy + offset * u), pin_col, 2.0 * u)
            # Outer chip package
            self.draw_rect(x + 4.0 * u, y + 4.0 * u, 16.0 * u, 16.0 * u, fill="#0F172A", stroke="#10B981", radius=3.5 * u, stroke_width=1.6 * u)
            # Inner silicon die
            self.draw_rect(x + 6.8 * u, y + 6.8 * u, 10.4 * u, 10.4 * u, fill="#064E3B", stroke="#34D399", radius=2.0 * u, stroke_width=1.0 * u)
            # Stylized geometric 'A' peak + crossbar inside die
            self.draw_polygon(
                [
                    (cx, y + 8.3 * u),
                    (x + 15.2 * u, y + 15.6 * u),
                    (x + 13.4 * u, y + 15.6 * u),
                    (cx, y + 11.1 * u),
                    (x + 10.6 * u, y + 15.6 * u),
                    (x + 8.8 * u, y + 15.6 * u),
                ],
                fill="#ECFDF5",
            )
            self.draw_line((x + 10.3 * u, y + 13.8 * u), (x + 13.7 * u, y + 13.8 * u), "#34D399", 1.3 * u)

        elif kind == "microsoft":
            # Classic 4-pane Microsoft logo (M365 & Entra ID)
            self.draw_rect(x, y, size, size, fill="#FFFFFF", stroke="#CBD5E1", radius=5.0, stroke_width=1.0)
            g = 1.4 * u
            pane = 7.4 * u
            sx = x + 3.8 * u
            sy = y + 3.8 * u
            self.draw_rect(sx, sy, pane, pane, fill="#F25022", stroke=None, radius=0.8)
            self.draw_rect(sx + pane + g, sy, pane, pane, fill="#7FBA00", stroke=None, radius=0.8)
            self.draw_rect(sx, sy + pane + g, pane, pane, fill="#00A4EF", stroke=None, radius=0.8)
            self.draw_rect(sx + pane + g, sy + pane + g, pane, pane, fill="#FFB900", stroke=None, radius=0.8)

        elif kind == "google":
            # Iconic 4-color Google 'G' mark
            self.draw_rect(x, y, size, size, fill="#FFFFFF", stroke="#CBD5E1", radius=5.0, stroke_width=1.0)
            r_out, r_in = 8.4 * u, 4.9 * u
            # Red top, Yellow left, Green bottom, Blue right-bottom + bar
            self.draw_arc_ring(cx, cy, r_out, r_in, 215, 325, "#EA4335")
            self.draw_arc_ring(cx, cy, r_out, r_in, 145, 218, "#FBBC05")
            self.draw_arc_ring(cx, cy, r_out, r_in, 40, 148, "#34A853")
            self.draw_arc_ring(cx, cy, r_out, r_in, -8, 43, "#4285F4")
            self.draw_rect(cx - 0.3 * u, cy - 1.6 * u, 8.6 * u, 3.2 * u, fill="#4285F4", stroke=None, radius=0.6)

        elif kind == "databricks":
            # Databricks stacked isometric red-orange brick chevrons
            self.draw_rect(x, y, size, size, fill="#FFF5F5", stroke="#FECACA", radius=5.0, stroke_width=1.0)
            col_top = "#FF3621"
            col_mid = "#E02916"
            col_bot = "#B91C1C"
            # Top diamond
            self.draw_polygon(
                [(cx, y + 3.2 * u), (x + 20.0 * u, y + 7.2 * u), (cx, y + 11.2 * u), (x + 4.0 * u, y + 7.2 * u)],
                fill=col_top,
            )
            # Middle chevron
            self.draw_polygon(
                [(x + 4.0 * u, y + 10.6 * u), (cx, y + 14.5 * u), (x + 20.0 * u, y + 10.6 * u), (x + 20.0 * u, y + 13.0 * u), (cx, y + 16.8 * u), (x + 4.0 * u, y + 13.0 * u)],
                fill=col_mid,
            )
            # Bottom chevron
            self.draw_polygon(
                [(x + 4.0 * u, y + 15.2 * u), (cx, y + 19.1 * u), (x + 20.0 * u, y + 15.2 * u), (x + 20.0 * u, y + 17.6 * u), (cx, y + 21.4 * u), (x + 4.0 * u, y + 17.6 * u)],
                fill=col_bot,
            )

        elif kind == "snowflake":
            # Snowflake 6-arm cyan crystal
            self.draw_rect(x, y, size, size, fill="#F0F9FF", stroke="#BAE6FD", radius=5.0, stroke_width=1.0)
            scol = "#29B5E8"
            for i in range(6):
                a = math.radians(i * 60 - 90)
                x2 = cx + 8.6 * u * math.cos(a)
                y2 = cy + 8.6 * u * math.sin(a)
                self.draw_line((cx, cy), (x2, y2), scol, 1.9 * u)
                # Little V branches
                bx = cx + 5.3 * u * math.cos(a)
                by = cy + 5.3 * u * math.sin(a)
                for da in (-0.65, 0.65):
                    tx = bx + 2.8 * u * math.cos(a + da)
                    ty = by + 2.8 * u * math.sin(a + da)
                    self.draw_line((bx, by), (tx, ty), scol, 1.4 * u)
            self.draw_circle(cx, cy, 2.2 * u, fill="#FFFFFF", stroke=scol, stroke_width=1.4 * u)

        elif kind == "fabric":
            # Microsoft Fabric layered teal-emerald folded ribbons
            self.draw_rect(x, y, size, size, fill="#ECFDF5", stroke="#A7F3D0", radius=5.0, stroke_width=1.0)
            # Back dark-teal ribbon
            self.draw_polygon(
                [(x + 4.5 * u, y + 17.5 * u), (x + 11.5 * u, y + 5.0 * u), (x + 19.5 * u, y + 5.0 * u), (x + 12.5 * u, y + 17.5 * u)],
                fill="#0F766E",
            )
            # Mid emerald ribbon
            self.draw_polygon(
                [(x + 5.0 * u, y + 19.8 * u), (x + 9.2 * u, y + 9.5 * u), (x + 18.2 * u, y + 9.5 * u), (x + 13.8 * u, y + 19.8 * u)],
                fill="#10B981",
            )
            # Highlight fold
            self.draw_polygon(
                [(x + 7.2 * u, y + 14.5 * u), (x + 15.8 * u, y + 14.5 * u), (x + 13.8 * u, y + 19.8 * u), (x + 5.0 * u, y + 19.8 * u)],
                fill="#34D399",
            )

        elif kind == "redshift":
            # Amazon Redshift: central orange/crimson cube flanked by data pillars
            self.draw_rect(x, y, size, size, fill="#FFF1F2", stroke="#FECDD3", radius=5.0, stroke_width=1.0)
            # Left & right pillars
            self.draw_rect(x + 3.4 * u, y + 6.5 * u, 3.2 * u, 11.0 * u, fill="#FB7185", stroke=None, radius=1.2)
            self.draw_rect(x + 17.4 * u, y + 6.5 * u, 3.2 * u, 11.0 * u, fill="#BE123C", stroke=None, radius=1.2)
            # Central 3D prism
            self.draw_polygon([(cx, y + 4.0 * u), (x + 16.4 * u, y + 7.4 * u), (cx, y + 10.8 * u), (x + 7.6 * u, y + 7.4 * u)], fill="#F97316")
            self.draw_polygon([(x + 7.6 * u, y + 7.4 * u), (cx, y + 10.8 * u), (cx, y + 19.8 * u), (x + 7.6 * u, y + 16.6 * u)], fill="#E11D48")
            self.draw_polygon([(cx, y + 10.8 * u), (x + 16.4 * u, y + 7.4 * u), (x + 16.4 * u, y + 16.6 * u), (cx, y + 19.8 * u)], fill="#9F1239")

        elif kind == "bigquery":
            # Google BigQuery: Google Cloud blue hexagon + white magnifying glass & bars
            self.draw_rect(x, y, size, size, fill="#EFF6FF", stroke="#BFDBFE", radius=5.0, stroke_width=1.0)
            hex_pts = []
            for i in range(6):
                a = math.radians(i * 60)
                hex_pts.append((cx + 9.6 * u * math.cos(a), cy + 9.6 * u * math.sin(a)))
            self.draw_polygon(hex_pts, fill="#4285F4")
            self.draw_circle(cx - 1.2 * u, cy - 1.0 * u, 4.6 * u, fill="#1D4ED8", stroke="#FFFFFF", stroke_width=1.7 * u)
            self.draw_line((cx + 2.2 * u, cy + 2.2 * u), (cx + 5.6 * u, cy + 5.6 * u), "#FFFFFF", 2.2 * u)
            # Tiny data bars inside lens
            self.draw_line((cx - 2.6 * u, cy + 0.6 * u), (cx - 2.6 * u, cy - 1.4 * u), "#93C5FD", 1.3 * u)
            self.draw_line((cx - 1.0 * u, cy + 0.6 * u), (cx - 1.0 * u, cy - 2.8 * u), "#FFFFFF", 1.3 * u)
            self.draw_line((cx + 0.6 * u, cy + 0.6 * u), (cx + 0.6 * u, cy - 0.6 * u), "#93C5FD", 1.3 * u)

        elif kind == "nextjs":
            # Next.js dark circle with clean N
            self.draw_circle(cx, cy, 11.2 * u, fill="#0F172A", stroke="#334155", stroke_width=1.2)
            self.draw_line((cx - 4.2 * u, cy + 4.8 * u), (cx - 4.2 * u, cy - 4.8 * u), "#FFFFFF", 2.1 * u)
            self.draw_line((cx - 4.2 * u, cy - 4.8 * u), (cx + 4.6 * u, cy + 5.2 * u), "#FFFFFF", 2.1 * u)
            self.draw_line((cx + 4.2 * u, cy + 2.0 * u), (cx + 4.2 * u, cy - 4.8 * u), "#FFFFFF", 2.1 * u)

        elif kind == "fastapi":
            # FastAPI teal circle with lightning bolt
            self.draw_circle(cx, cy, 11.2 * u, fill="#059669", stroke="#047857", stroke_width=1.2)
            self.draw_polygon(
                [
                    (cx + 1.4 * u, cy - 6.8 * u),
                    (cx - 4.6 * u, cy + 0.8 * u),
                    (cx - 0.2 * u, cy + 0.8 * u),
                    (cx - 1.6 * u, cy + 6.8 * u),
                    (cx + 4.8 * u, cy - 0.8 * u),
                    (cx + 0.3 * u, cy - 0.8 * u),
                ],
                fill="#FFFFFF",
            )

        elif kind == "rust":
            # Rust-style gear badge
            self.draw_circle(cx, cy, 10.2 * u, fill="#3730A3", stroke="#4F46E5", stroke_width=1.5)
            for i in range(8):
                a = math.radians(i * 45)
                tx = cx + 10.6 * u * math.cos(a)
                ty = cy + 10.6 * u * math.sin(a)
                self.draw_circle(tx, ty, 2.0 * u, fill="#3730A3", stroke=None)
            self.draw_circle(cx, cy, 7.6 * u, fill="#EEF2FF", stroke="#3730A3", stroke_width=1.2)
            self.draw_text(cx, cy + 4.2 * u, "R", size=11.5 * u, color="#3730A3", bold=True, anchor="middle")

        elif kind == "postgres":
            # PostgreSQL elephant-shield / cylinder badge
            self.draw_rect(x, y, size, size, fill="#336791", stroke="#1E3A8A", radius=6.0, stroke_width=1.2)
            # Database cylinder rings
            self.draw_rect(x + 5.0 * u, y + 6.0 * u, 14.0 * u, 12.0 * u, fill="#FFFFFF", stroke=None, radius=3.5 * u)
            self.draw_line((x + 5.5 * u, y + 9.5 * u), (x + 18.5 * u, y + 9.5 * u), "#336791", 1.4 * u)
            self.draw_line((x + 5.5 * u, y + 13.5 * u), (x + 18.5 * u, y + 13.5 * u), "#336791", 1.4 * u)
            self.draw_text(cx, y + 18.0 * u, "PG", size=7.2 * u, color="#1E3A8A", bold=True, anchor="middle")

        elif kind == "redis":
            # Redis red stacked isometric tiles
            self.draw_rect(x, y, size, size, fill="#FEF2F2", stroke="#FECACA", radius=5.0, stroke_width=1.0)
            for dy, col in ((4.0, "#B91C1C"), (1.5, "#DC2626"), (-1.0, "#EF4444")):
                self.draw_polygon(
                    [
                        (cx, cy + (dy - 4.2) * u),
                        (cx + 7.8 * u, cy + dy * u),
                        (cx, cy + (dy + 4.2) * u),
                        (cx - 7.8 * u, cy + dy * u),
                    ],
                    fill=col,
                    stroke="#FFFFFF",
                    stroke_width=0.7,
                )

        elif kind == "portkey":
            # Portkey golden key / gateway badge
            self.draw_rect(x, y, size, size, fill="#FEF3C7", stroke="#F59E0B", radius=5.5, stroke_width=1.2)
            self.draw_circle(cx - 3.6 * u, cy, 4.2 * u, fill="#D97706", stroke="#78350F", stroke_width=1.0)
            self.draw_circle(cx - 3.6 * u, cy, 1.7 * u, fill="#FEF3C7", stroke=None)
            self.draw_line((cx + 0.5 * u, cy), (cx + 8.0 * u, cy), "#92400E", 2.4 * u)
            self.draw_line((cx + 4.6 * u, cy), (cx + 4.6 * u, cy + 3.6 * u), "#92400E", 2.0 * u)
            self.draw_line((cx + 7.4 * u, cy), (cx + 7.4 * u, cy + 2.8 * u), "#92400E", 2.0 * u)

        elif kind == "sandbox":
            # OpenSandbox isolated isometric cube
            self.draw_rect(x, y, size, size, fill="#FFFBEB", stroke="#F59E0B", radius=5.5, stroke_width=1.2)
            self.draw_polygon([(cx, y + 4.2 * u), (x + 19.2 * u, y + 8.2 * u), (cx, y + 12.2 * u), (x + 4.8 * u, y + 8.2 * u)], fill="#FBBF24")
            self.draw_polygon([(x + 4.8 * u, y + 8.2 * u), (cx, y + 12.2 * u), (cx, y + 20.0 * u), (x + 4.8 * u, y + 16.0 * u)], fill="#D97706")
            self.draw_polygon([(cx, y + 12.2 * u), (x + 19.2 * u, y + 8.2 * u), (x + 19.2 * u, y + 16.0 * u), (cx, y + 20.0 * u)], fill="#B45309")

        elif kind == "mcp":
            # MCP protocol node-bridge icon
            self.draw_rect(x, y, size, size, fill="#F5F3FF", stroke="#C4B5FD", radius=5.5, stroke_width=1.2)
            self.draw_line((x + 6.5 * u, y + 7.5 * u), (x + 17.5 * u, cy), "#6D28D9", 2.0 * u)
            self.draw_line((x + 6.5 * u, y + 16.5 * u), (x + 17.5 * u, cy), "#6D28D9", 2.0 * u)
            self.draw_circle(x + 6.5 * u, y + 7.5 * u, 2.8 * u, fill="#7C3AED", stroke="#FFFFFF", stroke_width=1.0)
            self.draw_circle(x + 6.5 * u, y + 16.5 * u, 2.8 * u, fill="#7C3AED", stroke="#FFFFFF", stroke_width=1.0)
            self.draw_circle(x + 17.5 * u, cy, 3.2 * u, fill="#4F46E5", stroke="#FFFFFF", stroke_width=1.0)

        elif kind == "storage":
            # Object/Blob bucket stack icon
            self.draw_rect(x, y, size, size, fill="#FFFBEB", stroke="#FCD34D", radius=5.0, stroke_width=1.0)
            self.draw_polygon([(x + 5.5 * u, y + 7.0 * u), (x + 18.5 * u, y + 7.0 * u), (x + 16.6 * u, y + 19.2 * u), (x + 7.4 * u, y + 19.2 * u)], fill="#D97706")
            self.draw_line((x + 6.2 * u, y + 11.2 * u), (x + 17.8 * u, y + 11.2 * u), "#FEF3C7", 1.5 * u)

        elif kind == "docker":
            # Container / Docker stacked blocks icon
            self.draw_rect(x, y, size, size, fill="#EFF6FF", stroke="#93C5FD", radius=5.0, stroke_width=1.0)
            for bx, by in ((5, 11), (9.5, 11), (14, 11), (9.5, 6.5), (14, 6.5)):
                self.draw_rect(x + bx * u, y + by * u, 3.8 * u, 3.6 * u, fill="#2563EB", stroke=None, radius=0.6)
            self.draw_polygon([(x + 4.0 * u, y + 15.8 * u), (x + 20.0 * u, y + 15.8 * u), (x + 17.8 * u, y + 19.5 * u), (x + 6.0 * u, y + 19.5 * u)], fill="#1D4ED8")

        elif kind == "shield":
            # TLS / Security shield-lock icon
            self.draw_rect(x, y, size, size, fill="#FFFBEB", stroke="#FCD34D", radius=5.0, stroke_width=1.0)
            self.draw_polygon(
                [(cx, y + 4.0 * u), (x + 19.0 * u, y + 7.2 * u), (x + 17.6 * u, y + 15.0 * u), (cx, y + 20.5 * u), (x + 6.4 * u, y + 15.0 * u), (x + 5.0 * u, y + 7.2 * u)],
                fill="#D97706",
            )
            self.draw_rect(cx - 2.6 * u, cy - 0.5 * u, 5.2 * u, 4.8 * u, fill="#FFFFFF", stroke=None, radius=1.0)

    def draw_box(self, box: Box) -> None:
        self.draw_rect(
            box.x,
            box.y,
            box.w,
            box.h,
            fill=box.fill,
            stroke=box.stroke,
            radius=box.radius,
            stroke_width=box.stroke_width,
            dashed=box.dashed,
        )

        # Optional vector icon at top-left
        icon_x_offset = 0.0
        icon_bottom = box.y + box.padding
        if box.icon:
            iy = box.y + box.padding - 3
            self.draw_logo(box.icon, box.x + box.padding, iy, size=box.icon_size)
            icon_x_offset = box.icon_size + 9.0
            icon_bottom = iy + box.icon_size

        title_y = box.y + box.padding + box.title_size
        badge_reserve = 0.0
        if box.badge:
            bw = self.draw_pill(
                box.x + box.w - box.padding,
                box.y + box.padding - 3,
                box.badge,
                bg=box.badge_bg,
                fg=box.badge_fg,
                size=10,
                anchor="end",
            )
            badge_reserve = bw + 10

        max_tw = box.w - 2 * box.padding - icon_x_offset - badge_reserve
        t_lines = self.wrap_plain(box.title, max_tw, FONT_BOLD, box.title_size)
        cur_ty = title_y
        for tl in t_lines:
            self.draw_text(
                box.x + box.padding + icon_x_offset,
                cur_ty,
                tl,
                size=box.title_size,
                color=box.title_color,
                bold=True,
            )
            cur_ty += box.title_size + 4

        cur_y = max(cur_ty + 6, icon_bottom + 14)
        max_w = box.w - 2 * box.padding
        for raw_line in box.lines:
            if not raw_line.strip():
                cur_y += 5
                continue
            wrapped = self.wrap_rich_line(raw_line, max_w, box.body_size)
            for wl in wrapped:
                if cur_y > box.y + box.h - 8:
                    break
                self.draw_rich_line(box.x + box.padding, cur_y, wl, box.body_size, box.body_color)
                cur_y += box.body_size + 5
            cur_y += 2

    def _draw_arrowhead_pil(
        self, p_from: tuple[float, float], p_to: tuple[float, float], color: str, size: float = 9.0
    ) -> None:
        x1, y1 = self._s(p_from[0]), self._s(p_from[1])
        x2, y2 = self._s(p_to[0]), self._s(p_to[1])
        ang = math.atan2(y2 - y1, x2 - x1)
        s_len = self._s(size)
        spread = math.pi / 6.5
        p1 = (x2 - s_len * math.cos(ang - spread), y2 - s_len * math.sin(ang - spread))
        p2 = (x2 - s_len * math.cos(ang + spread), y2 - s_len * math.sin(ang + spread))
        self.draw.polygon([(x2, y2), p1, p2], fill=hex_to_rgb(color))

    def draw_arrow(self, arrow: Arrow) -> None:
        pts = arrow.points
        if len(pts) < 2:
            return
        col_rgb = hex_to_rgb(arrow.color)
        w_px = max(1, round(self._s(arrow.width)))
        for i in range(len(pts) - 1):
            x1, y1 = self._s(pts[i][0]), self._s(pts[i][1])
            x2, y2 = self._s(pts[i + 1][0]), self._s(pts[i + 1][1])
            if arrow.dashed:
                self._draw_dashed_line_pil(x1, y1, x2, y2, col_rgb, w_px, self._s(7), self._s(4))
            else:
                self.draw.line([(x1, y1), (x2, y2)], fill=col_rgb, width=w_px)

        self._draw_arrowhead_pil(pts[-2], pts[-1], arrow.color)
        if arrow.bidirectional:
            self._draw_arrowhead_pil(pts[1], pts[0], arrow.color)

        pts_str = " ".join(f"{px},{py}" for px, py in pts)
        dash_attr = ' stroke-dasharray="7,4"' if arrow.dashed else ""
        mid = f"arr_{arrow.color.lstrip('#')}"
        m_start = f' marker-start="url(#{mid}_start)"' if arrow.bidirectional else ""
        self.svg_parts.append(
            f'<polyline points="{pts_str}" fill="none" stroke="{arrow.color}" '
            f'stroke-width="{arrow.width}" stroke-linejoin="round"{dash_attr} '
            f'marker-end="url(#{mid})"{m_start}/>'
        )

        if arrow.label and arrow.label_pos:
            lx, ly = arrow.label_pos
            tw = self.text_width(arrow.label, FONT_BOLD, 10.5)
            pad = 6.0
            bw = tw + pad * 2
            bh = 19.0
            self.draw_rect(
                lx - bw / 2.0,
                ly - bh / 2.0,
                bw,
                bh,
                fill="#FFFFFF",
                stroke=arrow.color,
                radius=5.0,
                stroke_width=1.2,
            )
            self.draw_text(
                lx,
                ly + 3.5,
                arrow.label,
                size=10.5,
                color=arrow.color,
                bold=True,
                anchor="middle",
            )

    def render(self, svg_path: Path, png_path: Path) -> None:
        svg_path.parent.mkdir(parents=True, exist_ok=True)
        png_path.parent.mkdir(parents=True, exist_ok=True)

        arrow_colors = [
            PALETTE["arrow_solid"],
            PALETTE["arrow_blue"],
            PALETTE["arrow_indigo"],
            PALETTE["arrow_purple"],
            PALETTE["arrow_teal"],
            PALETTE["arrow_amber"],
            PALETTE["arrow_rose"],
        ]
        markers: list[str] = ["<defs>"]
        for col in arrow_colors:
            cid = f"arr_{col.lstrip('#')}"
            markers.append(
                f'<marker id="{cid}" viewBox="0 0 10 10" refX="9" refY="5" '
                f'markerWidth="7" markerHeight="7" orient="auto">'
                f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{col}"/></marker>'
            )
            markers.append(
                f'<marker id="{cid}_start" viewBox="0 0 10 10" refX="1" refY="5" '
                f'markerWidth="7" markerHeight="7" orient="auto">'
                f'<path d="M 10 1 L 0 5 L 10 9 z" fill="{col}"/></marker>'
            )
        markers.append("</defs>")

        svg_doc = (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}">\n'
            f'<rect width="100%" height="100%" fill="{PALETTE["bg"]}"/>\n'
            + "\n".join(markers)
            + "\n"
            + "\n".join(self.svg_parts)
            + "\n</svg>\n"
        )
        svg_path.write_text(svg_doc, encoding="utf-8")
        self.img.save(png_path, format="PNG", optimize=True)


def build_diagram() -> DualCanvas:
    c = DualCanvas(WIDTH, HEIGHT, scale=SCALE)

    # ------------------------------------------------------------------
    # HEADER WITH AURON CHIP LOGO & LEGEND
    # ------------------------------------------------------------------
    c.draw_logo("auron_chip", 36, 22, size=52)
    c.draw_text(
        102,
        48,
        "Auron (AURAON) — Current Architecture & Scalable Enterprise Blueprint",
        size=25,
        color=PALETTE["text_dark"],
        bold=True,
    )
    c.draw_text(
        102,
        74,
        "Cloud-Agnostic Containerized Runtime  •  Implemented Core (Next.js + FastAPI/FastMCP + Rust + PostgreSQL)  •  Future: M365, Google Workspace & 5 Data Warehouses",
        size=13,
        color=PALETTE["text_muted"],
    )

    c.draw_rect(1424, 20, 660, 62, fill="#FFFFFF", stroke="#CBD5E1", radius=10, stroke_width=1.5)
    c.draw_rect(1442, 36, 22, 16, fill="#ECFDF5", stroke="#059669", radius=4, stroke_width=2.0, dashed=False)
    c.draw_text(1472, 48, "Implemented Today", size=12, color=PALETTE["text_dark"], bold=True)

    c.draw_rect(1622, 36, 22, 16, fill="#F5F3FF", stroke="#7C3AED", radius=4, stroke_width=2.0, dashed=True)
    c.draw_text(1652, 48, "Future / Scale-Out", size=12, color=PALETTE["text_dark"], bold=True)

    c.draw_pill(1820, 34, "CURRENT", bg=PALETTE["badge_current_bg"], fg=PALETTE["badge_current_fg"], size=10)
    c.draw_pill(1910, 34, "FUTURE", bg=PALETTE["badge_future_bg"], fg=PALETTE["badge_future_fg"], size=10)
    c.draw_text(
        1442,
        70,
        "Auth Rule: M365 & Google Workspace use delegated OAuth2 (UI only) • Warehouses use read-only SQL via MCP",
        size=10.5,
        color=PALETTE["text_subtle"],
    )

    # ------------------------------------------------------------------
    # ZONE 1 (TOP): EXTERNAL CONSUMERS & IDENTITY ENTRY
    # ------------------------------------------------------------------
    c.draw_box(
        Box(
            x=36,
            y=102,
            w=370,
            h=126,
            title="Interactive Users & Browser",
            lines=[
                "Procurement teams, site engineers & bid reviewers",
                "**Current:** Open local or hosted Command Center UI",
                "**Future:** OIDC / OAuth2 login grants delegated M365 & Google tokens",
            ],
            fill=PALETTE["green_fill"],
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            badge="UI ENTRY",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
        )
    )

    c.draw_box(
        Box(
            x=472,
            y=102,
            w=1612,
            h=126,
            title="External AI Consumers & Agent Protocols (Headless / Service-Auth Entry)",
            lines=[],
            fill="#FAF5FF",
            stroke=PALETTE["purple_stroke"],
            title_color=PALETTE["purple_header"],
            dashed=True,
            radius=12,
        )
    )

    c.draw_box(
        Box(
            x=492,
            y=138,
            w=352,
            h=76,
            title="Amber / External MCP Clients",
            icon="mcp",
            icon_size=22,
            lines=[
                "FastMCP: amber-procurement (stdio -> HTTP/SSE)",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11.5,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=862,
            y=138,
            w=368,
            h=76,
            title="External Agent / A2A Consumers",
            icon="mcp",
            icon_size=22,
            lines=[
                "Service-scoped tokens · Plan DAG, Bid Audit & KB",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["purple_stroke"],
            title_color=PALETTE["purple_header"],
            dashed=True,
            badge="FUTURE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            title_size=13.5,
            body_size=11.5,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1248,
            y=138,
            w=386,
            h=76,
            title="Vertical Agent Catalog (Scoped)",
            icon="auron_chip",
            icon_size=22,
            lines=[
                "Bid Auditor · DAG Orchestrator · Custom Agents",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["blue_stroke"],
            title_color=PALETTE["blue_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11.5,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1652,
            y=138,
            w=412,
            h=76,
            title="Delegation & Security Boundary",
            icon="shield",
            icon_size=22,
            lines=[
                "Headless MCP/A2A callers have NO delegated user tokens.",
            ],
            fill=PALETTE["sand_fill"],
            stroke=PALETTE["sand_stroke"],
            title_color=PALETTE["sand_header"],
            title_size=13,
            body_size=11,
            padding=10,
        )
    )

    # ------------------------------------------------------------------
    # LEFT RAIL: COMMAND CENTER UI, IDENTITY & DESIGN NOTES
    # ------------------------------------------------------------------
    c.draw_box(
        Box(
            x=36,
            y=270,
            w=370,
            h=172,
            title="Auron Command Center UI",
            icon="nextjs",
            icon_size=26,
            lines=[
                "**Next.js (:3000)**  •  App Router + TypeScript",
                "• Chat Center (SSE token streaming + citations)",
                "• Plan DAG Card + Inspector Drawer + PDF Export",
                "• Knowledge Base Modal & Vertical Agents Modal",
                "• Upload Dropzone (site photos, voice, PDF/XLSX)",
            ],
            fill=PALETTE["green_fill"],
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
        )
    )

    c.draw_box(
        Box(
            x=36,
            y=470,
            w=370,
            h=142,
            title="Identity & OAuth2 Providers",
            icon="microsoft",
            icon_size=24,
            lines=[
                "**Microsoft Entra ID** & **Google Identity**",
                "• OIDC SSO authentication for Command Center UI",
                "• Short-lived user-delegated OAuth2 tokens",
                "• Scoped to MS Graph & Google Workspace APIs",
            ],
            fill=PALETTE["teal_fill"],
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            badge="FUTURE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
        )
    )
    # Google logo sits cleanly on the right below FUTURE badge (no overlap with title)

    c.draw_box(
        Box(
            x=36,
            y=638,
            w=370,
            h=186,
            title="M365 & Google Workspace Policy",
            lines=[
                "**Live Delegated Queries Only (No KB Copy)**",
                "• Agents query Mail, Drive, SharePoint, Calendar & Teams at runtime on the signed-in user's behalf.",
                "• No background replication of private workspace files into shared Postgres KBs.",
                "• Preserves source ACLs and tenant permissions.",
            ],
            fill="#F0FDFA",
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            title_size=14,
            body_size=11.5,
        )
    )

    c.draw_box(
        Box(
            x=36,
            y=850,
            w=370,
            h=204,
            title="System-Owned KB on PostgreSQL",
            icon="postgres",
            icon_size=24,
            lines=[
                "**Built-In KB Creation & Retrieval**",
                "1. Upload .pdf, .xlsx, .csv, .md, .txt via UI/API",
                "2. Extract text & slide-chunk (500c / 80c overlap)",
                "3. Persist in Postgres (auron_knowledge_bases)",
                "4. Retrieve via BM25/TF-IDF + cosine similarity",
                "**Scale Path:** Normalized kb_chunks + pgvector HNSW + GIN FTS inside the same PostgreSQL cluster.",
            ],
            fill=PALETTE["blue_fill"],
            stroke=PALETTE["blue_stroke"],
            title_color=PALETTE["blue_header"],
            title_size=14,
            body_size=11.5,
        )
    )

    # ------------------------------------------------------------------
    # CENTER-RIGHT MAIN ZONE: CLOUD-AGNOSTIC CONTAINERIZED RUNTIME
    # ------------------------------------------------------------------
    c.draw_box(
        Box(
            x=472,
            y=270,
            w=1612,
            h=784,
            title="Cloud-Agnostic Containerized Production Runtime (Docker / Podman / Kubernetes / Container Platform)",
            icon="docker",
            icon_size=24,
            lines=[],
            fill="#F8FAFC",
            stroke=PALETTE["blue_stroke"],
            title_color=PALETTE["blue_header"],
            dashed=True,
            radius=14,
        )
    )

    # Tier A: Ingress & Core Services
    c.draw_box(
        Box(
            x=492,
            y=314,
            w=240,
            h=102,
            title="TLS Ingress / Gateway",
            icon="shield",
            icon_size=22,
            lines=[
                "HTTPS :443  •  SSE stream",
                "Rate limit & OIDC / service check",
            ],
            fill=PALETTE["amber_fill"],
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            dashed=True,
            badge="SCALE",
            badge_bg=PALETTE["badge_proto_bg"],
            badge_fg=PALETTE["badge_proto_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=750,
            y=314,
            w=236,
            h=102,
            title="Frontend Container",
            icon="nextjs",
            icon_size=22,
            lines=[
                "Next.js (:3000)",
                "UI & /api -> Backend proxy",
            ],
            fill=PALETTE["blue_fill"],
            stroke=PALETTE["blue_stroke"],
            title_color=PALETTE["blue_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1004,
            y=314,
            w=348,
            h=102,
            title="Backend API & FastMCP",
            icon="fastapi",
            icon_size=22,
            lines=[
                "FastAPI (:8000) + amber-procurement MCP",
                "SSE chat, projects, uploads, KBs, agents, PDF",
            ],
            fill=PALETTE["blue_fill"],
            stroke=PALETTE["blue_stroke"],
            title_color=PALETTE["blue_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1370,
            y=314,
            w=346,
            h=102,
            title="auron-core (Rust / Axum)",
            icon="rust",
            icon_size=22,
            lines=[
                "HTTP (:8080)  •  deadpool_postgres",
                "rust_decimal bid leveler, diff & durable DAG",
            ],
            fill=PALETTE["indigo_fill"],
            stroke=PALETTE["indigo_stroke"],
            title_color=PALETTE["indigo_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1736,
            y=314,
            w=328,
            h=102,
            title="Secrets & Observability",
            icon="shield",
            icon_size=22,
            lines=[
                "Vault / Secrets Manager (API, OAuth, DB keys)",
                "Logs, OTel traces & token/cost metrics",
            ],
            fill=PALETTE["amber_fill"],
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            dashed=True,
            badge="SCALE",
            badge_bg=PALETTE["badge_proto_bg"],
            badge_fg=PALETTE["badge_proto_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    # Tier B: Agent Runtime, Specialists, Own KB & Governed Connectors
    c.draw_box(
        Box(
            x=492,
            y=442,
            w=1224,
            h=264,
            title="Auron Agent Runtime — Orchestration, Specialists, Own KB Pipeline & Governed Connectors",
            icon="auron_chip",
            icon_size=24,
            lines=[],
            fill="#FFFFFF",
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            radius=12,
        )
    )

    c.draw_box(
        Box(
            x=508,
            y=478,
            w=274,
            h=100,
            title="Agent Harness",
            icon="auron_chip",
            icon_size=22,
            lines=[
                "Planner · DagExecutor (resume)",
                "OrchestratorChat SSE · Checkpoints",
            ],
            fill=PALETTE["green_fill"],
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=796,
            y=478,
            w=292,
            h=100,
            title="Own KB Creation & RAG",
            icon="postgres",
            icon_size=22,
            lines=[
                "Extract -> Chunk (500c) -> BM25 + Cosine",
                "Attached per project & vertical agent",
            ],
            fill=PALETTE["blue_fill"],
            stroke=PALETTE["blue_stroke"],
            title_color=PALETTE["blue_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1102,
            y=478,
            w=322,
            h=100,
            title="Vertical Agents & Specialists",
            icon="fastapi",
            icon_size=22,
            lines=[
                "AgentRegistry (Bid Auditor, DAG Orch)",
                "Track 2 Vision/Whisper · Track 3 Auditor/PDF",
            ],
            fill=PALETTE["green_fill"],
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1438,
            y=478,
            w=262,
            h=100,
            title="Sandbox Runner",
            icon="sandbox",
            icon_size=22,
            lines=[
                "OpenSandbox client + isolated",
                "Python subprocess fallback",
            ],
            fill=PALETTE["amber_fill"],
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=508,
            y=594,
            w=380,
            h=96,
            title="Delegated Workplace Adapters",
            icon="microsoft",
            icon_size=22,
            lines=[
                "User-scoped OAuth2 pass-through (UI only)",
                "Live MS Graph & Google Workspace tools",
            ],
            fill=PALETTE["teal_fill"],
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            badge="FUTURE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=932,
            y=594,
            w=768,
            h=96,
            title="Unified MCP / Data Connector Gateway",
            icon="mcp",
            icon_size=22,
            lines=[
                "Governed live read-only SQL & NL2SQL adapters across analytical warehouses",
                "Schema discovery · Read-only service principals / RBAC · Short-lived query cache",
            ],
            fill=PALETTE["purple_fill"],
            stroke=PALETTE["purple_stroke"],
            title_color=PALETTE["purple_header"],
            dashed=True,
            badge="FUTURE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    # Right Notes panel inside Runtime
    c.draw_box(
        Box(
            x=1736,
            y=442,
            w=328,
            h=264,
            title="Core Architectural Principles",
            lines=[
                "• **Deterministic Math Boundary:** All currency, unit & GST leveling runs in Rust (rust_decimal) + OpenSandbox, never raw LLM math.",
                "• **Crash-Resilient DAG:** Every decompose, branch, chain & merge node is checkpointed by idempotency key for instant resume.",
                "• **Zero Warehouse ETL Bloat:** Warehouses stay in place and are queried live via governed MCP SQL adapters.",
                "• **Postgres-First Simplicity:** Transactional state, DAG memory & system-owned KB all share PostgreSQL 16.",
            ],
            fill=PALETTE["green_fill"],
            stroke=PALETTE["green_stroke"],
            title_color=PALETTE["green_header"],
            title_size=14,
            body_size=11.5,
            padding=12,
        )
    )

    # Tier C: Data, Persistence & Platform Services
    c.draw_box(
        Box(
            x=492,
            y=742,
            w=1572,
            h=292,
            title="Data, Persistence & Platform State Layer",
            lines=[],
            fill="#F1F5F9",
            stroke=PALETTE["slate_stroke"],
            title_color=PALETTE["slate_header"],
            dashed=True,
            radius=12,
        )
    )

    c.draw_box(
        Box(
            x=508,
            y=778,
            w=878,
            h=242,
            title="PostgreSQL 16 (:5432) — Primary System of Record & KB Store",
            icon="postgres",
            icon_size=24,
            lines=[],
            fill=PALETTE["rose_fill"],
            stroke=PALETTE["rose_stroke"],
            title_color=PALETTE["rose_header"],
            badge="CURRENT + SCALE",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            radius=10,
        )
    )

    c.draw_box(
        Box(
            x=522,
            y=818,
            w=278,
            h=188,
            title="Own KB Data & Search",
            lines=[
                "**Current (auron_knowledge_bases):**",
                "• JSONB KB docs, chunks & embeddings",
                "• In-app BM25 + cosine retrieval",
                "**Scale Path (Same Postgres):**",
                "• Normalized kb_chunks table",
                "• pgvector (HNSW) + GIN tsvector FTS",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["rose_stroke"],
            title_color=PALETTE["rose_header"],
            title_size=13,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=812,
            y=818,
            w=276,
            h=188,
            title="Backend JSONB State",
            lines=[
                "• amber_checkpoints (workspaces &",
                "  Plan DAG recovery snapshots)",
                "• auron_vertical_agents (custom &",
                "  starter agent definitions)",
                "• Local .amber_checkpoints/*.json",
                "  resilient fallback for offline dev",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["rose_stroke"],
            title_color=PALETTE["rose_header"],
            title_size=13,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1100,
            y=818,
            w=272,
            h=188,
            title="auron-core Relational Tables",
            lines=[
                "• workspaces & plan_nodes (DAG)",
                "• site_constraints & vendor_memory",
                "• quote_revisions & clarifications",
                "• Idempotency keys & audit trail",
                "• Managed by Rust deadpool_postgres",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["indigo_stroke"],
            title_color=PALETTE["indigo_header"],
            title_size=13,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1444,
            y=778,
            w=296,
            h=112,
            title="Object / Blob Storage",
            icon="storage",
            icon_size=22,
            lines=[
                "Raw PDFs, site photos, voice logs",
                "& PDF reports (local volume today)",
            ],
            fill=PALETTE["amber_fill"],
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            dashed=True,
            badge="SCALE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1444,
            y=908,
            w=296,
            h=112,
            title="Distributed Cache (Redis)",
            icon="redis",
            icon_size=22,
            lines=[
                "SSE pub/sub fanout, rate limits &",
                "short-lived warehouse SQL cache",
            ],
            fill=PALETTE["teal_fill"],
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            badge="SCALE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            title_size=13.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1756,
            y=778,
            w=292,
            h=242,
            title="KB & Storage Scale Notes",
            lines=[
                "• **No Separate Vector DB:** Keeping vectors (pgvector) + FTS + relational state in PostgreSQL avoids dual-write drift.",
                "• **Binary Offload:** Large site videos, photos & raw PDFs move to Object Storage while Postgres holds metadata & chunks.",
                "• **Project Isolation:** Every KB & chunk query filters by workspace / agent KB bindings.",
            ],
            fill="#FFFFFF",
            stroke=PALETTE["slate_stroke"],
            title_color=PALETTE["slate_header"],
            dashed=True,
            title_size=13.5,
            body_size=11.5,
            padding=12,
        )
    )

    # ------------------------------------------------------------------
    # BOTTOM ZONE: EXTERNAL PLATFORMS, AI GATEWAYS & DATA WAREHOUSES
    # ------------------------------------------------------------------
    c.draw_box(
        Box(
            x=36,
            y=1108,
            w=2048,
            h=366,
            title="External Platforms, AI Gateways & Enterprise Data Sources",
            lines=[],
            fill=PALETTE["sand_fill"],
            stroke=PALETTE["sand_stroke"],
            title_color=PALETTE["sand_header"],
            radius=14,
        )
    )

    c.draw_box(
        Box(
            x=56,
            y=1146,
            w=566,
            h=308,
            title="Workplace Suites (Live Delegated OAuth2 — UI Only)",
            lines=[],
            fill="#FFFFFF",
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            badge="FUTURE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            radius=10,
        )
    )

    c.draw_box(
        Box(
            x=72,
            y=1188,
            w=260,
            h=248,
            title="Microsoft 365 (MS Graph)",
            icon="microsoft",
            icon_size=26,
            lines=[
                "• SharePoint & OneDrive files",
                "• Outlook Email & Calendar",
                "• Microsoft Teams & Planner",
                " ",
                "**Access:** Entra ID delegated OAuth2",
                "**Policy:** Runtime query only (no KB copy)",
            ],
            fill=PALETTE["teal_fill"],
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            title_size=13.5,
            body_size=11.5,
            padding=12,
        )
    )

    c.draw_box(
        Box(
            x=346,
            y=1188,
            w=260,
            h=248,
            title="Google Workspace APIs",
            icon="google",
            icon_size=26,
            lines=[
                "• Google Drive, Docs & Sheets",
                "• Gmail & Google Calendar",
                "• Workspace files & threads",
                " ",
                "**Access:** Google OAuth2 delegated",
                "**Policy:** Runtime query only (no KB copy)",
            ],
            fill=PALETTE["teal_fill"],
            stroke=PALETTE["teal_stroke"],
            title_color=PALETTE["teal_header"],
            dashed=True,
            title_size=13.5,
            body_size=11.5,
            padding=12,
        )
    )

    c.draw_box(
        Box(
            x=640,
            y=1146,
            w=386,
            h=308,
            title="AI & Execution Providers",
            lines=[],
            fill="#FFFFFF",
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            badge="CURRENT",
            badge_bg=PALETTE["badge_current_bg"],
            badge_fg=PALETTE["badge_current_fg"],
            radius=10,
        )
    )

    c.draw_box(
        Box(
            x=656,
            y=1188,
            w=172,
            h=248,
            title="Portkey LLM Gateway",
            icon="portkey",
            icon_size=24,
            lines=[
                "• Chat completions",
                "• OpenAI Vision",
                "  (site photos)",
                "• Whisper (voice logs)",
                "• Virtual keys &",
                "  fallback routing",
            ],
            fill=PALETTE["amber_fill"],
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            title_size=12.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=840,
            y=1188,
            w=170,
            h=248,
            title="OpenSandbox",
            icon="sandbox",
            icon_size=24,
            lines=[
                "• Remote isolated",
                "  Python execution",
                "• Deterministic bid",
                "  & constraint checks",
                "• OPENSANDBOX_",
                "  ENDPOINT",
            ],
            fill=PALETTE["amber_fill"],
            stroke=PALETTE["amber_stroke"],
            title_color=PALETTE["amber_header"],
            title_size=12.5,
            body_size=11,
            padding=10,
        )
    )

    c.draw_box(
        Box(
            x=1044,
            y=1146,
            w=1020,
            h=308,
            title="Enterprise Data Warehouses & Lakehouses (Governed Live SQL / NL2SQL via Unified MCP Gateway)",
            lines=[],
            fill="#FFFFFF",
            stroke=PALETTE["purple_stroke"],
            title_color=PALETTE["purple_header"],
            dashed=True,
            badge="FUTURE",
            badge_bg=PALETTE["badge_future_bg"],
            badge_fg=PALETTE["badge_future_fg"],
            radius=10,
        )
    )

    warehouses = [
        ("Databricks", "databricks", ["SQL Statement API", "Databricks Genie", "Unity Catalog RBAC", "Read-only SP / OAuth"]),
        ("Snowflake", "snowflake", ["Snowflake SQL API", "Cortex Analyst", "Role-scoped WH", "Read-only key-pair"]),
        ("Microsoft Fabric", "fabric", ["Fabric Warehouse", "OneLake SQL Endpoint", "Entra / SP auth", "Governed views"]),
        ("Amazon Redshift", "redshift", ["Redshift Data API", "Serverless / RA3", "IAM / Secret auth", "Read-only schemas"]),
        ("Google BigQuery", "bigquery", ["BigQuery SQL API", "Storage Read API", "Service Account", "Dataset-level IAM"]),
    ]
    wx = 1060
    ww = 186
    wgap = 14
    for name, icon_name, wlines in warehouses:
        c.draw_box(
            Box(
                x=wx,
                y=1188,
                w=ww,
                h=248,
                title=name,
                icon=icon_name,
                icon_size=26,
                lines=wlines + [" ", "**Mode:** Live query", "only (no Postgres ETL)"],
                fill=PALETTE["purple_fill"],
                stroke=PALETTE["purple_stroke"],
                title_color=PALETTE["purple_header"],
                dashed=True,
                title_size=13,
                body_size=11,
                padding=10,
            )
        )
        wx += ww + wgap

    # Place Google badge neatly below FUTURE on Identity & Delegated Adapters cards
    c.draw_logo("google", 36 + 370 - 38, 470 + 36, size=22)
    c.draw_logo("google", 508 + 380 - 34, 594 + 36, size=22)

    # ------------------------------------------------------------------
    # CLEAN NON-OVERLAPPING ARROWS (CORRIDOR ROUTED)
    # ------------------------------------------------------------------
    c.draw_arrow(
        Arrow(
            points=[(220, 228), (220, 270)],
            color=PALETTE["arrow_solid"],
            label="Browser",
            label_pos=(220, 249),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(220, 442), (220, 470)],
            color=PALETTE["arrow_teal"],
            dashed=True,
            bidirectional=True,
            label="OIDC / OAuth2",
            label_pos=(220, 456),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(406, 365), (492, 365)],
            color=PALETTE["arrow_blue"],
            bidirectional=True,
            label="HTTPS / SSE",
            label_pos=(449, 347),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(668, 214), (668, 252), (1178, 252), (1178, 314)],
            color=PALETTE["arrow_solid"],
            label="MCP (stdio / HTTP)",
            label_pos=(930, 252),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(1046, 214), (1046, 236), (612, 236), (612, 314)],
            color=PALETTE["arrow_purple"],
            dashed=True,
            label="A2A / Service Auth",
            label_pos=(820, 236),
        )
    )

    c.draw_arrow(Arrow(points=[(732, 365), (750, 365)], color=PALETTE["arrow_blue"]))
    c.draw_arrow(Arrow(points=[(986, 365), (1004, 365)], color=PALETTE["arrow_blue"]))
    c.draw_arrow(
        Arrow(
            points=[(1352, 365), (1370, 365)],
            color=PALETTE["arrow_indigo"],
            bidirectional=True,
        )
    )

    c.draw_arrow(Arrow(points=[(1178, 416), (1178, 442)], color=PALETTE["arrow_solid"]))

    c.draw_arrow(
        Arrow(
            points=[(508, 528), (482, 528), (482, 798), (508, 798)],
            color=PALETTE["arrow_rose"],
            bidirectional=True,
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(910, 578), (910, 726), (660, 726), (660, 778)],
            color=PALETTE["arrow_rose"],
            bidirectional=True,
            label="KB CRUD + Search",
            label_pos=(795, 726),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(1543, 416), (1543, 430), (1724, 430), (1724, 760), (1236, 760), (1236, 778)],
            color=PALETTE["arrow_indigo"],
            bidirectional=True,
            label="Rust SQL Pool",
            label_pos=(1540, 760),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(508, 642), (438, 642), (438, 1078), (339, 1078), (339, 1146)],
            color=PALETTE["arrow_teal"],
            dashed=True,
            bidirectional=True,
            label="Delegated OAuth2",
            label_pos=(438, 1078),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(1263, 578), (1263, 586), (1400, 586), (1400, 1064), (742, 1064), (742, 1188)],
            color=PALETTE["arrow_amber"],
            bidirectional=True,
            label="LLM / Vision / Whisper",
            label_pos=(820, 1064),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(1569, 578), (1569, 586), (1414, 586), (1414, 1082), (925, 1082), (925, 1188)],
            color=PALETTE["arrow_amber"],
            bidirectional=True,
            label="Verify",
            label_pos=(1010, 1082),
        )
    )

    c.draw_arrow(
        Arrow(
            points=[(1316, 690), (1316, 720), (1428, 720), (1428, 1078), (1554, 1078), (1554, 1146)],
            color=PALETTE["arrow_purple"],
            dashed=True,
            bidirectional=True,
            label="Read-Only SQL / NL2SQL",
            label_pos=(1554, 1078),
        )
    )

    return c


def main() -> None:
    repo_root = Path(__file__).resolve().parent.parent
    svg_path = repo_root / "docs" / "architecture" / "auron-architecture.svg"
    png_path = repo_root / "docs" / "architecture" / "auron-architecture.png"

    canvas = build_diagram()
    canvas.render(svg_path, png_path)
    print(f"Generated:\n  - {svg_path}\n  - {png_path}")


if __name__ == "__main__":
    main()
