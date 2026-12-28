"""Deterministic rule-based evidence classifier.

Pure Python logic with zero external I/O or LLM calls.
Classifies custody records into:
  - Counted   (rank 3): physically counted or individually scanned
  - Attested  (rank 2): acknowledged without independent individual verification
  - Inherited (rank 1): quantity copied from a previous record
  - Unknown   (rank 0): evidence is insufficient, missing quantity, or unclear
"""

from dataclasses import dataclass
import re
from typing import Literal, Optional

EvidenceClass = Literal["Counted", "Attested", "Inherited", "Unknown"]

RELIABILITY_RANK: dict[EvidenceClass, int] = {
    "Counted": 3,
    "Attested": 2,
    "Inherited": 1,
    "Unknown": 0,
}


@dataclass(frozen=True)
class ClassificationResult:
    evidence_class: EvidenceClass
    reliability_rank: int
    matched_rules: list[str]
    reason: str

    def to_dict(self) -> dict:
        return {
            "evidence_class": self.evidence_class,
            "reliability_rank": self.reliability_rank,
            "matched_rules": self.matched_rules,
            "reason": self.reason,
        }


# Negated count phrases are stripped before evaluating Counted rules so that
# statements like "not physically counted" or "without carton-level count"
# never produce false positive Counted classifications.
NEGATION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("NEG_NO_COUNT", re.compile(r"\b(?:no|not|without|lacks?)\s+(?:any\s+)?(?:independent\s+)?(?:physical(?:ly)?\s+|carton[- ]level\s+|individual(?:ly)?\s+|itemized\s+|piece[- ]by[- ]piece\s+)?(?:re[- ]?count(?:ed)?|count(?:ed|ing)?|scan(?:ned|ning)?|verif(?:ied|ication))\b", re.IGNORECASE)),
    ("NEG_STC_NO_CHECK", re.compile(r"\bunverified\b", re.IGNORECASE)),
]

# Explicit Counted indicators (physical verification or individual scan).
# \s* tolerates occasional dropped spaces in real-world OCR output.
COUNTED_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("COUNTED_INDIVIDUAL_SCAN", re.compile(r"\bindividuall?y\s*scanned\b|\bindividual\s*scan\b|\beach\s*(?:carton|unit|box|package)\s*scanned\b", re.IGNORECASE), "Mentions individual carton/unit scanning"),
    ("COUNTED_BARCODE_SCAN", re.compile(r"\bbarcode\s*scan(?:ned|ning)?\b|\brfid\s*scan\b|\b100%\s*scanned\b|\bitemized\s*scan\b|\bserial\s*scan\b", re.IGNORECASE), "Mentions barcode/itemized scan verification"),
    ("COUNTED_SCAN_LOG", re.compile(r"\b(?:inbound|outbound|receiving|loading|hub)\s*scan\s*log\b|\bscan\s*log\b", re.IGNORECASE), "Document is an operational scan log"),
    ("COUNTED_PHYSICAL", re.compile(r"\bphysically\s*counted\b|\bphysical\s*count\b|\bhand[- ]?counted\b|\bmanual\s*tally\b|\btally\s*sheet\b", re.IGNORECASE), "Mentions physical count or tally sheet"),
    ("COUNTED_PIECE", re.compile(r"\bpiece[- ]by[- ]piece\b|\bcarton[- ]by[- ]carton\b|\bbox[- ]by[- ]box\b|\bpiece\s*count\b|\bcarton\s*count\s*verified\b", re.IGNORECASE), "Mentions piece/carton-by-carton counting"),
    ("COUNTED_RECOUNT", re.compile(r"\bre[- ]?counted\b|\bindependent\s*count\b|\bverified\s*count\b|\bjoint\s*count\b|\bspot\s*verified\b", re.IGNORECASE), "Mentions independent or verified recount"),
]

# Explicit Inherited indicators (quantity copied from a prior record).
INHERITED_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("INHERITED_COPIED", re.compile(r"\bcopied\s*from\b|\binherited\s*from\b|\btranscribed\s*from\b|\bduplicate(?:d)?\s*from\b", re.IGNORECASE), "Quantity was copied from an earlier record"),
    ("INHERITED_PREV_DOC", re.compile(r"\b(?:per|from|as\s*per)\s*(?:previous|prior|dispatch|origin)\s*(?:manifest|challan|receipt|invoice|lr|waybill|document|record)\b", re.IGNORECASE), "Quantity references a prior document without new count"),
    ("INHERITED_CARRIED", re.compile(r"\bbrought\s*forward\b|\bcarried\s*(?:forward|over)\b|\bsame\s*as\s*(?:dispatch|challan|manifest|previous)\b|\bauto[- ]?populated\b", re.IGNORECASE), "Quantity carried forward from a prior handover"),
    ("INHERITED_CROSS_DOCK", re.compile(r"\bcross[- ]dock\s*transfer\s*without\s*(?:re[- ]?count|scan|opening)\b|\bno\s*re[- ]?count\b|\bwithout\s*re[- ]?count(?:ing)?\b", re.IGNORECASE), "Passed through without recounting"),
]

# Explicit Attested indicators (acknowledged without independent count).
ATTESTED_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("ATTESTED_STC", re.compile(r"\bsaid\s*to\s*contain\b|\bstc\b", re.IGNORECASE), "Carrier used 'Said to Contain' (STC) qualification"),
    ("ATTESTED_SLAC", re.compile(r"\bshipper'?s?\s*load\s*and\s*count\b|\bslac\b", re.IGNORECASE), "Qualified as Shipper's Load and Count (SLAC)"),
    ("ATTESTED_APPARENT", re.compile(r"\bapparent\s*good\s*order\b|\bsealed\s*(?:container|trailer|truck|load)\b|\bloaded\s*sealed\b|\breceived\s*intact\b", re.IGNORECASE), "Acknowledged sealed/intact without opening for count"),
    ("ATTESTED_ACK", re.compile(r"\backnowledg(?:ed|ment)\b|\bdeclared\s*quantity\b|\bsubject\s*to\s*count\b|\bwithout\s*opening\b|\bsigned\s*subject\s*to\b", re.IGNORECASE), "Quantity acknowledged without independent verification"),
    ("ATTESTED_LR_DEFAULT", re.compile(r"\b(?:transport\s*receipt|lorry\s*receipt|consignment\s*note|bill\s*of\s*lading)\b", re.IGNORECASE), "Carrier receipt acknowledges consignment without independent count"),
]

UNCLEAR_RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("UNKNOWN_ILLEGIBLE", re.compile(r"\billegible\b|\bunreadable\b|\bblurred\b|\bsmudged\b|\bunclear\b", re.IGNORECASE), "Document text explicitly indicates unclear or illegible evidence"),
    ("UNKNOWN_CONFLICT", re.compile(r"\bconflicting\s+(?:count|quantity|qty)\b|\bdisputed\s+(?:count|quantity|qty)\b", re.IGNORECASE), "Document indicates unresolved conflicting/disputed count"),
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _strip_negated_phrases(text: str) -> tuple[str, list[str]]:
    matched_negations: list[str] = []
    cleaned = text
    for rule_id, pattern in NEGATION_PATTERNS:
        found = pattern.findall(cleaned)
        if found:
            matched_negations.append(f"{rule_id}: matched '{found[0]}'")
            cleaned = pattern.sub(" ", cleaned)
    return cleaned, matched_negations


def classify_evidence(
    document_type: str,
    remarks: Optional[str] = None,
    raw_text: Optional[str] = None,
    quantity: Optional[int] = None,
) -> ClassificationResult:
    """Classify a custody record using deterministic keyword rules.

    Note: Missing quantity ALWAYS yields 'Unknown' because a record without
    a quantity cannot substantiate a carton count at that handover.
    """
    if quantity is None:
        return ClassificationResult(
            evidence_class="Unknown",
            reliability_rank=RELIABILITY_RANK["Unknown"],
            matched_rules=["UNKNOWN_NO_QTY: quantity is missing or not recorded"],
            reason="No carton quantity is recorded (status-only or incomplete document), so quantity reliability is Unknown.",
        )

    # Prioritize explicit remarks + document type, plus raw_text if supplied.
    parts = [p for p in [document_type, remarks or "", raw_text or ""] if p.strip()]
    combined = _normalize(" | ".join(parts))

    if not combined:
        return ClassificationResult(
            evidence_class="Unknown",
            reliability_rank=RELIABILITY_RANK["Unknown"],
            matched_rules=["UNKNOWN_EMPTY_CONTEXT: no document type or remarks provided"],
            reason="Insufficient descriptive evidence to determine how the quantity was obtained.",
        )

    # 1. Check explicit unclear/conflicting indicators first.
    unclear_hits = [
        f"{rid}: {desc} ('{pat.search(combined).group(0)}')"
        for rid, pat, desc in UNCLEAR_RULES
        if pat.search(combined)
    ]
    if unclear_hits:
        return ClassificationResult(
            evidence_class="Unknown",
            reliability_rank=RELIABILITY_RANK["Unknown"],
            matched_rules=unclear_hits,
            reason="Evidence contains explicit illegibility or conflict markers; classified as Unknown.",
        )

    # 2. Strip negated counting statements before checking Counted rules.
    scrubbed_for_counted, negation_hits = _strip_negated_phrases(combined)

    # Note: Check explicit Inherited and Attested cues as well so that if a
    # record clearly states "copied from previous manifest" (and was not
    # actually recounted), it is classified as Inherited.
    inherited_hits = [
        f"{rid}: {desc} ('{pat.search(combined).group(0)}')"
        for rid, pat, desc in INHERITED_RULES
        if pat.search(combined)
    ]

    # When evaluating "Counted", ignore the document_type field only if it is
    # contradicted by a negation in remarks; remarks carry direct handover truth.
    remarks_scrubbed, remarks_negations = _strip_negated_phrases(_normalize(remarks or ""))
    all_negations = list(dict.fromkeys(negation_hits + remarks_negations))

    counted_hits = [
        f"{rid}: {desc} ('{pat.search(scrubbed_for_counted).group(0)}')"
        for rid, pat, desc in COUNTED_RULES
        if pat.search(scrubbed_for_counted)
    ]

    # Evaluate Attested rules excluding the generic document-type default first.
    attested_strong_hits = [
        f"{rid}: {desc} ('{pat.search(combined).group(0)}')"
        for rid, pat, desc in ATTESTED_RULES
        if rid != "ATTESTED_LR_DEFAULT" and pat.search(combined)
    ]
    attested_default_hits = [
        f"{rid}: {desc} ('{pat.search(combined).group(0)}')"
        for rid, pat, desc in ATTESTED_RULES
        if rid == "ATTESTED_LR_DEFAULT" and pat.search(combined)
    ]

    # Decision precedence:
    # A. Explicit Inherited + negation of counting -> definitely Inherited.
    if inherited_hits and all_negations:
        return ClassificationResult(
            evidence_class="Inherited",
            reliability_rank=RELIABILITY_RANK["Inherited"],
            matched_rules=inherited_hits + all_negations,
            reason="Quantity appears copied from a prior record with no independent recount performed.",
        )

    # B. Explicit Counted statement inside remarks or scan log (when not negated in remarks).
    if counted_hits:
        # Check if "copied from" appears *in remarks* alongside "counted/recounted".
        # If remarks say "recounted" or "individually scanned", the recount overrides prior reference.
        recount_override = bool(
            re.search(r"\bre[- ]?counted\b|\bindividuall?y\s*scanned\b|\bphysically\s*counted\b|\bbarcode\s*scan\b|\bscan\s*log\b", remarks_scrubbed, re.IGNORECASE)
        )
        if not inherited_hits or recount_override:
            return ClassificationResult(
                evidence_class="Counted",
                reliability_rank=RELIABILITY_RANK["Counted"],
                matched_rules=counted_hits,
                reason="Quantity is backed by direct physical counting or individual scanning.",
            )

    # C. Explicit Inherited indicators.
    if inherited_hits:
        return ClassificationResult(
            evidence_class="Inherited",
            reliability_rank=RELIABILITY_RANK["Inherited"],
            matched_rules=inherited_hits + all_negations,
            reason="Quantity is derived from a previous document rather than an independent verification.",
        )

    # D. Explicit Attested indicators (e.g., STC, SLAC, sealed trailer).
    if attested_strong_hits:
        return ClassificationResult(
            evidence_class="Attested",
            reliability_rank=RELIABILITY_RANK["Attested"],
            matched_rules=attested_strong_hits + all_negations,
            reason="Quantity was acknowledged without independent individual carton verification.",
        )

    # E. Generic carrier receipt document type (when no stronger evidence is present).
    if attested_default_hits:
        return ClassificationResult(
            evidence_class="Attested",
            reliability_rank=RELIABILITY_RANK["Attested"],
            matched_rules=attested_default_hits + all_negations,
            reason="Transport receipt records an acknowledged quantity without explicit individual scanning or counting.",
        )

    # F. Default fallback: never guess reliability.
    extra = all_negations if all_negations else ["UNKNOWN_NO_MATCH: no qualifying verification keywords found"]
    return ClassificationResult(
        evidence_class="Unknown",
        reliability_rank=RELIABILITY_RANK["Unknown"],
        matched_rules=extra,
        reason="Verification method is not specified clearly enough to classify as Counted, Attested, or Inherited.",
    )
