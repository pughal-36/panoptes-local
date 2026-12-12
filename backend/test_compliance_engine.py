import os
import sys
import tempfile
import shutil
import cv2

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import (
    run_compliance_pipeline,
    check_mrp,
    check_net_quantity,
    check_manufacturer_details,
    check_address,
    check_consumer_care,
    check_date_declarations,
    check_country_of_origin,
    check_usp_and_rule_6_11,
    check_font_compliance_table_ii,
    check_category_statutory_mandates,
    generate_forensic_pdf_report,
    compute_sha256,
    detect_symbols,
)


def test_check_mrp_rules():
    mrp_pass = check_mrp([], "MRP: Rs. 55.00 (Inclusive of all taxes)")
    assert mrp_pass["status"] == "PASS", f"Expected PASS, got {mrp_pass}"

    mrp_fail = check_mrp([], "MRP: Rs. 55.00")
    assert mrp_fail["status"] == "FAIL"
    assert mrp_fail["error_code"] == "MRP_NO_TAX_DECLARATION"

    mrp_missing = check_mrp([], "Fresh Organic Flour")
    assert mrp_missing["status"] == "FAIL"
    assert mrp_missing["error_code"] == "MRP_MISSING"


def test_check_net_quantity_rules():
    qty_pass = check_net_quantity([], "Net Quantity: 1 kg")
    assert qty_pass["status"] == "PASS" and qty_pass["parsed_kg"] == 1.0

    qty_fail_gm = check_net_quantity([], "Net Weight: 200 gm")
    assert qty_fail_gm["status"] == "FAIL"
    assert qty_fail_gm["error_code"] == "NON_SI_UNIT_GM"

    qty_fail_ltr = check_net_quantity([], "Net Volume: 1 ltr")
    assert qty_fail_ltr["status"] == "FAIL"
    assert qty_fail_ltr["error_code"] == "NON_SI_UNIT_LTR"


def test_check_usp_and_exemptions():
    usp_exempt = check_usp_and_rule_6_11([], "MRP: Rs. 55", 55.0, 1000.0, 1.0)
    assert usp_exempt["status"] == "EXEMPT"

    usp_small = check_usp_and_rule_6_11([], "MRP: Rs. 5", 5.0, 8.0, 0.008)
    assert usp_small["status"] == "EXEMPT"

    usp_fail = check_usp_and_rule_6_11([], "MRP: Rs. 55", 55.0, 500.0, 0.5)
    assert usp_fail["status"] == "FAIL"

    usp_pass = check_usp_and_rule_6_11([], "USP: Rs. 0.05 / ml", 40.0, 750.0, 0.75)
    assert usp_pass["status"] == "PASS"


def test_check_country_of_origin():
    origin_electronics_fail = check_country_of_origin([], "Wireless Earbuds Made by Imagine", "ELECTRONICS")
    assert origin_electronics_fail["status"] == "FAIL"

    origin_electronics_pass = check_country_of_origin([], "Country of Origin: India", "ELECTRONICS")
    assert origin_electronics_pass["status"] == "PASS"

    origin_food_exempt = check_country_of_origin([], "Aashirvaad Atta ITC", "FOOD")
    assert origin_food_exempt["status"] == "EXEMPT"


def test_symbol_detection_and_pdf_generation(tmp_path):
    preset_img = os.path.join(BACKEND_DIR, "presets", "atta_1kg.jpg")
    img = cv2.imread(preset_img)
    assert img is not None, f"Missing tracked preset: {preset_img}"

    symbols = detect_symbols(img, "Aashirvaad Shuddh Chakki Atta 1 kg FSSAI Lic 10012031000085 Recyclable")
    assert any("Vegetarian" in s["name"] for s in symbols), "Veg symbol should be detected"

    dummy_ocr_data = [{"text": "55.00", "confidence": 0.98, "bbox": [[100, 100], [200, 100], [200, 130], [100, 130]]}]
    pipeline_res = run_compliance_pipeline(
        [
            "AASHIRVAAD SHUDDH CHAKKI ATTA",
            "Net Quantity: 1 kg",
            "MRP: Rs. 55.00 (Inclusive of all taxes)",
            "08/2026",
            "ITC Limited",
            "Kolkata, West Bengal - 700071",
            "1800-425-4444",
            "FSSAI 10012031000085",
        ],
        dummy_ocr_data,
        140.0,
        "FOOD",
        800,
        1000,
        symbols,
    )
    assert pipeline_res["compliance_status"] == "PASS"
    assert pipeline_res["total_violations"] == 0

    pdf_path = str(tmp_path / "Test_Audit_BSA2023.pdf")
    generate_forensic_pdf_report(
        999,
        preset_img,
        pipeline_res,
        pdf_path,
        "TEST_INSPECTOR",
        "West Bengal",
        "Kolkata",
        compute_sha256(b"test_data"),
    )
    assert os.path.exists(pdf_path)
    assert os.path.getsize(pdf_path) > 500


if __name__ == "__main__":
    tmp = tempfile.mkdtemp(prefix="panoptes_compliance_")
    try:
        from pathlib import Path
        test_check_mrp_rules()
        test_check_net_quantity_rules()
        test_check_usp_and_exemptions()
        test_check_country_of_origin()
        test_symbol_detection_and_pdf_generation(Path(tmp))
        print("ALL COMPLIANCE ENGINE TESTS PASSED!")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
