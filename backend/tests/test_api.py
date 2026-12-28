"""End-to-end API workflow tests using FastAPI TestClient."""

from fastapi.testclient import TestClient

from app.main import app


def test_full_demo_workflow_and_live_recalculation():
    with TestClient(app) as client:
        # 1. Health check reports OCR status.
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        # 2. Reset demo to clean deterministic starting state.
        reset_res = client.post("/api/shipments/demo/reset")
        assert reset_res.status_code == 200
        initial = reset_res.json()
        shipment_id = initial["shipment"]["id"]
        assert initial["shipment"]["data_origin"] == "SIMULATED_DEMO"
        assert initial["shortage_qty"] == 6
        assert initial["exact_loss_established"] is False
        assert initial["recommendation"]["stage_key"] == "intermediate_hub"
        assert "Intermediate Hub Inbound Scan Log" in initial["recommendation"]["recommended_document"]

        # 3. Run real OCR extraction on bundled sample PNG.
        extract_res = client.post("/api/samples/hub_inbound_scan_94.png/extract")
        assert extract_res.status_code == 200
        ext = extract_res.json()
        assert ext["extracted_quantity"] == 94
        assert ext["extracted_shipment_id"] == "SHP-2026-100"
        assert ext["preview_classification"]["evidence_class"] == "Counted"

        # 4. Save verified Hub Inbound Scan Log (94) and verify live recalculation.
        add_res = client.post(
            f"/api/shipments/{shipment_id}/documents",
            json={
                "stage_key": ext["extracted_stage_key"] or "intermediate_hub",
                "stage_label": ext["extracted_stage_label"] or "Intermediate Hub",
                "document_type": ext["extracted_document_type"] or "Intermediate Hub Inbound Scan Log",
                "quantity": ext["extracted_quantity"],
                "document_date": ext["extracted_date"],
                "remarks": ext["extracted_remarks"],
                "raw_text": ext["raw_text"],
                "extraction_method": ext["extraction_method"],
                "ocr_confidence": ext["ocr_confidence"],
                "extraction_warnings": ext["warnings"],
                "data_origin": "OCR_EXTRACTED",
                "user_verified": True,
                "file_name": ext["file_name"],
            },
        )
        assert add_res.status_code == 201
        updated = add_res.json()
        assert updated["shortage_qty"] == 6
        assert updated["shortage_intervals"][0]["start_stage_key"] == "dispatch"
        assert updated["shortage_intervals"][0]["end_stage_key"] == "intermediate_hub"
        assert updated["shortage_intervals"][0]["leg_count"] == 2
        assert updated["latest_change"] is not None
        assert updated["latest_change"]["uncertainty_reduced"] is True
        assert updated["recommendation"]["stage_key"] == "transporter"

        # 5. Reject unsupported file upload cleanly.
        bad_upload = client.post(
            "/api/documents/extract",
            files={"file": ("malware.exe", b"nope", "application/octet-stream")},
        )
        assert bad_upload.status_code == 400

        # 6. Restore demo state for immediate clean presentation.
        restore = client.post("/api/shipments/demo/reset")
        assert restore.status_code == 200
