"""Application configuration and filesystem paths."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = BASE_DIR / "uploads"
SAMPLE_DOCS_DIR = BASE_DIR / "sample_uploads"
DB_PATH = DATA_DIR / "tracewise.db"

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/jpg",
    "application/octet-stream",  # Some browsers/curl send generic mime type
}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

STAGE_PRESETS = {
    "dispatch": {"label": "Dispatch Warehouse", "order": 10},
    "transporter": {"label": "Transporter", "order": 20},
    "intermediate_hub": {"label": "Intermediate Hub", "order": 30},
    "destination": {"label": "Destination Warehouse", "order": 40},
    "pod": {"label": "Proof of Delivery", "order": 50},
}


def ensure_directories() -> None:
    """Ensure runtime directories exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    SAMPLE_DOCS_DIR.mkdir(parents=True, exist_ok=True)
