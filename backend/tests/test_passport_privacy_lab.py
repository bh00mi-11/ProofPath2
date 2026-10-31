"""Synthetic, owner-scoped ProofPATH acceptance tests for new prototype features."""
import hashlib
import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

TEST_DIR = Path(__file__).resolve().parent / "test_data"
TEST_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("PROOFPATH_DB_PATH", str(TEST_DIR / "test_proofpath.db"))
os.environ.setdefault("PROOFPATH_VAULT_DIR", str(TEST_DIR / "test_vault"))
os.environ["PROOFPATH_ENV"] = "testing"

from app.main import app, get_connection  # noqa: E402

client = TestClient(app)


def create_case_with_file():
    uid = uuid.uuid4().hex[:12]
    email = f"tester_{uid}@example.test"
    password = "correct horse battery stage 1234"
    registration = client.post("/api/auth/register", json={"email": email, "password": password})
    assert registration.status_code == 200, registration.text
    logged = client.post("/api/auth/login", json={"email": email, "password": password})
    assert logged.status_code == 200, logged.text
    headers = {"Authorization": "Bearer " + logged.json()["access_token"]}
    created = client.post("/api/cases", json={"title": "Fictional Privacy Case <Case>", "description": "Sample only"}, headers=headers)
    assert created.status_code == 200, created.text
    case_id = created.json()["case"]["id"]
    payload = b"SYNTHETIC DEMO EVIDENCE\nMessage: Sensitive Example Name\n"
    uploaded = client.post(
        "/api/artifacts/upload?case_id=" + case_id,
        files={"file": ("synthetic.txt", payload, "text/plain")},
        headers=headers,
    )
    assert uploaded.status_code == 200, uploaded.text
    artifact_id = uploaded.json()["artifact"]["id"]
    return headers, case_id, artifact_id, payload


def test_passport_integrity_and_tamper_detection():
    headers, case_id, artifact_id, payload = create_case_with_file()
    res = client.get(f"/api/cases/{case_id}/passport", headers=headers)
    assert res.status_code == 200, res.text
    manifest = res.json()
    assert manifest["evidence"][0]["integrity"] == "MATCH"
    assert manifest["evidence"][0]["sha256"] == hashlib.sha256(payload).hexdigest()
    assert "vault_path" not in str(manifest)
    verified = client.post(f"/api/cases/{case_id}/passport/verify", json={"evidence": manifest["evidence"]}, headers=headers)
    assert verified.status_code == 200 and verified.json()["passed"]
    assert not client.post(f"/api/cases/{case_id}/passport/verify", json={"evidence": []}, headers=headers).json()["passed"]

    conn = get_connection()
    try:
        file_path = Path(conn.execute("SELECT vault_path FROM artifacts WHERE id=?", (artifact_id,)).fetchone()["vault_path"])
    finally:
        conn.close()
    original = file_path.read_bytes()
    try:
        file_path.write_bytes(original + b"TAMPER")
        tampered = client.get(f"/api/cases/{case_id}/passport", headers=headers).json()
        assert tampered["evidence"][0]["integrity"] == "MISMATCH"
        verified = client.post(f"/api/cases/{case_id}/passport/verify", json={"evidence": manifest["evidence"]}, headers=headers)
        assert not verified.json()["passed"]
        assert verified.json()["results"][0]["status"] == "MISMATCH"
    finally:
        file_path.write_bytes(original)


def test_review_ladder_and_generation_history():
    headers, case_id, artifact_id, _ = create_case_with_file()
    created = client.post("/api/observations", json={
        "case_id": case_id, "artifact_id": artifact_id, "field": "sender", "value": "Unknown",
        "source_type": "manual_observation",
    }, headers=headers)
    assert created.status_code == 200, created.text
    observation_id = created.json()["observation"]["id"]
    before = client.get(f"/api/cases/{case_id}/passport", headers=headers).json()
    assert before["observations"][0]["provenance_level"] == "USER_REPORTED"
    reviewed = client.post(f"/api/cases/{case_id}/observations/{observation_id}/review", json={"note": "Checked against fictional document"}, headers=headers)
    assert reviewed.status_code == 200, reviewed.text
    reviewed_again = client.post(f"/api/cases/{case_id}/observations/{observation_id}/review", json={}, headers=headers)
    assert reviewed_again.json()["status"] == "already_reviewed"
    after = client.get(f"/api/cases/{case_id}/passport", headers=headers).json()
    assert after["observations"][0]["provenance_level"] == "USER_REVIEWED"

    exported = client.post("/api/export/pdf", json={
        "case_id": case_id, "recipient_type": "TRUSTED_CONTACT", "confirmed_config": True,
        "redacted_terms": ["Sensitive Example Name"],
        "selected_fields": ["name", "type", "ingestedAt", "integrity", "observations", "explanation"],
    }, headers=headers)
    assert exported.status_code == 200, exported.text
    assert exported.headers["x-pdf-sha256"] == hashlib.sha256(exported.content).hexdigest()
    history = client.get(f"/api/cases/{case_id}/passport", headers=headers).json()["disclosure_generations"]
    assert len(history) >= 1
    assert history[-1]["pdf_sha256"] == hashlib.sha256(exported.content).hexdigest()
    assert history[-1]["recipient_type"] == "TRUSTED_CONTACT"


def test_privacy_red_team_and_actual_field_toggle():
    headers, case_id, artifact_id, _ = create_case_with_file()
    claim = client.post("/api/claims", json={
        "case_id": case_id,
        "claim_text": "Sensitive Example Name was messaged.",
        "category": "Fictional harassment",
    }, headers=headers)
    assert claim.status_code == 200, claim.text
    redteam = client.post(f"/api/cases/{case_id}/privacy/red-team", json={
        "recipient_type": "TRUSTED_CONTACT",
        "redacted_terms": ["Sensitive Example Name"],
        "selected_fields": ["name", "type", "ingestedAt", "integrity", "observations", "explanation"],
    }, headers=headers)
    assert redteam.status_code == 200, redteam.text
    assert redteam.json()["can_export"]
    assert redteam.json()["checks"]["raw_evidence_attachments_included"] is False
    # UI toggles now affect PDF server-side, not just a frontend mock.
    from pypdf import PdfReader
    from io import BytesIO
    export = client.post("/api/export/pdf", json={
        "case_id": case_id, "recipient_type": "LEGAL_PROFESSIONAL", "confirmed_config": True,
        "selected_fields": ["type", "ingestedAt", "integrity", "observations", "explanation"],
    }, headers=headers)
    assert export.status_code == 200, export.text
    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(export.content)).pages)
    assert "Fictional Privacy Case" not in text  # case title toggle disabled
    assert "Fictional harassment" in text
    # Invalid selections are rejected instead of bypassing the policy.
    bad = client.post("/api/export/pdf", json={
        "case_id": case_id, "recipient_type": "LEGAL_PROFESSIONAL", "confirmed_config": True,
        "selected_fields": ["invented_backend_override"],
    }, headers=headers)
    assert bad.status_code == 400


def test_one_click_synthetic_case_has_reversible_conflict():
    unique = uuid.uuid4().hex[:10]
    email = f"synthetic_{unique}@example.test"
    password = "synthetic case password 1234"
    assert client.post("/api/auth/register", json={"email": email, "password": password}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": password}).json()
    headers = {"Authorization": "Bearer " + login["access_token"]}
    response = client.post("/api/cases", json={"title": "Demo only", "load_sample_case": True}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["synthetic_demo_loaded"] is True
    case_id = response.json()["case"]["id"]
    baseline = client.get(f"/api/cases/{case_id}", headers=headers).json()
    assert len(baseline["artifacts"]) == 2
    assert baseline["claims"][0]["state"] == "CONFLICTED"
    assert all(a["integrity"] == "MATCH" for a in baseline["artifacts"])
    # Temporarily excluding the conflicting record must not modify the original evidence.
    conflicting = baseline["artifacts"][1]["id"]
    sim = client.post("/api/scenarios/simulate", json={
        "case_id": case_id,
        "overrides": [{"target_id": conflicting, "enabled": False, "reason": "Test what-if exclusion"}],
    }, headers=headers)
    assert sim.status_code == 200, sim.text
    assert sim.json()["claims"][0]["state"] == "SUPPORTED"
    assert client.get(f"/api/cases/{case_id}", headers=headers).json()["claims"][0]["state"] == "CONFLICTED"
