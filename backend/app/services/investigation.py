"""Deterministic custody investigation & next-best-evidence engine.

Pure Python logic. Evaluates reliability-ordered handover records to:
  1. Select the strongest (effective) document per custody stage while
     preserving superseded records for auditability.
  2. Identify Counted anchor points across the custody chain.
  3. Compute the narrowest defensible shortage interval(s).
  4. Never assign blame or overclaim certainty when intermediate handovers
     are only Attested, Inherited, or Unknown.
  5. Recommend the single missing/unverified document that reduces worst-case
     uncertainty the most.
"""

from typing import Optional

from app.schemas import (
    CustodyStageNode,
    DocumentRecord,
    EvidenceRecommendation,
    HandoverLeg,
    InvestigationComparison,
    InvestigationResult,
    ShipmentSummary,
    ShortageInterval,
    SnapshotRecord,
)

RECOMMENDED_DOC_BY_STAGE: dict[str, str] = {
    "dispatch": "Dispatch Warehouse Outbound Tally / Scan Log",
    "transporter": "Transporter Loading Scan Sheet / Joint Dispatch Receipt",
    "intermediate_hub": "Intermediate Hub Inbound Scan Log",
    "destination": "Destination Warehouse Physical Count GRN",
    "pod": "Itemized Delivery Count Sheet (Signed by Receiver)",
}


def _recommended_doc_name(stage_key: str, stage_label: str) -> str:
    if stage_key in RECOMMENDED_DOC_BY_STAGE:
        return RECOMMENDED_DOC_BY_STAGE[stage_key]
    return f"{stage_label} Independent Scan / Tally Log"


def _select_effective_documents(documents: list[DocumentRecord]) -> tuple[list[CustodyStageNode], dict[int, bool]]:
    """Group documents by stage_key and pick the highest-reliability record.

    Tie-breaking: higher reliability_rank -> user_verified -> newer id.
    """
    grouped: dict[str, list[DocumentRecord]] = {}
    for doc in documents:
        grouped.setdefault(doc.stage_key, []).append(doc)

    nodes: list[CustodyStageNode] = []
    effective_map: dict[int, bool] = {}

    for stage_key, docs in grouped.items():
        ordered = sorted(
            docs,
            key=lambda d: (d.reliability_rank, 1 if d.user_verified else 0, d.id),
            reverse=True,
        )
        effective = ordered[0]
        superseded = sorted(ordered[1:], key=lambda d: d.id, reverse=True)
        effective_map[effective.id] = True
        for s in superseded:
            effective_map[s.id] = False

        stage_order = min(d.stage_order for d in docs)
        nodes.append(
            CustodyStageNode(
                stage_key=stage_key,
                stage_label=effective.stage_label,
                stage_order=stage_order,
                effective_document=effective.model_copy(update={"is_effective": True}),
                superseded_documents=[
                    s.model_copy(update={"is_effective": False}) for s in superseded
                ],
            )
        )

    nodes.sort(key=lambda n: (n.stage_order, n.stage_key))
    return nodes, effective_map


def _compute_recommendation(
    nodes: list[CustodyStageNode],
    anchor_indices: list[int],
    shortage_intervals: list[ShortageInterval],
) -> Optional[EvidenceRecommendation]:
    """Select the next best document to reduce investigation uncertainty."""
    if len(anchor_indices) < 2:
        # Recommend obtaining a physical count at the first missing anchor stage.
        uncounted = [n for n in nodes if n.effective_document.evidence_class != "Counted" or n.effective_document.quantity is None]
        # Prefer dispatch or destination first to establish endpoints.
        priority = {"dispatch": 0, "destination": 1, "intermediate_hub": 2, "transporter": 3, "pod": 4}
        uncounted.sort(key=lambda n: (priority.get(n.stage_key, 10), n.stage_order))
        if not uncounted:
            return None
        target = uncounted[0]
        alternatives = [
            {
                "stage_key": n.stage_key,
                "stage_label": n.stage_label,
                "recommended_document": _recommended_doc_name(n.stage_key, n.stage_label),
                "current_evidence_class": n.effective_document.evidence_class,
                "reason": "Helps establish a Counted anchor endpoint.",
            }
            for n in uncounted[1:3]
        ]
        return EvidenceRecommendation(
            stage_key=target.stage_key,
            stage_label=target.stage_label,
            recommended_document=_recommended_doc_name(target.stage_key, target.stage_label),
            current_evidence_class=target.effective_document.evidence_class,
            rationale=(
                f"Fewer than two independently Counted records exist. Obtaining a physical count at "
                f"{target.stage_label} is required to establish a defensible shortage baseline."
            ),
            expected_uncertainty_reduction="Establishes an anchor count to measure actual quantity variance.",
            worst_case_legs_after=max(len(nodes) - 1, 0),
            current_legs=max(len(nodes) - 1, 0),
            alternatives=alternatives,
        )

    # Filter shortage intervals that still span more than 1 handover leg.
    multi_leg_intervals = [iv for iv in shortage_intervals if iv.leg_count > 1]
    if not multi_leg_intervals:
        # All shortage intervals are already narrowed to a single adjacent handover leg.
        if shortage_intervals:
            iv = shortage_intervals[0]
            return EvidenceRecommendation(
                stage_key=iv.end_stage_key,
                stage_label=iv.end_stage_label,
                recommended_document=f"Seal Integrity Log & Handover Gate Pass ({iv.start_stage_label} → {iv.end_stage_label})",
                current_evidence_class="Counted",
                rationale=(
                    f"Both endpoints of the {iv.variance_qty}-carton loss interval "
                    f"({iv.start_stage_label} → {iv.end_stage_label}) are already Counted. "
                    f"No intermediate custody stage remains to bisect. Corroborating seal/CCTV/outbound "
                    f"handover records are recommended before determining operational responsibility."
                ),
                expected_uncertainty_reduction="Corroborates custody transfer conditions on the already isolated single leg.",
                worst_case_legs_after=1,
                current_legs=1,
                alternatives=[],
            )
        return None

    # Pick the widest multi-leg shortage interval (tie-break by largest variance).
    stage_idx_by_key = {n.stage_key: idx for idx, n in enumerate(nodes)}
    target_interval = max(multi_leg_intervals, key=lambda iv: (iv.leg_count, abs(iv.variance_qty)))
    start_idx = stage_idx_by_key[target_interval.start_stage_key]
    end_idx = stage_idx_by_key[target_interval.end_stage_key]
    total_legs = end_idx - start_idx
    midpoint = (start_idx + end_idx) / 2.0

    candidates: list[dict] = []
    for idx in range(start_idx + 1, end_idx):
        node = nodes[idx]
        left_legs = idx - start_idx
        right_legs = end_idx - idx
        worst_after = max(left_legs, right_legs)
        candidates.append(
            {
                "idx": idx,
                "node": node,
                "left_legs": left_legs,
                "right_legs": right_legs,
                "worst_after": worst_after,
                "rank": node.effective_document.reliability_rank,
                "dist_mid": abs(idx - midpoint),
            }
        )

    # Deterministic scoring:
    # 1. Minimize worst-case remaining interval legs after verifying this stage.
    # 2. Prefer weaker existing evidence (Inherited/Unknown before Attested).
    # 3. Prefer node closest to interval midpoint.
    candidates.sort(key=lambda c: (c["worst_after"], c["rank"], c["dist_mid"]))
    best = candidates[0]
    best_node: CustodyStageNode = best["node"]
    doc_name = _recommended_doc_name(best_node.stage_key, best_node.stage_label)

    alternatives = [
        {
            "stage_key": c["node"].stage_key,
            "stage_label": c["node"].stage_label,
            "recommended_document": _recommended_doc_name(c["node"].stage_key, c["node"].stage_label),
            "current_evidence_class": c["node"].effective_document.evidence_class,
            "reason": (
                f"Would reduce the {total_legs}-leg interval to at most {c['worst_after']} leg(s) "
                f"(currently {c['node'].effective_document.evidence_class})."
            ),
        }
        for c in candidates[1:]
    ]

    current_cls = best_node.effective_document.evidence_class
    weak_note = (
        "currently relies on a quantity copied from a previous record (Inherited)"
        if current_cls == "Inherited"
        else f"currently has only {current_cls} evidence without an independent count"
    )

    if best["left_legs"] == 1 or best["right_legs"] == 1:
        reduction_text = (
            f"Splits {total_legs}-leg interval into {best['left_legs']} leg(s) and "
            f"{best['right_legs']} leg(s) — immediately isolating a single leg if loss occurred on the 1-leg side."
        )
    else:
        reduction_text = (
            f"Reduces worst-case interval from {total_legs} legs to {best['worst_after']} legs "
            f"({best['left_legs']} + {best['right_legs']})."
        )

    rationale = (
        f"{best_node.stage_label} sits inside the unresolved {target_interval.variance_qty}-carton interval "
        f"({target_interval.start_stage_label} → {target_interval.end_stage_label}) and {weak_note}. "
        f"Adding an independently Counted record here narrows the defensible loss window more reliably "
        f"than existing {current_cls.lower()} documentation."
    )

    return EvidenceRecommendation(
        stage_key=best_node.stage_key,
        stage_label=best_node.stage_label,
        recommended_document=doc_name,
        current_evidence_class=current_cls,
        rationale=rationale,
        expected_uncertainty_reduction=reduction_text,
        worst_case_legs_after=best["worst_after"],
        current_legs=total_legs,
        alternatives=alternatives,
    )


def _build_comparison(
    snapshots: list[SnapshotRecord],
    current_summary: str,
    current_leg_count: Optional[int],
) -> Optional[InvestigationComparison]:
    """Compare current investigation against the immediately prior snapshot."""
    if len(snapshots) < 2:
        return None
    # Snapshots arrive newest-first; snapshots[1] is prior state before latest recalculation.
    prev = snapshots[1]
    prev_legs = prev.interval_leg_count
    uncertainty_reduced = False

    if prev_legs is not None and current_leg_count is not None:
        if current_leg_count < prev_legs:
            uncertainty_reduced = True
            change = (
                f"Uncertainty reduced: narrowest interval narrowed from {prev_legs} handover leg(s) "
                f"({prev.interval_summary}) down to {current_leg_count} leg(s) ({current_summary})."
            )
        elif current_leg_count == prev_legs and prev.interval_summary != current_summary:
            change = (
                f"Interval updated from '{prev.interval_summary}' to '{current_summary}' "
                f"(same span of {current_leg_count} leg(s))."
            )
        elif current_leg_count > prev_legs:
            change = (
                f"Interval changed from '{prev.interval_summary}' ({prev_legs} leg(s)) to "
                f"'{current_summary}' ({current_leg_count} leg(s))."
            )
        else:
            change = f"No change in defensible interval ({current_summary})."
    else:
        change = f"Updated from '{prev.interval_summary}' to '{current_summary}'."

    return InvestigationComparison(
        previous_snapshot=prev,
        current_summary=current_summary,
        previous_leg_count=prev_legs,
        current_leg_count=current_leg_count,
        change_description=change,
        uncertainty_reduced=uncertainty_reduced,
    )


def analyze_shipment(
    shipment: ShipmentSummary,
    documents: list[DocumentRecord],
    snapshots: list[SnapshotRecord] | None = None,
) -> InvestigationResult:
    """Run deterministic custody investigation across all shipment records."""
    snapshots = snapshots or []
    nodes, _ = _select_effective_documents(documents)

    evidence_counts = {"Counted": 0, "Attested": 0, "Inherited": 0, "Unknown": 0}
    for node in nodes:
        evidence_counts[node.effective_document.evidence_class] = (
            evidence_counts.get(node.effective_document.evidence_class, 0) + 1
        )

    anchor_indices = [
        idx
        for idx, node in enumerate(nodes)
        if node.effective_document.evidence_class == "Counted"
        and node.effective_document.quantity is not None
    ]

    for idx in anchor_indices:
        nodes[idx].is_anchor = True

    shortage_intervals: list[ShortageInterval] = []
    verified_segments: list[ShortageInterval] = []

    for pos in range(len(anchor_indices) - 1):
        start_idx = anchor_indices[pos]
        end_idx = anchor_indices[pos + 1]
        start_node = nodes[start_idx]
        end_node = nodes[end_idx]
        start_qty = start_node.effective_document.quantity
        end_qty = end_node.effective_document.quantity
        assert start_qty is not None and end_qty is not None

        variance = start_qty - end_qty
        leg_count = end_idx - start_idx
        inter_labels = [nodes[i].stage_label for i in range(start_idx + 1, end_idx)]
        leg_labels = [
            f"{nodes[i].stage_label} → {nodes[i + 1].stage_label}"
            for i in range(start_idx, end_idx)
        ]

        if variance > 0:
            is_exact = leg_count == 1
            summary = (
                f"{start_node.stage_label} → {end_node.stage_label} "
                f"({variance} carton{'s' if variance != 1 else ''} short across {leg_count} leg{'s' if leg_count != 1 else ''})"
            )
            shortage_intervals.append(
                ShortageInterval(
                    start_stage_key=start_node.stage_key,
                    start_stage_label=start_node.stage_label,
                    start_quantity=start_qty,
                    end_stage_key=end_node.stage_key,
                    end_stage_label=end_node.stage_label,
                    end_quantity=end_qty,
                    variance_qty=variance,
                    leg_count=leg_count,
                    intermediate_stages=inter_labels,
                    legs=leg_labels,
                    is_exact_leg=is_exact,
                    summary=summary,
                )
            )
            for idx in range(start_idx, end_idx + 1):
                nodes[idx].in_shortage_interval = True
        else:
            status_word = "no variance" if variance == 0 else f"surplus of {abs(variance)}"
            verified_segments.append(
                ShortageInterval(
                    start_stage_key=start_node.stage_key,
                    start_stage_label=start_node.stage_label,
                    start_quantity=start_qty,
                    end_stage_key=end_node.stage_key,
                    end_stage_label=end_node.stage_label,
                    end_quantity=end_qty,
                    variance_qty=variance,
                    leg_count=leg_count,
                    intermediate_stages=inter_labels,
                    legs=leg_labels,
                    is_exact_leg=(leg_count == 1),
                    summary=f"{start_node.stage_label} → {end_node.stage_label} ({status_word})",
                )
            )

    # Build handover leg status descriptors.
    legs: list[HandoverLeg] = []
    shortage_leg_sets: list[tuple[int, int, bool]] = []
    verified_leg_ranges: list[tuple[int, int]] = []
    stage_idx_by_key = {n.stage_key: i for i, n in enumerate(nodes)}

    for iv in shortage_intervals:
        shortage_leg_sets.append(
            (stage_idx_by_key[iv.start_stage_key], stage_idx_by_key[iv.end_stage_key], iv.is_exact_leg)
        )
    for seg in verified_segments:
        verified_leg_ranges.append(
            (stage_idx_by_key[seg.start_stage_key], stage_idx_by_key[seg.end_stage_key])
        )

    last_anchor_idx = anchor_indices[-1] if anchor_indices else -1
    for i in range(len(nodes) - 1):
        status = "Unverified Baseline"
        if last_anchor_idx != -1 and i >= last_anchor_idx:
            status = "Post-Delivery"
        else:
            matched = False
            for s, e, exact in shortage_leg_sets:
                if s <= i < e:
                    status = "Isolated Shortage Leg" if exact else "Uncertain Shortage Interval"
                    matched = True
                    break
            if not matched:
                for s, e in verified_leg_ranges:
                    if s <= i < e:
                        status = "Verified No Loss"
                        break
        legs.append(
            HandoverLeg(
                from_stage_key=nodes[i].stage_key,
                from_stage_label=nodes[i].stage_label,
                to_stage_key=nodes[i + 1].stage_key,
                to_stage_label=nodes[i + 1].stage_label,
                status=status,
            )
        )

    # Overall summary numbers.
    dispatched_qty: Optional[int] = None
    received_qty: Optional[int] = None
    shortage_qty: Optional[int] = None

    if len(anchor_indices) >= 2:
        dispatched_qty = nodes[anchor_indices[0]].effective_document.quantity
        received_qty = nodes[anchor_indices[-1]].effective_document.quantity
        if dispatched_qty is not None and received_qty is not None:
            shortage_qty = dispatched_qty - received_qty
    elif len(anchor_indices) == 1:
        dispatched_qty = nodes[anchor_indices[0]].effective_document.quantity

    recommendation = _compute_recommendation(nodes, anchor_indices, shortage_intervals)
    if recommendation:
        for node in nodes:
            if node.stage_key == recommendation.stage_key:
                node.is_recommended_target = True

    exact_loss_established = False
    if len(anchor_indices) < 2:
        uncertainty_status = "Insufficient Evidence"
        status_headline = "Cannot determine shortage — fewer than 2 Counted records"
        explanation = (
            "At least two independently Counted custody records are needed to establish a defensible "
            "shortage interval. Attested, Inherited, and Unknown records cannot confirm carton counts."
        )
        interval_summary = "No Counted interval available"
        total_shortage_legs = None
    elif not shortage_intervals:
        if shortage_qty is not None and shortage_qty < 0:
            uncertainty_status = "Surplus Detected"
            status_headline = f"Counted surplus of {abs(shortage_qty)} carton(s) between anchors"
            explanation = (
                f"Earliest Counted record shows {dispatched_qty} cartons and latest Counted record shows "
                f"{received_qty} cartons. No shortage interval detected."
            )
        else:
            uncertainty_status = "No Shortage"
            status_headline = "No shortage detected across Counted records"
            explanation = (
                f"Both Counted anchor points reconcile cleanly ({dispatched_qty} → {received_qty} cartons)."
            )
        interval_summary = "Reconciled (0 cartons short)"
        total_shortage_legs = 0
    else:
        total_shortage_legs = sum(iv.leg_count for iv in shortage_intervals)
        if len(shortage_intervals) == 1:
            iv = shortage_intervals[0]
            interval_summary = iv.summary
            if iv.is_exact_leg:
                exact_loss_established = True
                uncertainty_status = "Leg Isolated"
                status_headline = (
                    f"{shortage_qty}-carton shortage isolated to {iv.start_stage_label} → {iv.end_stage_label}"
                )
                explanation = (
                    f"Independent Counted records show {iv.start_quantity} cartons at {iv.start_stage_label} "
                    f"and {iv.end_quantity} cartons at {iv.end_stage_label} with no unverified intermediate "
                    f"handovers between them. The variance of {iv.variance_qty} carton(s) occurred on this single leg."
                )
            else:
                uncertainty_status = "Loss Stage Unresolved"
                status_headline = (
                    f"{shortage_qty}-carton shortage detected — exact loss stage cannot yet be established"
                )
                inter_list = ", ".join(iv.intermediate_stages)
                explanation = (
                    f"Counted records confirm {iv.start_quantity} cartons at {iv.start_stage_label} and "
                    f"{iv.end_quantity} cartons at {iv.end_stage_label}, establishing a shortage of "
                    f"{iv.variance_qty} carton(s). However, intermediate stages ({inter_list}) rely only on "
                    f"non-Counted records (Attested/Inherited/Unknown), so the exact loss stage cannot yet be "
                    f"established. The narrowest defensible interval is {iv.start_stage_label} → "
                    f"{iv.end_stage_label} ({iv.leg_count} handover legs)."
                )
        else:
            # Multiple separate intervals with shortage (split shortage).
            exact_all = all(iv.is_exact_leg for iv in shortage_intervals)
            exact_loss_established = exact_all
            uncertainty_status = "Split Shortage (Isolated)" if exact_all else "Split Shortage (Partially Unresolved)"
            status_headline = (
                f"{shortage_qty}-carton shortage split across {len(shortage_intervals)} distinct intervals"
            )
            parts = [iv.summary for iv in shortage_intervals]
            interval_summary = " + ".join(parts)
            explanation = (
                f"Intermediate Counted evidence confirms the {shortage_qty}-carton shortage did not occur "
                f"in a single stage. Separate variances were detected in: {'; '.join(parts)}."
            )

    disclaimer = (
        "TRACEWISE evaluates evidentiary reliability only. It does not assign legal blame, fault, "
        "or certainty where handover quantities are unverified (Attested, Inherited, or Unknown)."
    )

    latest_change = _build_comparison(snapshots, interval_summary, total_shortage_legs)

    return InvestigationResult(
        shipment=shipment,
        dispatched_qty=dispatched_qty,
        received_qty=received_qty,
        shortage_qty=shortage_qty,
        status_headline=status_headline,
        uncertainty_status=uncertainty_status,
        exact_loss_established=exact_loss_established,
        explanation=explanation,
        disclaimer=disclaimer,
        shortage_intervals=shortage_intervals,
        verified_segments=verified_segments,
        custody_chain=nodes,
        legs=legs,
        recommendation=recommendation,
        evidence_counts=evidence_counts,
        snapshots=snapshots,
        latest_change=latest_change,
    )
