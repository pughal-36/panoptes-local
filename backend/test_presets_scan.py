import os
import sys
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main
from conftest import make_inspector_headers

PRESET_MOCK_TOKENS = {
    "atta_1kg.jpg": [
        "AASHIRVAAD SHUDDH CHAKKI ATTA",
        "Net Quantity: 1.0 kg",
        "MRP: Rs. 55.00 (Inclusive of all taxes)",
        "Date of Packaging: 08/2026",
        "Manufactured & Packed by: ITC Limited",
        "37, J.L. Nehru Road, Kolkata, West Bengal - 700071",
        "FSSAI License No: 10012031000085",
        "Consumer Care: 1800-425-4444",
    ],
    "biscuit_violation.jpg": [
        "PARLE GLUCOSE CRUNCH BISCUITS",
        "Net Weight: 200 gm",
        "MRP: Rs. 30.00",
        "Date of Manufacture: 07/2026",
        "Manufactured by: Parle Biscuits Pvt Ltd",
        "Vile Parle East, Mumbai - 400057",
        "FSSAI License No: 10013022000552",
        "Customer Helpline: 1800-222-111",
    ],
    "drink_750ml.jpg": [
        "THUMS UP SPARKLING BEVERAGE",
        "Net Volume: 750 ml",
        "MRP: Rs. 40.00 (Inclusive of all taxes)",
        "USP: Rs. 0.05 / ml",
        "Date of Manufacture: 08/2026",
        "Manufactured by: Hindustan Coca-Cola Beverages Pvt Ltd",
        "Bidadi Industrial Area, Bengaluru, Karnataka - 562109",
        "FSSAI License No: 10014043000991",
        "Consumer Care: 1800-208-2653",
    ],
    "soap_125g.jpg": [
        "SANTOOR NATURAL SANDAL SOAP",
        "Net Weight: 125 g",
        "MRP: Rs. 65.00 (Inclusive of all taxes)",
        "USP: Rs. 0.52 / g",
        "Mfg Date: 06/2026",
        "Total Fatty Matter: TFM 76% Grade 1 Soap",
        "Cosmetic Mfg Lic No: M-KTK/28/1998",
        "Manufactured by: Wipro Enterprises Pvt Ltd",
        "Bengaluru, Karnataka - 560035",
        "Consumer Care Cell: 1800-425-1993",
    ],
    "earbuds_violation.jpg": [
        "BOAT AIRDOPES WIRELESS STEREO EARPHONES",
        "Net Quantity: 1 N",
        "MRP: Rs. 1499.00 (Inclusive of all taxes)",
        "Month & Year of Import: 07/2026",
        "Marketed by: Imagine Marketing Limited",
        "Andheri West, Mumbai, Maharashtra - 400053",
        "Consumer Care: 022-69181920",
        "Country of Origin: Not Declared",
        "BIS STANDARD IS 616:2017 R-41001234",
    ],
}


class _PresetMockReader:
    def __init__(self):
        self.current_tokens = []

    def readtext(self, image, **kwargs):
        return [
            ([[30, 80 + i * 40], [520, 80 + i * 40], [520, 112 + i * 40], [30, 112 + i * 40]], tok, 0.95)
            for i, tok in enumerate(self.current_tokens)
        ]


def test_presets_api_end_to_end_mocked_ocr(monkeypatch):
    mock_reader = _PresetMockReader()
    monkeypatch.setattr(main, "init_ocr_engine", lambda: None)
    monkeypatch.setattr(main, "paddle_reader", None)
    monkeypatch.setattr(main, "easyocr_reader", mock_reader)

    expected_cases = [
        ("atta_1kg.jpg", "FOOD", "140.0", "PASS"),
        ("biscuit_violation.jpg", "FOOD", "85.0", "FAIL"),
        ("drink_750ml.jpg", "DRINKS", "110.0", "PASS"),
        ("soap_125g.jpg", "SOAP", "60.0", "PASS"),
        ("earbuds_violation.jpg", "ELECTRONICS", "75.0", "FAIL"),
    ]

    with TestClient(main.app) as client:
        headers = make_inspector_headers()

        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        assert "evidence_standard" in health_res.json()

        presets_res = client.get("/api/presets")
        assert presets_res.status_code == 200
        assert len(presets_res.json()) == 5

        rules_res = client.get("/api/rules")
        assert rules_res.status_code == 200
        assert len(rules_res.json()["rules"]) == 10

        for filename, category, area, expected_status in expected_cases:
            mock_reader.current_tokens = PRESET_MOCK_TOKENS[filename]
            preset_path = os.path.join(BACKEND_DIR, "presets", filename)
            assert os.path.exists(preset_path)

            with open(preset_path, "rb") as f:
                scan_res = client.post(
                    "/api/scan",
                    headers=headers,
                    files={"file": (filename, f, "image/jpeg")},
                    data={
                        "category": category,
                        "surface_area": area,
                        "state": "Maharashtra",
                        "district": "Mumbai City",
                    },
                )

            assert scan_res.status_code == 200, scan_res.text
            data = scan_res.json()
            assert data["compliance_status"] == expected_status, f"{filename}: {data['rules']}"
            assert data["category"] == category
            assert data["area"] == float(area)
            assert data["report_pdf_url"].startswith("/reports/")

            pdf_res = client.get(data["report_pdf_url"], headers=headers)
            assert pdf_res.status_code == 200
            assert pdf_res.headers["content-type"] == "application/pdf"

            detail_res = client.get(f"/api/inspections/{data['inspection_id']}", headers=headers)
            assert detail_res.status_code == 200
            assert detail_res.json()["caseId"] == data["case_id"]

        hist_res = client.get("/api/inspections", headers=headers)
        assert hist_res.status_code == 200
        items = hist_res.json()
        assert len(items) >= 5
        assert all("category" in it and "area" in it for it in items)
