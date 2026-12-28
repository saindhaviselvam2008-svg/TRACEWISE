"""Seed helper creating the SHP-2026-100 simulated demo shipment."""

from datetime import datetime, timezone
import json
from pathlib import Path

from app.database import get_connection
from app.schemas import DocumentRecord, ShipmentSummary
from app.services.classifier import classify_evidence
from app.services.investigation import analyze_shipment

DEMO_SHIPMENT_CODE = "SHP-2026-100"

DEMO_DOCUMENTS = [
    {
        "stage_key": "dispatch",
        "stage_label": "Dispatch Warehouse",
        "stage_order": 10,
        "document_type": "Delivery Challan",
        "quantity": 100,
        "document_date": "2026-12-25",
        "remarks": "100 cartons individually scanned prior to dispatch loading. Seal #TW-8841 applied.",
        "raw_text": (
            "DELIVERY CHALLAN\nShipment ID: SHP-2026-100\nStage: Dispatch Warehouse\n"
            "Date: 2026-12-25\nQuantity: 100 cartons\n"
            "Remarks: 100 cartons individually scanned prior to dispatch loading. Seal #TW-8841 applied."
        ),
    },
    {
        "stage_key": "transporter",
        "stage_label": "Transporter",
        "stage_order": 20,
        "document_type": "Transport Receipt (LR)",
        "quantity": 100,
        "document_date": "2026-12-25",
        "remarks": "Said to Contain (STC) 100 cartons; acknowledgement signed on sealed truck without opening.",
        "raw_text": (
            "TRANSPORT RECEIPT (LR)\nShipment ID: SHP-2026-100\nStage: Transporter\n"
            "Date: 2026-12-25\nQuantity: 100 cartons\n"
            "Remarks: Said to Contain (STC) 100 cartons; acknowledgement signed on sealed truck without opening."
        ),
    },
    {
        "stage_key": "intermediate_hub",
        "stage_label": "Intermediate Hub",
        "stage_order": 30,
        "document_type": "Hub Manifest",
        "quantity": 100,
        "document_date": "2026-12-26",
        "remarks": "Quantity copied from previous manifest during cross-dock transfer without recount.",
        "raw_text": (
            "HUB MANIFEST\nShipment ID: SHP-2026-100\nStage: Intermediate Hub\n"
            "Date: 2026-12-26\nQuantity: 100 cartons\n"
            "Remarks: Quantity copied from previous manifest during cross-dock transfer without recount."
        ),
    },
    {
        "stage_key": "destination",
        "stage_label": "Destination Warehouse",
        "stage_order": 40,
        "document_type": "Destination GRN",
        "quantity": 94,
        "document_date": "2026-12-27",
        "remarks": "94 cartons physically counted during unloading inspection; 6 cartons short vs challan.",
        "raw_text": (
            "DESTINATION GRN\nShipment ID: SHP-2026-100\nStage: Destination Warehouse\n"
            "Date: 2026-12-27\nReceived Quantity: 94 cartons\n"
            "Remarks: 94 cartons physically counted during unloading inspection; 6 cartons short vs challan."
        ),
    },
    {
        "stage_key": "pod",
        "stage_label": "Proof of Delivery",
        "stage_order": 50,
        "document_type": "Proof of Delivery (POD)",
        "quantity": None,
        "document_date": "2026-12-27",
        "remarks": "Status: Delivered. Receiver signed POD without carton-level count.",
        "raw_text": (
            "PROOF OF DELIVERY (POD)\nShipment ID: SHP-2026-100\nStage: Proof of Delivery\n"
            "Date: 2026-12-27\nStatus: Delivered\n"
            "Remarks: Status: Delivered. Receiver signed POD without carton-level count."
        ),
    },
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def seed_demo_data(db_path: Path | None = None, force_reset: bool = False) -> int:
    """Seed the SHP-2026-100 demo shipment. Returns its shipment_id."""
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM shipments WHERE shipment_code = ?",
            (DEMO_SHIPMENT_CODE,),
        ).fetchone()

        if existing and not force_reset:
            return int(existing["id"])

        if existing and force_reset:
            conn.execute("DELETE FROM shipments WHERE id = ?", (existing["id"],))

        now = _utc_now()
        cur = conn.execute(
            """
            INSERT INTO shipments (
                shipment_code, origin, destination, carrier,
                expected_cartons, status, data_origin, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                DEMO_SHIPMENT_CODE,
                "Chennai Fulfillment Center",
                "Mumbai Regional Warehouse",
                "Meridian Freight Lines",
                100,
                "Open Investigation",
                "SIMULATED_DEMO",
                "Simulated demo shipment (100 cartons dispatched, 94 physically counted at destination).",
                now,
            ),
        )
        shipment_id = int(cur.lastrowid)

        doc_records: list[DocumentRecord] = []
        for item in DEMO_DOCUMENTS:
            cls = classify_evidence(
                document_type=item["document_type"],
                remarks=item["remarks"],
                raw_text=item["raw_text"],
                quantity=item["quantity"],
            )
            doc_cur = conn.execute(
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
                    item["stage_key"],
                    item["stage_label"],
                    item["stage_order"],
                    item["document_type"],
                    item["quantity"],
                    "cartons",
                    item["document_date"],
                    item["remarks"],
                    item["raw_text"],
                    "simulated",
                    None,
                    json.dumps([]),
                    "SIMULATED_DEMO",
                    1,
                    cls.evidence_class,
                    cls.reliability_rank,
                    json.dumps(cls.matched_rules),
                    cls.reason,
                    None,
                    None,
                    now,
                ),
            )
            doc_records.append(
                DocumentRecord(
                    id=int(doc_cur.lastrowid),
                    shipment_id=shipment_id,
                    stage_key=item["stage_key"],
                    stage_label=item["stage_label"],
                    stage_order=item["stage_order"],
                    document_type=item["document_type"],
                    quantity=item["quantity"],
                    unit="cartons",
                    document_date=item["document_date"],
                    remarks=item["remarks"],
                    raw_text=item["raw_text"],
                    extraction_method="simulated",
                    ocr_confidence=None,
                    extraction_warnings=[],
                    data_origin="SIMULATED_DEMO",
                    user_verified=True,
                    evidence_class=cls.evidence_class,
                    reliability_rank=cls.reliability_rank,
                    matched_rules=cls.matched_rules,
                    classification_reason=cls.reason,
                    file_name=None,
                    created_at=now,
                    is_effective=True,
                )
            )

        summary = ShipmentSummary(
            id=shipment_id,
            shipment_code=DEMO_SHIPMENT_CODE,
            origin="Chennai Fulfillment Center",
            destination="Mumbai Regional Warehouse",
            carrier="Meridian Freight Lines",
            expected_cartons=100,
            status="Open Investigation",
            data_origin="SIMULATED_DEMO",
            notes="Simulated demo shipment (100 cartons dispatched, 94 physically counted at destination).",
            created_at=now,
            document_count=len(doc_records),
        )
        result = analyze_shipment(summary, doc_records)
        leg_count = sum(iv.leg_count for iv in result.shortage_intervals) if result.shortage_intervals else 0
        interval_summary = (
            " + ".join(iv.summary for iv in result.shortage_intervals)
            if result.shortage_intervals
            else "Reconciled"
        )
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
                "Initial seeded demo dataset",
                result.dispatched_qty,
                result.received_qty,
                result.shortage_qty,
                interval_summary,
                leg_count,
                result.uncertainty_status,
                result.recommendation.stage_label if result.recommendation else None,
                result.recommendation.recommended_document if result.recommendation else None,
                now,
            ),
        )

        return shipment_id
