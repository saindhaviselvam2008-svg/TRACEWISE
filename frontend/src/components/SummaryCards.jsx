import React from 'react';
import { PackageCheck, PackageMinus, GitCommitHorizontal, AlertCircle } from 'lucide-react';

export default function SummaryCards({ investigation }) {
  const {
    dispatched_qty,
    received_qty,
    shortage_qty,
    shortage_intervals,
    uncertainty_status,
    exact_loss_established,
  } = investigation;

  const primaryInterval =
    shortage_intervals && shortage_intervals.length > 0 ? shortage_intervals[0] : null;

  const totalShortageLegs = shortage_intervals
    ? shortage_intervals.reduce((acc, iv) => acc + iv.leg_count, 0)
    : 0;

  let intervalValue = '—';
  let intervalSub = 'Need 2 Counted anchors';
  let intervalAccent = 'text-slate-700';

  if (shortage_qty === 0) {
    intervalValue = '0 legs';
    intervalSub = 'No variance between Counted records';
    intervalAccent = 'text-teal-700';
  } else if (shortage_intervals && shortage_intervals.length === 1 && primaryInterval) {
    intervalValue = `${primaryInterval.leg_count} leg${primaryInterval.leg_count === 1 ? '' : 's'}`;
    intervalSub = `${primaryInterval.start_stage_label} → ${primaryInterval.end_stage_label}`;
    intervalAccent = exact_loss_established ? 'text-teal-700' : 'text-blue-700';
  } else if (shortage_intervals && shortage_intervals.length > 1) {
    intervalValue = `${shortage_intervals.length} intervals`;
    intervalSub = `Split shortage (${totalShortageLegs} legs total)`;
    intervalAccent = 'text-amber-700';
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Earliest Counted
          </span>
          <PackageCheck className="h-4 w-4 text-teal-600" />
        </div>
        <div className="mt-2 text-2xl font-bold text-slate-900">
          {dispatched_qty !== null ? `${dispatched_qty} cartons` : 'Not available'}
        </div>
        <div className="mt-1 text-xs text-slate-500">Dispatch baseline anchor</div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Latest Counted
          </span>
          <PackageCheck className="h-4 w-4 text-blue-600" />
        </div>
        <div className="mt-2 text-2xl font-bold text-slate-900">
          {received_qty !== null ? `${received_qty} cartons` : 'Not available'}
        </div>
        <div className="mt-1 text-xs text-slate-500">Most reliable arrival count</div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Verified Shortage
          </span>
          <PackageMinus
            className={`h-4 w-4 ${
              shortage_qty && shortage_qty > 0 ? 'text-amber-600' : 'text-teal-600'
            }`}
          />
        </div>
        <div
          className={`mt-2 text-2xl font-bold ${
            shortage_qty && shortage_qty > 0
              ? 'text-amber-700'
              : shortage_qty === 0
                ? 'text-teal-700'
                : 'text-slate-700'
          }`}
        >
          {shortage_qty !== null
            ? shortage_qty > 0
              ? `${shortage_qty} cartons`
              : shortage_qty === 0
                ? '0 cartons'
                : `+${Math.abs(shortage_qty)} surplus`
            : 'Undetermined'}
        </div>
        <div className="mt-1 text-xs text-slate-500">
          Counted anchor delta only
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Defensible Interval
          </span>
          {exact_loss_established ? (
            <GitCommitHorizontal className="h-4 w-4 text-teal-600" />
          ) : (
            <AlertCircle className="h-4 w-4 text-blue-600" />
          )}
        </div>
        <div className={`mt-2 text-2xl font-bold ${intervalAccent}`}>{intervalValue}</div>
        <div className="mt-1 truncate text-xs text-slate-500" title={intervalSub}>
          {uncertainty_status === 'Loss Stage Unresolved' ? intervalSub : uncertainty_status}
        </div>
      </div>
    </div>
  );
}
