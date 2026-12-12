import os
import sys
import cv2
import numpy as np
from PIL import Image, ImageDraw

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import run_compliance_pipeline, detect_symbols


def _build_synthetic_noodle_label(path: str) -> np.ndarray:
    img = Image.new("RGB", (900, 600), color=(255, 252, 240))
    draw = ImageDraw.Draw(img)
    # Draw statutory green veg symbol so detect_symbols finds it visually
    draw.rectangle([780, 40, 824, 84], outline=(0, 130, 0), width=3)
    draw.ellipse([790, 50, 814, 74], fill=(0, 130, 0))
    draw.text((40, 40), "MASALA INSTANT NOODLES 70 g", fill=(20, 20, 20))
    img.save(path, format="JPEG")
    loaded = cv2.imread(path)
    assert loaded is not None
    return loaded


def test_synthetic_food_label_pipeline(tmp_path):
    img_path = str(tmp_path / "synthetic_noodles.jpg")
    img = _build_synthetic_noodle_label(img_path)
    h, w = img.shape[:2]

    raw_lines = [
        "INSTANT NOODLES MASALA",
        "Net Weight: 70 g",
        "MRP: Rs. 15.00 (Inclusive of all taxes)",
        "USP: Rs. 0.21 / g",
        "PKD: 05/2026",
        "Best Before 9 months from packaging",
        "Manufactured by: ITC Limited",
        "37, J.L. Nehru Road, Kolkata, West Bengal - 700071",
        "FSSAI Lic No: 10012031000085",
        "Consumer Care: 1800-425-4444 | care@itc.in",
    ]
    ocr_data = [
        {"text": line, "confidence": 0.94, "bbox": [[40, 40 + i * 35], [500, 40 + i * 35], [500, 68 + i * 35], [40, 68 + i * 35]]}
        for i, line in enumerate(raw_lines)
    ]

    symbols = detect_symbols(img, " ".join(raw_lines))
    assert any(s["type"] == "VEG_SYMBOL" for s in symbols)
    assert any(s["type"] == "FSSAI_MARK" for s in symbols)

    result = run_compliance_pipeline(
        raw_lines=raw_lines,
        ocr_data=ocr_data,
        area=95.0,
        category="FOOD",
        orig_w=w,
        orig_h=h,
        detected_symbols=symbols,
    )

    assert result["compliance_status"] == "PASS"
    assert result["total_violations"] == 0
    assert result["rules"]["mrp"]["status"] == "PASS"
    assert result["rules"]["net_qty"]["status"] == "PASS"
    assert result["rules"]["usp"]["status"] == "PASS"
    assert result["rules"]["category_statutory"]["status"] == "PASS"
