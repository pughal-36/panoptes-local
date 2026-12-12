from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_user
from app.core.storage import resolve_safe_storage_file
from app.db.models import InspectionRecord, UserAccount
from app.db.session import get_db

router = APIRouter(tags=["files"])


def _authorize_record_file(
    record: InspectionRecord | None,
    current_user: UserAccount,
) -> None:
    if current_user.role == "INSPECTOR":
        return
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied.",
        )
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
            detail="You do not have permission to access this inspection file.",
        )


@router.get("/api/files/uploads/{filename}")
@router.get("/uploads/{filename}")
def download_upload_file(
    filename: str,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    safe_path = resolve_safe_storage_file(settings.upload_dir, filename)
    record = (
        db.query(InspectionRecord)
        .filter(InspectionRecord.image_filename == safe_path.name)
        .first()
    )
    _authorize_record_file(record, current_user)
    return FileResponse(path=str(safe_path), filename=safe_path.name)


@router.get("/api/files/reports/{filename}")
@router.get("/reports/{filename}")
def download_report_file(
    filename: str,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    safe_path = resolve_safe_storage_file(settings.report_dir, filename)
    record = (
        db.query(InspectionRecord)
        .filter(
            (InspectionRecord.pdf_report_path.endswith(safe_path.name))
            | (InspectionRecord.pdf_report_path == safe_path.name)
        )
        .first()
    )
    if record is None and safe_path.name.startswith("Audit_Report_") and safe_path.name.endswith(".pdf"):
        try:
            rec_id = int(safe_path.name[len("Audit_Report_") : -len(".pdf")])
            record = db.query(InspectionRecord).filter(InspectionRecord.id == rec_id).first()
        except ValueError:
            record = None

    _authorize_record_file(record, current_user)
    return FileResponse(
        path=str(safe_path),
        media_type="application/pdf",
        filename=safe_path.name,
    )
