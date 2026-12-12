import os
import sys

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import check_mrp, check_net_quantity, check_consumer_care, check_date_declarations


CASE_39_TEXT = (
    "Jr Premidm Producte in Bpt WELL IELL SREE BELL PREMIUM IDLY RAVVA Cooks WELL TAsTES GoOd "
    "CeNtric_ ALL The Products Are GIENIcALLY MANUFACTURED UNTOUCHED By HAND StrIcT QUALITY CONTROL "
    "Eai license No; 10112004000197| NUTRITiONAL FACTS Serving Per : 100 9 Energy; 355 kcal Total Fat; 0.56 g "
    "Cholesterol:_ 0.0 g Carbohydrates. 83 g Protein . 7.0 g Minerals. 1.8 g INGREDIENTS BOILED RICE "
    "StorE IN AN Airtigh CONTAINER AWAY Quallty Product trom FROM Light AND MURALI MOHANA Moisture To KEEP "
    "Manuractured Packed DNE 0610 200 The CONTENTS Fresh SRee MURALI MOHANA D: No: (Oid 1-54) savaram (QuD "
    "NET WEIGHT: kg Komarlpalem, Blccavole Mandal 555 Andhra Pradbal 5JJ J46. "
    "Max. Retail Price: RS 60.00 of all taxes) RS.0.060 per 9 consurier CARE "
    "Per GRAM Price: 001 For any 135,40 235056,878 BATCH No: 01/08/2026 ao@ To PACKED ON: 21/01/2027 "
    "Best Before: Rice GROUP BOiLeD Limited , 1-90, (Incluslve 70057 425"
)


def test_case39_ocr_noise_resilience():
    raw_lines = CASE_39_TEXT.split(" ")
    norm_text = CASE_39_TEXT

    res_mrp = check_mrp(raw_lines, norm_text)
    assert res_mrp["status"] == "PASS", f"Expected PASS, got {res_mrp['status']}: {res_mrp['explanation']}"
    assert res_mrp["error_code"] is None

    res_net = check_net_quantity(raw_lines, norm_text)
    assert res_net["status"] == "PASS"

    res_care = check_consumer_care(raw_lines, norm_text)
    assert res_care["status"] == "PASS"

    res_date = check_date_declarations(raw_lines, norm_text)
    assert res_date["status"] == "PASS"


if __name__ == "__main__":
    test_case39_ocr_noise_resilience()
    print(">>> ALL TESTS PASSED! Case 39 correctly evaluated as PASS! <<<")
