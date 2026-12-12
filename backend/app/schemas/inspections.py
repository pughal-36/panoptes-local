from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ChatQuery(BaseModel):
    query: str
    session_id: Optional[str] = "guest"


class InspectionSummaryOut(BaseModel):
    id: int
    caseId: str
    userRole: str
    userIdentifier: str
    time: str
    timestamp: Optional[str] = None
    brand: str
    category: str
    area: float
    state: Optional[str] = None
    district: Optional[str] = None
    pincode: Optional[str] = None
    location: str
    status: str
    is_compliant: bool
    total_violations: int
    violations: str
    evidence_sha256: Optional[str] = None
    pdf_url: str


class InspectionDetailOut(InspectionSummaryOut):
    image_url: str
    extracted_text: str
    rules: Dict[str, Any]
    symbols: List[Dict[str, Any]]
    evidence_standard: str
