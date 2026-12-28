import React from 'react';
import {
  PackageSearch,
  Plus,
  RotateCcw,
  ShieldCheck,
  AlertTriangle,
  X,
} from 'lucide-react';
import { OriginChip } from './StatusBadge';

export default function Sidebar({
  shipments,
  selectedId,
  onSelect,
  onNewShipment,
  onResetDemo,
  resetting,
  health,
  mobileOpen,
  onCloseMobile,
}) {
  const ocrReady = health?.ocr?.rapidocr_available || health?.ocr?.tesseract_available;
  const ocrEngineLabel = health?.ocr?.rapidocr_available
    ? 'RapidOCR ready'
    : health?.ocr?.tesseract_available
      ? 'Tesseract ready'
      : 'OCR unavailable';

  const content = (
    <div className="flex h-full w-72 flex-col border-r border-slate-200 bg-white">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-700 text-white shadow-sm">
            <PackageSearch className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-wide text-slate-900">TRACEWISE</div>
            <div className="text-[11px] font-medium text-teal-700">Shortage Investigation</div>
          </div>
        </div>
        <button
          onClick={onCloseMobile}
          className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 lg:hidden"
          aria-label="Close sidebar"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Actions */}
      <div className="space-y-2 border-b border-slate-200 p-4">
        <button
          onClick={onNewShipment}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-700 px-3 py-2 text-sm font-medium text-white hover:bg-blue-800 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
        >
          <Plus className="h-4 w-4" />
          New Shipment
        </button>
        <button
          onClick={onResetDemo}
          disabled={resetting}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          {resetting ? 'Resetting Demo...' : 'Reset Demo Shipment'}
        </button>
      </div>

      {/* Shipments list */}
      <div className="flex-1 overflow-y-auto p-3">
        <div className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
          Shipments ({shipments.length})
        </div>
        <div className="space-y-1.5">
          {shipments.map((shp) => {
            const active = shp.id === selectedId;
            return (
              <button
                key={shp.id}
                onClick={() => {
                  onSelect(shp.id);
                  onCloseMobile();
                }}
                className={`w-full rounded-lg border p-3 text-left transition-colors ${
                  active
                    ? 'border-blue-300 bg-blue-50/70'
                    : 'border-transparent hover:border-slate-200 hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-semibold text-slate-900">
                    {shp.shipment_code}
                  </span>
                  {shp.shortage_qty !== null && shp.shortage_qty > 0 ? (
                    <span className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                      -{shp.shortage_qty}
                    </span>
                  ) : shp.shortage_qty === 0 ? (
                    <span className="shrink-0 rounded-full bg-teal-100 px-2 py-0.5 text-[11px] font-semibold text-teal-800">
                      0 diff
                    </span>
                  ) : (
                    <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      —
                    </span>
                  )}
                </div>
                <div className="mt-1 truncate text-xs text-slate-500">
                  {shp.origin} → {shp.destination}
                </div>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <OriginChip origin={shp.data_origin} />
                  <span className="text-[11px] text-slate-400">
                    {shp.document_count} docs
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Engine Status Footer */}
      <div className="border-t border-slate-200 bg-slate-50 p-4">
        <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
          Pipeline Status
        </div>
        <div className="mt-2 space-y-1.5 text-xs">
          <div className="flex items-center gap-2 text-slate-700">
            {ocrReady ? (
              <ShieldCheck className="h-4 w-4 shrink-0 text-teal-600" />
            ) : (
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
            )}
            <span>{ocrEngineLabel}</span>
          </div>
          <div className="flex items-center gap-2 text-slate-600">
            <span className="inline-block h-2 w-2 rounded-full bg-blue-600 ml-1 mr-1" />
            <span>Deterministic rule engine</span>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden lg:block lg:shrink-0">{content}</aside>
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/30"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <div className="relative z-50">{content}</div>
        </div>
      )}
    </>
  );
}
