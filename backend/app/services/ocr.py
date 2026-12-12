import re
import threading
from typing import Any, Dict, List, Optional, Tuple

import cv2
import easyocr
import numpy as np

from app.core.config import settings

ocr_engine_name: str = "EasyOCR (CPU Inference, Multi-Orientation)"
easyocr_reader: Optional[easyocr.Reader] = None
paddle_reader: Any = None
_ocr_init_lock = threading.Lock()


def init_ocr_engine() -> Optional[easyocr.Reader]:
    """Initialize the CPU EasyOCR reader once and reuse the singleton instance."""
    global ocr_engine_name, easyocr_reader

    if easyocr_reader is not None:
        return easyocr_reader

    with _ocr_init_lock:
        if easyocr_reader is not None:
            return easyocr_reader

        try:
            settings.model_dir.mkdir(parents=True, exist_ok=True)
            has_local_weights = (
                (settings.model_dir / "craft_mlt_25k.pth").exists()
                and (settings.model_dir / "english_g2.pth").exists()
            )
            reader = easyocr.Reader(
                ["en"],
                gpu=False,
                model_storage_directory=str(settings.model_dir),
                download_enabled=not has_local_weights,
            )
            dummy = np.zeros((80, 240, 3), dtype=np.uint8)
            reader.readtext(dummy, batch_size=4, decoder="greedy")
            easyocr_reader = reader
            ocr_engine_name = "EasyOCR (CPU Inference, Multi-Orientation)"
        except Exception as exc:
            print(f"[BOOT ERROR] Failed to pre-warm EasyOCR on CPU: {exc}")

    return easyocr_reader


def _score_lines(lines: List[str]) -> Tuple[int, int]:
    keywords = r"\b(mrp|rs|tax|taxes|net|wt|weight|qty|quantity|mfg|pkd|date|lot|care|call|email|toll|free|ltd|limited|pvt|corp|labs|india|made|for|packed|by|reg|bar|g|kg|ml|l)\b"
    kw = sum(len(re.findall(keywords, line, re.IGNORECASE)) for line in lines)
    vw = sum(1 for line in lines if len(line.strip()) >= 3)
    avg = sum(len(line.strip()) for line in lines) / max(len(lines), 1)
    return kw * 10 + vw * 2 + int(avg), kw


def run_ocr_pipeline(
    img: np.ndarray,
    active_easyocr: Optional[Any] = None,
    active_paddle: Optional[Any] = None,
) -> Tuple[List[str], List[Dict[str, Any]], np.ndarray]:
    """Runs OCR with multi-orientation fallback and returns lines, detections, and oriented image."""
    raw_lines: List[str] = []
    ocr_data: List[Dict[str, Any]] = []

    p_reader = active_paddle if active_paddle is not None else paddle_reader
    e_reader = active_easyocr if active_easyocr is not None else easyocr_reader

    if p_reader is not None:
        try:
            p_results = p_reader.ocr(img, cls=True)
            if p_results and len(p_results) > 0 and p_results[0]:
                for line in p_results[0]:
                    bbox = [[int(p[0]), int(p[1])] for p in line[0]]
                    txt = str(line[1][0]).strip()
                    conf = float(line[1][1])
                    if txt:
                        raw_lines.append(txt)
                        ocr_data.append({"text": txt, "confidence": conf, "bbox": bbox})
        except Exception as exc:
            print(f"[WARN] PaddleOCR inference error, falling back to EasyOCR: {exc}")

    best_lines = raw_lines
    best_ocr_data = ocr_data
    best_img = img

    if e_reader is not None:
        ocr_0 = e_reader.readtext(img, decoder="greedy", batch_size=4)
        lines_0 = [str(t).strip() for (_, t, c) in ocr_0 if str(t).strip() and float(c) > 0.15]
        score_0, kw_0 = _score_lines(lines_0)
        best_score = score_0
        best_lines = lines_0
        best_ocr_data = [
            {
                "text": str(t).strip(),
                "confidence": float(c),
                "bbox": [[int(p[0]), int(p[1])] for p in bbox],
            }
            for (bbox, t, c) in ocr_0
            if str(t).strip()
        ]

        if kw_0 < 5 or score_0 < 60:
            img_270 = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
            ocr_270 = e_reader.readtext(img_270, decoder="greedy", batch_size=4)
            lines_270 = [
                str(t).strip() for (_, t, c) in ocr_270 if str(t).strip() and float(c) > 0.15
            ]
            score_270, kw_270 = _score_lines(lines_270)

            if score_270 > best_score:
                best_score = score_270
                best_lines = lines_270
                best_img = img_270
                best_ocr_data = [
                    {
                        "text": str(t).strip(),
                        "confidence": float(c),
                        "bbox": [[int(p[0]), int(p[1])] for p in bbox],
                    }
                    for (bbox, t, c) in ocr_270
                    if str(t).strip()
                ]

            if kw_270 < 4:
                img_90 = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
                ocr_90 = e_reader.readtext(img_90, decoder="greedy", batch_size=4)
                lines_90 = [
                    str(t).strip() for (_, t, c) in ocr_90 if str(t).strip() and float(c) > 0.15
                ]
                score_90, _ = _score_lines(lines_90)
                if score_90 > best_score:
                    best_lines = lines_90
                    best_img = img_90
                    best_ocr_data = [
                        {
                            "text": str(t).strip(),
                            "confidence": float(c),
                            "bbox": [[int(p[0]), int(p[1])] for p in bbox],
                        }
                        for (bbox, t, c) in ocr_90
                        if str(t).strip()
                    ]

    return best_lines, best_ocr_data, best_img


def detect_symbols(img_bgr: np.ndarray, full_text: str) -> List[Dict[str, Any]]:
    """Detects packaging symbols and regulatory marks."""
    symbols: List[Dict[str, Any]] = []
    h, w = img_bgr.shape[:2]

    try:
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)

        lower_green = np.array([35, 60, 60])
        upper_green = np.array([85, 255, 255])
        green_mask = cv2.inRange(hsv, lower_green, upper_green)
        green_contours, _ = cv2.findContours(
            green_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        has_veg_contour = False
        for cnt in green_contours:
            area = cv2.contourArea(cnt)
            if 100 < area < (h * w * 0.08):
                x, y, cw, ch = cv2.boundingRect(cnt)
                aspect = float(cw) / max(ch, 1)
                if 0.75 <= aspect <= 1.35:
                    symbols.append(
                        {
                            "name": "Vegetarian Mark (Green Dot/Square)",
                            "type": "VEG_SYMBOL",
                            "status": "PASS",
                            "confidence": 0.92,
                            "bbox": [[x, y], [x + cw, y], [x + cw, y + ch], [x, y + ch]],
                        }
                    )
                    has_veg_contour = True
                    break

        if not has_veg_contour and re.search(
            r"\b(veg|vegetarian|100%\s*veg|green\s*dot)\b", full_text, re.IGNORECASE
        ):
            symbols.append(
                {
                    "name": "Vegetarian Declaration",
                    "type": "VEG_SYMBOL",
                    "status": "PASS",
                    "confidence": 0.88,
                    "bbox": [[10, 10], [100, 10], [100, 50], [10, 50]],
                }
            )

        lower_brown = np.array([8, 100, 50])
        upper_brown = np.array([20, 255, 180])
        brown_mask = cv2.inRange(hsv, lower_brown, upper_brown)
        brown_contours, _ = cv2.findContours(
            brown_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        has_nonveg = False
        for cnt in brown_contours:
            area = cv2.contourArea(cnt)
            if 100 < area < (h * w * 0.08):
                x, y, cw, ch = cv2.boundingRect(cnt)
                aspect = float(cw) / max(ch, 1)
                if 0.75 <= aspect <= 1.35:
                    symbols.append(
                        {
                            "name": "Non-Vegetarian Mark (Brown Square/Triangle)",
                            "type": "NON_VEG_SYMBOL",
                            "status": "PASS",
                            "confidence": 0.89,
                            "bbox": [[x, y], [x + cw, y], [x + cw, y + ch], [x, y + ch]],
                        }
                    )
                    has_nonveg = True
                    break

        if not has_nonveg and re.search(
            r"\b(non[\s-]*veg|non-vegetarian|contains\s*egg|meat|fish)\b",
            full_text,
            re.IGNORECASE,
        ):
            symbols.append(
                {
                    "name": "Non-Vegetarian Declaration",
                    "type": "NON_VEG_SYMBOL",
                    "status": "PASS",
                    "confidence": 0.85,
                    "bbox": [[10, 10], [100, 10], [100, 50], [10, 50]],
                }
            )
    except Exception as exc:
        print(f"[SYMBOL DETECT WARN]: {exc}")

    if re.search(
        r"(?:recycle|recyclable|pete?|hdpe|pp\b|ldpe|mobius|plastic\s*waste|50\s*micron)",
        full_text,
        re.IGNORECASE,
    ):
        symbols.append(
            {
                "name": "Recycling & EPR Plastic Mark",
                "type": "RECYCLING_MARK",
                "status": "PASS",
                "confidence": 0.90,
                "bbox": [[w - 120, h - 60], [w - 10, h - 60], [w - 10, h - 10], [w - 120, h - 10]],
            }
        )

    fssai_match = re.search(
        r"(?:fssai|lic(?:\.|\s*no)?[:\s]*)(\d{14})", full_text, re.IGNORECASE
    )
    if fssai_match or re.search(r"\bfssai\b", full_text, re.IGNORECASE):
        symbols.append(
            {
                "name": "FSSAI Statutory Safety Stamp",
                "type": "FSSAI_MARK",
                "status": "PASS",
                "confidence": 0.95,
                "bbox": [[w - 140, 20], [w - 10, 20], [w - 10, 70], [w - 140, 70]],
            }
        )

    if re.search(
        r"(?:is[:\s]*\d{3,5}|cm[\s\/]*l[\s\-]*\d{7}|bis\s*reg|isi\s*mark)",
        full_text,
        re.IGNORECASE,
    ):
        symbols.append(
            {
                "name": "BIS / ISI Quality Certification",
                "type": "BIS_MARK",
                "status": "PASS",
                "confidence": 0.93,
                "bbox": [[20, h - 70], [140, h - 70], [140, h - 20], [20, h - 20]],
            }
        )

    dot_matrix_found = []
    if "##" in full_text:
        dot_matrix_found.append("## (MRP Marker)")
    if "@@" in full_text:
        dot_matrix_found.append("@@ (Net Qty Marker)")
    if "Δ" in full_text or re.search(r"Δ\s*(?:rs\.?|₹)?\s*0\.[0-9]", full_text, re.IGNORECASE):
        dot_matrix_found.append("Δ (Unit Sale Price Marker)")

    if dot_matrix_found:
        symbols.append(
            {
                "name": f"Dot-Matrix Inkjet Markers: {', '.join(dot_matrix_found)}",
                "type": "DOT_MATRIX_MARKERS",
                "status": "PASS",
                "confidence": 0.96,
                "bbox": [[10, 80], [240, 80], [240, 120], [10, 120]],
            }
        )

    has_qr_symbol = False
    try:
        qr_detector = cv2.QRCodeDetector()
        _, qr_pts, _ = qr_detector.detectAndDecode(img_bgr)
        if qr_pts is not None and len(qr_pts) > 0:
            p_arr = qr_pts[0]
            bbox = [[int(pt[0]), int(pt[1])] for pt in p_arr]
            symbols.append(
                {
                    "name": "Statutory Digital E-Label QR Code (Rule 6(1) Brand & Manufacturing Address)",
                    "type": "QR_CODE",
                    "status": "PASS",
                    "confidence": 0.98,
                    "bbox": bbox,
                }
            )
            has_qr_symbol = True
    except Exception:
        pass

    if not has_qr_symbol and re.search(
        r"(?:scan\s*(?:the\s*)?qr(?:\s*code)?|qr\s*code\s*(?:for|to|please)|please\s*scan)",
        full_text,
        re.IGNORECASE,
    ):
        symbols.append(
            {
                "name": "Statutory Digital E-Label QR Code (Rule 6(1) Brand & Manufacturing Address)",
                "type": "QR_CODE",
                "status": "PASS",
                "confidence": 0.92,
                "bbox": [[w - 120, 10], [w - 10, 10], [w - 10, 100], [w - 120, 100]],
            }
        )

    return symbols
