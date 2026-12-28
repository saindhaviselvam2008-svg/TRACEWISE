"""Pydantic schemas for TRACEWISE API."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

EvidenceClass = Literal["Counted", "Attested", "Inherited", "Unknown"]
DataOrigin = Literal["SIMULATED_DEMO", "OCR_EXTRACTED", "MANUAL_ENTRY", "USER_CREATED"]


class ShipmentCreate(BaseModel):
    shipment_code: str = Field(..., min_length=2, max_length=64)
    origin: str = Field(..., min_length=2, max_length=120)
    destination: str = Field(..., min_length=2, max_length=120)
    carrier: str = Field(..., min_length=2, max_length=120)
    expected_cartons: Optional[int] = Field(None, ge=0, le=1_000_000)
    notes: Optional[str] = Field(None, max_length=1000)


class ShipmentSummary(BaseModel):
    id: int
    shipment_code: str
    origin: str
    destination: str
    carrier: str
    expected_cartons: Optional[int] = None
    status: str
    data_origin: str
    notes: Optional[str] = None
    created_at: str
    document_count: int = 0
    shortage_qty: Optional[int] = None
    uncertainty_status: str = "Insufficient Evidence"


class DocumentRecord(BaseModel):
    id: int
    shipment_id: int
    stage_key: str
    stage_label: str
    stage_order: int
    document_type: str
    quantity: Optional[int] = None
    unit: str = "cartons"
    document_date: Optional[str] = None
    remarks: Optional[str] = None
    raw_text: Optional[str] = None
    extraction_method: str
    ocr_confidence: Optional[float] = None
    extraction_warnings: list[str] = Field(default_factory=list)
    data_origin: str
    user_verified: bool
    evidence_class: EvidenceClass
    reliability_rank: int
    matched_rules: list[str] = Field(default_factory=list)
    classification_reason: str
    file_name: Optional[str] = None
    created_at: str
    is_effective: bool = True


class DocumentCreateRequest(BaseModel):
    stage_key: str = Field(..., min_length=2, max_length=64)
    stage_label: Optional[str] = Field(None, max_length=120)
    stage_order: Optional[int] = Field(None, ge=1, le=1000)
    document_type: str = Field(..., min_length=2, max_length=120)
    quantity: Optional[int] = Field(None, ge=0, le=1_000_000)
    unit: str = Field("cartons", max_length=32)
    document_date: Optional[str] = Field(None, max_length=40)
    remarks: Optional[str] = Field("", max_length=2000)
    raw_text: Optional[str] = Field(None, max_length=20000)
    extraction_method: str = Field("manual", max_length=40)
    ocr_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    extraction_warnings: list[str] = Field(default_factory=list)
    data_origin: Literal["OCR_EXTRACTED", "MANUAL_ENTRY", "SIMULATED_DEMO"] = "MANUAL_ENTRY"
    user_verified: bool = True
    file_name: Optional[str] = Field(None, max_length=255)
    file_path: Optional[str] = Field(None, max_length=500)


class DocumentUpdateRequest(BaseModel):
    stage_key: Optional[str] = Field(None, min_length=2, max_length=64)
    stage_label: Optional[str] = Field(None, max_length=120)
    stage_order: Optional[int] = Field(None, ge=1, le=1000)
    document_type: Optional[str] = Field(None, min_length=2, max_length=120)
    quantity: Optional[int] = Field(None, ge=0, le=1_000_000)
    clear_quantity: bool = False
    unit: Optional[str] = Field(None, max_length=32)
    document_date: Optional[str] = Field(None, max_length=40)
    remarks: Optional[str] = Field(None, max_length=2000)
    user_verified: Optional[bool] = None


class ExtractionResponse(BaseModel):
    file_name: str
    stored_file_path: str
    extraction_method: str
    ocr_confidence: Optional[float] = None
    raw_text: str
    extracted_shipment_id: Optional[str] = None
    extracted_document_type: Optional[str] = None
    extracted_quantity: Optional[int] = None
    extracted_stage_key: Optional[str] = None
    extracted_stage_label: Optional[str] = None
    extracted_date: Optional[str] = None
    extracted_remarks: Optional[str] = None
    warnings: list[str] = Field(default_factory=list)
    preview_classification: dict


class HandoverLeg(BaseModel):
    from_stage_key: str
    from_stage_label: str
    to_stage_key: str
    to_stage_label: str
    status: Literal["Verified No Loss", "Uncertain Shortage Interval", "Isolated Shortage Leg", "Unverified Baseline", "Post-Delivery"]


class ShortageInterval(BaseModel):
    start_stage_key: str
    start_stage_label: str
    start_quantity: int
    end_stage_key: str
    end_stage_label: str
    end_quantity: int
    variance_qty: int  # start_quantity - end_quantity (positive = shortage)
    leg_count: int
    intermediate_stages: list[str] = Field(default_factory=list)
    legs: list[str] = Field(default_factory=list)
    is_exact_leg: bool
    summary: str


class EvidenceRecommendation(BaseModel):
    stage_key: str
    stage_label: str
    recommended_document: str
    current_evidence_class: str
    rationale: str
    expected_uncertainty_reduction: str
    worst_case_legs_after: int
    current_legs: int
    alternatives: list[dict] = Field(default_factory=list)


class CustodyStageNode(BaseModel):
    stage_key: str
    stage_label: str
    stage_order: int
    effective_document: DocumentRecord
    superseded_documents: list[DocumentRecord] = Field(default_factory=list)
    in_shortage_interval: bool = False
    is_anchor: bool = False
    is_recommended_target: bool = False


class SnapshotRecord(BaseModel):
    id: int
    shipment_id: int
    trigger_event: str
    dispatched_qty: Optional[int] = None
    received_qty: Optional[int] = None
    shortage_qty: Optional[int] = None
    interval_summary: str
    interval_leg_count: Optional[int] = None
    uncertainty_status: str
    recommended_stage: Optional[str] = None
    recommended_document: Optional[str] = None
    created_at: str


class InvestigationComparison(BaseModel):
    previous_snapshot: SnapshotRecord
    current_summary: str
    previous_leg_count: Optional[int] = None
    current_leg_count: Optional[int] = None
    change_description: str
    uncertainty_reduced: bool


class InvestigationResult(BaseModel):
    shipment: ShipmentSummary
    dispatched_qty: Optional[int] = None
    received_qty: Optional[int] = None
    shortage_qty: Optional[int] = None
    status_headline: str
    uncertainty_status: str
    exact_loss_established: bool
    explanation: str
    disclaimer: str
    shortage_intervals: list[ShortageInterval] = Field(default_factory=list)
    verified_segments: list[ShortageInterval] = Field(default_factory=list)
    custody_chain: list[CustodyStageNode] = Field(default_factory=list)
    legs: list[HandoverLeg] = Field(default_factory=list)
    recommendation: Optional[EvidenceRecommendation] = None
    evidence_counts: dict[str, int] = Field(default_factory=dict)
    snapshots: list[SnapshotRecord] = Field(default_factory=list)
    latest_change: Optional[InvestigationComparison] = None
