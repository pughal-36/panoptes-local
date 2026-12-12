import os
import sys
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main


def test_e2e_inspection_and_persistence_across_reload():
    """
    Phase H E2E Scenario:
    1. Register & authenticate citizen.
    2. Upload generic preset image.
    3. Run real offline EasyOCR + deterministic compliance validation.
    4. Persist inspection, view history, retrieve PDF & uploaded image.
    5. Re-instantiate FastAPI TestClient (app reload) and confirm persistence.
    """
    preset_path = os.path.join(BACKEND_DIR, "presets", "atta_1kg.jpg")
    assert os.path.exists(preset_path)

    username = "e2e_persistence_user"
    password = "E2eStrongPassword123!"

    with TestClient(main.app) as client:
        reg_res = client.post(
            "/api/auth/register",
            json={
                "username": username,
                "password": password,
                "display_name": "E2E Citizen",
                "state": "West Bengal",
                "district": "Kolkata",
            },
        )
        assert reg_res.status_code == 201, reg_res.text
        token = reg_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        with open(preset_path, "rb") as f:
            scan_res = client.post(
                "/api/scan",
                headers=headers,
                files={"file": ("atta_1kg.jpg", f, "image/jpeg")},
                data={
                    "category": "FOOD",
                    "surface_area": "140.0",
                    "state": "West Bengal",
                    "district": "Kolkata",
                    "pincode": "700071",
                },
            )

        assert scan_res.status_code == 200, scan_res.text
        scan_payload = scan_res.json()
        insp_id = scan_payload["inspection_id"]
        assert scan_payload["compliance_status"] == "PASS"
        assert len(scan_payload["detections"]) >= 10
        assert len(scan_payload["rules"]) == 10

        img_res = client.get(scan_payload["image_url"], headers=headers)
        assert img_res.status_code == 200
        assert len(img_res.content) > 1000

        pdf_res = client.get(scan_payload["report_pdf_url"], headers=headers)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.content.startswith(b"%PDF")

    # Simulate application restart/reload with a fresh TestClient & fresh login
    with TestClient(main.app) as reloaded_client:
        login_res = reloaded_client.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        assert login_res.status_code == 200
        reloaded_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

        hist_res = reloaded_client.get("/api/inspections", headers=reloaded_headers)
        assert hist_res.status_code == 200
        assert any(item["id"] == insp_id for item in hist_res.json())

        detail_res = reloaded_client.get(
            f"/api/inspections/{insp_id}", headers=reloaded_headers
        )
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["caseId"] == scan_payload["case_id"]
        assert detail["evidence_sha256"] == scan_payload["evidence_sha256"]

        reloaded_pdf = reloaded_client.get(
            detail["pdf_url"], headers=reloaded_headers
        )
        assert reloaded_pdf.status_code == 200
        assert reloaded_pdf.content.startswith(b"%PDF")
