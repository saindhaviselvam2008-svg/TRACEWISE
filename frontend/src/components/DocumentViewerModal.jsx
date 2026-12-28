import React, { useEffect, useState } from 'react';
import { X, AlertCircle, Save, Trash2 } from 'lucide-react';
import { api } from '../api';
import { EvidenceBadge, OriginChip } from './StatusBadge';

export default function DocumentViewerModal({ doc, onClose, onUpdated, onDeleted }) {
  const [editing, setEditing] = useState(false);
  const [quantity, setQuantity] = useState('');
  const [remarks, setRemarks] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (doc) {
      setEditing(false);
      setQuantity(doc.quantity !== null && doc.quantity !== undefined ? String(doc.quantity) : '');
      setRemarks(doc.remarks || '');
      setError('');
    }
  }, [doc]);

  if (!doc) return null;

  const handleSave = async () => {
    setError('');
    const payload = {
      remarks: remarks.trim(),
      user_verified: true,
    };
    if (quantity.trim() === '') {
      payload.clear_quantity = true;
    } else {
      const n = Number(quantity);
      if (!Number.isInteger(n) || n < 0) {
        setError('Quantity must be a non-negative integer or blank.');
        return;
      }
      payload.quantity = n;
    }
    setSaving(true);
    try {
      const res = await api.updateDocument(doc.id, payload);
      onUpdated(res);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to update document.');
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setSaving(true);
    try {
      const res = await api.deleteDocument(doc.id);
      onDeleted(res);
      onClose();
    } catch (err) {
      setError(err.message || 'Failed to delete document.');
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-slate-900">{doc.document_type}</h2>
              <EvidenceBadge evidenceClass={doc.evidence_class} />
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">
              <span>{doc.stage_label}</span>
              <span>·</span>
              <OriginChip origin={doc.data_origin} />
              {doc.file_name && (
                <>
                  <span>·</span>
                  <span>{doc.file_name}</span>
                </>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-6 text-sm">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {/* Metadata grid */}
          <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs sm:grid-cols-4">
            <div>
              <div className="text-slate-500">Quantity</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {doc.quantity !== null ? `${doc.quantity} ${doc.unit}` : 'Not recorded'}
              </div>
            </div>
            <div>
              <div className="text-slate-500">Reliability Rank</div>
              <div className="mt-0.5 font-semibold text-slate-900">{doc.reliability_rank} / 3</div>
            </div>
            <div>
              <div className="text-slate-500">Extraction</div>
              <div className="mt-0.5 font-semibold text-slate-900">{doc.extraction_method}</div>
            </div>
            <div>
              <div className="text-slate-500">OCR Confidence</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {doc.ocr_confidence !== null ? `${Math.round(doc.ocr_confidence * 100)}%` : 'N/A'}
              </div>
            </div>
          </div>

          {/* Classification rationale */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Rule-Based Classification Reasoning
            </h3>
            <p className="mt-1.5 text-xs text-slate-700">{doc.classification_reason}</p>
            <div className="mt-2 space-y-1">
              {(doc.matched_rules || []).map((rule, i) => (
                <div
                  key={i}
                  className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5 font-mono text-[11px] text-slate-700"
                >
                  {rule}
                </div>
              ))}
            </div>
          </div>

          {/* Remarks / edit */}
          <div>
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Remarks &amp; Quantity
              </h3>
              {!editing && (
                <button
                  onClick={() => setEditing(true)}
                  className="text-xs font-medium text-blue-700 hover:underline"
                >
                  Edit &amp; Reclassify
                </button>
              )}
            </div>
            {editing ? (
              <div className="mt-2 space-y-3 rounded-lg border border-blue-200 bg-blue-50/40 p-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Quantity (leave blank if not recorded)
                  </label>
                  <input
                    type="number"
                    min="0"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    className="w-44 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Remarks
                  </label>
                  <textarea
                    rows={3}
                    value={remarks}
                    onChange={(e) => setRemarks(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
                  />
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={handleSave}
                    disabled={saving}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-800 disabled:opacity-50"
                  >
                    <Save className="h-3.5 w-3.5" />
                    Save &amp; Recalculate
                  </button>
                  <button
                    onClick={() => setEditing(false)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <p className="mt-1.5 rounded-lg border border-slate-200 bg-white p-3 text-xs text-slate-700">
                {doc.remarks || 'No remarks recorded.'}
              </p>
            )}
          </div>

          {/* Raw text */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Extracted / Source Text
            </h3>
            <pre className="mt-1.5 max-h-48 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 font-mono text-[11px] leading-relaxed text-slate-700">
              {doc.raw_text || '(No raw text stored for this record)'}
            </pre>
          </div>

          {doc.extraction_warnings?.length > 0 && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              <div className="font-semibold">Extraction Warnings</div>
              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                {doc.extraction_warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-6 py-3.5">
          <button
            onClick={handleDelete}
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50 disabled:opacity-50"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Delete Record
          </button>
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-300 bg-white px-4 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
