"""TRACEWISE FastAPI application entry point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path

from app.config import SAMPLE_DOCS_DIR, ensure_directories
from app.database import init_db
from app.routes import documents, shipments
from app.seed import seed_demo_data
from app.services.extraction import get_ocr_capabilities
from app.services.sample_docs import generate_sample_documents


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_directories()
    init_db()
    seed_demo_data(force_reset=False)
    generate_sample_documents()
    yield


app = FastAPI(
    title="TRACEWISE API",
    description="Shipment Shortage Investigation System — deterministic evidence reliability analysis.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal server error: {exc}"},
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
        return JSONResponse(status_code=404, content={"detail": "Sample file not found."})
    media = "application/pdf" if sample_path.suffix.lower() == ".pdf" else "image/png"
    return FileResponse(sample_path, media_type=media, filename=safe_name)
