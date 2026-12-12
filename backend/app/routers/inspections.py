import sys
import uuid
from datetime import datetime, timezone
from typing import Optional

import cv2
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user, require_inspector
from app.core.storage import (
    ensure_storage_directories,
    generate_safe_upload_path,
    validate_and_decode_image,
)
from app.db.models import InspectionRecord, UserAccount
from app.db.session import get_db
from app.services import ocr as ocr_service
from app.services.compliance import compute_sha256, run_compliance_pipeline
from app.services.reports import generate_forensic_pdf_report

router = APIRouter(tags=["inspections"])


def _resolve_ocr_readers():
    """Supports both service-level and main-module test monkeypatching."""
    main_mod = sys.modules.get("main")
    e_reader = getattr(main_mod, "easyocr_reader", None) if main_mod else None
    p_reader = getattr(main_mod, "paddle_reader", None) if main_mod else None
    if e_reader is None:
        e_reader = ocr_service.easyocr_reader
    if p_reader is None:
        p_reader = ocr_service.paddle_reader
    return e_reader, p_reader


def _serialize_summary(r: InspectionRecord) -> dict:
    return {
        "id": r.id,
        "caseId": r.case_id or f"DoCA-LM-2026-{r.id:04d}",
        "userRole": r.user_role,
        "userIdentifier": r.user_identifier,
        "time": r.timestamp.strftime("%Y-%m-%d %H:%M") if r.timestamp else "",
        "timestamp": r.timestamp.isoformat() if r.timestamp else None,
        "brand": r.brand_name,
        "category": r.commodity_category or "FOOD",
        "area": r.package_area_sq_cm if r.package_area_sq_cm is not None else 120.0,
        "state": r.state,
        "district": r.district,
        "pincode": r.pincode,
        "location": f"{r.district}, {r.state}",
        "status": r.compliance_status or ("PASS" if r.is_compliant else "FAIL"),
        "is_compliant": bool(r.is_compliant),
        "total_violations": int(r.total_violations or 0),
        "violations": "None (Compliant)" if r.is_compliant else f"{r.total_violations} Violations",
        "evidence_sha256": r.evidence_sha256,
        "pdf_url": f"/reports/Audit_Report_{r.id}.pdf",
    }


def _check_record_access(record: InspectionRecord, current_user: UserAccount) -> None:
    if current_user.role == "INSPECTOR":
        return
    is_owner = (
        record.owner_user_id == current_user.id
        or (
            record.owner_user_id is None
            and record.user_identifier == current_user.username
        )
    )
    if not is_owner:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this inspection record.",
        )


@router.post("/api/scan")
async def scan_package(
    file: UploadFile = File(...),
    surface_area: Optional[str] = Form("120.0"),
    state: Optional[str] = Form("National"),
    district: Optional[str] = Form("General"),
    pincode: Optional[str] = Form("110001"),
    category: Optional[str] = Form("FOOD"),
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ensure_storage_directories()
    content = await file.read()
    evidence_hash = compute_sha256(content)

    img, safe_ext = validate_and_decode_image(
        content, file.filename, file.content_type
    )

    h, w = img.shape[:2]
    orig_w, orig_h = w, h
    if max(h, w) > 1200:
        scale = 1200.0 / float(max(h, w))
        img = cv2.resize(
            img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )

    try:
        area_float = float(surface_area) if surface_area else 120.0
        if area_float <= 0 or area_float > 50000:
            raise ValueError("Invalid area")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="surface_area must be a positive number between 1 and 50000 cm².",
        ) from exc

    saved_filename, saved_path = generate_safe_upload_path(safe_ext)
    with open(saved_path, "wb") as out_f:
        out_f.write(content)

    e_reader, p_reader = _resolve_ocr_readers()
    raw_lines, ocr_data, oriented_img = ocr_service.run_ocr_pipeline(
        img, active_easyocr=e_reader, active_paddle=p_reader
    )

    detected_symbols = ocr_service.detect_symbols(oriented_img, " ".join(raw_lines))

    clean_category = str(category or "FOOD").upper()
    pipeline_result = run_compliance_pipeline(
        raw_lines,
        ocr_data,
        area_float,
        clean_category,
        orig_w,
        orig_h,
        detected_symbols,
    )
    brand = str(
        pipeline_result["rules"]["manufacturer"]["detected_value"]
        or "Packaged Commodity"
    )

    # Role and identity are always derived from the verified server-side user.
    record = InspectionRecord(
        case_id="DoCA-LM-2026-TEMP",
        owner_user_id=current_user.id,
        user_role=current_user.role,
        user_identifier=current_user.username,
        state=str(state or current_user.state or "National")[:100],
        district=str(district or current_user.district or "General")[:100],
        pincode=str(pincode or "110001")[:16],
        commodity_category=clean_category[:64],
        brand_name=brand[:120],
        image_filename=saved_filename,
        package_area_sq_cm=area_float,
        is_compliant=bool(pipeline_result["is_compliant"]),
        compliance_status=str(pipeline_result["compliance_status"]),
        total_violations=int(pipeline_result["total_violations"]),
        extracted_text=" ".join(raw_lines),
        rule_verifications=pipeline_result["rules"],
        detected_symbols=detected_symbols,
        evidence_sha256=evidence_hash,
    )
    try:
        db.add(record)
        db.commit()
        db.refresh(record)
        db_id = int(record.id)
        case_id_str = f"DoCA-LM-2026-{db_id:04d}"
        record.case_id = case_id_str

        pdf_filename = f"Audit_Report_{db_id}.pdf"
        pdf_path = (settings.report_dir / pdf_filename).resolve()
        generate_forensic_pdf_report(
            db_id,
            str(saved_path),
            pipeline_result,
            str(pdf_path),
            record.user_identifier,
            record.state,
            record.district,
            evidence_hash,
        )
        record.pdf_report_path = pdf_filename
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to persist inspection record: {exc.__class__.__name__}",
        ) from exc

    return {
        "inspection_id": db_id,
        "case_id": case_id_str,
        "user_role": current_user.role,
        "user_identifier": current_user.username,
        "brand": brand,
        "category": clean_category,
        "area": area_float,
        "state": record.state,
        "district": record.district,
        "pincode": record.pincode,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"),
        "image_url": f"/uploads/{saved_filename}",
        "report_pdf_url": f"/reports/{pdf_filename}",
        "evidence_sha256": evidence_hash,
        "evidence_standard": "Section 63 Bharatiya Sakshya Adhiniyam, 2023 / Section 65B Indian Evidence Act, 1872",
        "is_compliant": bool(pipeline_result["is_compliant"]),
        "compliance_status": str(pipeline_result["compliance_status"]),
        "total_violations": int(pipeline_result["total_violations"]),
        "extracted_text": " ".join(raw_lines),
        "rules": pipeline_result["rules"],
        "symbols": detected_symbols,
        "detections": ocr_data,
    }


@router.get("/api/inspections")
def get_inspections(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(InspectionRecord)
    if current_user.role != "INSPECTOR":
        query = query.filter(
            (InspectionRecord.owner_user_id == current_user.id)
            | (
                (InspectionRecord.owner_user_id.is_(None))
                & (InspectionRecord.user_identifier == current_user.username)
            )
        )
    records = query.order_by(InspectionRecord.id.desc()).all()
    return [_serialize_summary(r) for r in records]


@router.get("/api/inspections/{inspection_id}")
def get_inspection_detail(
    inspection_id: int,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = (
        db.query(InspectionRecord)
        .filter(InspectionRecord.id == inspection_id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inspection record not found.",
        )
    _check_record_access(record, current_user)

    summary = _serialize_summary(record)
    return {
        **summary,
        "image_url": f"/uploads/{record.image_filename}",
        "extracted_text": record.extracted_text or "",
        "rules": record.rule_verifications or {},
        "symbols": record.detected_symbols or [],
        "evidence_standard": "Section 63 Bharatiya Sakshya Adhiniyam, 2023 / Section 65B Indian Evidence Act, 1872",
    }


@router.delete("/api/inspections/{inspection_id}")
def delete_inspection(
    inspection_id: int,
    _inspector: UserAccount = Depends(require_inspector),
    db: Session = Depends(get_db),
):
    record = (
        db.query(InspectionRecord)
        .filter(InspectionRecord.id == inspection_id)
        .first()
    )
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Inspection record not found.",
        )
    db.delete(record)
    db.commit()
    return {"status": "success"}


@router.delete("/api/inspections/clear/all")
@router.post("/api/inspections/clear/all")
def clear_all_inspections(
    _inspector: UserAccount = Depends(require_inspector),
    db: Session = Depends(get_db),
):
    try:
        db.query(InspectionRecord).delete()
        db.commit()
        return {"status": "success", "message": "Inspection history reset to 0."}
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to clear inspection history: {exc.__class__.__name__}",
        ) from exc


@router.post("/api/complaints/dispatch")
def dispatch_statutory_notice(
    case_id: str = Form(...),
    recipient_type: str = Form(...),
    recipient_contact: Optional[str] = Form("enforcement@doca.gov.in"),
    current_user: UserAccount = Depends(get_current_user),
):
    token = f"NOTICE-{uuid.uuid4().hex[:8].upper()}"
    return {
        "status": "DISPATCHED",
        "reference_id": token,
        "case_id": case_id,
        "sender": current_user.username,
        "target": recipient_type,
        "contact": recipient_contact,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "message": f"Statutory escalation reference logged for Case {case_id}.",
    }
