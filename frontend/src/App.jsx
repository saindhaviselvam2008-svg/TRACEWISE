import React, { useCallback, useEffect, useState } from 'react';
import {
  Menu,
  Upload,
  RefreshCw,
  AlertCircle,
  Loader2,
  Truck,
  MapPin,
} from 'lucide-react';
import { api } from './api';
import Sidebar from './components/Sidebar';
import SummaryCards from './components/SummaryCards';
import CustodyTimeline from './components/CustodyTimeline';
import InvestigationPanel from './components/InvestigationPanel';
import DocumentUploadModal from './components/DocumentUploadModal';
import DocumentViewerModal from './components/DocumentViewerModal';
import NewShipmentModal from './components/NewShipmentModal';
import { OriginChip } from './components/StatusBadge';

export default function App() {
  const [health, setHealth] = useState(null);
  const [samples, setSamples] = useState([]);
  const [shipments, setShipments] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [investigation, setInvestigation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [resetting, setResetting] = useState(false);
  const [recalculating, setRecalculating] = useState(false);
  const [busyDocId, setBusyDocId] = useState(null);

  // Modals & mobile nav
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadStageKey, setUploadStageKey] = useState('intermediate_hub');
  const [inspectDoc, setInspectDoc] = useState(null);
  const [newShipmentOpen, setNewShipmentOpen] = useState(false);

  const refreshShipments = useCallback(async (keepId = null) => {
    const list = await api.listShipments();
    setShipments(list);
    if (keepId) return keepId;
    return list.length > 0 ? list[0].id : null;
  }, []);

  const loadInvestigation = useCallback(async (shipmentId) => {
    if (!shipmentId) {
      setInvestigation(null);
      return;
    }
    const res = await api.getInvestigation(shipmentId);
    setInvestigation(res);
  }, []);

  useEffect(() => {
    let active = true;
    async function bootstrap() {
      setLoading(true);
      setError('');
      try {
        const [healthRes, sampleRes, listRes] = await Promise.all([
          api.health(),
          api.listSamples(),
          api.listShipments(),
        ]);
        if (!active) return;
        setHealth(healthRes);
        setSamples(sampleRes.samples || []);
        setShipments(listRes);
        if (listRes.length > 0) {
          const initialId = listRes[0].id;
          setSelectedId(initialId);
          const inv = await api.getInvestigation(initialId);
          if (active) setInvestigation(inv);
        }
      } catch (err) {
        if (active) {
          setError(
            err.message ||
              'Unable to connect to TRACEWISE backend. Ensure FastAPI is running on port 8000.'
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    bootstrap();
    return () => {
      active = false;
    };
  }, []);

  const handleSelectShipment = async (id) => {
    setSelectedId(id);
    setError('');
    try {
      await loadInvestigation(id);
    } catch (err) {
      setError(err.message || 'Failed to load shipment investigation.');
    }
  };

  const handleResetDemo = async () => {
    setResetting(true);
    setError('');
    try {
      const inv = await api.resetDemo();
      setSelectedId(inv.shipment.id);
      setInvestigation(inv);
      await refreshShipments(inv.shipment.id);
    } catch (err) {
      setError(err.message || 'Failed to reset demo shipment.');
    } finally {
      setResetting(false);
    }
  };

  const handleRecalculate = async () => {
    if (!selectedId) return;
    setRecalculating(true);
    setError('');
    try {
      const inv = await api.recalculate(selectedId);
      setInvestigation(inv);
      await refreshShipments(selectedId);
    } catch (err) {
      setError(err.message || 'Recalculation failed.');
    } finally {
      setRecalculating(false);
    }
  };

  const handleInvestigationUpdated = async (inv) => {
    setInvestigation(inv);
    setSelectedId(inv.shipment.id);
    await refreshShipments(inv.shipment.id);
  };

  const handleDeleteDoc = async (doc) => {
    setBusyDocId(doc.id);
    setError('');
    try {
      const inv = await api.deleteDocument(doc.id);
      await handleInvestigationUpdated(inv);
    } catch (err) {
      setError(err.message || 'Failed to delete document.');
    } finally {
      setBusyDocId(null);
    }
  };

  const handleOpenUpload = (stageKey = null) => {
    setUploadStageKey(
      stageKey || investigation?.recommendation?.stage_key || 'intermediate_hub'
    );
    setUploadOpen(true);
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <Sidebar
        shipments={shipments}
        selectedId={selectedId}
        onSelect={handleSelectShipment}
        onNewShipment={() => setNewShipmentOpen(true)}
        onResetDemo={handleResetDemo}
        resetting={resetting}
        health={health}
        mobileOpen={mobileNavOpen}
        onCloseMobile={() => setMobileNavOpen(false)}
      />

      <main className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3.5 sm:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50 lg:hidden"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            {investigation ? (
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="truncate text-lg font-bold text-slate-900">
                    {investigation.shipment.shipment_code}
                  </h1>
                  <OriginChip origin={investigation.shipment.data_origin} />
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3 w-3" />
                    {investigation.shipment.origin} → {investigation.shipment.destination}
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Truck className="h-3 w-3" />
                    {investigation.shipment.carrier}
                  </span>
                </div>
              </div>
            ) : (
              <h1 className="text-lg font-bold text-slate-900">TRACEWISE Dashboard</h1>
            )}
          </div>

          {investigation && (
            <div className="flex items-center gap-2">
              <button
                onClick={handleRecalculate}
                disabled={recalculating}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${recalculating ? 'animate-spin' : ''}`} />
                Recalculate
              </button>
              <button
                onClick={() => handleOpenUpload()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-blue-700 px-3.5 py-2 text-xs font-medium text-white hover:bg-blue-800"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload Evidence
              </button>
            </div>
          )}
        </header>

        {/* Main Workspace */}
        <div className="mx-auto w-full max-w-[1440px] flex-1 space-y-5 p-4 sm:p-6">
          {error && (
            <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
              <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
              <div>
                <div className="font-semibold">Error</div>
                <div className="text-xs">{error}</div>
              </div>
            </div>
          )}

          {loading ? (
            <div className="flex h-64 flex-col items-center justify-center rounded-xl border border-slate-200 bg-white">
              <Loader2 className="h-7 w-7 animate-spin text-blue-700" />
              <p className="mt-3 text-sm text-slate-600">Loading shipment investigation...</p>
            </div>
          ) : investigation ? (
            <>
              <SummaryCards investigation={investigation} />
              <CustodyTimeline
                investigation={investigation}
                onInspectDoc={(doc) => setInspectDoc(doc)}
              />
              <InvestigationPanel
                investigation={investigation}
                onOpenUpload={handleOpenUpload}
                onInspectDoc={(doc) => setInspectDoc(doc)}
                onDeleteDoc={handleDeleteDoc}
                busyDocId={busyDocId}
              />
            </>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-10 text-center">
              <p className="text-sm font-medium text-slate-700">No shipment selected.</p>
              <button
                onClick={handleResetDemo}
                className="mt-3 rounded-lg bg-blue-700 px-4 py-2 text-xs font-medium text-white hover:bg-blue-800"
              >
                Load Demo Shipment
              </button>
            </div>
          )}
        </div>
      </main>

      {/* Modals */}
      {investigation && (
        <DocumentUploadModal
          open={uploadOpen}
          onClose={() => setUploadOpen(false)}
          shipment={investigation.shipment}
          defaultStageKey={uploadStageKey}
          samples={samples}
          onSaved={handleInvestigationUpdated}
        />
      )}

      <DocumentViewerModal
        doc={inspectDoc}
        onClose={() => setInspectDoc(null)}
        onUpdated={handleInvestigationUpdated}
        onDeleted={handleInvestigationUpdated}
      />

      <NewShipmentModal
        open={newShipmentOpen}
        onClose={() => setNewShipmentOpen(false)}
        onCreated={async (created) => {
          await refreshShipments(created.id);
          await handleSelectShipment(created.id);
        }}
      />
    </div>
  );
}
