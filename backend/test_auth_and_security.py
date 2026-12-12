import os
import sys
import cv2
import numpy as np
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

import main
from conftest import make_citizen_headers, make_inspector_headers


class _SimpleMockReader:
    def readtext(self, image, **kwargs):
        return [
            ([[20, 20], [320, 20], [320, 48], [20, 48]], "Net Quantity: 1 kg", 0.95),
            ([[20, 60], [420, 60], [420, 88], [20, 88]], "MRP: Rs. 50.00 (Inclusive of all taxes)", 0.95),
        ]


def test_unauthenticated_private_endpoints_rejected():
    with TestClient(main.app) as client:
        assert client.get("/api/inspections").status_code == 401
        assert client.get("/api/inspections/1").status_code == 401
        assert client.delete("/api/inspections/1").status_code == 401
        assert client.delete("/api/inspections/clear/all").status_code == 401
        assert client.get("/uploads/nonexistent.jpg").status_code == 401
        assert client.get("/reports/Audit_Report_1.pdf").status_code == 401


def test_registration_cannot_self_assign_inspector_role():
    with TestClient(main.app) as client:
        res = client.post(
            "/api/auth/register",
            json={
                "username": "ambitious_citizen",
                "password": "StrongPassword123!",
                "role": "INSPECTOR",
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["user"]["role"] == "CITIZEN"


def test_citizen_isolation_and_inspector_access(monkeypatch):
    monkeypatch.setattr(main, "init_ocr_engine", lambda: None)
    monkeypatch.setattr(main, "paddle_reader", None)
    monkeypatch.setattr(main, "easyocr_reader", _SimpleMockReader())

    img = np.full((300, 500, 3), 240, dtype=np.uint8)
    ok, encoded = cv2.imencode(".jpg", img)
    assert ok

    with TestClient(main.app) as client:
        c1_headers = make_citizen_headers(client, "citizen_alpha")
        c2_headers = make_citizen_headers(client, "citizen_beta")
        insp_headers = make_inspector_headers("state_inspector_one")

        # Citizen 1 creates an inspection
        scan_res = client.post(
            "/api/scan",
            headers=c1_headers,
            files={"file": ("../../etc/passwd.jpg", encoded.tobytes(), "image/jpeg")},
            data={"category": "FOOD", "surface_area": "100.0"},
        )
        assert scan_res.status_code == 200, scan_res.text
        scan_data = scan_res.json()
        insp_id = scan_data["inspection_id"]

        # Uploaded filename must be randomized UUID, never client path
        assert "passwd" not in scan_data["image_url"]
        assert scan_data["user_role"] == "CITIZEN"

        # Citizen 1 can access own record, image, and PDF
        assert client.get(f"/api/inspections/{insp_id}", headers=c1_headers).status_code == 200
        assert client.get(scan_data["image_url"], headers=c1_headers).status_code == 200
        assert client.get(scan_data["report_pdf_url"], headers=c1_headers).status_code == 200

        # Citizen 2 CANNOT access Citizen 1's record, image, or PDF
        assert client.get(f"/api/inspections/{insp_id}", headers=c2_headers).status_code == 403
        assert client.get(scan_data["image_url"], headers=c2_headers).status_code == 403
        assert client.get(scan_data["report_pdf_url"], headers=c2_headers).status_code == 403
        c2_list = client.get("/api/inspections", headers=c2_headers).json()
        assert all(row["id"] != insp_id for row in c2_list)

        # Citizen CANNOT delete inspections or clear history
        assert client.delete(f"/api/inspections/{insp_id}", headers=c1_headers).status_code == 403
        assert client.delete("/api/inspections/clear/all", headers=c1_headers).status_code == 403

        # Inspector CAN view, download PDF, and delete
        assert client.get(f"/api/inspections/{insp_id}", headers=insp_headers).status_code == 200
        assert client.get(scan_data["report_pdf_url"], headers=insp_headers).status_code == 200
        assert client.delete(f"/api/inspections/{insp_id}", headers=insp_headers).status_code == 200


def test_upload_validation_and_path_traversal_guards(monkeypatch):
    monkeypatch.setattr(main, "init_ocr_engine", lambda: None)

    with TestClient(main.app) as client:
        headers = make_citizen_headers(client)

        bad_payload = client.post(
            "/api/scan",
            headers=headers,
            files={"file": ("not_an_image.jpg", b"not-a-jpeg-file", "image/jpeg")},
        )
        assert bad_payload.status_code == 400

        bad_ext = client.post(
            "/api/scan",
            headers=headers,
            files={"file": ("script.exe", b"\xff\xd8\xff\xe0", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        traversal = client.get("/api/files/uploads/..%2Fmain.py", headers=headers)
        assert traversal.status_code in (400, 404)


def test_idempotent_demo_account_seeding_and_login(monkeypatch):
    from app.db.seed import seed_demo_accounts
    from app.db.models import UserAccount
    from app.db.session import SessionLocal

    monkeypatch.setattr(main, "init_ocr_engine", lambda: None)

    # Guard: production environment must never seed default demo credentials
    monkeypatch.setenv("PANOPTES_ENV", "production")
    monkeypatch.setenv("PANOPTES_SEED_DEMO_ACCOUNTS", "true")
    seed_demo_accounts()
    db = SessionLocal()
    try:
        assert db.query(UserAccount).filter(UserAccount.username == "demo.citizen").first() is None
    finally:
        db.close()

    # Non-production opt-in: repeatable seed creates both CITIZEN and INSPECTOR demo users
    monkeypatch.setenv("PANOPTES_ENV", "development")
    monkeypatch.setenv("PANOPTES_SEED_DEMO_ACCOUNTS", "true")
    seed_demo_accounts()
    seed_demo_accounts()

    with TestClient(main.app) as client:
        cit_login = client.post(
            "/api/auth/login",
            json={"username": "demo.citizen", "password": "PanoptesDemo#2026"},
        )
        assert cit_login.status_code == 200, cit_login.text
        cit_data = cit_login.json()
        assert cit_data["user"]["role"] == "CITIZEN"

        insp_login = client.post(
            "/api/auth/login",
            json={"username": "demo.inspector", "password": "PanoptesInsp#2026"},
        )
        assert insp_login.status_code == 200, insp_login.text
        insp_data = insp_login.json()
        assert insp_data["user"]["role"] == "INSPECTOR"

        # Verify /api/auth/me and RBAC distinction
        cit_headers = {"Authorization": f"Bearer {cit_data['access_token']}"}
        insp_headers = {"Authorization": f"Bearer {insp_data['access_token']}"}
        assert client.get("/api/auth/me", headers=cit_headers).json()["role"] == "CITIZEN"
        assert client.get("/api/auth/me", headers=insp_headers).json()["role"] == "INSPECTOR"
        assert client.delete("/api/inspections/clear/all", headers=cit_headers).status_code == 403
