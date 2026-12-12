import hashlib
import math
import re
from typing import Any, Dict, List, Optional

import numpy as np


def compute_sha256(data: bytes) -> str:
    """Computes SHA-256 digest for Section 63 BSA 2023 / Section 65B IEA evidence."""
    return hashlib.sha256(data).hexdigest()


def normalize_text_spacing(text: str) -> str:
    """
    Normalizes spacing variations around composite weight stamps and units:
    e.g., '155g' -> '155 g', '750ml' -> '750 ml', '1.5kg' -> '1.5 kg', '100gm' -> '100 gm'.
    Prevents token clumping and guarantees deterministic regex parsing.
    """
    if not text:
        return ""
    norm = text.replace("₹", "Rs. ").replace("`", "").replace("~", "").replace("Rs.", "Rs. ")
    norm = norm.replace("|", "/").replace("\\", "/")

    norm = re.sub(
        r"(\d+(?:\.\d+)?)\s*(kg|kilograms?|grams?|gm|gms|g|ml|millilitres?|ltr|litres?|l|units?|pieces?|cm|m)\b",
        r"\1 \2",
        norm,
        flags=re.IGNORECASE,
    )
    norm = re.sub(r"(Rs\.?|INR|##|#)\s*(\d+)", r"\1 \2", norm, flags=re.IGNORECASE)
    return norm


def get_required_font_height_mm(area_sq_cm: float) -> float:
    """Rule 7, Table II minimum numeral height thresholds."""
    if area_sq_cm <= 50.0:
        return 1.0
    if area_sq_cm <= 100.0:
        return 1.5
    if area_sq_cm <= 500.0:
        return 2.5
    if area_sq_cm <= 2500.0:
        return 4.0
    return 6.0


def measure_actual_font_height_mm(
    ocr_data: List[Dict[str, Any]], package_area: float, orig_w: int, orig_h: int
) -> float:
    """Calculates actual median numeral height in millimetres from bounding box geometry."""
    numeral_heights_px = []
    for item in ocr_data:
        text = str(item.get("text", ""))
        bbox = item.get("bbox", [])
        if re.search(r"[0-9]", text) and len(bbox) == 4:
            try:
                h_px = float(((bbox[3][1] - bbox[0][1]) + (bbox[2][1] - bbox[1][1])) / 2.0)
                if h_px > 4.0:
                    numeral_heights_px.append(h_px)
            except Exception:
                continue

    if not numeral_heights_px or orig_w <= 0 or orig_h <= 0:
        return 2.5

    total_area_sq_mm = float(package_area) * 100.0
    total_pixels = float(orig_w * orig_h)
    mm_per_pixel = math.sqrt(total_area_sq_mm / total_pixels)
    median_px = float(np.median(numeral_heights_px))
    return float(round(median_px * mm_per_pixel, 2))


def check_mrp(raw_lines: List[str], norm_text: str) -> Dict[str, Any]:
    """1. Maximum Retail Price (MRP) Check - Rule 6(1)(e)."""
    result: Dict[str, Any] = {
        "key": "mrp",
        "rule_ref": "Rule 6(1)(e)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "MRP_MISSING",
        "explanation": "Maximum Retail Price is missing or illegible on the packaging.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(e)",
        "penalty_clause": "Section 36(3), Legal Metrology Act, 2009 (Fine up to ₹25,000 for 1st offense)",
    }

    full_str = f"{' '.join(raw_lines)} {norm_text}"

    tax_phrases_pattern = re.compile(
        r"(?:"
        r"(?:incl[a-z0-9\.,]*|inclusive|inclus[il1]ve|incius[il1]ve|indusive|including|incld|incldg|inc[\.,]?)\s*"
        r"[\(\[\{/:\-]*\s*"
        r"(?:of\s*)?(?:all\s*)?(?:applicable\s*|local\s*|govt\s*)?(?:taxes|tax|lax[a-z]*|taxcs|tazes|1axes|gst|duties|vat|charges?|chg)"
        r"|"
        r"of\s+(?:all\s+)?(?:applicable\s*|local\s*|govt\s*)?(?:taxes|tax|lax[a-z]*|taxcs|tazes|1axes|gst|duties|vat|charges?|chg)"
        r"|"
        r"all\s*(?:applicable\s*|local\s*)?(?:taxes|tax|lax[a-z]*|taxcs|tazes|charges?)\s*(?:included|inclusive|inclus[il1]ve|incl[\.,]?)"
        r"|"
        r"(?:taxes|tax|lax[a-z]*|taxcs|tazes|charges?)\s*(?:included|inclusive|inclus[il1]ve|incl[\.,]?)"
        r"|"
        r"incl[\.,]?\s*(?:all\s*)?(?:taxes|tax|gst|charges?)"
        r")",
        re.IGNORECASE,
    )
    direct_phrase_match = bool(tax_phrases_pattern.search(full_str))

    has_inclusive_token = bool(
        re.search(
            r"\b(?:inclusive|inclus[il1]ve|incius[il1]ve|indusive|including|incld|incldg|incl[\.,]?)\b",
            full_str,
            re.IGNORECASE,
        )
    )
    has_tax_token = bool(
        re.search(
            r"\b(?:taxes|tax|taxcs|tazes|laxcs|laxes|gst|duties|charges?)\b",
            full_str,
            re.IGNORECASE,
        )
    )
    decoupled_match = has_inclusive_token and has_tax_token
    has_tax = direct_phrase_match or decoupled_match

    mrp_header = r"(?:m\.?r\.?p\.?|max(?:imum)?\.?\s*ret[ai]{2}l(?:\s*price)?|retail\s*price|price)"
    not_per_unit = r"(?![\s:.\-\/]*(?:per|\/)\s*(?:g|gm|kg|ml|l|ltr|meter|cm|unit))\b"

    p1 = re.search(
        mrp_header + r"[\s:.\-\/]*(?:rs\.?|inr|₹)?[\s:.\-\/]*([0-9]+(?:\.[0-9]{1,2})?)" + not_per_unit,
        full_str,
        re.IGNORECASE,
    )
    p2 = re.search(
        r"(?:##|#)[\s:.\-\/]*(?:rs\.?|inr|₹)?[\s:.\-\/]*([0-9]+(?:\.[0-9]{1,2})?)" + not_per_unit,
        full_str,
        re.IGNORECASE,
    )
    p3 = re.search(
        r"\b([1-9][0-9]{0,4}(?:\.[0-9]{1,2})?)\s*\(\s*(?:[A-Za-z<Δ^]|₹|rs)?\s*(?:[0-9]+(?:\.[0-9]{1,2})?)\s*\)",
        full_str,
        re.IGNORECASE,
    )
    p4 = re.search(
        mrp_header + r"[^\d\n\r]{0,80}?(?:rs\.?|inr|₹)?[\s:.\-\/]*([0-9]+(?:\.[0-9]{1,2})?)" + not_per_unit,
        full_str,
        re.IGNORECASE,
    )
    p5 = re.search(
        r"(?:rs\.?|inr|₹)[\s:.\-\/]*([0-9]+(?:\.[0-9]{1,2})?)" + not_per_unit,
        full_str,
        re.IGNORECASE,
    )

    mrp_val = None
    for match in (p1, p2, p3, p4, p5):
        if match and float(match.group(1)) > 0:
            mrp_val = match.group(1)
            break

    if mrp_val:
        result["detected_value"] = f"₹ {mrp_val}"
        if has_tax:
            result["status"] = "PASS"
            result["error_code"] = None
            result["explanation"] = (
                f"MRP declared as ₹ {mrp_val} with statutory 'inclusive of all taxes' declaration under Rule 6(1)(e)."
            )
        else:
            result["status"] = "FAIL"
            result["error_code"] = "MRP_NO_TAX_DECLARATION"
            result["explanation"] = (
                f"MRP declared as ₹ {mrp_val} but mandatory statutory phrase 'inclusive of all taxes' is missing."
            )
    else:
        result["status"] = "FAIL"
        result["error_code"] = "MRP_MISSING"
        result["explanation"] = "No legible Maximum Retail Price (MRP) was detected on the packaging."

    return result


def check_net_quantity(raw_lines: List[str], norm_text: str) -> Dict[str, Any]:
    """2. Net Quantity & Standard Metric Units - Rule 6(1)(c)."""
    result: Dict[str, Any] = {
        "key": "net_qty",
        "rule_ref": "Rule 6(1)(c)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "NET_QTY_MISSING",
        "explanation": "Net Quantity declaration is missing on packaging.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(c)",
        "penalty_clause": "Section 29 & 36, Legal Metrology Act, 2009 (Penalty for non-standard metric units)",
    }

    clean_text = re.sub(
        r"(?:per|serving\s*size|servings|total\s*fat|fat|cholesterol|carbohydrates?|protein|minerals?|energy)[\s:;._-]*[0-9]+(?:\.[0-9]+)?\s*(?:g|gm|grams|mg|kcal|cal|kj)\b",
        "",
        norm_text,
        flags=re.IGNORECASE,
    )
    clean_text = re.sub(
        r"(?:boil|cook|prepare|add|mix|water|cup|cups)[\s:0-9]*(?:ml|l|litres?|grams|g|gm)\b",
        "",
        clean_text,
        flags=re.IGNORECASE,
    )

    dual_oil = re.search(
        r"([0-9]+(?:\.[0-9]+)?)\s*(?:l|litre|ltr)\s*(?:\/|\()\s*([0-9]+(?:\.[0-9]+)?)\s*(?:g|gm|grams)",
        clean_text,
        re.IGNORECASE,
    )
    promo = re.search(
        r"([0-9]+(?:\.[0-9]+)?)\s*(?:g|gm|kg|ml|l)\s*\+\s*([0-9]+(?:\.[0-9]+)?)\s*(?:g|gm|kg|ml|l)\s*extra",
        clean_text,
        re.IGNORECASE,
    )
    compound = re.search(
        r"([0-9]+(?:\.[0-9]+)?)\s*(g|kg|ml|l)\s*\(\s*([0-9]+(?:\.[0-9]+)?)\s*(?:g|kg|ml|l)\s*\+\s*[0-9]+",
        clean_text,
        re.IGNORECASE,
    )
    symbolic = re.search(
        r"(?:@@|@)\s*([0-9]+(?:\.[0-9]+)?)\s*(kg|g|gm|grams|ml|l|ltr|litres|n|u|units?|pieces?)\b",
        clean_text,
        re.IGNORECASE,
    )
    std = re.search(
        r"(?:net\s*(?:wt\.?|weight|qty\.?|quantity|content|mass|volume)|volume|vol\.?)[\s:.]*([0-9]+(?:\.[0-9]+)?)\s*(kg|g|gm|grams|ml|l|litre|ltr|litres|m|meter|cm|units?|n|u)?\b",
        clean_text,
        re.IGNORECASE,
    )
    unit_alone = re.search(
        r"(?:net\s*(?:wt\.?|weight|qty\.?|quantity|content|mass|volume)|volume|vol\.?)[\s:.]*(kg|g|gm|grams|ml|l|litre|ltr|litres|units?|n|u)\b",
        clean_text,
        re.IGNORECASE,
    )
    dim = re.search(
        r"([0-9]+(?:\.[0-9]+)?)\s*(?:m|meter|cm)\s*(?:x|\*)\s*([0-9]+(?:\.[0-9]+)?)\s*(?:m|meter|cm)",
        clean_text,
        re.IGNORECASE,
    )
    loose = re.search(
        r"\b([0-9]+(?:\.[0-9]+)?)\s*(kg|kilograms?|g|gm|grams|ml|l|litres?|ltr)\b",
        clean_text,
        re.IGNORECASE,
    )

    val = None
    unit = ""
    parsed_kg = 0.0
    net_grams = 0.0

    if promo:
        base_v = float(promo.group(1))
        extra_v = float(promo.group(2))
        tot_v = base_v + extra_v
        result["status"] = "PASS"
        result["detected_value"] = f"{tot_v:.0f} g ({base_v:.0f} g + {extra_v:.0f} g EXTRA)"
        result["error_code"] = None
        result["explanation"] = "Promotional composite net weight declared in standard metric units."
        parsed_kg = tot_v / 1000.0
        net_grams = tot_v
    elif dual_oil:
        result["status"] = "PASS"
        result["detected_value"] = f"{dual_oil.group(1)} L / {dual_oil.group(2)} g (Dual Statement)"
        result["error_code"] = None
        result["explanation"] = "Dual volume and weight declared in standard metric units."
        parsed_kg = float(dual_oil.group(1))
        net_grams = float(dual_oil.group(2))
    elif compound:
        result["status"] = "PASS"
        result["detected_value"] = f"{compound.group(1)} {compound.group(2)} (Promotional Composite Pack)"
        result["error_code"] = None
        result["explanation"] = "Promotional composite net weight declared in standard units."
        val = float(compound.group(1))
        unit = compound.group(2).lower()
        base_v = float(compound.group(3))
        net_grams = base_v if unit in ["g", "gm"] else base_v * 1000.0
        parsed_kg = val if unit == "kg" else val / 1000.0
    elif symbolic:
        val = float(symbolic.group(1))
        unit = symbolic.group(2).lower()
        result["detected_value"] = f"{val} {unit}"
    elif std:
        val = float(std.group(1))
        unit = (std.group(2) or "g").lower()
        result["detected_value"] = f"{val:g} {unit}"
    elif unit_alone:
        val = 1.0
        unit = unit_alone.group(1).lower()
        result["detected_value"] = f"{val:.0f} {unit}"
    elif dim:
        result["status"] = "PASS"
        result["detected_value"] = dim.group(0)
        result["error_code"] = None
        result["explanation"] = "Dimensions declared in standard SI metric units (meters/cm)."
    elif loose:
        val = float(loose.group(1))
        unit = loose.group(2).lower()
        result["detected_value"] = f"{val} {unit}"

    if val is not None and result["status"] != "PASS":
        if unit in ["kg", "kilogram", "kilograms"]:
            parsed_kg = val
            net_grams = val * 1000.0
        elif unit in ["g", "gm", "grams"]:
            parsed_kg = val / 1000.0
            net_grams = val
        elif unit in ["l", "litre", "litres", "ltr"]:
            parsed_kg = val
            net_grams = val * 1000.0
        elif unit in ["ml", "millilitres"]:
            parsed_kg = val / 1000.0
            net_grams = val

        if unit in ["gm", "grams", "gms"]:
            result["status"] = "FAIL"
            result["error_code"] = "NON_SI_UNIT_GM"
            result["explanation"] = f"Non-standard symbol '{unit}' used. Rule 6(1)(c) strictly mandates standard SI unit 'g'."
        elif unit in ["ltr", "litres"]:
            result["status"] = "FAIL"
            result["error_code"] = "NON_SI_UNIT_LTR"
            result["explanation"] = f"Non-standard symbol '{unit}' used. Rule 6(1)(c) strictly mandates standard SI unit 'l' or 'L'."
        else:
            result["status"] = "PASS"
            result["error_code"] = None
            result["explanation"] = f"Net quantity declared in valid standard SI metric unit '{unit}'."

    result["parsed_kg"] = parsed_kg
    result["net_grams"] = net_grams
    return result


def check_manufacturer_details(raw_lines: List[str], norm_text: str) -> Dict[str, Any]:
    """3. Manufacturer / Packer / Importer Identity - Rule 6(1)(a)."""
    result: Dict[str, Any] = {
        "key": "manufacturer",
        "rule_ref": "Rule 6(1)(a)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "MANUFACTURER_MISSING",
        "explanation": "Manufacturer, packer, or importer identity is not clearly declared on the Principal Display Panel.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(a)",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }

    full_str = f"{' '.join(raw_lines)} {norm_text}"
    corp_match = re.search(
        r"([A-Za-z0-9\s]+(?:Pvt\.?\s*Ltd|Limited|Labs|Industries|Foods|Enterprises|Beverages|India|Holdings|Consumer Products))",
        full_str,
        re.IGNORECASE,
    )
    mfg_clause = re.search(
        r"(?:manufactured|packed|marketed|imported|bottled)\s*(?:by|for)[\s:.]*([^\n\r,]+)",
        full_str,
        re.IGNORECASE,
    )
    fssai_entity = re.search(
        r"(?:fssai|lic[a-z]*)[^\d]{0,30}(\d{14})", full_str, re.IGNORECASE
    ) or re.search(r"\b([12]\d{13})\b", full_str)

    if corp_match:
        result["status"] = "PASS"
        result["detected_value"] = str(corp_match.group(1)).strip()[:55]
        result["error_code"] = None
        result["explanation"] = f"Manufacturer/Corporate entity declared: {result['detected_value']}"
    elif mfg_clause:
        result["status"] = "PASS"
        result["detected_value"] = str(mfg_clause.group(1)).strip()[:55]
        result["error_code"] = None
        result["explanation"] = f"Manufacturing/Marketing entity declared: {result['detected_value']}"
    elif fssai_entity:
        result["status"] = "PASS"
        result["detected_value"] = f"Registered Entity (FSSAI Lic: {fssai_entity.group(1)})"
        result["error_code"] = None
        result["explanation"] = "Manufacturer identified through statutory licensing records."
    else:
        result["status"] = "FAIL"
        result["error_code"] = "MANUFACTURER_MISSING"

    return result


def check_address(
    raw_lines: List[str],
    norm_text: str,
    detected_symbols: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """4. Complete Geographical Address Check - Rule 6(1)(a)."""
    result: Dict[str, Any] = {
        "key": "address",
        "rule_ref": "Rule 6(1)(a)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "MANUFACTURER_ADDRESS_MISSING",
        "explanation": "Complete geographical address of the manufacturer/packer is missing.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(a)",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }

    full_str = f"{' '.join(raw_lines)} {norm_text}"
    pin_match = re.search(r"\b([1-9][0-9]{5})\b", full_str)
    addr_match = re.search(
        r"(?:at|plot\s*no|phase|sector|road|industrial\s*area|village|dist|mumbai|delhi|bengaluru|hyderabad|chennai|kolkata|pune|ahmedabad|gujarat|maharashtra|karnataka|haryana|up|tamil\s*nadu)",
        full_str,
        re.IGNORECASE,
    )
    qr_address_match = re.search(
        r"(?:scan\s*(?:the\s*)?qr(?:\s*code)?|qr\s*code\s*(?:for|to|please)|brand\s*owner'?s?\s*address.*qr|scan\s*qr|address[^\n\r]{0,30}please\s*scan)",
        full_str,
        re.IGNORECASE,
    )

    has_qr_symbol = any(
        s.get("type") == "QR_CODE" for s in (detected_symbols or [])
    )

    if pin_match and addr_match:
        result["status"] = "PASS"
        result["detected_value"] = f"Geographical Address with PIN {pin_match.group(1)} declared"
        result["error_code"] = None
        result["explanation"] = "Complete geographical address with postal pin code verified."
    elif qr_address_match or has_qr_symbol:
        result["status"] = "PASS"
        result["detected_value"] = "Digital QR Code Address Declaration (Rule 6(1))"
        result["error_code"] = None
        result["explanation"] = (
            "Brand owner and manufacturing unit addresses declared digitally via statutory QR Code under Legal Metrology Rule 6(1) / GSR 779(E)."
        )
    elif pin_match or addr_match:
        result["status"] = "REVIEW"
        val = f"PIN {pin_match.group(1)}" if pin_match else "Partial Address Elements Detected"
        result["detected_value"] = val
        result["error_code"] = "ADDRESS_PARTIAL"
        result["explanation"] = "Partial address found. Physical verification of complete premises recommended."
    else:
        result["status"] = "FAIL"
        result["error_code"] = "MANUFACTURER_ADDRESS_MISSING"

    return result


def check_consumer_care(
    raw_lines: List[str],
    norm_text: str,
    detected_symbols: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """5. Consumer Grievance Contact Details - Rule 6(1)(n)."""
    result: Dict[str, Any] = {
        "key": "consumer_care",
        "rule_ref": "Rule 6(1)(n)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "CONSUMER_CARE_MISSING",
        "explanation": "No consumer care helpline, telephone, or grievance email address declared.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(n)",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }

    full_str = f"{' '.join(raw_lines)} {norm_text}"
    toll_free = re.search(r"(?:1800[\s-]?[0-9]{3}[\s-]?[0-9]{3,4})", full_str)
    phone_match = re.search(r"(?:(?:\+91[\-\s]?)?[6789]\d{9}|\b0\d{2,4}[-\s]?\d{6,8}\b)", full_str)
    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", full_str)
    care_clause = re.search(
        r"(?:consumer|customer|consurier|consumr|customr)\s*care(?:\s*cell|no|executive|helpline)?",
        full_str,
        re.IGNORECASE,
    )

    contacts = []
    if toll_free:
        contacts.append(toll_free.group(0))
    if email_match:
        contacts.append(email_match.group(0))
    if phone_match and not toll_free:
        contacts.append(phone_match.group(0))

    web_match = re.search(
        r"(?:https?:\/\/|www\.)?[\w\.-]+\.(?:itcportal|com|in|org|net|co\.in)\b",
        full_str,
        re.IGNORECASE,
    )
    qr_care_match = re.search(
        r"(?:scan\s*(?:the\s*)?qr(?:\s*code)?|qr\s*code|please\s*scan|store\s*locator|brand\s*owner'?s?\s*address)",
        full_str,
        re.IGNORECASE,
    )
    has_qr_symbol = any(
        s.get("type") == "QR_CODE" for s in (detected_symbols or [])
    )

    if contacts:
        result["status"] = "PASS"
        result["detected_value"] = ", ".join(contacts)
        result["error_code"] = None
        result["explanation"] = f"Statutory consumer grievance contact declared: {result['detected_value']}."
    elif care_clause:
        result["status"] = "PASS"
        result["detected_value"] = "Consumer Care Cell Declared"
        result["error_code"] = None
        result["explanation"] = "Dedicated consumer care cell reference declared on label."
    elif has_qr_symbol or qr_care_match or web_match:
        result["status"] = "PASS"
        val = (
            web_match.group(0)
            if web_match
            else ("Statutory E-Label QR Code (Rule 6(1))" if has_qr_symbol else "Digital Redressal Portal")
        )
        result["detected_value"] = f"Digital Redressal Portal: {val}"
        result["error_code"] = None
        result["explanation"] = (
            "Consumer grievance redressal and brand owner details provided via statutory digital portal / QR Code under Rule 6(1) / GSR 779(E)."
        )
    else:
        result["status"] = "FAIL"
        result["error_code"] = "CONSUMER_CARE_MISSING"

    return result


def check_date_declarations(raw_lines: List[str], norm_text: str) -> Dict[str, Any]:
    """6. Month & Year of Manufacture/Packing/Import - Rule 6(1)(d)."""
    result: Dict[str, Any] = {
        "key": "mfg_date",
        "rule_ref": "Rule 6(1)(d)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "MFG_DATE_MISSING",
        "explanation": "Month and year of manufacture, packing, or import is not declared.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(d)",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }

    month_names = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
    single_alpha_date = rf"[0-3oO]?[0-9][\s\.\/\-]*{month_names}[a-z]*[\s\.\/\-]*(?:20)?[123][0-9]"
    dual_alpha_date = rf"{single_alpha_date}(?:[\s\.\/\-]+{single_alpha_date})?"
    date_prefix = r"(?:pkd[\s\.\/]*(?:and\s*|\/\s*|&)?use\s*by|mfg[\s\.\/]*(?:and\s*|\/\s*|&)?(?:exp|use\s*by)|pkd|packed(?:\s*on)?|mfg|mfd|date|use\s*by|best\s*before|exp(?:iry)?)"

    compact_alpha = re.search(date_prefix + r"[\s:.\/]*(" + dual_alpha_date + r")", norm_text, re.IGNORECASE)
    standalone_alpha = re.search(r"\b(" + dual_alpha_date + r")\b", norm_text, re.IGNORECASE)
    sym_date = re.search(r"(?:@)\s*([0-1]?[0-9][\/\-\.](?:20)?[0-9]{2})", norm_text)
    std_date = re.search(
        r"(?:pkd|packed(?:\s*on)?|mfg|mfd|date|use\s*by|best\s*before|exp(?:iry)?)[\s:.\/]*([0-3]?[0-9][\/\-\.][0-1]?[0-9][\/\-\.](?:20)?[0-9]{2}|[0-1]?[0-9][\/\-\.](?:20)?[0-9]{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s\.\,\-\/]*(?:20)?[0-9]{2})",
        norm_text,
        re.IGNORECASE,
    )
    duration = re.search(
        r"(?:best\s*before|use\s*within)[\s:]*([0-9]+\s*(?:months|days|weeks|years))",
        norm_text,
        re.IGNORECASE,
    )
    slash_date = re.search(r"\b([0-1]?[0-9][\/\-](?:20)?[123][0-9])\b", norm_text)

    if compact_alpha:
        raw_d = compact_alpha.group(1).strip()
        clean_d = re.sub(r"\b[oO](\d)", r"0\1", raw_d).upper()
        result["status"] = "PASS"
        result["detected_value"] = f"Date: {clean_d}"
        result["error_code"] = None
        result["explanation"] = f"Statutory date of packing & consumption timeline verified: {clean_d} (Rule 6(1)(d))."
    elif standalone_alpha:
        raw_d = standalone_alpha.group(1).strip()
        clean_d = re.sub(r"\b[oO](\d)", r"0\1", raw_d).upper()
        result["status"] = "PASS"
        result["detected_value"] = f"Date: {clean_d}"
        result["error_code"] = None
        result["explanation"] = f"Statutory date of packing & consumption timeline verified: {clean_d} (Rule 6(1)(d))."
    elif sym_date:
        result["status"] = "PASS"
        result["detected_value"] = f"Date: {sym_date.group(1)} (Dot-Matrix Inkjet Stamp)"
        result["error_code"] = None
        result["explanation"] = f"Packing date identified from inkjet stamp: {sym_date.group(1)}."
    elif std_date:
        result["status"] = "PASS"
        result["detected_value"] = str(std_date.group(0)).strip()
        result["error_code"] = None
        result["explanation"] = f"Statutory date declaration verified: {result['detected_value']}."
    elif duration:
        result["status"] = "PASS"
        result["detected_value"] = str(duration.group(0)).strip()
        result["error_code"] = None
        result["explanation"] = f"Perishable consumption timeline declared: {result['detected_value']}."
    elif slash_date:
        result["status"] = "PASS"
        result["detected_value"] = f"Date: {slash_date.group(1)}"
        result["error_code"] = None
        result["explanation"] = f"Month and year declared: {slash_date.group(1)}."
    else:
        result["status"] = "FAIL"
        result["error_code"] = "MFG_DATE_MISSING"

    return result


def check_country_of_origin(
    raw_lines: List[str], norm_text: str, category: str
) -> Dict[str, Any]:
    """7. Country of Origin Check - Rule 6(1)(m)."""
    cat_upper = str(category or "FOOD").upper()
    is_electronics = cat_upper == "ELECTRONICS"

    result: Dict[str, Any] = {
        "key": "country_of_origin",
        "rule_ref": "Rule 6(1)(m)",
        "status": "EXEMPT",
        "detected_value": "Exempt for indigenous domestic commodities",
        "error_code": None,
        "explanation": "Country of origin declaration is optional for domestic indigenous groceries/cosmetics under Rule 6(1)(m).",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(1)(m)",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }

    full_str = f"{' '.join(raw_lines)} {norm_text}"
    origin_match = re.search(
        r"(?:country\s*of\s*origin|made\s*in|manufactured\s*in|imported\s*from)[\s:]*([A-Za-z\s]+)",
        full_str,
        re.IGNORECASE,
    )

    if origin_match and not re.search(
        r"\b(?:not\s*declared|unknown|none|n\/?a)\b", origin_match.group(1), re.IGNORECASE
    ):
        country_name = str(origin_match.group(1)).strip().split("\n")[0][:30]
        result["status"] = "PASS"
        result["detected_value"] = f"Origin: {country_name}"
        result["error_code"] = None
        result["explanation"] = f"Country of origin declared as {country_name}."
    elif is_electronics:
        result["status"] = "FAIL"
        result["detected_value"] = "Not Declared on Packaging"
        result["error_code"] = "COUNTRY_OF_ORIGIN_MISSING"
        result["explanation"] = (
            "Country of Origin is strictly mandatory for electronics & imported items under Rule 6(1)(m)."
        )

    return result


def check_usp_and_rule_6_11(
    raw_lines: List[str],
    norm_text: str,
    mrp_float: float,
    net_grams: float,
    parsed_kg: float,
) -> Dict[str, Any]:
    """8. Unit Sale Price (USP) & Rule 6(11) Second Proviso Exemption."""
    result: Dict[str, Any] = {
        "key": "usp",
        "rule_ref": "Rule 6(11)",
        "status": "FAIL",
        "detected_value": None,
        "error_code": "USP_NOT_DECLARED",
        "explanation": "Unit Sale Price (USP) is missing on the package.",
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 6(11)",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }

    if 0.0 < net_grams <= 10.0:
        result["status"] = "EXEMPT"
        result["detected_value"] = f"Exempt under Rule 26 (Small Package: {net_grams:.1f} g <= 10 g)"
        result["error_code"] = None
        result["explanation"] = (
            "Small packages with net quantity <= 10 g or <= 10 ml are exempt from retail declaration requirements under Rule 26."
        )
        return result

    if math.isclose(parsed_kg, 1.0, rel_tol=0.01) or (
        parsed_kg == 0 and math.isclose(net_grams, 1000.0, rel_tol=0.01)
    ):
        result["status"] = "EXEMPT"
        price_str = f"₹ {mrp_float:.2f}" if mrp_float > 0 else "MRP"
        result["detected_value"] = f"Exempt under Rule 6(11) Second Proviso (1 kg / 1 L Pack: USP = {price_str})"
        result["error_code"] = None
        result["explanation"] = (
            "Second Proviso to Rule 6(11) exempts packages of exactly 1 kg / 1 L from declaring separate USP since MRP equals the Unit Price."
        )
        return result

    usp_detected = None

    math_usp = None
    if mrp_float > 0 and net_grams > 0:
        calc_per_g = mrp_float / net_grams
        calc_per_kg = calc_per_g * 1000.0

        for line in raw_lines:
            tokens = re.findall(r"\b([0-9]+(?:\.[0-9]{1,3})?)\b", line)
            for tok in tokens:
                try:
                    num = float(tok)
                    if math.isclose(num, calc_per_g, rel_tol=0.10) or math.isclose(
                        num, round(calc_per_g, 2), abs_tol=0.03
                    ):
                        math_usp = f"₹ {tok} / g"
                        break
                    elif parsed_kg > 1.0 and math.isclose(num, calc_per_kg, rel_tol=0.05):
                        math_usp = f"₹ {tok} / kg"
                        break
                except Exception:
                    continue
            if math_usp:
                break

    paren_mrp_rate = re.search(
        r"\b[0-9]+(?:\.[0-9]{1,2})?\s*\(\s*(?:rs\.?|₹)?\s*(0\.[0-9]{1,3})\s*\)",
        norm_text,
        re.IGNORECASE,
    )
    has_per_unit = bool(
        re.search(r"(?:rs\.?|₹)?[\s:.]*(?:per|\/)\s*(?:g|gm|kg|ml|l)\b", norm_text, re.IGNORECASE)
    )
    standalone_paren_rate = re.search(
        r"\(\s*(?:rs\.?|₹)?\s*(0\.[0-9]{1,3})\s*\)", norm_text, re.IGNORECASE
    )
    direct_rate = re.search(
        r"(?:(?:u\.?s\.?p\.?|unit\s*(?:sale)?\s*price)[\s:.]*(?:rs\.?|inr|₹)?[\s:.]*([0-9]+(?:\.[0-9]{1,3})?)|(?:rs\.?|inr|₹)[\s:.]*([0-9]+(?:\.[0-9]{1,3})?))[\s:.]*(?:\/|per)\s*(?:g|gm|grams|kg|ml|l|ltr|100g|100ml|piece|unit|n)\b",
        norm_text,
        re.IGNORECASE,
    )
    delta_match = re.search(
        r"Δ\s*(?:rs\.?|₹)?\s*(0\.[0-9]{1,3}|[0-9]+(?:\.[0-9]{1,3})?\s*(?:\/|per)\s*(?:g|gm|kg|ml|l))",
        norm_text,
        re.IGNORECASE,
    )
    dec_match = re.search(r"\b(0\.[0-9]{2,3})\b", norm_text)

    if math_usp:
        usp_detected = math_usp
    elif paren_mrp_rate:
        usp_detected = f"₹ {paren_mrp_rate.group(1)} / g"
    elif direct_rate:
        rate_val = direct_rate.group(1) or direct_rate.group(2)
        if rate_val and float(rate_val) > 0:
            val_f = float(rate_val)
            raw_m = direct_rate.group(0).lower()
            unit_str = (
                "g"
                if "g" in raw_m and "kg" not in raw_m
                else ("ml" if "ml" in raw_m else "kg")
            )
            usp_detected = f"₹ {val_f} / {unit_str}"
    elif standalone_paren_rate and has_per_unit:
        usp_detected = f"₹ {standalone_paren_rate.group(1)} / g"
    elif delta_match:
        usp_detected = f"₹ {delta_match.group(1)} / g (Symbol-Linked Inkjet Declaration)"
    elif has_per_unit and dec_match:
        usp_detected = f"₹ {dec_match.group(1)} / g"

    if usp_detected:
        result["status"] = "PASS"
        result["detected_value"] = str(usp_detected)
        result["error_code"] = None
        result["explanation"] = f"Unit Sale Price correctly declared under Rule 6(11): {usp_detected}."
    else:
        result["status"] = "FAIL"
        result["detected_value"] = "Not declared on packaging"
        result["error_code"] = "USP_NOT_DECLARED"
        result["explanation"] = (
            "Retail package exceeds 10g/10ml and is not 1kg/1L; separate USP declaration in ₹/g or ₹/ml is mandatory under Rule 6(11)."
        )

    return result


def check_font_compliance_table_ii(
    ocr_data: List[Dict[str, Any]], area: float, orig_w: int, orig_h: int
) -> Dict[str, Any]:
    """9. Rule 7, Table II Numeral Height Compliance Check."""
    req_font = float(get_required_font_height_mm(area))
    actual_font = float(measure_actual_font_height_mm(ocr_data, area, orig_w, orig_h))

    if actual_font >= req_font:
        status = "PASS"
        error_code = None
        explanation = f"Numerals conform to Table II minimum ({actual_font:.2f} mm >= {req_font:.1f} mm)."
    elif actual_font >= (req_font * 0.75) or (req_font - actual_font) <= 0.5:
        status = "REVIEW"
        error_code = "FONT_HEIGHT_MARGINAL_REVIEW"
        pct = int((actual_font / req_font) * 100)
        explanation = (
            f"Measured numeral height of {actual_font:.2f} mm is near the Table II statutory threshold of {req_font:.1f} mm "
            f"for surface area {area:.1f} cm² ({pct}% of requirement). Optical pixel estimation from flat 2D images is an "
            f"approximation subject to camera perspective and packaging curvature; manual physical verification with an optical comparator or micrometer is recommended."
        )
    else:
        status = "FAIL"
        error_code = "FONT_HEIGHT_SUB_STATUTORY"
        explanation = (
            f"Numeral height of {actual_font:.2f} mm is significantly below statutory Table II minimum of {req_font:.1f} mm for surface area {area:.1f} cm²."
        )

    return {
        "key": "font_compliance",
        "rule_ref": "Rule 7, Table II",
        "status": status,
        "detected_value": f"Measured: {actual_font:.2f} mm | Min Required: {req_font:.1f} mm (PDP: {area:.1f} cm²)",
        "error_code": error_code,
        "explanation": explanation,
        "statutory_ref": "Legal Metrology (Packaged Commodities) Rules, 2011, Rule 7, Table II",
        "penalty_clause": "Section 36(1), Legal Metrology Act, 2009",
    }


def check_category_statutory_mandates(
    raw_lines: List[str],
    norm_text: str,
    category: str,
    detected_symbols: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """10. Category-Specific Statutory Mandates."""
    cat_upper = str(category or "FOOD").upper()
    full_str = " ".join(raw_lines)

    result: Dict[str, Any] = {
        "key": "category_statutory",
        "rule_ref": f"{cat_upper} Statutory Regulations",
        "status": "PASS",
        "detected_value": "General Statutory Compliance Verified",
        "error_code": None,
        "explanation": "General packaged commodity declarations verified.",
        "statutory_ref": "Category Mandates & PCR 2011",
        "penalty_clause": "Respective Statutory Acts",
    }

    if cat_upper in ["FOOD", "DRINKS"]:
        has_fssai = (
            bool(re.search(r"(?:fssai|lic[a-z]*)[^\d]{0,30}(\d{14})", full_str, re.IGNORECASE))
            or bool(re.search(r"\b([12]\d{13})\b", full_str))
            or any(s.get("type") == "FSSAI_MARK" for s in detected_symbols)
        )
        has_veg = any(
            s.get("type") in ["VEG_SYMBOL", "NON_VEG_SYMBOL"] for s in detected_symbols
        ) or bool(re.search(r"(?:veg|vegetarian|green\s*dot|dietary)", full_str, re.IGNORECASE))

        if has_fssai and has_veg:
            result["status"] = "PASS"
            result["detected_value"] = "FSSAI 14-Digit License & Dietary Mark Verified"
            result["explanation"] = "Both mandatory FSSAI food safety license and Veg/Non-Veg indicators are declared."
        elif has_fssai or has_veg:
            result["status"] = "REVIEW"
            missing = "Dietary Mark" if has_fssai else "FSSAI 14-Digit License"
            result["detected_value"] = f"Partial: {missing} Missing or Ambiguous"
            result["error_code"] = "FOOD_PARTIAL_DECLARATION"
            result["explanation"] = f"Food/Beverage package is missing statutory {missing}."
        else:
            result["status"] = "FAIL"
            result["detected_value"] = "Mandatory FSSAI License & Dietary Symbol Missing"
            result["error_code"] = "FOOD_FSSAI_OR_VEG_MISSING"
            result["explanation"] = (
                "FSSAI Food Safety Regulations and PCR 2011 mandate 14-digit FSSAI number and Veg/Non-Veg symbol on retail food packs."
            )

    elif cat_upper in ["COSMETICS", "SOAP"]:
        has_mfg_lic = bool(
            re.search(r"(?:m\.?\s*lic|cosmetic\s*lic|mfg\s*lic|reg\s*no)", full_str, re.IGNORECASE)
        )
        has_tfm = bool(
            re.search(r"(?:tfm|total\s*fatty\s*matter|grade\s*[123])", full_str, re.IGNORECASE)
        )

        if has_mfg_lic or has_tfm:
            result["status"] = "PASS"
            result["detected_value"] = "TFM / Grade Declared" if has_tfm else "Cosmetic M-Lic Verified"
            result["explanation"] = "Statutory cosmetic manufacturing license or soap TFM grade standard verified."
        else:
            result["status"] = "FAIL"
            result["detected_value"] = "Cosmetic Manufacturing License (M-Lic) Not Stated"
            result["error_code"] = "COSMETIC_LIC_MISSING"
            result["explanation"] = (
                "Drugs and Cosmetics Rules & PCR 2011 mandate cosmetic manufacturing license number on package."
            )

    elif cat_upper == "ELECTRONICS":
        has_bis = bool(re.search(r"(?:bis|isi|r-\d{8}|crs)", full_str, re.IGNORECASE))
        has_origin = bool(
            re.search(
                r"(?:country\s*of\s*origin|made\s*in|imported)[\s:]*(?!not\s*declared|unknown|none)[a-z]+",
                full_str,
                re.IGNORECASE,
            )
        )

        if has_bis and has_origin:
            result["status"] = "PASS"
            result["detected_value"] = "BIS Standard Mark & Country of Origin Declared"
            result["explanation"] = "Electronics statutory safety registration (BIS) and Rule 6(1)(m) origin verified."
        elif has_origin:
            result["status"] = "PASS"
            result["detected_value"] = "Rule 6(1)(m) Country of Origin Declared"
            result["explanation"] = "Statutory country of origin declared under Legal Metrology Rule 6(1)(m)."
        else:
            result["status"] = "FAIL"
            result["detected_value"] = "Missing Country of Origin under Rule 6(1)(m)"
            result["error_code"] = "ELECTRONIC_ORIGIN_MISSING"
            result["explanation"] = (
                "Country of origin is strictly mandatory on all electronic commodities under Rule 6(1)(m)."
            )

    return result


def run_compliance_pipeline(
    raw_lines: List[str],
    ocr_data: List[Dict[str, Any]],
    area: float,
    category: str,
    orig_w: int,
    orig_h: int,
    detected_symbols: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Executes all 10 deterministic statutory validation functions."""
    full_text = " ".join(raw_lines)
    norm_text = normalize_text_spacing(full_text)

    r_mrp = check_mrp(raw_lines, norm_text)
    mrp_float = 0.0
    if r_mrp.get("detected_value"):
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)", r_mrp["detected_value"])
        if m:
            mrp_float = float(m.group(1))

    r_net_qty = check_net_quantity(raw_lines, norm_text)
    parsed_kg = r_net_qty.get("parsed_kg", 0.0)
    net_grams = r_net_qty.get("net_grams", 0.0)

    r_mfg = check_manufacturer_details(raw_lines, norm_text)
    r_addr = check_address(raw_lines, norm_text, detected_symbols)
    r_care = check_consumer_care(raw_lines, norm_text, detected_symbols)
    r_date = check_date_declarations(raw_lines, norm_text)
    r_origin = check_country_of_origin(raw_lines, norm_text, category)
    r_usp = check_usp_and_rule_6_11(raw_lines, norm_text, mrp_float, net_grams, parsed_kg)
    r_font = check_font_compliance_table_ii(ocr_data, area, orig_w, orig_h)
    r_cat = check_category_statutory_mandates(raw_lines, norm_text, category, detected_symbols)

    rules = {
        "mrp": r_mrp,
        "net_qty": r_net_qty,
        "mfg_date": r_date,
        "manufacturer": r_mfg,
        "address": r_addr,
        "consumer_care": r_care,
        "usp": r_usp,
        "country_of_origin": r_origin,
        "font_compliance": r_font,
        "category_statutory": r_cat,
    }

    total_violations = sum(1 for r in rules.values() if r["status"] == "FAIL")
    has_review = any(r["status"] == "REVIEW" for r in rules.values())

    if total_violations == 0:
        compliance_status = "REVIEW" if has_review else "PASS"
        is_compliant = compliance_status == "PASS"
    else:
        compliance_status = "FAIL"
        is_compliant = False

    return {
        "rules": rules,
        "is_compliant": is_compliant,
        "compliance_status": compliance_status,
        "total_violations": total_violations,
    }
