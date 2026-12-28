import React from 'react';
import { ArrowRight, Target, Eye, Layers } from 'lucide-react';
import { EvidenceBadge, OriginChip } from './StatusBadge';

const LEG_STYLE = {
  'Uncertain Shortage Interval': 'bg-amber-100 text-amber-800 border-amber-300',
  'Isolated Shortage Leg': 'bg-rose-50 text-rose-800 border-rose-300',
  'Verified No Loss': 'bg-teal-50 text-teal-800 border-teal-200',
  'Post-Delivery': 'bg-slate-100 text-slate-500 border-slate-200',
  'Unverified Baseline': 'bg-slate-100 text-slate-600 border-slate-200',
};

export default function CustodyTimeline({ investigation, onInspectDoc }) {
  const { custody_chain, legs, shortage_intervals } = investigation;

  if (!custody_chain || custody_chain.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
        <p className="text-sm font-medium text-slate-700">
          No custody documents recorded for this shipment yet.
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Upload a delivery challan, transport receipt, hub manifest, or GRN to start the investigation.
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-4">
        <div>
          <h2 className="text-base font-semibold text-slate-900">Custody Handover Timeline</h2>
          <p className="text-xs text-slate-500">
            Ordered handover records with highest-reliability evidence active at each stage.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-teal-600" /> Counted Anchor
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm bg-amber-400" /> Shortage Interval
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border-2 border-teal-600 bg-white" /> Next Evidence Target
          </span>
        </div>
      </div>

      {/* Horizontal scrollable chain on narrow screens */}
      <div className="mt-5 overflow-x-auto pb-2">
        <div className="flex min-w-max items-stretch gap-0">
          {custody_chain.map((node, idx) => {
            const doc = node.effective_document;
            const leg = idx < legs.length ? legs[idx] : null;
            const isTarget = node.is_recommended_target;
            const borderCls = isTarget
              ? 'border-teal-500 ring-2 ring-teal-100 bg-teal-50/20'
              : node.is_anchor
                ? 'border-teal-300 bg-white'
                : node.in_shortage_interval
                  ? 'border-amber-300 bg-amber-50/30'
                  : 'border-slate-200 bg-white';

            return (
              <React.Fragment key={node.stage_key}>
                <div
                  className={`flex w-52 shrink-0 flex-col justify-between rounded-xl border p-3.5 transition-colors ${borderCls}`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-1.5">
                      <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                        Stage {idx + 1}
                      </span>
                      {isTarget ? (
                        <span className="inline-flex items-center gap-1 rounded bg-teal-600 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                          <Target className="h-2.5 w-2.5" /> Next Evidence
                        </span>
                      ) : node.is_anchor ? (
                        <span className="rounded bg-teal-100 px-1.5 py-0.5 text-[10px] font-semibold text-teal-800">
                          Anchor
                        </span>
                      ) : null}
                    </div>

                    <div className="mt-1.5 text-sm font-semibold text-slate-900">
                      {node.stage_label}
                    </div>
                    <div className="text-xs text-slate-500">{doc.document_type}</div>

                    <div className="mt-3 flex items-baseline gap-1.5">
                      <span className="text-xl font-bold text-slate-900">
                        {doc.quantity !== null ? doc.quantity : '—'}
                      </span>
                      <span className="text-xs text-slate-500">
                        {doc.quantity !== null ? doc.unit : 'No count'}
                      </span>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
                      <EvidenceBadge evidenceClass={doc.evidence_class} />
                    </div>
                  </div>

                  <div className="mt-3 border-t border-slate-100 pt-2.5">
                    <div className="flex items-center justify-between gap-1">
                      <OriginChip origin={doc.data_origin} />
                      <button
                        onClick={() => onInspectDoc(doc)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-700 hover:text-blue-900"
                      >
                        <Eye className="h-3 w-3" />
                        Inspect
                      </button>
                    </div>
                    {node.superseded_documents.length > 0 && (
                      <div className="mt-1.5 inline-flex items-center gap-1 text-[10px] font-medium text-slate-500">
                        <Layers className="h-3 w-3" />
                        Supersedes {node.superseded_documents.length} older record
                        {node.superseded_documents.length > 1 ? 's' : ''}
                      </div>
                    )}
                  </div>
                </div>

                {/* Connecting Leg */}
                {leg && (
                  <div className="flex w-16 shrink-0 flex-col items-center justify-center px-1">
                    <div
                      title={leg.status}
                      className={`h-1 w-full rounded-full ${
                        leg.status === 'Uncertain Shortage Interval'
                          ? 'bg-amber-400'
                          : leg.status === 'Isolated Shortage Leg'
                            ? 'bg-rose-500'
                            : leg.status === 'Verified No Loss'
                              ? 'bg-teal-500'
                              : 'bg-slate-200'
                      }`}
                    />
                    <ArrowRight
                      className={`mt-1 h-4 w-4 ${
                        leg.status === 'Uncertain Shortage Interval'
                          ? 'text-amber-600'
                          : leg.status === 'Isolated Shortage Leg'
                            ? 'text-rose-600'
                            : leg.status === 'Verified No Loss'
                              ? 'text-teal-600'
                              : 'text-slate-400'
                      }`}
                    />
                    <span
                      className={`mt-1 rounded border px-1 py-0.5 text-center text-[9px] font-semibold leading-tight ${
                        LEG_STYLE[leg.status] || LEG_STYLE['Unverified Baseline']
                      }`}
                    >
                      {leg.status === 'Uncertain Shortage Interval'
                        ? 'Uncertain'
                        : leg.status === 'Isolated Shortage Leg'
                          ? 'Isolated'
                          : leg.status === 'Verified No Loss'
                            ? 'Verified'
                            : leg.status === 'Post-Delivery'
                              ? 'Post-POD'
                              : 'Pending'}
                    </span>
                  </div>
                )}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      {/* Defensible interval callout strips */}
      {shortage_intervals && shortage_intervals.length > 0 && (
        <div className="mt-4 space-y-2">
          {shortage_intervals.map((iv, i) => (
            <div
              key={`${iv.start_stage_key}-${iv.end_stage_key}-${i}`}
              className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3.5 py-2.5 text-xs ${
                iv.is_exact_leg
                  ? 'border-teal-200 bg-teal-50 text-teal-900'
                  : 'border-amber-200 bg-amber-50 text-amber-900'
              }`}
            >
              <div>
                <span className="font-semibold">
                  {iv.is_exact_leg
                    ? 'Isolated Shortage Leg: '
                    : 'Narrowest Defensible Interval: '}
                </span>
                <span>
                  {iv.start_stage_label} ({iv.start_quantity}) → {iv.end_stage_label} ({iv.end_quantity})
                </span>
                {iv.intermediate_stages.length > 0 && (
                  <span className="text-amber-800">
                    {' '}
                    · unverified inside: {iv.intermediate_stages.join(', ')}
                  </span>
                )}
              </div>
              <span className="rounded-full bg-white/80 px-2.5 py-0.5 font-semibold">
                -{iv.variance_qty} carton{iv.variance_qty === 1 ? '' : 's'} · {iv.leg_count} leg
                {iv.leg_count === 1 ? '' : 's'}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
