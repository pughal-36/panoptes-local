import os
import sys
from contextlib import asynccontextmanager

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.storage import ensure_storage_directories  # noqa: E402
from app.db.seed import seed_database  # noqa: E402
from app.db.session import Base, engine  # noqa: E402
from app.routers import advisor, auth, files, health, inspections, rules  # noqa: E402
from app.services import ocr as ocr_service  # noqa: E402

# Re-export core functions for backwards compatibility with existing scripts/tests
from app.services.compliance import (  # noqa: E402,F401
    check_address,
    check_category_statutory_mandates,
    check_consumer_care,
    check_country_of_origin,
    check_date_declarations,
    check_font_compliance_table_ii,
    check_manufacturer_details,
    check_mrp,
    check_net_quantity,
    check_usp_and_rule_6_11,
    compute_sha256,
    get_required_font_height_mm,
    measure_actual_font_height_mm,
    normalize_text_spacing,
    run_compliance_pipeline,
)
from app.services.ocr import detect_symbols, init_ocr_engine  # noqa: E402,F401
from app.services.reports import generate_forensic_pdf_report  # noqa: E402,F401

easyocr_reader = None
paddle_reader = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_storage_directories()
    if settings.database_url.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
    seed_database()
    init_ocr_engine()
    print(f"[BOOT] Panoptes API ready | OCR: {ocr_service.ocr_engine_name}")
    yield
    print("[SHUTDOWN] Panoptes Legal Metrology API stopped.")


app = FastAPI(
    title="Panoptes Legal Metrology API",
    description="Packaged-commodity label inspection and PCR 2011 compliance screening gateway.",
    version="21.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept"],
    expose_headers=["Content-Disposition"],
)

ensure_storage_directories()

# Only public synthetic demo presets are served statically; uploads & reports are private & authorized.
app.mount("/presets", StaticFiles(directory=str(settings.preset_dir)), name="presets")

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(rules.router)
app.include_router(inspections.router)
app.include_router(files.router)
app.include_router(advisor.router)

# Preserve legacy static frontend mount for local fallback compatibility when present
frontend_dir = os.path.abspath(os.path.join(BACKEND_DIR, "..", "FRONTEND"))
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
