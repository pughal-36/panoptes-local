from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.models import ComplianceRule, FontHeightThreshold
from app.db.session import get_db

router = APIRouter(tags=["rules"])


@router.get("/api/rules")
def get_compliance_rules(db: Session = Depends(get_db)):
    """Retrieves all statutory PCR 2011 compliance rules and Table II thresholds."""
    rules = db.query(ComplianceRule).order_by(ComplianceRule.id).all()
    thresholds = (
        db.query(FontHeightThreshold)
        .order_by(FontHeightThreshold.min_area_sq_cm)
        .all()
    )
    return {
        "rules": [
            {
                "id": r.id,
                "key": r.rule_key,
                "rule_reference": r.rule_reference,
                "title": r.title,
                "description": r.description,
                "is_mandatory": r.is_mandatory,
                "category": r.category_applicability,
                "error_code": r.default_error_code,
                "penalty": r.penalty_reference,
            }
            for r in rules
        ],
        "thresholds": [
            {
                "min_area": t.min_area_sq_cm,
                "max_area": t.max_area_sq_cm,
                "min_font_height_mm": t.min_font_height_mm,
                "reference": t.rule_reference,
            }
            for t in thresholds
        ],
    }


@router.get("/api/presets")
def get_packaging_presets():
    """Returns pre-configured synthetic packaging test cases across commodity archetypes."""
    return [
        {
            "id": "atta_1kg_compliant",
            "title": "Aashirvaad Shuddh Chakki Atta 1 kg",
            "category": "FOOD",
            "pdp_area": 140,
            "expected_verdict": "PASS",
            "highlight": "Compliant: Rule 6(11) Second Proviso USP Exemption (1 kg pack), FSSAI license & Veg mark",
            "image_url": "/presets/atta_1kg.jpg",
        },
        {
            "id": "biscuit_non_si_violation",
            "title": "Glucose Biscuits 200 gm",
            "category": "FOOD",
            "pdp_area": 85,
            "expected_verdict": "FAIL",
            "highlight": "Violation: Non-SI unit 'gm' (Rule 6(1)(c)) and missing 'inclusive of all taxes'",
            "image_url": "/presets/biscuit_violation.jpg",
        },
        {
            "id": "cold_drink_750ml_compliant",
            "title": "Sparkling Cola Beverage 750 ml",
            "category": "DRINKS",
            "pdp_area": 110,
            "expected_verdict": "PASS",
            "highlight": "Compliant: Explicit USP ₹0.05/ml, Dual volume, Best before date",
            "image_url": "/presets/drink_750ml.jpg",
        },
        {
            "id": "soap_tfm_compliant",
            "title": "Natural Sandal Soap Bar 125 g",
            "category": "SOAP",
            "pdp_area": 60,
            "expected_verdict": "PASS",
            "highlight": "Compliant: TFM 76% Grade 1 standard, M-Lic, standard SI unit 'g'",
            "image_url": "/presets/soap_125g.jpg",
        },
        {
            "id": "earbuds_origin_violation",
            "title": "Wireless Stereo Earphones",
            "category": "ELECTRONICS",
            "pdp_area": 75,
            "expected_verdict": "FAIL",
            "highlight": "Violation: Missing Country of Origin under Rule 6(1)(m) & BIS registration",
            "image_url": "/presets/earbuds_violation.jpg",
        },
    ]
