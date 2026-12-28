"""Generate realistic sample PNG & PDF logistics documents for live OCR demo."""

from pathlib import Path
import threading
from PIL import Image, ImageDraw, ImageFont

from app.config import SAMPLE_DOCS_DIR, ensure_directories

_SAMPLE_GEN_LOCK = threading.Lock()


def _load_font(size: int, bold: bool = False):
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _render_document_image(
    output_path: Path,
    title: str,
    subtitle: str,
    fields: list[tuple[str, str]],
    remarks: str,
    footer: str,
    save_pdf_path: Path | None = None,
) -> None:
    width, height = 1000, 760
    img = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    title_font = _load_font(30, bold=True)
    sub_font = _load_font(18, bold=False)
    label_font = _load_font(20, bold=True)
    val_font = _load_font(20, bold=False)
    small_font = _load_font(16, bold=False)

    # Clean corporate header bar (blue & teal)
    draw.rectangle([0, 0, width, 110], fill=(15, 76, 129))
    draw.rectangle([0, 110, width, 118], fill=(13, 148, 136))
    draw.text((48, 28), title, fill=(255, 255, 255), font=title_font)
    draw.text((48, 70), subtitle, fill=(219, 234, 254), font=sub_font)

    # Border box
    draw.rectangle([42, 150, width - 42, height - 90], outline=(203, 213, 225), width=2)

    y = 185
    for label, value in fields:
        draw.text((74, y), f"{label}:", fill=(30, 41, 59), font=label_font)
        draw.text((340, y), value, fill=(15, 23, 42), font=val_font)
        y += 52
        draw.line([74, y - 14, width - 74, y - 14], fill=(226, 232, 240), width=1)

    # Remarks box
    y += 12
    draw.rectangle([74, y, width - 74, y + 145], fill=(248, 250, 252), outline=(148, 163, 184), width=1)
    draw.text((92, y + 16), "Remarks:", fill=(15, 76, 129), font=label_font)

    # Simple line wrap
    words = remarks.split()
    lines = []
    cur = ""
    for w in words:
        if len(cur) + len(w) + 1 <= 68:
            cur = f"{cur} {w}".strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)

    ry = y + 54
    for line in lines[:3]:
        draw.text((92, ry), line, fill=(30, 41, 59), font=val_font)
        ry += 30

    draw.text((48, height - 58), footer, fill=(100, 116, 139), font=small_font)
    img.save(output_path, format="PNG")
    if save_pdf_path is not None:
        img.save(save_pdf_path, format="PDF", resolution=150.0)


def generate_sample_documents() -> list[dict]:
    """Create sample documents users can upload to test real OCR & recalculation."""
    ensure_directories()

    specs = [
        {
            "filename": "hub_inbound_scan_94.png",
            "pdf_filename": "hub_inbound_scan_94.pdf",
            "label": "Hub Inbound Scan Log (94 cartons)",
            "scenario": "Narrows shortage to Dispatch → Intermediate Hub (2 legs)",
            "title": "INTERMEDIATE HUB INBOUND SCAN LOG",
            "subtitle": "TRACEWISE SAMPLE DOCUMENT — SIMULATED DATA FOR OCR TESTING",
            "fields": [
                ("Shipment ID", "SHP-2026-100"),
                ("Document Type", "Intermediate Hub Inbound Scan Log"),
                ("Stage", "Intermediate Hub"),
                ("Date", "2026-12-26"),
                ("Scanned Quantity", "94 cartons"),
                ("Verification Method", "Barcode scan at dock bay 4"),
            ],
            "remarks": "Individually scanned 94 cartons during inbound cross-dock unloading. Seal was intact on arrival.",
            "footer": "Operator: H. Verma | Terminal: HUB-BLR-02 | Simulated sample record",
        },
        {
            "filename": "hub_inbound_scan_100.png",
            "pdf_filename": None,
            "label": "Hub Inbound Scan Log (100 cartons)",
            "scenario": "Isolates shortage to Intermediate Hub → Destination (1 leg)",
            "title": "INTERMEDIATE HUB INBOUND SCAN LOG",
            "subtitle": "TRACEWISE SAMPLE DOCUMENT — SIMULATED DATA FOR OCR TESTING",
            "fields": [
                ("Shipment ID", "SHP-2026-100"),
                ("Document Type", "Intermediate Hub Inbound Scan Log"),
                ("Stage", "Intermediate Hub"),
                ("Date", "2026-12-26"),
                ("Scanned Quantity", "100 cartons"),
                ("Verification Method", "Barcode scan at dock bay 2"),
            ],
            "remarks": "Individually scanned all 100 cartons on inbound receiving line. No shortage observed at hub arrival.",
            "footer": "Operator: R. Nair | Terminal: HUB-BLR-02 | Simulated sample record",
        },
        {
            "filename": "hub_inbound_scan_97.png",
            "pdf_filename": None,
            "label": "Hub Inbound Scan Log (97 cartons)",
            "scenario": "Detects split shortage: 3 before Hub + 3 after Hub",
            "title": "INTERMEDIATE HUB INBOUND SCAN LOG",
            "subtitle": "TRACEWISE SAMPLE DOCUMENT — SIMULATED DATA FOR OCR TESTING",
            "fields": [
                ("Shipment ID", "SHP-2026-100"),
                ("Document Type", "Intermediate Hub Inbound Scan Log"),
                ("Stage", "Intermediate Hub"),
                ("Date", "2026-12-26"),
                ("Scanned Quantity", "97 cartons"),
                ("Verification Method", "Barcode scan at dock bay 7"),
            ],
            "remarks": "Individually scanned 97 cartons during inbound sorting. 3 cartons missing prior to hub receipt.",
            "footer": "Operator: A. Kulkarni | Terminal: HUB-BLR-02 | Simulated sample record",
        },
        {
            "filename": "transporter_loading_scan_100.png",
            "pdf_filename": None,
            "label": "Transporter Loading Scan Sheet (100 cartons)",
            "scenario": "Combined with Hub=94, isolates loss to Transporter → Hub",
            "title": "TRANSPORTER LOADING SCAN SHEET",
            "subtitle": "TRACEWISE SAMPLE DOCUMENT — SIMULATED DATA FOR OCR TESTING",
            "fields": [
                ("Shipment ID", "SHP-2026-100"),
                ("Document Type", "Loading Scan Sheet"),
                ("Stage", "Transporter"),
                ("Date", "2026-12-25"),
                ("Counted Quantity", "100 cartons"),
                ("Verification Method", "Joint barcode scan on loading"),
            ],
            "remarks": "Individually scanned 100 cartons during vehicle loading. Carrier confirmed full piece count.",
            "footer": "Vehicle: KA-01-TW-4420 | Simulated sample record",
        },
    ]

    manifest: list[dict] = []
    with _SAMPLE_GEN_LOCK:
        for spec in specs:
            png_path = SAMPLE_DOCS_DIR / spec["filename"]
            pdf_path = SAMPLE_DOCS_DIR / spec["pdf_filename"] if spec["pdf_filename"] else None
            if not png_path.exists() or (pdf_path is not None and not pdf_path.exists()):
                _render_document_image(
                    output_path=png_path,
                    title=spec["title"],
                    subtitle=spec["subtitle"],
                    fields=spec["fields"],
                    remarks=spec["remarks"],
                    footer=spec["footer"],
                    save_pdf_path=pdf_path,
                )
            manifest.append(
                {
                    "file_name": spec["filename"],
                    "label": spec["label"],
                    "scenario": spec["scenario"],
                    "format": "PNG",
                    "download_url": f"/api/samples/{spec['filename']}",
                }
            )
            if spec["pdf_filename"]:
                manifest.append(
                    {
                        "file_name": spec["pdf_filename"],
                        "label": f"{spec['label']} [PDF]",
                        "scenario": "Tests scanned PDF rendering + OCR pipeline",
                        "format": "PDF",
                        "download_url": f"/api/samples/{spec['pdf_filename']}",
                    }
                )
    return manifest
