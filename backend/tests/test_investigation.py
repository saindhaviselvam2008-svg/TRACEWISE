"""Unit tests for the deterministic custody investigation engine."""

from app.schemas import DocumentRecord, ShipmentSummary
from app.services.classifier import classify_evidence
from app.services.investigation import analyze_shipment


def _make_doc(
    doc_id: int,
    stage_key: str,
    stage_label: str,
    stage_order: int,
    doc_type: str,
    qty: int | None,
    remarks: str,
) -> DocumentRecord:
    cls = classify_evidence(doc_type, remarks=remarks, quantity=qty)
    return DocumentRecord(
        id=doc_id,
        shipment_id=1,
        stage_key=stage_key,
        stage_label=stage_label,
        stage_order=stage_order,
        document_type=doc_type,
        quantity=qty,
        unit="cartons",
        document_date="2026-12-26",
        remarks=remarks,
        raw_text=remarks,
        extraction_method="simulated",
        ocr_confidence=None,
        extraction_warnings=[],
        data_origin="SIMULATED_DEMO",
        user_verified=True,
        evidence_class=cls.evidence_class,
        reliability_rank=cls.reliability_rank,
        matched_rules=cls.matched_rules,
        classification_reason=cls.reason,
        created_at="2026-12-26T10:00:00+00:00",
    )


def _demo_shipment() -> ShipmentSummary:
    return ShipmentSummary(
        id=1,
        shipment_code="SHP-2026-100",
        origin="Chennai",
        destination="Mumbai",
        carrier="Meridian Freight",
        expected_cartons=100,
        status="Open Investigation",
        data_origin="SIMULATED_DEMO",
        created_at="2026-12-26T10:00:00+00:00",
        document_count=5,
    )


def _demo_docs() -> list[DocumentRecord]:
    return [
        _make_doc(1, "dispatch", "Dispatch Warehouse", 10, "Delivery Challan", 100, "Individually scanned prior to loading."),
        _make_doc(2, "transporter", "Transporter", 20, "Transport Receipt (LR)", 100, "Said to Contain (STC) 100 cartons."),
        _make_doc(3, "intermediate_hub", "Intermediate Hub", 30, "Hub Manifest", 100, "Copied from previous manifest without recount."),
        _make_doc(4, "destination", "Destination Warehouse", 40, "Destination GRN", 94, "Physically counted during unloading."),
        _make_doc(5, "pod", "Proof of Delivery", 50, "Proof of Delivery (POD)", None, "Delivered without carton-level count."),
    ]


def test_initial_demo_shortage_and_recommendation():
    res = analyze_shipment(_demo_shipment(), _demo_docs())
    assert res.dispatched_qty == 100
    assert res.received_qty == 94
    assert res.shortage_qty == 6
    assert res.exact_loss_established is False
    assert res.uncertainty_status == "Loss Stage Unresolved"
    assert len(res.shortage_intervals) == 1
    iv = res.shortage_intervals[0]
    assert iv.start_stage_key == "dispatch"
    assert iv.end_stage_key == "destination"
    assert iv.leg_count == 3
    assert res.recommendation is not None
    assert res.recommendation.stage_key == "intermediate_hub"
    assert "Intermediate Hub Inbound Scan Log" in res.recommendation.recommended_document


def test_hub_counted_94_narrows_to_dispatch_hub():
    docs = _demo_docs()
    docs.append(
        _make_doc(6, "intermediate_hub", "Intermediate Hub", 30, "Intermediate Hub Inbound Scan Log", 94, "Individually scanned 94 cartons at dock.")
    )
    res = analyze_shipment(_demo_shipment(), docs)
    assert res.shortage_qty == 6
    assert len(res.shortage_intervals) == 1
    iv = res.shortage_intervals[0]
    assert iv.start_stage_key == "dispatch"
    assert iv.end_stage_key == "intermediate_hub"
    assert iv.leg_count == 2
    assert res.exact_loss_established is False
    assert res.recommendation is not None
    assert res.recommendation.stage_key == "transporter"


def test_hub_counted_100_isolates_hub_to_destination():
    docs = _demo_docs()
    docs.append(
        _make_doc(6, "intermediate_hub", "Intermediate Hub", 30, "Intermediate Hub Inbound Scan Log", 100, "Individually scanned 100 cartons at dock.")
    )
    res = analyze_shipment(_demo_shipment(), docs)
    assert res.shortage_qty == 6
    assert len(res.shortage_intervals) == 1
    iv = res.shortage_intervals[0]
    assert iv.start_stage_key == "intermediate_hub"
    assert iv.end_stage_key == "destination"
    assert iv.leg_count == 1
    assert iv.is_exact_leg is True
    assert res.exact_loss_established is True
    assert res.uncertainty_status == "Leg Isolated"


def test_hub_counted_97_detects_split_shortage():
    docs = _demo_docs()
    docs.append(
        _make_doc(6, "intermediate_hub", "Intermediate Hub", 30, "Intermediate Hub Inbound Scan Log", 97, "Individually scanned 97 cartons at dock.")
    )
    res = analyze_shipment(_demo_shipment(), docs)
    assert res.shortage_qty == 6
    assert len(res.shortage_intervals) == 2
    assert res.shortage_intervals[0].variance_qty == 3
    assert res.shortage_intervals[0].start_stage_key == "dispatch"
    assert res.shortage_intervals[0].end_stage_key == "intermediate_hub"
    assert res.shortage_intervals[1].variance_qty == 3
    assert res.shortage_intervals[1].start_stage_key == "intermediate_hub"
    assert res.shortage_intervals[1].end_stage_key == "destination"
    assert res.shortage_intervals[1].is_exact_leg is True
    assert "Split Shortage" in res.uncertainty_status


def test_transporter_100_plus_hub_94_isolates_exact_leg():
    docs = _demo_docs()
    docs.append(
        _make_doc(6, "intermediate_hub", "Intermediate Hub", 30, "Intermediate Hub Inbound Scan Log", 94, "Individually scanned 94 cartons at dock.")
    )
    docs.append(
        _make_doc(7, "transporter", "Transporter", 20, "Loading Scan Sheet", 100, "Individually scanned 100 cartons during loading.")
    )
    res = analyze_shipment(_demo_shipment(), docs)
    assert len(res.shortage_intervals) == 1
    iv = res.shortage_intervals[0]
    assert iv.start_stage_key == "transporter"
    assert iv.end_stage_key == "intermediate_hub"
    assert iv.leg_count == 1
    assert iv.is_exact_leg is True
    assert res.exact_loss_established is True


def test_insufficient_counted_anchors():
    docs = [
        _make_doc(1, "transporter", "Transporter", 20, "Transport Receipt (LR)", 100, "Said to Contain 100 cartons."),
        _make_doc(2, "intermediate_hub", "Intermediate Hub", 30, "Hub Manifest", 100, "Copied from previous manifest."),
    ]
    res = analyze_shipment(_demo_shipment(), docs)
    assert res.uncertainty_status == "Insufficient Evidence"
    assert res.shortage_qty is None
    assert res.recommendation is not None
