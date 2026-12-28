import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileUp,
  Info,
  Target,
  TrendingDown,
  Eye,
  Trash2,
  History,
} from 'lucide-react';
import { EvidenceBadge, OriginChip } from './StatusBadge';

export default function InvestigationPanel({
  investigation,
  onOpenUpload,
  onInspectDoc,
  onDeleteDoc,
  busyDocId,
}) {
  const [showSuperseded, setShowSuperseded] = useState(true);

  const {
    status_headline,
    uncertainty_status,
    exact_loss_established,
    explanation,
    disclaimer,
    recommendation,
    latest_change,
    custody_chain,
    evidence_counts,
    snapshots,
  } = investigation;

  const allRows = [];
  for (const node of custody_chain || []) {
    allRows.push({ ...node.effective_document, is_effective: true });
    if (showSuperseded) {
      for (const s of node.superseded_documents || []) {
        allRows.push({ ...s, is_effective: false });
      }
    }
  }

  return (
    <div className="space-y-5">
      {/* Live Recalculation Change Callout */}
      {latest_change && (
        <div
          className={`flex items-start gap-3 rounded-xl border p-4 ${
            latest_change.uncertainty_reduced
              ? 'border-teal-300 bg-teal-50 text-teal-950'
              : 'border-blue-200 bg-blue-50 text-blue-950'
          }`}
        >
          <TrendingDown
            className={`mt-0.5 h-5 w-5 shrink-0 ${
              latest_change.uncertainty_reduced ? 'text-teal-700' : 'text-blue-700'
            }`}
          />
          <div className="text-sm">
            <div className="font-semibold">
              {latest_change.uncertainty_reduced
                ? 'Investigation Updated — Uncertainty Reduced'
                : 'Investigation Recalculated'}
            </div>
            <p className="mt-0.5 text-xs opacity-90">{latest_change.change_description}</p>
            <div className="mt-2 flex flex-wrap gap-3 text-[11px] opacity-80">
              <span>Previous: {latest_change.previous_snapshot.interval_summary}</span>
              <span>→</span>
              <span className="font-medium">Current: {latest_change.current_summary}</span>
            </div>
          </div>
        </div>
      )}

      {/* Assessment + Next-Best-Evidence grid */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
        {/* Assessment Card */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 xl:col-span-3">
          <div className="flex items-start gap-3">
            {exact_loss_established || uncertainty_status === 'No Shortage' ? (
              <div className="rounded-lg bg-teal-100 p-2 text-teal-700">
                <CheckCircle2 className="h-5 w-5" />
              </div>
            ) : (
              <div className="rounded-lg bg-amber-100 p-2 text-amber-700">
                <AlertTriangle className="h-5 w-5" />
              </div>
            )}
            <div className="flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                  {uncertainty_status}
                </span>
              </div>
              <h2 className="mt-1.5 text-base font-semibold text-slate-900">
                {status_headline}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{explanation}</p>
            </div>
          </div>

          {/* Evidence Reliability Breakdown */}
          <div className="mt-5 grid grid-cols-2 gap-2.5 border-t border-slate-100 pt-4 sm:grid-cols-4">
            {['Counted', 'Attested', 'Inherited', 'Unknown'].map((cls) => (
              <div
                key={cls}
                className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2"
              >
                <span className="text-xs font-medium text-slate-600">{cls}</span>
                <span className="text-sm font-bold text-slate-900">
                  {evidence_counts?.[cls] ?? 0}
                </span>
              </div>
            ))}
          </div>

          <div className="mt-4 flex items-start gap-2 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
            <span>{disclaimer}</span>
          </div>
        </div>

        {/* Next-Best-Evidence Recommendation Card */}
        <div className="flex flex-col justify-between rounded-xl border border-teal-300 bg-gradient-to-br from-teal-50/70 to-white p-5 xl:col-span-2">
          {recommendation ? (
            <>
              <div>
                <div className="inline-flex items-center gap-1.5 rounded-full bg-teal-700 px-2.5 py-1 text-[11px] font-semibold text-white">
                  <Target className="h-3.5 w-3.5" />
                  Next-Best-Evidence
                </div>
                <h3 className="mt-3 text-base font-semibold text-slate-900">
                  {recommendation.recommended_document}
                </h3>
                <div className="mt-1 text-xs font-medium text-teal-800">
                  Target stage: {recommendation.stage_label} (currently{' '}
                  {recommendation.current_evidence_class})
                </div>
                <p className="mt-2.5 text-xs leading-relaxed text-slate-700">
                  {recommendation.rationale}
                </p>
                <div className="mt-3 rounded-lg border border-teal-200 bg-white px-3 py-2 text-xs text-slate-700">
                  <span className="font-semibold text-teal-800">Uncertainty reduction: </span>
                  {recommendation.expected_uncertainty_reduction}
                </div>
                {recommendation.alternatives?.length > 0 && (
                  <div className="mt-3 text-[11px] text-slate-500">
                    <span className="font-semibold text-slate-600">Alternative: </span>
                    {recommendation.alternatives[0].recommended_document} (
                    {recommendation.alternatives[0].current_evidence_class})
                  </div>
                )}
              </div>

              <button
                onClick={() => onOpenUpload(recommendation.stage_key)}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg bg-teal-700 px-4 py-2.5 text-sm font-medium text-white hover:bg-teal-800"
              >
                <FileUp className="h-4 w-4" />
                Upload Recommended Evidence
              </button>
            </>
          ) : (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <CheckCircle2 className="h-8 w-8 text-teal-600" />
              <h3 className="mt-2 text-sm font-semibold text-slate-900">
                No further missing evidence flagged
              </h3>
              <p className="mt-1 text-xs text-slate-500">
                All Counted anchor records currently reconcile cleanly.
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Evidence Records Table */}
      <div className="rounded-xl border border-slate-200 bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Evidence Records</h2>
            <p className="text-xs text-slate-500">
              Audit log of all documents classified by the deterministic Python rule engine.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-600">
            <input
              type="checkbox"
              checked={showSuperseded}
              onChange={(e) => setShowSuperseded(e.target.checked)}
              className="rounded border-slate-300 text-blue-700 focus:ring-blue-500"
            />
            Show superseded records
          </label>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="px-5 py-3">Stage</th>
                <th className="px-4 py-3">Document Type</th>
                <th className="px-4 py-3">Quantity</th>
                <th className="px-4 py-3">Evidence Class</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Remarks</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {allRows.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-xs text-slate-500">
                    No records uploaded yet.
                  </td>
                </tr>
              ) : (
                allRows.map((doc) => (
                  <tr
                    key={doc.id}
                    className={
                      doc.is_effective
                        ? 'hover:bg-slate-50/70'
                        : 'bg-slate-50/60 text-slate-400'
                    }
                  >
                    <td className="px-5 py-3 font-medium">
                      <div className={doc.is_effective ? 'text-slate-900' : 'text-slate-500'}>
                        {doc.stage_label}
                      </div>
                      {!doc.is_effective && (
                        <span className="text-[10px] font-semibold uppercase text-slate-400">
                          Superseded
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className={doc.is_effective ? 'font-medium text-slate-800' : 'text-slate-500'}>
                        {doc.document_type}
                      </div>
                      {doc.document_date && (
                        <div className="text-[11px] text-slate-400">{doc.document_date}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs font-semibold tabular-nums">
                      {doc.quantity !== null ? `${doc.quantity} ${doc.unit}` : 'Not recorded'}
                    </td>
                    <td className="px-4 py-3">
                      <EvidenceBadge evidenceClass={doc.evidence_class} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-col items-start gap-1">
                        <OriginChip origin={doc.data_origin} />
                        {doc.extraction_method === 'rapidocr' && doc.ocr_confidence !== null && (
                          <span className="text-[10px] text-slate-500">
                            OCR conf: {Math.round(doc.ocr_confidence * 100)}%
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="max-w-xs px-4 py-3 text-xs text-slate-600">
                      <div className="line-clamp-2">{doc.remarks || '—'}</div>
                    </td>
                    <td className="px-5 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          onClick={() => onInspectDoc(doc)}
                          className="rounded-md p-1.5 text-blue-700 hover:bg-blue-50"
                          title="Inspect extracted text & classification rules"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          onClick={() => onDeleteDoc(doc)}
                          disabled={busyDocId === doc.id}
                          className="rounded-md p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-40"
                          title="Remove record and recalculate"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Investigation History */}
      {snapshots && snapshots.length > 0 && (
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
            <History className="h-4 w-4 text-blue-700" />
            <h3 className="text-sm font-semibold text-slate-900">
              Recalculation History ({snapshots.length})
            </h3>
          </div>
          <div className="mt-3 space-y-2">
            {snapshots.slice(0, 6).map((snap, idx) => (
              <div
                key={snap.id}
                className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3.5 py-2.5 text-xs ${
                  idx === 0
                    ? 'border-blue-200 bg-blue-50/40'
                    : 'border-slate-100 bg-slate-50/60'
                }`}
              >
                <div>
                  <span className="font-semibold text-slate-800">{snap.trigger_event}</span>
                  <div className="mt-0.5 text-[11px] text-slate-500">
                    Interval: {snap.interval_summary}
                    {snap.recommended_document
                      ? ` · Recommended: ${snap.recommended_document}`
                      : ''}
                  </div>
                </div>
                <span className="rounded bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 border border-slate-200">
                  {snap.uncertainty_status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
