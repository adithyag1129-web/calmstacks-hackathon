"""Regression tests: what TRACE shows must match what it measured."""
from __future__ import annotations

import hashlib
import io
import re
import shutil
import subprocess

import pytest

from app.services import fixtures
from app.services.session_store import FileSessionStore
from p3_helpers import make_settings


def _carve(client, **data):
    response = client.post("/api/sessions/carve", data=data)
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def _upload(client, name, content, **data):
    response = client.post("/api/sessions/carve", files={"file": (name, io.BytesIO(content))}, data=data)
    assert response.status_code == 201, response.text
    return response.json()["session_id"]


def _jpeg() -> bytes:
    import pymupdf

    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 160, 160))
    for y in range(160):
        for x in range(160):
            pix.set_pixel(x, y, ((x * 7) % 256, (y * 5) % 256, (x * y) % 256))
    return pix.tobytes("jpeg")


@pytest.mark.parametrize("page", ["", "/evidence", "/provenance", "/bundle"])
def test_investigation_page_scripts_parse(client, page):
    """A syntax error here leaves the page on its placeholders without any visible failure."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    html = client.get(f"/investigations/abc123{page}").text
    for script in re.findall(r"<script[^>]*>(.*?)</script>", html, re.S):
        result = subprocess.run([node, "--check", "-"], input=script, text=True, capture_output=True, encoding="utf-8")
        assert result.returncode == 0, result.stderr


def test_pages_show_no_verdict_before_data_loads(client):
    html = client.get("/investigations/abc123").text
    assert not re.search(r'id="stage[12]-tag">\s*(VERIFIED|M0 CONFORMANT)', html)


@pytest.mark.parametrize("bad", ["';alert(1)", "%22%3E%3Cscript%3E", "not-hex"])
def test_malformed_session_id_gets_no_page(client, bad):
    for page in ("", "/evidence", "/provenance", "/bundle"):
        assert client.get(f"/investigations/{bad}{page}").status_code == 404


def test_corrupted_evidence_is_reported_as_corrupted(client):
    session = _carve(client, fixture_id="judge_scenario_c")
    meta = client.get(f"/api/sessions/{session}/reconstruction").json()
    assert "CORRUPTED" in meta["honest_status"]
    assert meta["byte_coverage"] == "N/A"
    assert meta["is_verified"] is False
    assert {a["integrity_status"] for a in meta["artifacts"]} == {"FAILED"}


def test_truncated_image_is_not_called_complete_or_verified(client):
    whole = _jpeg()
    session = _upload(client, "cut.jpg", whole[: len(whole) // 2])
    meta = client.get(f"/api/sessions/{session}/reconstruction").json()
    artifact = meta["artifacts"][0]
    assert meta["complete"] is False
    assert meta["is_verified"] is False
    assert meta["byte_coverage"] == "UNKNOWN"
    assert artifact["integrity_status"] == "UNVERIFIED"
    assert artifact["authentic_recovery_pct"] is None

    intact = client.get(f"/api/sessions/{_upload(client, 'ok.jpg', whole)}/reconstruction").json()
    assert intact["complete"] is True and intact["byte_coverage"] == "100%"


def test_fragment_bytes_are_the_real_bytes(client):
    media, _ = fixtures.resolve("judge_scenario_a")
    raw = media.read_bytes()
    session = _carve(client, fixture_id="judge_scenario_a")
    profiles = client.get(f"/api/sessions/{session}/evidence/fragment-profiles").json()
    assert profiles["media_available"] is True and len(profiles["fragments"]) == 10
    for item in profiles["fragments"]:
        expected = raw[item["offset_start"] : item["offset_end"]]
        shown = client.get(f"/api/sessions/{session}/evidence/fragments/{item['fragment_id']}/bytes").json()
        assert bytes.fromhex(shown["hex"]) == expected
        assert shown["computed_sha256"] == hashlib.sha256(expected).hexdigest()
        assert item["digest_matches"] is True


def test_fragment_bytes_unavailable_without_media(client):
    session = _carve(client, fixture_id="bundle_realistic")
    profiles = client.get(f"/api/sessions/{session}/evidence/fragment-profiles").json()
    assert profiles["media_available"] is False
    assert all(item["entropy"] is None for item in profiles["fragments"])
    fragment = profiles["fragments"][0]["fragment_id"]
    assert client.get(f"/api/sessions/{session}/evidence/fragments/{fragment}/bytes").status_code == 409


@pytest.mark.parametrize("attested, text", [("true", "ATTESTED BY EXAMINER"), ("false", "NOT ATTESTED")])
def test_reports_state_what_the_examiner_entered(client, attested, text):
    session = _carve(
        client, fixture_id="judge_scenario_a", write_blocked=attested, investigator="A. Examiner", case_title="Case Title"
    )
    html = client.get(f"/api/sessions/{session}/report.html").text
    assert text in html and "A. Examiner" in html and "Case Title" in html
    case = client.get(f"/api/sessions/{session}/report.json").json()["case"]
    assert case["write_blocked"] is (attested == "true")


def test_delete_removes_record_bytes_and_files(make_client, tmp_path):
    client = make_client(settings=make_settings(session_root=tmp_path), store=FileSessionStore(tmp_path))
    gone = _carve(client, fixture_id="visible_text_missing")
    kept = _carve(client, fixture_id="judge_scenario_a")
    assert list(tmp_path.glob(f"{gone}*"))
    assert client.delete(f"/api/sessions/{gone}").status_code == 204
    assert not list(tmp_path.glob(f"{gone}*"))
    assert client.get(f"/api/sessions/{gone}").status_code == 404
    assert client.get(f"/api/sessions/{gone}/reconstruction/download").status_code == 404
    assert client.get(f"/api/sessions/{kept}").status_code == 200
    assert client.delete(f"/api/sessions/{gone}").status_code == 404


def test_upload_limit_applies_to_raw_media(make_client):
    client = make_client(settings=make_settings(max_evidence_bytes=1000))
    response = client.post("/api/sessions/carve", files={"file": ("big.bin", b"x" * 1001)})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "evidence_too_large"


def test_session_list_carries_what_the_table_shows(client):
    session = _carve(client, fixture_id="judge_scenario_c", case_title="Listed Title")
    row = next(s for s in client.get("/api/sessions").json()["sessions"] if s["session_id"] == session)
    assert row["case_title"] == "Listed Title"
    assert "CORRUPTED" in row["recovery_state"]
    assert "recovery" in row["stage_statuses"]


def test_offered_fixtures_all_run(client):
    for item in client.get("/api/fixtures").json()["fixtures"]:
        if item["available"]:
            _carve(client, fixture_id=item["fixture_id"])


def test_building_fixtures_never_overwrites(monkeypatch, tmp_path):
    monkeypatch.setattr(fixtures, "DATASET_DIR", tmp_path)
    existing = tmp_path / "evidence" / "blob_1337.bin"
    existing.parent.mkdir(parents=True)
    existing.write_bytes(b"mine")
    fixtures.resolve("synthetic_blob")
    assert existing.read_bytes() == b"mine"
    assert (tmp_path / "groundtruth" / "synthetic.pdf").is_file()
