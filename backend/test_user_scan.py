import os
import sys
import cv2
import numpy as np
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main
from conftest import make_inspector_headers


class _FontTierMockReader:
    """Produces consistent bounding boxes of height 10 px on an 800x600 image for Table II testing."""

    def readtext(self, image, **kwargs):
        lines = [
            "TEST FOOD PACK",
            "Net Quantity: 1 kg",
            "MRP: Rs. 50.00 (Inclusive of all taxes)",
            "PKD: 08/2026",
            "Manufactured by: Acme Foods Pvt Ltd",
            "Plot 12, Industrial Area, Pune, Maharashtra - 411001",
            "FSSAI Lic No: 10012031000085",
            "Consumer Care: 1800-111-2222",
            "100% Vegetarian",
        ]
        return [
            ([[20, 20 + i * 30], [420, 20 + i * 30], [420, 30 + i * 30], [20, 30 + i * 30]], line, 0.96)
            for i, line in enumerate(lines)
        ]


def test_surface_area_font_tiers_and_history_lifecycle(monkeypatch):
    monkeypatch.setattr(main, "init_ocr_engine", lambda: None)
    monkeypatch.setattr(main, "paddle_reader", None)
    monkeypatch.setattr(main, "easyocr_reader", _FontTierMockReader())

    canvas_img = np.full((600, 800, 3), 245, dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", canvas_img)
    assert ok

    with TestClient(main.app) as client:
        headers = make_inspector_headers()

        res_95 = client.post(
            "/api/scan",
            headers=headers,
            files={"file": ("test_95.jpg", encoded.tobytes(), "image/jpeg")},
            data={"surface_area": "95.0", "category": "FOOD"},
        )
        assert res_95.status_code == 200
        d95 = res_95.json()
        assert d95["rules"]["font_compliance"]["status"] == "REVIEW"
        assert d95["compliance_status"] == "REVIEW"

        res_120 = client.post(
            "/api/scan",
            headers=headers,
            files={"file": ("test_120.jpg", encoded.tobytes(), "image/jpeg")},
            data={"surface_area": "120.0", "category": "FOOD"},
        )
        assert res_120.status_code == 200
        d120 = res_120.json()
        assert d120["rules"]["font_compliance"]["status"] == "FAIL"
        assert d120["compliance_status"] == "FAIL"

        del_res = client.delete(
            f"/api/inspections/{d120['inspection_id']}",
            headers=headers,
        )
        assert del_res.status_code == 200
        assert del_res.json()["status"] == "success"
