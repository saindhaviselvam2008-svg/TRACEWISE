"""Document extraction service (PDF text + OCR + conservative field parsing).

Strictly separated from evidence classification and custody investigation.
Never invents missing values — unmatched fields are returned as None with
explicit warnings so users can review and verify extracted content.
"""

from dataclasses import dataclass, field
from pathlib import Path
import re
import shutil
from typing import Optional

from app.config import STAGE_PRESETS

# Lazy-loaded RapidOCR singleton (avoids startup cost until OCR is needed).
_RAPIDOCR_ENGINE = None
_RAPIDOCR_INIT_ERROR: Optional[str] = None


@dataclass
class ExtractedDocument:
    extraction_method: str  # pdf_text | rapidocr | pytesseract | unavailable
    raw_text: str
    ocr_confidence: Optional[float] = None
    shipment_id: Optional[str] = None
    document_type: Optional[str] = None
    quantity: Optional[int] = None
    stage_key: Optional[str] = None
    stage_label: Optional[str] = None
    document_date: Optional[str] = None
    remarks: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


def get_ocr_capabilities() -> dict:
    """Report which OCR / PDF extraction engines are installed and usable."""
    rapidocr_available = False
    try:
        import rapidocr_onnxruntime  # noqa: F401
        rapidocr_available = True
    except Exception:
        rapidocr_available = False

    pypdf_available = False
    try:
        import pypdf  # noqa: F401
        pypdf_available = True
    except Exception:
        pypdf_available = False

    pypdfium_available = False
    try:
        import pypdfium2  # noqa: F401
        pypdfium_available = True
    except Exception:
        pypdfium_available = False

    tesseract_path = shutil.which("tesseract")
    return {
        "rapidocr_available": rapidocr_available,
        "pypdf_available": pypdf_available,
        "pypdfium2_available": pypdfium_available,
        "tesseract_available": bool(tesseract_path),
        "tesseract_path": tesseract_path,
    }


def _get_rapidocr():
    global _RAPIDOCR_ENGINE, _RAPIDOCR_INIT_ERROR
    if _RAPIDOCR_ENGINE is not None:
        return _RAPIDOCR_ENGINE
    if _RAPIDOCR_INIT_ERROR is not None:
        return None
    try:
        from rapidocr_onnxruntime import RapidOCR
        _RAPIDOCR_ENGINE = RapidOCR()
        return _RAPIDOCR_ENGINE
    except Exception as exc:
        _RAPIDOCR_INIT_ERROR = str(exc)
        return None


def _run_ocr_on_image_path(image_path: Path) -> tuple[str, Optional[float], str, list[str]]:
    """Run OCR on an image file. Returns (text, confidence, method, warnings)."""
    warnings: list[str] = []

    # Primary: RapidOCR (pure Python + ONNX Runtime, bundled models).
    engine = _get_rapidocr()
    if engine is not None:
        try:
            result, _elapse = engine(str(image_path))
            if not result:
                return "", None, "rapidocr", ["OCR ran successfully but detected no readable text in the image."]
            lines: list[str] = []
            confidences: list[float] = []
            for item in result:
                # Each entry is [bbox, text, confidence]
                if len(item) >= 3 and str(item[1]).strip():
                    lines.append(str(item[1]).strip())
                    try:
                        confidences.append(float(item[2]))
                    except (TypeError, ValueError):
                        pass
            avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else None
            if avg_conf is not None and avg_conf < 0.7:
                warnings.append(
                    f"OCR average confidence is moderate/low ({avg_conf:.0%}). Please verify extracted values carefully."
                )
            return "\n".join(lines), avg_conf, "rapidocr", warnings
        except Exception as exc:
            warnings.append(f"RapidOCR failed on image: {exc}")

    # Secondary optional fallback: Tesseract if installed on host.
    if shutil.which("tesseract"):
        try:
            import pytesseract
            from PIL import Image
            with Image.open(image_path) as img:
                text = pytesseract.image_to_string(img).strip()
            if not text:
                warnings.append("Tesseract OCR ran but detected no readable text.")
            return text, None, "pytesseract", warnings
        except Exception as exc:
            warnings.append(f"Tesseract OCR failed: {exc}")

    warnings.append(
        "No OCR engine is available in this Python environment. Install rapidocr-onnxruntime or Tesseract, or enter fields manually."
    )
    return "", None, "unavailable", warnings


def _extract_from_pdf(pdf_path: Path) -> tuple[str, Optional[float], str, list[str]]:
    """Extract embedded text from PDF; fall back to rendering pages + OCR for scanned PDFs."""
    warnings: list[str] = []
    embedded_text = ""

    try:
        from pypdf import PdfReader
        reader = PdfReader(str(pdf_path))
        page_texts = []
        for page in reader.pages:
            t = page.extract_text() or ""
            if t.strip():
                page_texts.append(t.strip())
        embedded_text = "\n\n".join(page_texts).strip()
    except Exception as exc:
        warnings.append(f"PDF text extraction encountered an issue: {exc}")

    if len(embedded_text) >= 20:
        return embedded_text, None, "pdf_text", warnings

    # Scanned/image-only PDF: render pages with pypdfium2 and run OCR.
    try:
        import pypdfium2 as pdfium
        import tempfile

        pdf = pdfium.PdfDocument(str(pdf_path))
        max_pages = min(len(pdf), 5)
        if len(pdf) > 5:
            warnings.append(f"PDF has {len(pdf)} pages; OCR processed only the first 5 pages.")

        all_lines: list[str] = []
        confs: list[float] = []
        method = "unavailable"
        with tempfile.TemporaryDirectory() as tmp_dir:
            for idx in range(max_pages):
                page = pdf[idx]
                bitmap = page.render(scale=1.5)
                pil_img = bitmap.to_pil()
                page_img_path = Path(tmp_dir) / f"page_{idx + 1}.png"
                pil_img.save(page_img_path)
                page_text, page_conf, page_method, page_warns = _run_ocr_on_image_path(page_img_path)
                method = page_method
                warnings.extend(page_warns)
                if page_text:
                    all_lines.append(page_text)
                if page_conf is not None:
                    confs.append(page_conf)

        avg_conf = round(sum(confs) / len(confs), 3) if confs else None
        return "\n\n".join(all_lines).strip(), avg_conf, method, warnings
    except Exception as exc:
        warnings.append(f"Unable to render scanned PDF pages for OCR: {exc}")
        return embedded_text, None, "pdf_text" if embedded_text else "unavailable", warnings


# --- Conservative regex field parsing (never invents missing values) ---

DOC_TYPE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Intermediate Hub Inbound Scan Log", re.compile(r"hub\s*inbound\s*scan\s*log|inbound\s*scan\s*log", re.IGNORECASE)),
    ("Outbound Scan Log", re.compile(r"outbound\s*scan\s*log|dispatch\s*scan\s*log", re.IGNORECASE)),
    ("Delivery Challan", re.compile(r"delivery\s*challan|dispatch\s*challan", re.IGNORECASE)),
    ("Transport Receipt (LR)", re.compile(r"transport\s*receipt|lorry\s*receipt|consignment\s*note|bill\s*of\s*lading", re.IGNORECASE)),
    ("Hub Manifest", re.compile(r"hub\s*manifest|cross[- ]?dock\s*manifest|transit\s*manifest", re.IGNORECASE)),
    ("Destination GRN", re.compile(r"destination\s*grn|goods\s*receipt\s*note|\bgrn\b", re.IGNORECASE)),
    ("Proof of Delivery (POD)", re.compile(r"proof\s*of\s*delivery|\bpod\b", re.IGNORECASE)),
    ("Loading Scan Sheet", re.compile(r"loading\s*scan\s*sheet|carrier\s*scan\s*log", re.IGNORECASE)),
    ("Tally Sheet", re.compile(r"tally\s*sheet", re.IGNORECASE)),
]

STAGE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("intermediate_hub", re.compile(r"intermediate\s*hub|transit\s*hub|cross[- ]?dock\s*hub|hub\s*inbound|hub\s*manifest", re.IGNORECASE)),
    ("dispatch", re.compile(r"dispatch\s*warehouse|dispatch\s*challan|delivery\s*challan|origin\s*warehouse|outbound\s*scan", re.IGNORECASE)),
    ("transporter", re.compile(r"\btransporter\b|\bcarrier\b|transport\s*receipt|lorry\s*receipt|loading\s*scan", re.IGNORECASE)),
    ("destination", re.compile(r"destination\s*warehouse|destination\s*grn|goods\s*receipt\s*note|receiving\s*warehouse", re.IGNORECASE)),
    ("pod", re.compile(r"proof\s*of\s*delivery|\bpod\b", re.IGNORECASE)),
]

SHIPMENT_ID_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bshipment\s*(?:id|no|number|code|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-/]{3,30})", re.IGNORECASE),
    re.compile(r"\b(SHP[-_][A-Z0-9\-]{3,20})\b", re.IGNORECASE),
]

DATE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bdate\s*[:\-]?\s*(\d{4}[-/]\d{2}[-/]\d{2})\b", re.IGNORECASE),
    re.compile(r"\b(\d{4}-\d{2}-\d{2})\b"),
    re.compile(r"\b(\d{2}[/-]\d{2}[/-]\d{4})\b"),
]

# Ordered from most specific (scanned/counted qty) to general carton quantity.
QUANTITY_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(?:total\s+)?(?:scanned|counted|received|verified|dispatch(?:ed)?|actual)\s*(?:qty|quantity|count|cartons?)\s*[:=\-]?\s*(\d{1,6})\b", re.IGNORECASE),
    re.compile(r"\b(?:qty|quantity|carton\s+count|total\s+cartons?)\s*[:=\-]?\s*(\d{1,6})\s*(?:cartons?|ctns?|boxes|units)?\b", re.IGNORECASE),
    re.compile(r"\b(\d{1,6})\s*(?:cartons?|ctns?)\b", re.IGNORECASE),
]

REMARKS_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(?:remarks?|notes?|verification\s+method|verification|condition|status)\s*[:\-]\s*(.+)", re.IGNORECASE),
]


def parse_fields_from_text(raw_text: str) -> dict:
    """Conservatively parse logistics fields from extracted text.

    Returns None for any field that cannot be reliably detected.
    """
    text = (raw_text or "").strip()
    warnings: list[str] = []

    if not text:
        return {
            "shipment_id": None,
            "document_type": None,
            "quantity": None,
            "stage_key": None,
            "stage_label": None,
            "document_date": None,
            "remarks": None,
            "warnings": ["No text could be extracted; enter fields manually if the scan is legible."],
        }

    shipment_id = None
    for pat in SHIPMENT_ID_PATTERNS:
        m = pat.search(text)
        if m:
            shipment_id = m.group(1).strip().upper()
            break

    document_type = None
    for label, pat in DOC_TYPE_PATTERNS:
        if pat.search(text):
            document_type = label
            break

    stage_key = None
    stage_label = None
    for key, pat in STAGE_PATTERNS:
        if pat.search(text):
            stage_key = key
            stage_label = STAGE_PRESETS[key]["label"]
            break

    # Collect all distinct quantity candidates to warn if conflicting numbers appear.
    quantity = None
    found_quantities: list[int] = []
    for pat in QUANTITY_PATTERNS:
        for m in pat.finditer(text):
            try:
                val = int(m.group(1))
                if 0 <= val <= 1_000_000 and val not in found_quantities:
                    found_quantities.append(val)
            except ValueError:
                pass
        if found_quantities and quantity is None:
            # First hit from highest-priority pattern wins as suggestion.
            quantity = found_quantities[0]

    if len(found_quantities) > 1:
        warnings.append(
            f"Multiple carton quantities detected in text ({', '.join(str(x) for x in found_quantities)}). "
            f"Please confirm which value applies to this handover."
        )

    document_date = None
    for pat in DATE_PATTERNS:
        m = pat.search(text)
        if m:
            document_date = m.group(1).strip()
            break

    # Extract remarks/verification lines (supporting both inline "Remarks: ..."
    # and OCR-split "Remarks:\n...next line..." layouts).
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    remarks_parts: list[str] = []
    i = 0
    while i < len(lines):
        line_clean = lines[i]
        standalone_label = re.match(
            r"^(?:remarks?|notes?|verification\s*method|verification|condition|status)\s*[:\-]?$",
            line_clean,
            re.IGNORECASE,
        )
        if standalone_label:
            # Grab up to 2 subsequent content lines until next label or footer.
            for j in range(i + 1, min(i + 3, len(lines))):
                nxt = lines[j]
                if re.match(r"^[A-Za-z][A-Za-z\s]{1,22}[:\-]$", nxt) or nxt.lower().startswith("operator"):
                    break
                if nxt not in remarks_parts:
                    remarks_parts.append(nxt)
            i += 1
            continue

        matched_inline = False
        for pat in REMARKS_PATTERNS:
            m = pat.match(line_clean)
            if m:
                val = m.group(1).strip()
                if val and val not in remarks_parts:
                    remarks_parts.append(val)
                matched_inline = True
                break
        if not matched_inline and re.search(
            r"individually\s*scanned|barcode\s*scan|physically\s*counted|said\s*to\s*contain|\bstc\b|copied\s*from|without\s*re[- ]?count|seal\s*#|without\s*carton[- ]level\s*count|shortage|variance",
            line_clean,
            re.IGNORECASE,
        ):
            if line_clean not in remarks_parts:
                remarks_parts.append(line_clean)
        i += 1

    remarks = " ".join(remarks_parts)[:600] if remarks_parts else None

    if shipment_id is None:
        warnings.append("Shipment ID was not detected automatically — please verify.")
    if document_type is None:
        warnings.append("Document type was not detected automatically — please select or enter it.")
    if quantity is None:
        warnings.append("Carton quantity was not detected automatically — leave blank if this is a status-only document, or enter it after manual inspection.")

    return {
        "shipment_id": shipment_id,
        "document_type": document_type,
        "quantity": quantity,
        "stage_key": stage_key,
        "stage_label": stage_label,
        "document_date": document_date,
        "remarks": remarks,
        "warnings": warnings,
    }


def extract_document(file_path: Path) -> ExtractedDocument:
    """Run extraction (PDF text or OCR) and conservative regex field parsing."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        raw_text, conf, method, extract_warnings = _extract_from_pdf(file_path)
    elif ext in {".jpg", ".jpeg", ".png"}:
        raw_text, conf, method, extract_warnings = _run_ocr_on_image_path(file_path)
    else:
        return ExtractedDocument(
            extraction_method="unavailable",
            raw_text="",
            warnings=[f"Unsupported file type: {ext}"],
        )

    parsed = parse_fields_from_text(raw_text)
    all_warnings = extract_warnings + parsed["warnings"]

    return ExtractedDocument(
        extraction_method=method,
        raw_text=raw_text,
        ocr_confidence=conf,
        shipment_id=parsed["shipment_id"],
        document_type=parsed["document_type"],
        quantity=parsed["quantity"],
        stage_key=parsed["stage_key"],
        stage_label=parsed["stage_label"],
        document_date=parsed["document_date"],
        remarks=parsed["remarks"],
        warnings=all_warnings,
    )
