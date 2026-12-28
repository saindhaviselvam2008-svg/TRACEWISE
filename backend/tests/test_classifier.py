"""Unit tests for the rule-based evidence classifier."""

from app.services.classifier import classify_evidence


def test_counted_individually_scanned():
    res = classify_evidence(
        document_type="Delivery Challan",
        remarks="100 cartons individually scanned prior to loading.",
        quantity=100,
    )
    assert res.evidence_class == "Counted"
    assert res.reliability_rank == 3
    assert any("COUNTED" in r for r in res.matched_rules)


def test_counted_physically_counted():
    res = classify_evidence(
        document_type="Destination GRN",
        remarks="94 cartons physically counted during unloading.",
        quantity=94,
    )
    assert res.evidence_class == "Counted"
    assert res.reliability_rank == 3


def test_attested_said_to_contain():
    res = classify_evidence(
        document_type="Transport Receipt (LR)",
        remarks="Said to Contain (STC) 100 cartons; sealed truck.",
        quantity=100,
    )
    assert res.evidence_class == "Attested"
    assert res.reliability_rank == 2


def test_inherited_copied_from_previous_manifest():
    res = classify_evidence(
        document_type="Hub Manifest",
        remarks="Quantity copied from previous manifest without recount.",
        quantity=100,
    )
    assert res.evidence_class == "Inherited"
    assert res.reliability_rank == 1


def test_unknown_when_quantity_missing():
    res = classify_evidence(
        document_type="Proof of Delivery (POD)",
        remarks="Status: Delivered. Receiver signed POD without carton-level count.",
        quantity=None,
    )
    assert res.evidence_class == "Unknown"
    assert res.reliability_rank == 0


def test_negated_physical_count_is_not_counted():
    res = classify_evidence(
        document_type="Hub Manifest",
        remarks="Copied from previous manifest; not physically counted.",
        quantity=100,
    )
    assert res.evidence_class == "Inherited"


def test_recount_overrides_previous_manifest_reference():
    res = classify_evidence(
        document_type="Intermediate Hub Inbound Scan Log",
        remarks="Individually scanned 94 cartons; previous manifest showed 100.",
        quantity=94,
    )
    assert res.evidence_class == "Counted"


def test_unknown_when_no_rules_match():
    res = classify_evidence(
        document_type="Note",
        remarks="Checked ok.",
        quantity=100,
    )
    assert res.evidence_class == "Unknown"
    assert res.reliability_rank == 0


def test_unknown_when_illegible():
    res = classify_evidence(
        document_type="Delivery Challan",
        remarks="Scan is illegible and smudged around count.",
        quantity=100,
    )
    assert res.evidence_class == "Unknown"
