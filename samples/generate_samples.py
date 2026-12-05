"""Generate realistic construction procurement sample packages for Auron.

Creates:
- samples/dc_mep/ (15-item Data Center MEP package with all 6 procurement traps)
- samples/civil_structural/ (5-item Civil & Structural package)
- samples/mixed_gc/ (5-item Mixed General Contracting package)
"""

from __future__ import annotations

import math
import os
import struct
import wave
import zlib
from pathlib import Path
from typing import Iterable

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from PIL import Image, ImageDraw


BASE_DIR = Path(__file__).resolve().parent


def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_simple_pdf(path: Path, pages: list[list[tuple[int, int, int, str]]]) -> None:
    """Write a clean multi-page PDF using standard PDF 1.4 objects (no external deps).

    Each page is a list of (x, y, font_size, text) tuples in points (612x792 Letter).
    """
    objects: list[bytes] = []

    def add_obj(data: bytes) -> int:
        objects.append(data)
        return len(objects)

    # 1: Catalog, 2: Pages, 3: Font Helvetica, 4: Font Helvetica-Bold
    add_obj(b"<< /Type /Catalog /Pages 2 0 R >>")
    add_obj(b"")  # placeholder for Pages
    add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")

    page_ids: list[int] = []
    for page_lines in pages:
        stream_parts = ["BT"]
        for x, y, size, text in page_lines:
            font_ref = "/F2" if size >= 11 and text.isupper() or text.startswith("VENDOR") or text.startswith("BOQ") else "/F1"
            stream_parts.append(f"{font_ref} {size} Tf")
            stream_parts.append(f"1 0 0 1 {x} {y} Tm")
            stream_parts.append(f"({_escape_pdf_text(text)}) Tj")
        stream_parts.append("ET")
        raw_stream = "\n".join(stream_parts).encode("latin-1", errors="replace")
        compressed = zlib.compress(raw_stream)
        content_id = add_obj(
            f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode("ascii")
            + compressed
            + b"\nendstream"
        )
        page_id = add_obj(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_id} 0 R >>".encode("ascii")
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("ascii"))
        out.extend(obj)
        out.extend(b"\nendobj\n")

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    path.write_bytes(bytes(out))


def write_excel_table(
    path: Path,
    sheet_name: str,
    title: str,
    headers: list[str],
    rows: Iterable[list[object]],
    footer_notes: list[str] | None = None,
) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name

    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(headers)

    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=3, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for row in rows:
        ws.append(list(row))

    if footer_notes:
        ws.append([])
        for note in footer_notes:
            ws.append([note])

    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 4, 12), 48)

    wb.save(path)


def generate_dc_mep() -> list[Path]:
    pkg_dir = BASE_DIR / "dc_mep"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    # 1. BOQ.xlsx (15 items)
    boq_headers = ["Item No", "Description", "Specification", "Qty", "Unit", "Est. Rate (INR)", "Est. Amount (INR)"]
    boq_items = [
        ["1", "11kV MV Switchgear Panel (Outdoor)", "IP65 Weatherproof, 1250A, 25kA", 2, "Nos", 1450000, 2900000],
        ["2", "2000 kVA Dry-Type Transformer", "11kV/433V, Dyn11, Cast Resin", 2, "Nos", 1850000, 3700000],
        ["3", "3200A Sandwich Busduct", "Copper, IP55, 110kA/1s", 120, "RM", 18500, 2220000],
        ["4", "Electrolytic Copper Earthing Strip", "50x6mm Pure Cu", 10, "MT", 920000, 9200000],
        ["5", "500 kVA Modular UPS System", "N+1 Redundant, Li-Ion Ready", 2, "Nos", 3200000, 6400000],
        ["6", "Precision Cooling Unit (CRAC)", "100 kW Sensible, EC Fans", 4, "Nos", 980000, 3920000],
        ["7", "Chilled Water Header Piping", "MS Seamless Sch 40, 200mm", 180, "RM", 6500, 1170000],
        ["8", "Perforated GI Cable Tray", "600x75x2mm Hot-Dip Galv", 450, "RM", 1450, 652500],
        ["9", "11kV XLPE Armoured Cable", "3C x 300 sqmm Cu", 320, "RM", 4200, 1344000],
        ["10", "Smart Rack PDU (32A 3-Phase)", "Metered & Switched, 36 Outlets", 10, "Nos", 45000, 450000],
        ["11", "Novec 1230 Fire Suppression", "Server Hall Zone-1", 1, "LS", 1650000, 1650000],
        ["12", "VESDA Aspirating Smoke Detection", "High-Sensitivity Laser", 4, "Nos", 210000, 840000],
        ["13", "BMS & DCIM Integration", "BACnet/Modbus TCP", 1, "LS", 950000, 950000],
        ["14", "DG Synchronization & AMF Panel", "PLC Based, 415V", 1, "Nos", 780000, 780000],
        ["15", "Installation, Testing & Commissioning", "Full MEP Scope at Site", 1, "LS", 1200000, 1200000],
    ]
    boq_path = pkg_dir / "BOQ.xlsx"
    write_excel_table(
        boq_path,
        "BOQ",
        "DATA CENTER MEP PACKAGE - BILL OF QUANTITIES (15 ITEMS)",
        boq_headers,
        boq_items,
        footer_notes=["Delivery Terms: FOR Site (Chennai DC-02)", "All outdoor electricals must comply with IP65."],
    )
    created.append(boq_path)

    # 2. Vendor_A_v1.pdf (Traps: unit mismatch kg vs MT, IP54 vs IP65, arithmetic error 10x45000=425000, Ex-Works+18% GST, hidden footer exclusion)
    va_v1_lines = [
        (50, 750, 14, "VENDOR A - TECHNO MEP SOLUTIONS PVT LTD (QUOTATION V1)"),
        (50, 732, 10, "Ref: TMS/DC02/2026/001 | Date: Day 1 | Terms: Ex-Works Pune (GST 18% Extra)"),
        (50, 710, 9, "Item | Description | Spec | Qty | Unit | Rate (INR) | Amount (INR)"),
        (50, 694, 9, "1 | 11kV MV Switchgear Panel | IP54 Indoor Rated | 2 | Nos | 1,350,000 | 2,700,000"),
        (50, 678, 9, "2 | 2000 kVA Dry-Type Transformer | 11kV/433V Cast Resin | 2 | Nos | 1,780,000 | 3,560,000"),
        (50, 662, 9, "3 | 3200A Sandwich Busduct | Copper IP55 | 120 | RM | 17,500 | 2,100,000"),
        (50, 646, 9, "4 | Electrolytic Copper Earthing Strip | 50x6mm Cu | 10,000 | kg | 950 | 9,500,000"),
        (50, 630, 9, "5 | 500 kVA Modular UPS System | N+1 Redundant | 2 | Nos | 3,050,000 | 6,100,000"),
        (50, 614, 9, "6 | Precision Cooling Unit (CRAC) | 100 kW Sensible | 4 | Nos | 940,000 | 3,760,000"),
        (50, 598, 9, "7 | Chilled Water Header Piping | MS Sch 40 200mm | 180 | RM | 6,200 | 1,116,000"),
        (50, 582, 9, "8 | Perforated GI Cable Tray | 600x75x2mm | 450 | RM | 1,380 | 621,000"),
        (50, 566, 9, "9 | 11kV XLPE Armoured Cable | 3C x 300 sqmm | 320 | RM | 4,000 | 1,280,000"),
        (50, 550, 9, "10 | Smart Rack PDU (32A 3-Phase) | Metered 36-Out | 10 | Nos | 45,000 | 425,000"),
        (50, 534, 9, "11 | Novec 1230 Fire Suppression | Zone-1 | 1 | LS | 1,550,000 | 1,550,000"),
        (50, 518, 9, "12 | VESDA Aspirating Smoke Detection | Laser | 4 | Nos | 198,000 | 792,000"),
        (50, 502, 9, "13 | BMS & DCIM Integration | BACnet/Modbus | 1 | LS | 890,000 | 890,000"),
        (50, 486, 9, "14 | DG Synchronization & AMF Panel | PLC 415V | 1 | Nos | 740,000 | 740,000"),
        (50, 470, 9, "15 | Installation, Testing & Commissioning | Standard | 1 | LS | 1,100,000 | 1,100,000"),
        (50, 440, 10, "SUBTOTAL (Ex-Works, Excluding 18% GST): INR 36,234,000"),
        (50, 80, 7, "Terms & Conditions: Prices are Ex-Works Pune. Freight, transit insurance, unloading, craneage, and rigging at site are excluded from scope."),
    ]
    va_v1_path = pkg_dir / "Vendor_A_v1.pdf"
    write_simple_pdf(va_v1_path, [va_v1_lines])
    created.append(va_v1_path)

    # 3. Vendor_B_v1.pdf (FOR Site inclusive of 18% GST, IP65 compliant, bundled LS install)
    vb_v1_lines = [
        (50, 750, 14, "VENDOR B - APEX INFRASTRUCTURE SYSTEMS (QUOTATION V1)"),
        (50, 732, 10, "Ref: AIS/DC02/2026/014 | Date: Day 1 | Terms: FOR Site (Incl. 18% GST, Freight & Craneage)"),
        (50, 710, 9, "Item | Description | Spec | Qty | Unit | Rate (INR) | Amount (INR)"),
        (50, 694, 9, "1 | 11kV MV Switchgear Panel | IP65 Outdoor | 2 | Nos | 1,680,000 | 3,360,000"),
        (50, 678, 9, "2 | 2000 kVA Dry-Type Transformer | 11kV/433V Cast Resin | 2 | Nos | 2,120,000 | 4,240,000"),
        (50, 662, 9, "3 | 3200A Sandwich Busduct | Copper IP55 | 120 | RM | 21,000 | 2,520,000"),
        (50, 646, 9, "4 | Electrolytic Copper Earthing Strip | 50x6mm Cu | 10 | MT | 1,060,000 | 10,600,000"),
        (50, 630, 9, "5 | 500 kVA Modular UPS System | N+1 Redundant | 2 | Nos | 3,650,000 | 7,300,000"),
        (50, 614, 9, "6 | Precision Cooling Unit (CRAC) | 100 kW Sensible | 4 | Nos | 1,120,000 | 4,480,000"),
        (50, 598, 9, "7 | Chilled Water Header Piping | MS Sch 40 200mm | 180 | RM | 7,400 | 1,332,000"),
        (50, 582, 9, "8 | Perforated GI Cable Tray | 600x75x2mm | 450 | RM | 1,650 | 742,500"),
        (50, 566, 9, "9 | 11kV XLPE Armoured Cable | 3C x 300 sqmm | 320 | RM | 4,800 | 1,536,000"),
        (50, 550, 9, "10 | Smart Rack PDU (32A 3-Phase) | Metered 36-Out | 10 | Nos | 51,000 | 510,000"),
        (50, 534, 9, "11 | Novec 1230 Fire Suppression | Zone-1 | 1 | LS | 1,850,000 | 1,850,000"),
        (50, 518, 9, "12 | VESDA Aspirating Smoke Detection | Laser | 4 | Nos | 235,000 | 940,000"),
        (50, 502, 9, "13 | BMS & DCIM Integration | BACnet/Modbus | 1 | LS | 1,050,000 | 1,050,000"),
        (50, 486, 9, "14 | DG Synchronization & AMF Panel | PLC 415V | 1 | Nos | 880,000 | 880,000"),
        (50, 470, 9, "15 | Bundled LS Install, Rigging & Commissioning | All Items | 1 | LS | 1,450,000 | 1,450,000"),
        (50, 440, 10, "GRAND TOTAL (FOR Site, Inclusive of 18% GST): INR 42,790,500"),
    ]
    vb_v1_path = pkg_dir / "Vendor_B_v1.pdf"
    write_simple_pdf(vb_v1_path, [vb_v1_lines])
    created.append(vb_v1_path)

    # 4. Vendor_C_v1.xlsx
    vc_headers = ["Item No", "Description", "Spec", "Qty", "Unit", "Rate (INR)", "Amount (INR)"]
    vc_rows = [
        ["1", "11kV MV Switchgear Panel", "IP65 Outdoor", 2, "Nos", 1590000, 3180000],
        ["2", "2000 kVA Dry-Type Transformer", "11kV/433V", 2, "Nos", 1980000, 3960000],
        ["3", "3200A Sandwich Busduct", "Copper IP55", 120, "RM", 19800, 2376000],
        ["4", "Electrolytic Copper Earthing Strip", "50x6mm Cu", 10, "MT", 990000, 9900000],
        ["5", "500 kVA Modular UPS System", "N+1 Redundant", 2, "Nos", 3450000, 6900000],
        ["6", "Precision Cooling Unit (CRAC)", "100 kW", 4, "Nos", 1050000, 4200000],
        ["7", "Chilled Water Header Piping", "MS Sch 40", 180, "RM", 6900, 1242000],
        ["8", "Perforated GI Cable Tray", "600x75x2mm", 450, "RM", 1550, 697500],
        ["9", "11kV XLPE Armoured Cable", "3C x 300 sqmm", 320, "RM", 4500, 1440000],
        ["10", "Smart Rack PDU (32A 3-Phase)", "Metered", 10, "Nos", 48000, 480000],
        ["11", "Novec 1230 Fire Suppression", "Zone-1", 1, "LS", 1720000, 1720000],
        ["12", "VESDA Aspirating Smoke Detection", "Laser", 4, "Nos", 220000, 880000],
        ["13", "BMS & DCIM Integration", "BACnet", 1, "LS", 990000, 990000],
        ["14", "DG Synchronization & AMF Panel", "PLC 415V", 1, "Nos", 820000, 820000],
        ["15", "Installation & Commissioning", "FOR Site", 1, "LS", 1350000, 1350000],
    ]
    vc_path = pkg_dir / "Vendor_C_v1.xlsx"
    write_excel_table(
        vc_path,
        "Quote_V1",
        "VENDOR C - ZENITH ELECTRO-MECH (QUOTATION V1)",
        vc_headers,
        vc_rows,
        footer_notes=["Terms: FOR Site, 18% GST extra on supply items."],
    )
    created.append(vc_path)

    # 5. Vendor_A_v2_revised.pdf (Day-3 revision)
    va_v2_lines = [
        (50, 750, 14, "VENDOR A - TECHNO MEP SOLUTIONS PVT LTD (REVISED V2 - DAY 3)"),
        (50, 732, 10, "Ref: TMS/DC02/2026/001-R2 | Date: Day 3 | Terms: FOR Site (GST 18% Extra)"),
        (50, 710, 9, "Revision Notes: Upgraded Switchgear to IP65 (+6%), corrected Item 10 arithmetic (450,000)."),
        (50, 690, 9, "1 | 11kV MV Switchgear Panel | IP65 Outdoor (Upgraded) | 2 | Nos | 1,431,000 | 2,862,000"),
        (50, 674, 9, "4 | Electrolytic Copper Earthing Strip | 50x6mm Cu | 10 | MT | 950,000 | 9,500,000"),
        (50, 658, 9, "10 | Smart Rack PDU (32A 3-Phase) | Metered 36-Out | 10 | Nos | 45,000 | 450,000"),
        (50, 642, 9, "All other items unchanged from V1. Freight included; manual rigging at site included."),
        (50, 616, 10, "REVISED SUBTOTAL (FOR Site, Excl. 18% GST): INR 36,421,000"),
    ]
    va_v2_path = pkg_dir / "Vendor_A_v2_revised.pdf"
    write_simple_pdf(va_v2_path, [va_v2_lines])
    created.append(va_v2_path)

    # 6. site_photo.png (annotated switchgear/gate photo)
    img = Image.new("RGB", (900, 520), color=(232, 236, 240))
    draw = ImageDraw.Draw(img)
    # Sky & ground
    draw.rectangle([0, 0, 900, 320], fill=(205, 224, 242))
    draw.rectangle([0, 320, 900, 520], fill=(165, 170, 175))
    # Concrete outdoor pad
    draw.rectangle([70, 290, 390, 380], fill=(120, 125, 130), outline=(40, 40, 40), width=3)
    draw.text((95, 325), "OUTDOOR CONCRETE PAD (IP65 REQUIRED)", fill=(255, 255, 255))
    # Narrow gate
    draw.rectangle([560, 180, 780, 360], fill=(90, 95, 100), outline=(200, 30, 30), width=4)
    draw.text((575, 260), "SITE GATE: 3.2m WIDE", fill=(255, 230, 120))
    # Callout banner
    draw.rectangle([40, 20, 860, 85], fill=(180, 30, 30))
    draw.text((60, 38), "SITE INSPECTION PHOTO: OUTDOOR IP65 PAD & NO CRANE ACCESS THROUGH 3.2m GATE", fill=(255, 255, 255))
    photo_path = pkg_dir / "site_photo.png"
    img.save(photo_path)
    created.append(photo_path)

    # 7. site_voice_memo.wav + site_voice_memo.txt
    wav_path = pkg_dir / "site_voice_memo.wav"
    sample_rate = 16000
    duration_s = 2
    with wave.open(str(wav_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(sample_rate * duration_s):
            val = int(8000 * math.sin(2 * math.pi * 440 * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    created.append(wav_path)

    memo_txt_path = pkg_dir / "site_voice_memo.txt"
    memo_txt_path.write_text(
        "Site Engineer Voice Memo (Transcript):\n"
        "\"We just walked the Chennai DC-02 pad. The 11kV switchgear sits outdoors exposed to coastal monsoon, "
        "so IP65 is non-negotiable—reject any IP54 quote. Also, the east access gate is only 3.2 meters wide "
        "with overhead cable trays, meaning no mobile crane can enter. Whoever wins must include manual gantry/skid rigging.\"\n",
        encoding="utf-8",
    )
    created.append(memo_txt_path)

    # 8. site_field_log.txt
    log_path = pkg_dir / "site_field_log.txt"
    log_path.write_text(
        "SITE FIELD LOG - CHENNAI DC-02\n"
        "Day 1: Outdoor MV switchgear pad poured. Confirmed IP65 weatherproof rating mandatory.\n"
        "Day 2: Access gate measured at 3.2m; craneage cannot enter site. Vendors excluding unloading/rigging are non-compliant.\n"
        "Day 3: Requested Vendor A to submit revised V2 fixing IP54 deviation and PDU arithmetic error.\n",
        encoding="utf-8",
    )
    created.append(log_path)

    return created


def generate_civil_structural() -> list[Path]:
    pkg_dir = BASE_DIR / "civil_structural"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    headers = ["Item No", "Description", "Spec", "Qty", "Unit", "Est. Rate (INR)", "Est. Amount (INR)"]
    items = [
        ["1", "Ready-Mix Concrete M40", "OPC 53 Grade, Pumpable", 450, "Cum", 6200, 2790000],
        ["2", "TMT Reinforcement Steel", "Fe550D, 8mm-32mm", 65, "MT", 64000, 4160000],
        ["3", "Structural Steel ISMB 300", "E250 Grade A", 28, "MT", 72000, 2016000],
        ["4", "HDPE Waterproofing Membrane", "1.5mm Thick", 1200, "Sqm", 480, 576000],
        ["5", "Aluminium Formwork Rental", "Modular Slab & Wall", 1, "LS", 850000, 850000],
    ]
    boq = pkg_dir / "BOQ.xlsx"
    write_excel_table(boq, "BOQ", "CIVIL & STRUCTURAL PACKAGE - BOQ (5 ITEMS)", headers, items)
    created.append(boq)

    va = pkg_dir / "Vendor_A_v1.pdf"
    write_simple_pdf(
        va,
        [[
            (50, 750, 14, "VENDOR A - BHARAT INFRASTRUCTURES (CIVIL V1)"),
            (50, 725, 10, "Terms: Ex-Works | GST 18% Extra"),
            (50, 700, 9, "1 | Ready-Mix Concrete M40 | 450 | Cum | 6,050 | 2,722,500"),
            (50, 684, 9, "2 | TMT Reinforcement Steel Fe550D | 65 | MT | 63,000 | 4,095,000"),
            (50, 668, 9, "3 | Structural Steel ISMB 300 | 28 | MT | 70,500 | 1,974,000"),
            (50, 652, 9, "4 | HDPE Waterproofing Membrane | 1200 | Sqm | 460 | 552,000"),
            (50, 636, 9, "5 | Aluminium Formwork Rental | 1 | LS | 820,000 | 820,000"),
            (50, 610, 10, "SUBTOTAL: INR 10,163,500"),
        ]],
    )
    created.append(va)

    vb = pkg_dir / "Vendor_B_v1.xlsx"
    write_excel_table(
        vb,
        "Quote_V1",
        "VENDOR B - SKYLINE BUILDCON (CIVIL V1)",
        headers,
        [
            ["1", "Ready-Mix Concrete M40", "Pumpable", 450, "Cum", 6350, 2857500],
            ["2", "TMT Reinforcement Steel", "Fe550D", 65, "MT", 64500, 4192500],
            ["3", "Structural Steel ISMB 300", "E250", 28, "MT", 72500, 2030000],
            ["4", "HDPE Waterproofing Membrane", "1.5mm", 1200, "Sqm", 495, 594000],
            ["5", "Aluminium Formwork Rental", "Modular", 1, "LS", 860000, 860000],
        ],
    )
    created.append(vb)
    return created


def generate_mixed_gc() -> list[Path]:
    pkg_dir = BASE_DIR / "mixed_gc"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    headers = ["Item No", "Description", "Spec", "Qty", "Unit", "Est. Rate (INR)", "Est. Amount (INR)"]
    items = [
        ["1", "Acoustic Glass Partitioning", "STC 45, 12mm Toughened", 320, "Sqm", 4200, 1344000],
        ["2", "Raised Access Flooring", "600x600mm, 1250kg/sqm", 600, "Sqm", 2800, 1680000],
        ["3", "120-Min Fire-Rated Steel Doors", "UL Listed, Panic Bar", 14, "Nos", 42000, 588000],
        ["4", "LED High-Bay Fixtures (150W)", "IP65, 140 lm/W", 80, "Nos", 8500, 680000],
        ["5", "ESD Epoxy Floor Coating", "3mm Self-Leveling", 600, "Sqm", 950, 570000],
    ]
    boq = pkg_dir / "BOQ.xlsx"
    write_excel_table(boq, "BOQ", "MIXED GC FIT-OUT PACKAGE - BOQ (5 ITEMS)", headers, items)
    created.append(boq)

    va = pkg_dir / "Vendor_A_v1.pdf"
    write_simple_pdf(
        va,
        [[
            (50, 750, 14, "VENDOR A - PRIME INTERIORS & GC (QUOTATION V1)"),
            (50, 725, 10, "Terms: FOR Site | GST 18% Extra"),
            (50, 700, 9, "1 | Acoustic Glass Partitioning | 320 | Sqm | 4,100 | 1,312,000"),
            (50, 684, 9, "2 | Raised Access Flooring | 600 | Sqm | 2,750 | 1,650,000"),
            (50, 668, 9, "3 | 120-Min Fire-Rated Steel Doors | 14 | Nos | 41,000 | 574,000"),
            (50, 652, 9, "4 | LED High-Bay Fixtures (150W) | 80 | Nos | 8,200 | 656,000"),
            (50, 636, 9, "5 | ESD Epoxy Floor Coating | 600 | Sqm | 920 | 552,000"),
            (50, 610, 10, "SUBTOTAL: INR 4,744,000"),
        ]],
    )
    created.append(va)

    vb = pkg_dir / "Vendor_B_v1.xlsx"
    write_excel_table(
        vb,
        "Quote_V1",
        "VENDOR B - METRO FITOUTS (GC V1)",
        headers,
        [
            ["1", "Acoustic Glass Partitioning", "STC 45", 320, "Sqm", 4350, 1392000],
            ["2", "Raised Access Flooring", "600x600", 600, "Sqm", 2900, 1740000],
            ["3", "120-Min Fire-Rated Steel Doors", "UL Listed", 14, "Nos", 43500, 609000],
            ["4", "LED High-Bay Fixtures (150W)", "IP65", 80, "Nos", 8800, 704000],
            ["5", "ESD Epoxy Floor Coating", "3mm ESD", 600, "Sqm", 980, 588000],
        ],
    )
    created.append(vb)
    return created


def main() -> None:
    files = []
    files.extend(generate_dc_mep())
    files.extend(generate_civil_structural())
    files.extend(generate_mixed_gc())
    print(f"Generated {len(files)} sample files:")
    for f in files:
        print(f"  - {f.relative_to(BASE_DIR.parent)}")


if __name__ == "__main__":
    main()
