"""Document upload, OCR extraction, manual add, edit, and delete endpoints."""

import json
from pathlib import Path
import re
import uuid
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.config import ALLOWED_EXTENSIONS, MAX_UPLOAD_BYTES, SAMPLE_DOCS_DIR, STAGE_PRESETS, UPLOAD_DIR
from app.database import get_connection
from app.routes.helpers import (
    load_documents,
    load_shipment_summary,
    load_snapshots,
    record_snapshot,
    utc_now,
)
from app.schemas import (
    DocumentCreateRequest,
    DocumentUpdateRequest,
    ExtractionResponse,
    InvestigationResult,
)
from app.services.classifier import classify_evidence
from app.services.extraction import extract_document
from app.services.investigation import analyze_shipment
from app.services.sample_docs import generate_sample_documents

router = APIRouter(prefix="/api", tags=["documents"])


def _safe_stage_key(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_]+", "_", (raw or "").strip().lower()).strip("_")
    return cleaned or "custom_stage"


def _resolve_stage(stage_key: str, stage_label: str | None, stage_order: int | None) -> tuple[str, str, int]:
    key = _safe_stage_key(stage_key)
    preset = STAGE_PRESETS.get(key)
    label = (stage_label or "").strip() or (preset["label"] if preset else key.replace("_", " ").title())
    order = stage_order if stage_order is not None else (preset["order"] if preset else 35)
    return key, label, order


@router.post("/documents/extract", response_model=ExtractionResponse)
async def upload_and_extract(file: UploadFile = File(...)):
    """Save uploaded PDF/JPG/PNG and run text extraction / OCR.

    Does NOT add the document to a shipment yet — returns extracted text and
    nullable fields so the user can review and confirm before saving.
    """
    filename = Path(file.filename or "upload").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext or 'unknown'}'. Allowed formats: PDF, JPG, JPEG, PNG.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File exceeds maximum allowed size of 10 MB.",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = UPLOAD_DIR / stored_name
    stored_path.write_bytes(content)

    # Offload synchronous OCR/PDF work to a worker thread so the asyncio event
    # loop stays responsive for health checks and concurrent API requests.
    extracted = await run_in_threadpool(extract_document, stored_path)
    preview = classify_evidence(
        document_type=extracted.document_type or "",
        remarks=extracted.remarks,
        raw_text=extracted.raw_text,
        quantity=extracted.quantity,
    )

    return ExtractionResponse(
        file_name=filename,
        stored_file_path=str(stored_name),
        extraction_method=extracted.extraction_method,
        ocr_confidence=extracted.ocr_confidence,
        raw_text=extracted.raw_text,
        extracted_shipment_id=extracted.shipment_id,
        extracted_document_type=extracted.document_type,
        extracted_quantity=extracted.quantity,
        extracted_stage_key=extracted.stage_key,
        extracted_stage_label=extracted.stage_label,
        extracted_date=extracted.document_date,
        extracted_remarks=extracted.remarks,
        warnings=extracted.warnings,
        preview_classification=preview.to_dict(),
    )


@router.post("/samples/{sample_name}/extract", response_model=ExtractionResponse)
def extract_sample_document(sample_name: str):
    """Run the REAL extraction/OCR pipeline on one of the bundled sample files."""
    safe_name = Path(sample_name).name
    sample_path = SAMPLE_DOCS_DIR / safe_name
    if not sample_path.exists() or not sample_path.is_file():
        # Self-heal if sample_uploads/ was cleared on an ephemeral filesystem.
        generate_sample_documents()
    if not sample_path.exists() or not sample_path.is_file():
        raise HTTPException(status_code=404, detail="Sample document not found.")

    extracted = extract_document(sample_path)
    preview = classify_evidence(
        document_type=extracted.document_type or "",
        remarks=extracted.remarks,
        raw_text=extracted.raw_text,
        quantity=extracted.quantity,
    )

    return ExtractionResponse(
        file_name=safe_name,
        stored_file_path=f"sample:{safe_name}",
        extraction_method=extracted.extraction_method,
        ocr_confidence=extracted.ocr_confidence,
        raw_text=extracted.raw_text,
        extracted_shipment_id=extracted.shipment_id,
        extracted_document_type=extracted.document_type,
        extracted_quantity=extracted.quantity,
        extracted_stage_key=extracted.stage_key,
        extracted_stage_label=extracted.stage_label,
        extracted_date=extracted.document_date,
        extracted_remarks=extracted.remarks,
        warnings=extracted.warnings,
        preview_classification=preview.to_dict(),
    )


@router.post("/documents/preview-classification")
def preview_classification(payload: dict):
    """Live deterministic classification preview as user edits remarks/quantity."""
    qty_raw = payload.get("quantity")
    qty = None
    if qty_raw is not None and qty_raw != "":
        try:
            qty = int(qty_raw)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Quantity must be an integer or blank.")
    cls = classify_evidence(
        document_type=str(payload.get("document_type") or ""),
        remarks=payload.get("remarks"),
        raw_text=payload.get("raw_text"),
        quantity=qty,
    )
    return cls.to_dict()


@router.post(
    "/shipments/{shipment_id}/documents",
    response_model=InvestigationResult,
    status_code=status.HTTP_201_CREATED,
)
def add_document_and_recalculate(shipment_id: int, payload: DocumentCreateRequest):
    """Classify and persist a verified document, then recalculate the investigation."""
    with get_connection() as conn:
        summary = load_shipment_summary(conn, shipment_id)
        if not summary:
            raise HTTPException(status_code=404, detail="Shipment not found.")

        stage_key, stage_label, stage_order = _resolve_stage(
            payload.stage_key, payload.stage_label, payload.stage_order
        )
        cls = classify_evidence(
            document_type=payload.document_type,
            remarks=payload.remarks,
            raw_text=payload.raw_text,
            quantity=payload.quantity,
        )

        now = utc_now()
        conn.execute(
            """
            INSERT INTO documents (
                shipment_id, stage_key, stage_label, stage_order,
                document_type, quantity, unit, document_date,
                remarks, raw_text, extraction_method, ocr_confidence,
                extraction_warnings, data_origin, user_verified,
                evidence_class, reliability_rank, matched_rules,
                classification_reason, file_name, file_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                shipment_id,
                stage_key,
                stage_label,
                stage_order,
                payload.document_type.strip(),
                payload.quantity,
                (payload.unit or "cartons").strip(),
                payload.document_date.strip() if payload.document_date else None,
                payload.remarks.strip() if payload.remarks else "",
                payload.raw_text,
                payload.extraction_method,
                payload.ocr_confidence,
                json.dumps(payload.extraction_warnings),
                payload.data_origin,
                1 if payload.user_verified else 0,
                cls.evidence_class,
                cls.reliability_rank,
                json.dumps(cls.matched_rules),
                cls.reason,
                payload.file_name,
                payload.file_path,
                now,
            ),
        )

        qty_desc = f"{payload.quantity} {payload.unit}" if payload.quantity is not None else "no quantity"
        trigger = (
            f"Added {payload.document_type} at {stage_label} "
            f"({qty_desc}, classified as {cls.evidence_class})"
        )
        record_snapshot(conn, shipment_id, trigger)

        summary = load_shipment_summary(conn, shipment_id)
        assert summary is not None
        docs = load_documents(conn, shipment_id)
        snapshots = load_snapshots(conn, shipment_id)
        result = analyze_shipment(summary, docs, snapshots)
        result.shipment.shortage_qty = result.shortage_qty
        result.shipment.uncertainty_status = result.uncertainty_status
        return result


@router.patch("/documents/{doc_id}", response_model=InvestigationResult)
def update_document_and_recalculate(doc_id: int, payload: DocumentUpdateRequest):
    """Edit a document's verified fields, re-run classification, and recalculate."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found.")

        shipment_id = int(row["shipment_id"])
        stage_key, stage_label, stage_order = _resolve_stage(
            payload.stage_key if payload.stage_key is not None else row["stage_key"],
            payload.stage_label if payload.stage_label is not None else row["stage_label"],
            payload.stage_order if payload.stage_order is not None else int(row["stage_order"]),
        )
        doc_type = payload.document_type.strip() if payload.document_type is not None else row["document_type"]
        if payload.clear_quantity:
            quantity = None
        elif payload.quantity is not None:
            quantity = payload.quantity
        else:
            quantity = row["quantity"]
        unit = payload.unit.strip() if payload.unit is not None else row["unit"]
        doc_date = payload.document_date if payload.document_date is not None else row["document_date"]
        remarks = payload.remarks if payload.remarks is not None else row["remarks"]
        user_verified = (1 if payload.user_verified else 0) if payload.user_verified is not None else int(row["user_verified"])

        cls = classify_evidence(
            document_type=doc_type,
            remarks=remarks,
            raw_text=row["raw_text"],
            quantity=quantity,
        )

        conn.execute(
            """
            UPDATE documents
            SET stage_key = ?, stage_label = ?, stage_order = ?,
                document_type = ?, quantity = ?, unit = ?, document_date = ?,
                remarks = ?, user_verified = ?,
                evidence_class = ?, reliability_rank = ?, matched_rules = ?, classification_reason = ?
            WHERE id = ?
            """,
            (
                stage_key,
                stage_label,
                stage_order,
                doc_type,
                quantity,
                unit,
                doc_date,
                remarks,
                user_verified,
                cls.evidence_class,
                cls.reliability_rank,
                json.dumps(cls.matched_rules),
                cls.reason,
                doc_id,
            ),
        )

        record_snapshot(conn, shipment_id, f"Updated {doc_type} at {stage_label} ({cls.evidence_class})")

        summary = load_shipment_summary(conn, shipment_id)
        assert summary is not None
        docs = load_documents(conn, shipment_id)
        snapshots = load_snapshots(conn, shipment_id)
        result = analyze_shipment(summary, docs, snapshots)
        result.shipment.shortage_qty = result.shortage_qty
        result.shipment.uncertainty_status = result.uncertainty_status
        return result


@router.delete("/documents/{doc_id}", response_model=InvestigationResult)
def delete_document_and_recalculate(doc_id: int):
    """Remove a document record and recalculate the shipment investigation."""
    with get_connection() as conn:
        row = conn.execute("SELECT shipment_id, document_type, stage_label FROM documents WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Document not found.")
        shipment_id = int(row["shipment_id"])
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        record_snapshot(conn, shipment_id, f"Removed {row['document_type']} at {row['stage_label']}")

        summary = load_shipment_summary(conn, shipment_id)
        assert summary is not None
        docs = load_documents(conn, shipment_id)
        snapshots = load_snapshots(conn, shipment_id)
        result = analyze_shipment(summary, docs, snapshots)
        result.shipment.shortage_qty = result.shortage_qty
        result.shipment.uncertainty_status = result.uncertainty_status
        return result
