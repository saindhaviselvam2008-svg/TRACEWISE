import React, { useEffect, useRef, useState } from 'react';
import {
  X,
  UploadCloud,
  FileText,
  AlertCircle,
  Loader2,
  CheckCircle2,
  PenLine,
} from 'lucide-react';
import { api } from '../api';
import { EvidenceBadge } from './StatusBadge';

const STAGE_OPTIONS = [
  { key: 'dispatch', label: 'Dispatch Warehouse', order: 10 },
  { key: 'transporter', label: 'Transporter', order: 20 },
  { key: 'intermediate_hub', label: 'Intermediate Hub', order: 30 },
  { key: 'destination', label: 'Destination Warehouse', order: 40 },
  { key: 'pod', label: 'Proof of Delivery', order: 50 },
];

export default function DocumentUploadModal({
  open,
  onClose,
  shipment,
  defaultStageKey,
  samples,
  onSaved,
}) {
  const fileInputRef = useRef(null);
  const [tab, setTab] = useState('upload'); // 'upload' | 'manual'
  const [extracting, setExtracting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [extraction, setExtraction] = useState(null);

  // Editable verified form fields
  const [stageKey, setStageKey] = useState(defaultStageKey || 'intermediate_hub');
  const [documentType, setDocumentType] = useState('');
  const [quantity, setQuantity] = useState('');
  const [documentDate, setDocumentDate] = useState('');
  const [remarks, setRemarks] = useState('');
  const [rawText, setRawText] = useState('');
  const [verifiedChecked, setVerifiedChecked] = useState(true);
  const [previewClass, setPreviewClass] = useState(null);

  useEffect(() => {
    if (open) {
      setError('');
      setExtraction(null);
      setExtracting(false);
      setSaving(false);
      setStageKey(defaultStageKey || 'intermediate_hub');
      setDocumentType('');
      setQuantity('');
      setDocumentDate('');
      setRemarks('');
      setRawText('');
      setVerifiedChecked(true);
      setPreviewClass(null);
      setTab('upload');
    }
  }, [open, defaultStageKey]);

  // Live deterministic classification preview whenever key fields change
  useEffect(() => {
    if (!open) return;
    if (!documentType && !remarks && quantity === '') {
      setPreviewClass(null);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await api.previewClassification({
          document_type: documentType,
          remarks,
          raw_text: rawText,
          quantity: quantity === '' ? null : Number(quantity),
        });
        setPreviewClass(res);
      } catch {
        // Ignore transient preview errors while typing
      }
    }, 200);
    return () => clearTimeout(timer);
  }, [open, documentType, remarks, rawText, quantity]);

  if (!open) return null;

  const applyExtraction = (res) => {
    setExtraction(res);
    setRawText(res.raw_text || '');
    if (res.extracted_stage_key) setStageKey(res.extracted_stage_key);
    setDocumentType(res.extracted_document_type || '');
    setQuantity(
      res.extracted_quantity !== null && res.extracted_quantity !== undefined
        ? String(res.extracted_quantity)
        : ''
    );
    setDocumentDate(res.extracted_date || '');
    setRemarks(res.extracted_remarks || '');
    setPreviewClass(res.preview_classification || null);
    setVerifiedChecked(true);
  };

  const handleFileChange = async (file) => {
    if (!file) return;
    setError('');
    setExtracting(true);
    try {
      const res = await api.extractUpload(file);
      applyExtraction(res);
    } catch (err) {
      setError(err.message || 'Document extraction failed.');
    } finally {
      setExtracting(false);
    }
  };

  const handleSampleExtract = async (sampleName) => {
    setError('');
    setExtracting(true);
    try {
      const res = await api.extractSample(sampleName);
      applyExtraction(res);
    } catch (err) {
      setError(err.message || 'Sample OCR extraction failed.');
    } finally {
      setExtracting(false);
    }
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');

    if (!documentType.trim()) {
      setError('Document type is required.');
      return;
    }

    let parsedQty = null;
    if (quantity.trim() !== '') {
      const n = Number(quantity);
      if (!Number.isInteger(n) || n < 0) {
        setError('Quantity must be a non-negative whole number, or left blank if unknown.');
        return;
      }
      parsedQty = n;
    }

    const stageOpt = STAGE_OPTIONS.find((s) => s.key === stageKey);
    const isOcr = tab === 'upload' && extraction !== null;

    setSaving(true);
    try {
      const updatedInvestigation = await api.addDocument(shipment.id, {
        stage_key: stageKey,
        stage_label: stageOpt ? stageOpt.label : undefined,
        stage_order: stageOpt ? stageOpt.order : undefined,
        document_type: documentType.trim(),
        quantity: parsedQty,
        unit: 'cartons',
        document_date: documentDate.trim() || null,
        remarks: remarks.trim(),
        raw_text: isOcr ? rawText : remarks.trim() || null,
        extraction_method: isOcr ? extraction.extraction_method : 'manual',
        ocr_confidence: isOcr ? extraction.ocr_confidence : null,
        extraction_warnings: isOcr ? extraction.warnings || [] : [],
        data_origin: isOcr ? 'OCR_EXTRACTED' : 'MANUAL_ENTRY',
        user_verified: verifiedChecked,
        file_name: isOcr ? extraction.file_name : null,
        file_path: isOcr ? extraction.stored_file_path : null,
      });
      onSaved(updatedInvestigation);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to save document.');
    } finally {
      setSaving(false);
    }
  };

  const showForm = tab === 'manual' || extraction !== null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">
              Add Evidence — {shipment.shipment_code}
            </h2>
            <p className="text-xs text-slate-500">
              Upload a PDF, JPG, or PNG for OCR extraction and verification, or enter a record manually.
            </p>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Close modal"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-200 bg-slate-50 px-6">
          <button
            type="button"
            onClick={() => {
              setTab('upload');
              setError('');
            }}
            className={`flex items-center gap-2 border-b-2 px-4 py-3 text-sm font-medium ${
              tab === 'upload'
                ? 'border-blue-700 text-blue-700'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <UploadCloud className="h-4 w-4" />
            Upload &amp; OCR Extract
          </button>
          <button
            type="button"
            onClick={() => {
              setTab('manual');
              setError('');
            }}
            className={`flex items-center gap-2 border-b-2 px-4 py-3 text-sm font-medium ${
              tab === 'manual'
                ? 'border-blue-700 text-blue-700'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            <PenLine className="h-4 w-4" />
            Manual Entry
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6">
          {error && (
            <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {tab === 'upload' && !extraction && (
            <div className="space-y-5">
              <div
                onClick={() => !extracting && fileInputRef.current?.click()}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const f = e.dataTransfer.files?.[0];
                  if (f) handleFileChange(f);
                }}
                className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-10 text-center transition-colors hover:border-blue-500 hover:bg-blue-50/40"
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  className="hidden"
                  onChange={(e) => handleFileChange(e.target.files?.[0])}
                />
                {extracting ? (
                  <>
                    <Loader2 className="h-8 w-8 animate-spin text-blue-700" />
                    <div className="mt-3 text-sm font-semibold text-slate-900">
                      Running text extraction / OCR...
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      First OCR run may take a few seconds to load the local ONNX model.
                    </div>
                  </>
                ) : (
                  <>
                    <UploadCloud className="h-10 w-10 text-blue-600" />
                    <div className="mt-3 text-sm font-semibold text-slate-900">
                      Click to upload or drag and drop a shipment document
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      Supports PDF, JPG, and PNG (max 10 MB) — Delivery Challan, LR, Hub Manifest, Scan Log, GRN
                    </div>
                  </>
                )}
              </div>

              {/* Bundled sample documents that run REAL server-side OCR */}
              {samples && samples.length > 0 && (
                <div className="rounded-xl border border-slate-200 bg-white p-4">
                  <div className="flex items-center justify-between gap-2">
                    <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Try Simulated Sample Documents (runs real OCR pipeline)
                    </div>
                    <span className="rounded border border-slate-200 bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium uppercase text-slate-600">
                      Simulated Demo
                    </span>
                  </div>
                  <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    {samples.map((s) => (
                      <button
                        key={s.file_name}
                        type="button"
                        disabled={extracting}
                        onClick={() => handleSampleExtract(s.file_name)}
                        className="flex flex-col items-start rounded-lg border border-slate-200 bg-slate-50 p-3 text-left hover:border-teal-400 hover:bg-teal-50/50 disabled:opacity-50"
                      >
                        <div className="flex w-full items-center justify-between gap-2">
                          <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-900">
                            <FileText className="h-3.5 w-3.5 text-teal-700" />
                            {s.label}
                          </span>
                          <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 border border-slate-200">
                            {s.format}
                          </span>
                        </div>
                        <span className="mt-1 text-[11px] text-slate-600">{s.scenario}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {showForm && (
            <form id="add-doc-form" onSubmit={handleSave} className="space-y-5">
              {/* Extraction summary banner */}
              {tab === 'upload' && extraction && (
                <div className="rounded-xl border border-blue-200 bg-blue-50/60 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-xs font-semibold text-blue-900">
                      <CheckCircle2 className="h-4 w-4 text-teal-700" />
                      <span>
                        Extracted from <span className="underline">{extraction.file_name}</span>
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-[11px]">
                      <span className="rounded bg-white px-2 py-0.5 font-medium text-slate-700 border border-slate-200">
                        Method: {extraction.extraction_method}
                      </span>
                      {extraction.ocr_confidence !== null && (
                        <span className="rounded bg-white px-2 py-0.5 font-medium text-teal-800 border border-teal-200">
                          Confidence: {Math.round(extraction.ocr_confidence * 100)}%
                        </span>
                      )}
                      <button
                        type="button"
                        onClick={() => setExtraction(null)}
                        className="font-medium text-blue-700 hover:underline"
                      >
                        Choose another file
                      </button>
                    </div>
                  </div>
                  {extraction.extracted_shipment_id &&
                    extraction.extracted_shipment_id !== shipment.shipment_code && (
                      <div className="mt-2 rounded border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs text-amber-900">
                        Detected Shipment ID ({extraction.extracted_shipment_id}) does not match{' '}
                        {shipment.shipment_code}. Verify before adding.
                      </div>
                    )}
                  {extraction.warnings?.length > 0 && (
                    <ul className="mt-2 list-disc space-y-0.5 pl-5 text-[11px] text-amber-900">
                      {extraction.warnings.map((w, idx) => (
                        <li key={idx}>{w}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                {/* Left: Verified Fields */}
                <div className="space-y-3.5">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                      Verify Extracted / Entered Fields
                    </h3>
                    <span className="text-[10px] font-medium uppercase text-slate-400">
                      {tab === 'upload' && extraction ? 'OCR Extracted' : 'Manual Entry'}
                    </span>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Custody Stage
                    </label>
                    <select
                      value={stageKey}
                      onChange={(e) => setStageKey(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-1 focus:ring-blue-600"
                    >
                      {STAGE_OPTIONS.map((opt) => (
                        <option key={opt.key} value={opt.key}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Document Type *
                    </label>
                    <input
                      type="text"
                      value={documentType}
                      onChange={(e) => setDocumentType(e.target.value)}
                      placeholder="e.g. Intermediate Hub Inbound Scan Log"
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-1 focus:ring-blue-600"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Quantity (cartons)
                      </label>
                      <input
                        type="number"
                        min="0"
                        value={quantity}
                        onChange={(e) => setQuantity(e.target.value)}
                        placeholder="Leave blank if none"
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-1 focus:ring-blue-600"
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-medium text-slate-700">
                        Document Date
                      </label>
                      <input
                        type="text"
                        value={documentDate}
                        onChange={(e) => setDocumentDate(e.target.value)}
                        placeholder="YYYY-MM-DD"
                        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-1 focus:ring-blue-600"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-700">
                      Remarks / Verification Method
                    </label>
                    <textarea
                      rows={3}
                      value={remarks}
                      onChange={(e) => setRemarks(e.target.value)}
                      placeholder="e.g. Individually scanned 94 cartons at dock bay 4."
                      className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-1 focus:ring-blue-600"
                    />
                  </div>

                  <label className="flex items-start gap-2 text-xs text-slate-600">
                    <input
                      type="checkbox"
                      checked={verifiedChecked}
                      onChange={(e) => setVerifiedChecked(e.target.checked)}
                      className="mt-0.5 rounded border-slate-300 text-blue-700 focus:ring-blue-500"
                    />
                    <span>I have reviewed these fields against the source document.</span>
                  </label>
                </div>

                {/* Right: Raw Extracted Text + Live Classification Preview */}
                <div className="flex flex-col space-y-4">
                  {tab === 'upload' && extraction && (
                    <div className="flex-1">
                      <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Raw Extracted Text (Verify Accuracy)
                      </label>
                      <textarea
                        readOnly
                        rows={8}
                        value={rawText || '(No readable text extracted)'}
                        className="w-full rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-xs leading-relaxed text-slate-700"
                      />
                    </div>
                  )}

                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Rule Engine Classification Preview
                      </span>
                      {previewClass && (
                        <EvidenceBadge evidenceClass={previewClass.evidence_class} size="md" />
                      )}
                    </div>
                    {previewClass ? (
                      <div className="mt-2.5 space-y-2 text-xs">
                        <p className="text-slate-700">{previewClass.reason}</p>
                        <div className="space-y-1">
                          {(previewClass.matched_rules || []).map((rule, idx) => (
                            <div
                              key={idx}
                              className="rounded border border-slate-200 bg-white px-2.5 py-1 font-mono text-[11px] text-slate-600"
                            >
                              {rule}
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : (
                      <p className="mt-2 text-xs text-slate-500">
                        Enter document type, quantity, and remarks to preview deterministic evidence classification.
                      </p>
                    )}
                  </div>
                </div>
              </div>
            </form>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-2.5 border-t border-slate-200 bg-slate-50 px-6 py-3.5">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          {showForm && (
            <button
              type="submit"
              form="add-doc-form"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white hover:bg-teal-800 disabled:opacity-50"
            >
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              {saving ? 'Recalculating...' : 'Confirm & Recalculate Investigation'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
