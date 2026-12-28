"""Shipment CRUD, investigation, recalculation, and demo reset endpoints."""

import sqlite3
from fastapi import APIRouter, HTTPException, status

from app.database import get_connection
from app.routes.helpers import (
    load_documents,
    load_shipment_summary,
    load_snapshots,
    record_snapshot,
    utc_now,
)
from app.schemas import InvestigationResult, ShipmentCreate, ShipmentSummary
from app.seed import seed_demo_data
from app.services.investigation import analyze_shipment

router = APIRouter(prefix="/api/shipments", tags=["shipments"])


@router.get("", response_model=list[ShipmentSummary])
def list_shipments():
    with get_connection() as conn:
        rows = conn.execute("SELECT id FROM shipments ORDER BY id ASC").fetchall()
        summaries: list[ShipmentSummary] = []
        for r in rows:
            sid = int(r["id"])
            summary = load_shipment_summary(conn, sid)
            if not summary:
                continue
            docs = load_documents(conn, sid)
            inv = analyze_shipment(summary, docs, [])
            summary.shortage_qty = inv.shortage_qty
            summary.uncertainty_status = inv.uncertainty_status
            summaries.append(summary)
        return summaries


@router.post("", response_model=ShipmentSummary, status_code=status.HTTP_201_CREATED)
def create_shipment(payload: ShipmentCreate):
    with get_connection() as conn:
        try:
            cur = conn.execute(
                """
                INSERT INTO shipments (
                    shipment_code, origin, destination, carrier,
                    expected_cartons, status, data_origin, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.shipment_code.strip().upper(),
                    payload.origin.strip(),
                    payload.destination.strip(),
                    payload.carrier.strip(),
                    payload.expected_cartons,
                    "Awaiting Counted Evidence",
                    "USER_CREATED",
                    payload.notes.strip() if payload.notes else None,
                    utc_now(),
                ),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Shipment code '{payload.shipment_code.strip().upper()}' already exists.",
            )
        sid = int(cur.lastrowid)
        record_snapshot(conn, sid, "Shipment created")
        summary = load_shipment_summary(conn, sid)
        assert summary is not None
        summary.uncertainty_status = "Insufficient Evidence"
        return summary


@router.get("/{shipment_id}/investigation", response_model=InvestigationResult)
def get_investigation(shipment_id: int):
    with get_connection() as conn:
        summary = load_shipment_summary(conn, shipment_id)
        if not summary:
            raise HTTPException(status_code=404, detail="Shipment not found.")
        docs = load_documents(conn, shipment_id)
        snapshots = load_snapshots(conn, shipment_id)
        result = analyze_shipment(summary, docs, snapshots)
        result.shipment.shortage_qty = result.shortage_qty
        result.shipment.uncertainty_status = result.uncertainty_status
        return result


@router.post("/{shipment_id}/recalculate", response_model=InvestigationResult)
def recalculate_investigation(shipment_id: int):
    with get_connection() as conn:
        summary = load_shipment_summary(conn, shipment_id)
        if not summary:
            raise HTTPException(status_code=404, detail="Shipment not found.")
        record_snapshot(conn, shipment_id, "Manual recalculation triggered")
        summary = load_shipment_summary(conn, shipment_id)
        assert summary is not None
        docs = load_documents(conn, shipment_id)
        snapshots = load_snapshots(conn, shipment_id)
        result = analyze_shipment(summary, docs, snapshots)
        result.shipment.shortage_qty = result.shortage_qty
        result.shipment.uncertainty_status = result.uncertainty_status
        return result


@router.delete("/{shipment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shipment(shipment_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT id FROM shipments WHERE id = ?", (shipment_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Shipment not found.")
        conn.execute("DELETE FROM shipments WHERE id = ?", (shipment_id,))


@router.post("/demo/reset", response_model=InvestigationResult)
def reset_demo_shipment():
    sid = seed_demo_data(force_reset=True)
    with get_connection() as conn:
        summary = load_shipment_summary(conn, sid)
        assert summary is not None
        docs = load_documents(conn, sid)
        snapshots = load_snapshots(conn, sid)
        result = analyze_shipment(summary, docs, snapshots)
        result.shipment.shortage_qty = result.shortage_qty
        result.shipment.uncertainty_status = result.uncertainty_status
        return result
