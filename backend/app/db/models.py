from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)

from app.db.session import Base


class UserAccount(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(120), unique=True, index=True, nullable=False)
    display_name = Column(String(120), nullable=False)
    password_hash = Column(Text, nullable=False)
    role = Column(String(32), default="CITIZEN", nullable=False, index=True)
    state = Column(String(100), default="Delhi", nullable=False)
    district = Column(String(100), default="New Delhi", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class InspectionRecord(Base):
    __tablename__ = "inspections"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(String(64), index=True, nullable=True)
    owner_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )
    user_role = Column(String(32), default="CITIZEN", index=True)
    user_identifier = Column(String(120), default="GUEST_CITIZEN", index=True)
    state = Column(String(100), default="National Jurisdiction")
    district = Column(String(100), default="General Division")
    pincode = Column(String(16), default="110001")
    commodity_category = Column(String(64), default="FOOD", index=True)
    brand_name = Column(String(120), default="Packaged Commodity")
    image_filename = Column(String(255), nullable=False)
    package_area_sq_cm = Column(Float, default=100.0)
    is_compliant = Column(Boolean, default=False)
    compliance_status = Column(String(32), default="FAIL", index=True)
    total_violations = Column(Integer, default=0)
    extracted_text = Column(Text, default="")
    rule_verifications = Column(JSON, default=dict)
    detected_symbols = Column(JSON, default=list)
    evidence_sha256 = Column(String(64), nullable=True)
    pdf_report_path = Column(String(255), nullable=True)


class ComplianceRule(Base):
    __tablename__ = "compliance_rules"

    id = Column(Integer, primary_key=True, index=True)
    rule_key = Column(String(64), unique=True, index=True, nullable=False)
    rule_reference = Column(String(120), nullable=False)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    is_mandatory = Column(Boolean, default=True)
    category_applicability = Column(String(64), default="ALL")
    default_error_code = Column(String(64), nullable=False)
    penalty_reference = Column(
        String(255),
        default="Section 36 of Legal Metrology Act, 2009 (Fine up to ₹25,000)",
    )


class FontHeightThreshold(Base):
    __tablename__ = "compliance_thresholds"

    id = Column(Integer, primary_key=True, index=True)
    min_area_sq_cm = Column(Float, nullable=False)
    max_area_sq_cm = Column(Float, nullable=False)
    min_font_height_mm = Column(Float, nullable=False)
    rule_reference = Column(String(120), default="Rule 7, Table II")
