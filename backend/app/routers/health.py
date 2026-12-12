from datetime import datetime, timezone

from fastapi import APIRouter

from app.db.session import check_database_connectivity
from app.services import ocr as ocr_service

router = APIRouter(tags=["health"])


@router.get("/api/v1/health")
@router.get("/api/health")
def health_check():
    """System health and diagnostic telemetry endpoint for local monitoring."""
    db_ok, db_label = check_database_connectivity()
    return {
        "status": "ONLINE" if db_ok else "DEGRADED",
        "node_id": "26034-DOCA-CENTRAL-AI",
        "service": "Panoptes Legal Metrology Enforcement AI Engine",
        "authority": "Department of Consumer Affairs (DoCA), Government of India",
        "statutory_act": "Legal Metrology Act, 2009 & Packaged Commodities Rules, 2011",
        "pcr_rules_version": "PCR 2011 (Amended 2024)",
        "evidence_standard": "Section 63 BSA 2023 / Section 65B IEA 1872",
        "evidence_framework": "Section 63 Bharatiya Sakshya Adhiniyam, 2023 / Section 65B Indian Evidence Act",
        "ocr_engine": ocr_service.ocr_engine_name,
        "database": db_label,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
