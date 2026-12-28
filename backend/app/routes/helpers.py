"""Shared repository helpers for loading shipments, documents, and snapshots."""

from datetime import datetime, timezone
import json
import sqlite3
from typing import Optional

from app.schemas import DocumentRecord, ShipmentSummary, SnapshotRecord
from app.services.investigation import analyze_shipment


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def row_to_document(row: sqlite3.Row) -> DocumentRecord:
    return DocumentRecord(
        id=int(row["id"]),
        shipment_id=int(row["shipment_id"]),
        stage_key=row["stage_key"],
        stage_label=row["stage_label"],
        stage_order=int(row["stage_order"]),
        document_type=row["document_type"],
        quantity=row["quantity"],
        unit=row["unit"],
        document_date=row["document_date"],
        remarks=row["remarks"],
        raw_text=row["raw_text"],
        extraction_method=row["extraction_method"],
        ocr_confidence=row["ocr_confidence"],
        extraction_warnings=json.loads(row["extraction_warnings"] or "[]"),
        data_origin=row["data_origin"],
        user_verified=bool(row["user_verified"]),
        evidence_class=row["evidence_class"],
        reliability_rank=int(row["reliability_rank"]),
        matched_rules=json.loads(row["matched_rules"] or "[]"),
        classification_reason=row["classification_reason"],
        file_name=row["file_name"],
        created_at=row["created_at"],
        is_effective=True,
    )


def row_to_snapshot(row: sqlite3.Row) -> SnapshotRecord:
    return SnapshotRecord(
        id=int(row["id"]),
        shipment_id=int(row["shipment_id"]),
        trigger_event=row["trigger_event"],
        dispatched_qty=row["dispatched_qty"],
        received_qty=row["received_qty"],
        shortage_qty=row["shortage_qty"],
        interval_summary=row["interval_summary"],
        interval_leg_count=row["interval_leg_count"],
        uncertainty_status=row["uncertainty_status"],
        recommended_stage=row["recommended_stage"],
        recommended_document=row["recommended_document"],
        created_at=row["created_at"],
    )


def load_shipment_summary(conn: sqlite3.Connection, shipment_id: int) -> Optional[ShipmentSummary]:
    row = conn.execute("SELECT * FROM shipments WHERE id = ?", (shipment_id,)).fetchone()
    if not row:
        return None
    count_row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM documents WHERE shipment_id = ?",
        (shipment_id,),
    ).fetchone()
    return ShipmentSummary(
        id=int(row["id"]),
        shipment_code=row["shipment_code"],
        origin=row["origin"],
        destination=row["destination"],
        carrier=row["carrier"],
        expected_cartons=row["expected_cartons"],
        status=row["status"],
        data_origin=row["data_origin"],
        notes=row["notes"],
        created_at=row["created_at"],
        document_count=int(count_row["cnt"]) if count_row else 0,
    )


def load_documents(conn: sqlite3.Connection, shipment_id: int) -> list[DocumentRecord]:
    rows = conn.execute(
        "SELECT * FROM documents WHERE shipment_id = ? ORDER BY stage_order ASC, id ASC",
        (shipment_id,),
    ).fetchall()
    return [row_to_document(r) for r in rows]


def load_snapshots(conn: sqlite3.Connection, shipment_id: int, limit: int = 20) -> list[SnapshotRecord]:
    rows = conn.execute(
        "SELECT * FROM investigation_snapshots WHERE shipment_id = ? ORDER BY id DESC LIMIT ?",
        (shipment_id, limit),
    ).fetchall()
    return [row_to_snapshot(r) for r in rows]


def record_snapshot(conn: sqlite3.Connection, shipment_id: int, trigger_event: str) -> None:
    """Recalculate and store an audit snapshot of the shipment investigation."""
    summary = load_shipment_summary(conn, shipment_id)
    if not summary:
        return
    docs = load_documents(conn, shipment_id)
    result = analyze_shipment(summary, docs, [])

    if result.shortage_intervals:
        interval_summary = " + ".join(iv.summary for iv in result.shortage_intervals)
        leg_count: Optional[int] = sum(iv.leg_count for iv in result.shortage_intervals)
    elif result.uncertainty_status == "Insufficient Evidence":
        interval_summary = "No Counted interval available"
        leg_count = None
    else:
        interval_summary = "Reconciled (0 cartons short)"
        leg_count = 0

    conn.execute(
        """
        INSERT INTO investigation_snapshots (
            shipment_id, trigger_event, dispatched_qty, received_qty,
            shortage_qty, interval_summary, interval_leg_count,
            uncertainty_status, recommended_stage, recommended_document, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            shipment_id,
            trigger_event,
            result.dispatched_qty,
            result.received_qty,
            result.shortage_qty,
            interval_summary,
            leg_count,
            result.uncertainty_status,
            result.recommendation.stage_label if result.recommendation else None,
            result.recommendation.recommended_document if result.recommendation else None,
            utc_now(),
        ),
    )
    # Keep shipment status readable and accurate.
    if result.uncertainty_status == "No Shortage":
        status = "Reconciled"
    elif result.exact_loss_established:
        status = "Interval Isolated"
    elif result.uncertainty_status == "Insufficient Evidence":
        status = "Awaiting Counted Evidence"
    else:
        status = "Open Investigation"
    conn.execute("UPDATE shipments SET status = ? WHERE id = ?", (status, shipment_id))
