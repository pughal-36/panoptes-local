import os
import sys
import cv2
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main
from conftest import make_citizen_headers


class _RotatedMockReader:
    """Simulates OCR returning sparse garbage at 0 deg and valid SOAP declarations when rotated 270 deg."""

    def readtext(self, image, **kwargs):
        h, w = image.shape[:2]
        if w > h:
            return [
                ([[30, 95], [600, 95], [600, 130], [30, 130]], "SANTOOR NATURAL SANDAL SOAP", 0.96),
                ([[30, 155], [260, 155], [260, 185], [30, 185]], "Net Weight: 125 g", 0.95),
                ([[30, 205], [480, 205], [480, 235], [30, 235]], "MRP: Rs. 65.00 (Inclusive of all taxes)", 0.94),
                ([[30, 255], [260, 255], [260, 285], [30, 285]], "USP: Rs. 0.52 / g", 0.93),
                ([[30, 305], [260, 305], [260, 335], [30, 335]], "Mfg Date: 06/2026", 0.94),
                ([[30, 350], [450, 350], [450, 380], [30, 380]], "Total Fatty Matter: TFM 76% Grade 1", 0.92),
                ([[30, 395], [420, 395], [420, 425], [30, 425]], "Cosmetic Mfg Lic No: M-KTK/28/1998", 0.91),
                ([[30, 440], [460, 440], [460, 470], [30, 470]], "Manufactured by: Wipro Enterprises Pvt Ltd", 0.95),
                ([[30, 485], [620, 485], [620, 515], [30, 515]], "Doddakannelli, Bengaluru, Karnataka - 560035", 0.91),
                ([[30, 530], [520, 530], [520, 560], [30, 560]], "Consumer Care Cell: 1800-425-1993", 0.93),
            ]
        return [([[10, 10], [40, 10], [40, 25], [10, 25]], "x", 0.40)]


def test_rotated_soap_upload_recovers_orientation(monkeypatch):
    soap_preset = os.path.join(BACKEND_DIR, "presets", "soap_125g.jpg")
    img = cv2.imread(soap_preset)
    assert img is not None, f"Missing preset {soap_preset}"

    rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    ok, encoded = cv2.imencode(".jpg", rotated)
    assert ok

    monkeypatch.setattr(main, "init_ocr_engine", lambda: None)
    monkeypatch.setattr(main, "paddle_reader", None)
    monkeypatch.setattr(main, "easyocr_reader", _RotatedMockReader())

    with TestClient(main.app) as client:
        headers = make_citizen_headers(client)
        res = client.post(
            "/api/scan",
            headers=headers,
            files={"file": ("soap_rotated.jpg", encoded.tobytes(), "image/jpeg")},
            data={
                "category": "SOAP",
                "surface_area": "60.0",
                "state": "Karnataka",
                "district": "Bengaluru Urban",
            },
        )

    assert res.status_code == 200
    payload = res.json()
    assert payload["compliance_status"] == "PASS"
    assert payload["total_violations"] == 0
    assert payload["category"] == "SOAP"
    assert payload["area"] == 60.0
    assert payload["rules"]["category_statutory"]["status"] == "PASS"
