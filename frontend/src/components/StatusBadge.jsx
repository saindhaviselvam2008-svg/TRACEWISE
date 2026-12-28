import React from 'react';
import { CheckCircle2, FileSignature, Copy, HelpCircle } from 'lucide-react';

const CLASS_STYLES = {
  Counted: {
    bg: 'bg-teal-50',
    text: 'text-teal-800',
    border: 'border-teal-200',
    dot: 'bg-teal-600',
    Icon: CheckCircle2,
    hint: 'Physically counted or individually scanned',
  },
  Attested: {
    bg: 'bg-blue-50',
    text: 'text-blue-800',
    border: 'border-blue-200',
    dot: 'bg-blue-600',
    Icon: FileSignature,
    hint: 'Acknowledged without independent count',
  },
  Inherited: {
    bg: 'bg-amber-50',
    text: 'text-amber-800',
    border: 'border-amber-200',
    dot: 'bg-amber-500',
    Icon: Copy,
    hint: 'Copied from a previous record',
  },
  Unknown: {
    bg: 'bg-slate-100',
    text: 'text-slate-700',
    border: 'border-slate-300',
    dot: 'bg-slate-500',
    Icon: HelpCircle,
    hint: 'Insufficient or unclear evidence',
  },
};

export function EvidenceBadge({ evidenceClass, size = 'sm' }) {
  const cfg = CLASS_STYLES[evidenceClass] || CLASS_STYLES.Unknown;
  const Icon = cfg.Icon;
  const padding = size === 'md' ? 'px-2.5 py-1 text-xs' : 'px-2 py-0.5 text-[11px]';

  return (
    <span
      title={cfg.hint}
      className={`inline-flex items-center gap-1.5 rounded-full border font-semibold tracking-tight ${cfg.bg} ${cfg.text} ${cfg.border} ${padding}`}
    >
      <Icon className={size === 'md' ? 'h-3.5 w-3.5' : 'h-3 w-3'} />
      {evidenceClass}
    </span>
  );
}

export function OriginChip({ origin }) {
  const map = {
    SIMULATED_DEMO: {
      label: 'Simulated Demo',
      cls: 'bg-slate-100 text-slate-600 border-slate-200',
    },
    OCR_EXTRACTED: {
      label: 'OCR Extracted',
      cls: 'bg-teal-50 text-teal-700 border-teal-200',
    },
    MANUAL_ENTRY: {
      label: 'Manual Entry',
      cls: 'bg-blue-50 text-blue-700 border-blue-200',
    },
    USER_CREATED: {
      label: 'User Created',
      cls: 'bg-blue-50 text-blue-700 border-blue-200',
    },
  };
  const cfg = map[origin] || {
    label: origin || 'Unknown',
    cls: 'bg-slate-100 text-slate-600 border-slate-200',
  };

  return (
    <span
      className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide ${cfg.cls}`}
    >
      {cfg.label}
    </span>
  );
}

export function getClassMeta(evidenceClass) {
  return CLASS_STYLES[evidenceClass] || CLASS_STYLES.Unknown;
}
