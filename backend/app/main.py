"""TRACEWISE FastAPI application entry point."""

from contextlib import asynccontextmanager
import threading
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path

from app.config import SAMPLE_DOCS_DIR, ensure_directories, get_allowed_origins
from app.database import init_db
from app.routes import documents, shipments
from app.seed import seed_demo_data
from app.services.extraction import get_ocr_capabilities, warm_ocr_engine
from app.services.sample_docs import generate_sample_documents


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_directories()
    init_db()
    seed_demo_data(force_reset=False)
    generate_sample_documents()
    # Pre-warm OCR model in a background daemon thread so health checks return
    # immediately while eliminating first-request model-load latency.
    threading.Thread(target=warm_ocr_engine, daemon=True, name="ocr-prewarm").start()
    yield


app = FastAPI(
    title="TRACEWISE API",
    description="Shipment Shortage Investigation System — deterministic evidence reliability analysis.",
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = get_allowed_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials="*" not in allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Starlette's ServerErrorMiddleware wraps outside CORSMiddleware, so attach
    # CORS headers explicitly to prevent browsers from masking 500s as "Failed to fetch".
    headers: dict[str, str] = {}
    origin = request.headers.get("origin")
    if origin:
        if "*" in allowed_origins:
            headers["Access-Control-Allow-Origin"] = "*"
        elif origin in allowed_origins:
            headers["Access-Control-Allow-Origin"] = origin
            headers["Access-Control-Allow-Credentials"] = "true"
            headers["Vary"] = "Origin"
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {exc}"},
        headers=headers,
    )


app.include_router(shipments.router)
app.include_router(documents.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "TRACEWISE",
        "ocr": get_ocr_capabilities(),
    }


@app.get("/api/samples")
def list_samples():
    return {"samples": generate_sample_documents()}


@app.get("/api/samples/{sample_name}")
def download_sample(sample_name: str):
    safe_name = Path(sample_name).name
    sample_path = SAMPLE_DOCS_DIR / safe_name
    if not sample_path.exists() or not sample_path.is_file():
        generate_sample_documents()
    if not sample_path.exists() or not sample_path.is_file():
        return JSONResponse(status_code=404, content={"detail": "Sample file not found."})
    media = "application/pdf" if sample_path.suffix.lower() == ".pdf" else "image/png"
    return FileResponse(sample_path, media_type=media, filename=safe_name)
