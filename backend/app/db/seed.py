import os
from typing import Dict, List

from app.core.security import hash_password
from app.db.models import ComplianceRule, FontHeightThreshold, UserAccount
from app.db.session import SessionLocal

STATUTORY_RULES: List[Dict[str, object]] = [
    {
        "rule_key": "mrp",
        "rule_reference": "Rule 6(1)(e)",
        "title": "Maximum Retail Price (MRP)",
        "description": "MRP must be declared in Indian Rupees (₹) with the mandatory statutory phrase 'inclusive of all taxes'. Dual pricing or charging higher than MRP is an offense under Section 36(3).",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "MRP_NO_TAX_DECLARATION",
        "penalty_reference": "Section 36(3), Legal Metrology Act, 2009 (Up to ₹25,000 for 1st offense, ₹50,000 for 2nd offense)",
    },
    {
        "rule_key": "net_qty",
        "rule_reference": "Rule 6(1)(c)",
        "title": "Net Quantity & Standard Metric Units",
        "description": "Weight or measure must be declared strictly in standard SI units (g, kg, ml, l). Non-standard symbols like 'gm' or 'ltr' are illegal under Section 11 of the Act.",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "NET_QTY_NON_STANDARD_UNIT",
        "penalty_reference": "Section 29, Legal Metrology Act, 2009 (Penalty for non-standard units)",
    },
    {
        "rule_key": "mfg_date",
        "rule_reference": "Rule 6(1)(d)",
        "title": "Month & Year of Manufacture/Packing",
        "description": "Month and year of manufacture, packing, or import must be clearly printed on the label (e.g. MM/YYYY or Best Before date).",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "MFG_DATE_MISSING",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "manufacturer",
        "rule_reference": "Rule 6(1)(a)",
        "title": "Manufacturer / Packer / Importer Identity",
        "description": "Name of the manufacturer, packer, or importer must be clearly declared on the Principal Display Panel.",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "MANUFACTURER_MISSING",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "address",
        "rule_reference": "Rule 6(1)(a)",
        "title": "Complete Geographical Address",
        "description": "Complete geographical address with city, state, and pincode of the manufacturer, packer, or importer must be provided.",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "MANUFACTURER_ADDRESS_MISSING",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "consumer_care",
        "rule_reference": "Rule 6(1)(n)",
        "title": "Consumer Care Redressal Details",
        "description": "Contact details of the consumer grievance redressal cell (telephone/toll-free number, email address, or designated grievance executive) must be printed.",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "CONSUMER_CARE_MISSING",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "usp",
        "rule_reference": "Rule 6(11)",
        "title": "Unit Sale Price (USP) Declaration",
        "description": "Unit Sale Price (in ₹/g, ₹/ml for <1kg/<1L; or ₹/kg, ₹/L for >1kg/>1L) must be printed on packages. Packages of exactly 1 kg, 1 L, or 1 unit are exempt under the Second Proviso to Rule 6(11).",
        "is_mandatory": False,
        "category_applicability": "ALL",
        "default_error_code": "USP_NOT_DECLARED",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "country_of_origin",
        "rule_reference": "Rule 6(1)(m)",
        "title": "Country of Origin Declaration",
        "description": "Mandatory declaration of country of origin or manufacture for all imported commodities and electronic/electrical appliances.",
        "is_mandatory": False,
        "category_applicability": "ELECTRONICS",
        "default_error_code": "COUNTRY_OF_ORIGIN_MISSING",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "font_compliance",
        "rule_reference": "Rule 7, Table II",
        "title": "Minimum Height of Numerals and Letters",
        "description": "Minimum height of numerals and letters must strictly conform to Table II based on the Principal Display Panel surface area.",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "FONT_HEIGHT_SUB_STATUTORY",
        "penalty_reference": "Section 36(1), Legal Metrology Act, 2009",
    },
    {
        "rule_key": "category_statutory",
        "rule_reference": "Category Statutory Mandates",
        "title": "Commodity Category Statutory Mandate",
        "description": "Category-specific requirements: FSSAI License & Veg/Non-Veg symbol for Foods/Drinks; Cosmetic Manufacturing License (M-Lic) & TFM for Soaps/Cosmetics; BIS/ISI mark for Electronics.",
        "is_mandatory": True,
        "category_applicability": "ALL",
        "default_error_code": "CATEGORY_MANDATE_MISSING",
        "penalty_reference": "FSSAI Act 2006 / Drugs and Cosmetics Act 1940 / BIS Act 2016",
    },
]

FONT_THRESHOLDS: List[Dict[str, float]] = [
    {"min_area_sq_cm": 0.0, "max_area_sq_cm": 50.0, "min_font_height_mm": 1.0},
    {"min_area_sq_cm": 50.0, "max_area_sq_cm": 100.0, "min_font_height_mm": 1.5},
    {"min_area_sq_cm": 100.0, "max_area_sq_cm": 500.0, "min_font_height_mm": 2.5},
    {"min_area_sq_cm": 500.0, "max_area_sq_cm": 2500.0, "min_font_height_mm": 4.0},
    {"min_area_sq_cm": 2500.0, "max_area_sq_cm": 99999.0, "min_font_height_mm": 6.0},
]


def seed_demo_accounts(session_factory=SessionLocal) -> None:
    """
    Idempotently seeds non-production demo CITIZEN and INSPECTOR accounts
    when PANOPTES_SEED_DEMO_ACCOUNTS=true and PANOPTES_ENV is not production.
    Never overwrites or resets existing accounts.
    """
    env_mode = os.getenv("PANOPTES_ENV", "local").strip().lower()
    if env_mode in {"production", "prod"}:
        return
    if os.getenv("PANOPTES_SEED_DEMO_ACCOUNTS", "false").strip().lower() != "true":
        return

    demo_accounts = [
        {
            "username": os.getenv("PANOPTES_DEMO_CITIZEN_USERNAME", "demo.citizen").strip().lower(),
            "password": os.getenv("PANOPTES_DEMO_CITIZEN_PASSWORD", "PanoptesDemo#2026"),
            "display_name": "Demo Citizen",
            "role": "CITIZEN",
            "state": "Maharashtra",
            "district": "Mumbai City",
        },
        {
            "username": os.getenv("PANOPTES_DEMO_INSPECTOR_USERNAME", "demo.inspector").strip().lower(),
            "password": os.getenv("PANOPTES_DEMO_INSPECTOR_PASSWORD", "PanoptesInsp#2026"),
            "display_name": "Demo Inspector",
            "role": "INSPECTOR",
            "state": "Delhi",
            "district": "New Delhi",
        },
    ]

    db = session_factory()
    try:
        for acct in demo_accounts:
            if not acct["username"] or not acct["password"]:
                continue
            existing = (
                db.query(UserAccount)
                .filter(UserAccount.username == acct["username"])
                .first()
            )
            if not existing:
                db.add(
                    UserAccount(
                        username=acct["username"],
                        display_name=acct["display_name"],
                        password_hash=hash_password(acct["password"]),
                        role=acct["role"],
                        state=acct["state"],
                        district=acct["district"],
                        is_active=True,
                    )
                )
        db.commit()
    except Exception as exc:
        print("[DEMO SEED ERROR]:", exc)
        db.rollback()
    finally:
        db.close()


def seed_database(session_factory=SessionLocal) -> None:
    """Idempotently seed PCR 2011 rules, Table II font thresholds, and optional env-configured accounts."""
    db = session_factory()
    try:
        existing_keys = {
            row[0] for row in db.query(ComplianceRule.rule_key).all()
        }
        for rule_data in STATUTORY_RULES:
            if rule_data["rule_key"] not in existing_keys:
                db.add(ComplianceRule(**rule_data))

        existing_thresholds = db.query(FontHeightThreshold).count()
        if existing_thresholds == 0:
            for th in FONT_THRESHOLDS:
                db.add(FontHeightThreshold(**th))

        inspector_user = os.getenv("PANOPTES_BOOTSTRAP_INSPECTOR_USERNAME", "").strip().lower()
        inspector_pass = os.getenv("PANOPTES_BOOTSTRAP_INSPECTOR_PASSWORD", "").strip()
        if inspector_user and inspector_pass:
            existing_user = (
                db.query(UserAccount)
                .filter(UserAccount.username == inspector_user)
                .first()
            )
            if not existing_user:
                db.add(
                    UserAccount(
                        username=inspector_user,
                        display_name=os.getenv(
                            "PANOPTES_BOOTSTRAP_INSPECTOR_NAME", "Enforcement Inspector"
                        ),
                        password_hash=hash_password(inspector_pass),
                        role="INSPECTOR",
                        state=os.getenv("PANOPTES_BOOTSTRAP_INSPECTOR_STATE", "Delhi"),
                        district=os.getenv(
                            "PANOPTES_BOOTSTRAP_INSPECTOR_DISTRICT", "New Delhi"
                        ),
                    )
                )

        db.commit()
    except Exception as exc:
        print("[DB SEED ERROR]:", exc)
        db.rollback()
    finally:
        db.close()

    seed_demo_accounts(session_factory=session_factory)


if __name__ == "__main__":
    seed_database()
