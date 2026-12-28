
# TRACEWISE — Shipment Shortage Investigation System

A working full-stack prototype that investigates shipment shortages by evaluating the **evidentiary reliability** of quantity records across logistics handovers.

TRACEWISE strictly separates **document extraction (PDF text & OCR)** from the **deterministic rule-based classifier** and **custody interval investigation engine**. It never invents missing values and never assigns blame when intermediate handovers lack independent counts.

---

## Tech Stack

- **Frontend:** React 18, Vite, Tailwind CSS v4, Lucide icons
- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic v2
- **Database:** SQLite (`backend/data/tracewise.db`, auto-created & seeded on startup)
- **Document Extraction / OCR:**
  - Embedded PDF text extraction via `pypdf`
  - Scanned PDF page rendering via `pypdfium2`
  - Local ONNX OCR via `rapidocr-onnxruntime` (no external Tesseract binary required; falls back to `pytesseract` if Tesseract is installed on `PATH`)
- **Evidence Classification:** Pure deterministic Python rule engine (`Counted`, `Attested`, `Inherited`, `Unknown`)
- **Custody Analysis:** Pure deterministic Python interval & next-best-evidence engine

---

## Project Structure

```text
TRACEWISE/
├── backend/
│   ├── app/
│   │   ├── config.py                # Paths, limits, stage presets
│   │   ├── database.py              # SQLite schema & connection manager
│   │   ├── schemas.py               # Pydantic models
│   │   ├── seed.py                  # SHP-2026-100 simulated demo dataset
│   │   ├── main.py                  # FastAPI entry point, CORS, health, samples
│   │   ├── routes/
│   │   │   ├── helpers.py           # Repository queries & snapshot logging
│   │   │   ├── shipments.py         # Shipment CRUD, investigation, reset demo
│   │   │   └── documents.py         # Upload/OCR, preview, add, edit, delete
│   │   └── services/
│   │       ├── extraction.py        # PDF text + OCR + nullable regex parser
│   │       ├── classifier.py        # Rule-based evidence classifier
│   │       ├── investigation.py     # Deterministic shortage interval engine
│   │       └── sample_docs.py       # Generates demo PNG/PDF scan logs
│   ├── tests/
│   │   ├── test_classifier.py
│   │   ├── test_investigation.py
│   │   ├── test_extraction.py
│   │   └── test_api.py
│   └── requirements.txt
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── api.js
        ├── App.jsx
        └── components/
            ├── Sidebar.jsx
            ├── StatusBadge.jsx
            ├── SummaryCards.jsx
            ├── CustodyTimeline.jsx
            ├── InvestigationPanel.jsx
            ├── DocumentUploadModal.jsx
            ├── DocumentViewerModal.jsx
            └── NewShipmentModal.jsx
```

---

## Exact Commands to Run Locally (Windows PowerShell)

### 1. Start the Backend (Terminal 1)

From the `TRACEWISE` root folder:

```powershell
# Only needed once if backend\.venv does not exist yet:
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

# Start FastAPI server (auto-initializes SQLite DB, demo data, and sample PNG/PDF docs)
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

- API Health & OCR Status: http://127.0.0.1:8000/api/health
- Interactive Swagger Docs: http://127.0.0.1:8000/docs

### 2. Start the Frontend (Terminal 2)

From the `TRACEWISE` root folder:

```powershell
cd frontend
npm install
npm run dev
```

- Dashboard UI: http://localhost:5173

*(Vite proxies `/api` requests automatically to `http://127.0.0.1:8000`.)*

---

## Running Backend Tests

From the `TRACEWISE\backend` directory:

```powershell
.\.venv\Scripts\pytest.exe -v
```

Tests cover:
- Rule-based evidence classification (including negation handling like *"not physically counted"* and recount override)
- Deterministic custody intervals (initial 3-leg unresolved shortage, Hub=94 narrowing to 2 legs, Hub=100 isolating 1 exact leg, Hub=97 split shortage, Transporter=100 + Hub=94 exact leg, insufficient anchors)
- Conservative extraction parser (never invents missing values)
- Real OCR execution on generated PNG and PDF scan logs
- Full FastAPI end-to-end workflow including live recalculation and bad-upload rejection

---

## Demo Walkthrough (`SHP-2026-100` — Simulated Data)

On first launch, TRACEWISE seeds one clearly labeled **SIMULATED DEMO** shipment:

| Stage | Document | Qty | Evidence Class |
|---|---|---|---|
| Dispatch Warehouse | Delivery Challan | 100 cartons | **Counted** (individually scanned) |
| Transporter | Transport Receipt (LR) | 100 cartons | **Attested** (Said to Contain) |
| Intermediate Hub | Hub Manifest | 100 cartons | **Inherited** (copied from previous manifest) |
| Destination Warehouse | Destination GRN | 94 cartons | **Counted** (physically counted) |
| Proof of Delivery | POD | Not recorded | **Unknown** (delivered without carton count) |

1. **Initial Finding:** 6-carton shortage. Exact loss stage **cannot yet be established**. Narrowest defensible interval is `Dispatch Warehouse → Destination Warehouse` (3 handover legs).
2. **Next-Best-Evidence Recommendation:** **Intermediate Hub Inbound Scan Log** (bisects the 3-leg interval and replaces the weakest `Inherited` record).
3. **Live Recalculation (via Real OCR):** Click **Upload Recommended Evidence**, select one of the bundled sample documents (or upload your own PDF/JPG/PNG), review the extracted raw text & confidence, and click **Confirm & Recalculate Investigation**:
   - `hub_inbound_scan_94.png` (or `.pdf`) → narrows interval to **Dispatch Warehouse → Intermediate Hub** (2 legs) and recommends **Transporter Loading Scan Sheet** next.
   - `hub_inbound_scan_100.png` → isolates the single leg **Intermediate Hub → Destination Warehouse** (1 leg).
   - `hub_inbound_scan_97.png` → detects a **split shortage** (3 cartons before Hub + 3 cartons after Hub).
4. Click **Reset Demo Shipment** in the sidebar at any time to restore the initial state.

---

## Cloud Deployment (Render + Vercel)

### 1. Backend on Render (FastAPI)

Option A — **Blueprint (`render.yaml`)**: Push this repo to GitHub, open Render → **New** → **Blueprint**, select the repo, and provide `ALLOWED_ORIGINS` when prompted.

Option B — **Manual Web Service**:
- **Root Directory:** `backend`
- **Runtime:** Python 3 (`PYTHON_VERSION=3.11.9`)
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`
- **Health Check Path:** `/api/health`
- **Environment Variables:**
  - `PYTHON_VERSION`: `3.11.9`
  - `ALLOWED_ORIGINS`: comma-separated allowed frontend URLs (e.g., `https://your-app.vercel.app`). Localhost dev origins remain allowed automatically.

On startup, FastAPI automatically creates `backend/data`, `backend/uploads`, and `backend/sample_uploads`, initializes SQLite (`tracewise.db`), seeds `SHP-2026-100`, and generates sample PNG/PDF documents. *(Note: Render's free tier uses an ephemeral filesystem, so uploaded files and SQLite changes reset on redeploy/restart; attach a persistent disk for durable storage.)*

### 2. Frontend on Vercel (React + Vite)

- **Framework Preset:** Vite
- **Root Directory:** `frontend`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`
- **SPA Rewrite Config:** Included via `frontend/vercel.json`
- **Environment Variables:**
  - `VITE_API_BASE_URL`: your Render backend URL (e.g., `https://tracewise-api.onrender.com`; `/api` is appended automatically if omitted, and unset falls back to `/api` for local dev).

After Vercel deploys, copy the final Vercel production URL into Render's `ALLOWED_ORIGINS` variable and redeploy the backend if needed.

