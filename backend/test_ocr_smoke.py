import os
import sys
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main
from app.services import ocr as ocr_service
from conftest import make_citizen_headers


def test_offline_easyocr_smoke_on_tracked_preset():
    model_dir = os.path.join(BACKEND_DIR, "data", "models")
    assert os.path.exists(os.path.join(model_dir, "craft_mlt_25k.pth")), "Offline CRAFT weights missing"
    assert os.path.exists(os.path.join(model_dir, "english_g2.pth")), "Offline EasyOCR recognition weights missing"

    preset_path = os.path.join(BACKEND_DIR, "presets", "atta_1kg.jpg")
    assert os.path.exists(preset_path)

    with TestClient(main.app) as client:
        assert ocr_service.easyocr_reader is not None, "EasyOCR failed to initialize from local weights"
        headers = make_citizen_headers(client)
        with open(preset_path, "rb") as f:
            res = client.post(
                "/api/scan",
                headers=headers,
                files={"file": ("atta_1kg.jpg", f, "image/jpeg")},
                data={
                    "category": "FOOD",
                    "surface_area": "140.0",
                    "state": "West Bengal",
                    "district": "Kolkata",
                },
            )

    assert res.status_code == 200, res.text
    payload = res.json()
    assert len(payload["detections"]) >= 10
    extracted = payload["extracted_text"].lower()
    assert "mrp" in extracted or "55" in extracted
    assert "kg" in extracted
    assert payload["compliance_status"] == "PASS"
