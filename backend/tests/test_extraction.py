"""Tests for conservative field parsing and real OCR extraction on sample docs."""

from app.config import SAMPLE_DOCS_DIR
from app.services.extraction import extract_document, get_ocr_capabilities, parse_fields_from_text
from app.services.sample_docs import generate_sample_documents


def test_parse_fields_never_invents_missing_values():
    parsed = parse_fields_from_text("General note about a truck arriving on time.")
    assert parsed["shipment_id"] is None
    assert parsed["document_type"] is None
    assert parsed["quantity"] is None
    assert len(parsed["warnings"]) >= 3


def test_parse_fields_extracts_standard_values():
    text = """
    INTERMEDIATE HUB INBOUND SCAN LOG
    Shipment ID: SHP-2026-100
    Date: 2026-12-26
    Scanned Quantity: 94 cartons
    Remarks: Individually scanned 94 cartons at dock bay 4.
    """
    parsed = parse_fields_from_text(text)
    assert parsed["shipment_id"] == "SHP-2026-100"
    assert parsed["document_type"] == "Intermediate Hub Inbound Scan Log"
    assert parsed["stage_key"] == "intermediate_hub"
    assert parsed["quantity"] == 94
    assert parsed["document_date"] == "2026-12-26"
    assert "individually scanned" in (parsed["remarks"] or "").lower()


def test_real_ocr_on_generated_sample_png_and_pdf():
    generate_sample_documents()
    caps = get_ocr_capabilities()
    assert caps["rapidocr_available"] or caps["tesseract_available"], (
        "At least one OCR engine must be installed for OCR tests."
    )

    png_path = SAMPLE_DOCS_DIR / "hub_inbound_scan_94.png"
    res_png = extract_document(png_path)
    assert res_png.extraction_method in {"rapidocr", "pytesseract"}
    assert res_png.shipment_id == "SHP-2026-100"
    assert res_png.quantity == 94
    assert res_png.stage_key == "intermediate_hub"
    assert "individually scanned" in res_png.raw_text.lower()

    pdf_path = SAMPLE_DOCS_DIR / "hub_inbound_scan_94.pdf"
    res_pdf = extract_document(pdf_path)
    assert res_pdf.extraction_method in {"rapidocr", "pytesseract", "pdf_text"}
    assert res_pdf.quantity == 94
    assert res_pdf.shipment_id == "SHP-2026-100"
    assert res_pdf.stage_key == "intermediate_hub"
    assert res_pdf.document_type == "Intermediate Hub Inbound Scan Log"
    assert res_pdf.remarks is not None
