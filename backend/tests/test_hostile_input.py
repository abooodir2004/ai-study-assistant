"""What happens when files or requests are wrong, damaged or malicious."""

import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.db.models import Document, DocumentStatus
from app.db.session import SessionLocal
from app.main import create_app
from tests.conftest import FakeEmbedder, make_pdf


def office_zip(main_part: str, extra: dict[str, bytes] | None = None) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(main_part, "<x/>")
        for name, body in (extra or {}).items():
            archive.writestr(name, body)
    return buffer.getvalue()


@pytest.mark.parametrize(
    ("name", "body", "reason"),
    [
        ("virus.exe", b"MZ", "Unsupported"),
        ("noextension", b"hello", "Unsupported"),
        ("empty.txt", b"", "empty"),
        ("fake.pdf", b"just text", "not a PDF"),
        ("fake.docx", b"just text", "not a readable"),
        ("deck.docx", office_zip("ppt/presentation.xml"), "different content"),
        ("binary.txt", b"abc\x00\x01", "binary"),
        ("big.txt", b"a" * (1024 * 1024 + 1), "larger than 1 MB"),
    ],
)
def test_bad_files_are_refused_and_leave_nothing_behind(settings, upload, name, body, reason):
    result = upload((name, body))
    assert result["accepted"] == []
    assert reason in result["rejected"][0]["reason"]
    assert list(settings.upload_dir.iterdir()) == []


def test_zip_bomb_is_refused(settings, upload):
    settings.max_uncompressed_mb = 1
    bomb = office_zip("word/document.xml", {"word/big.xml": b"0" * 5_000_000})
    assert len(bomb) < 10_000
    assert "unsafe size" in upload(("bomb.docx", bomb))["rejected"][0]["reason"]


def test_one_bad_file_does_not_block_the_others(upload, finished):
    result = upload(("good.txt", b"fine"), ("bad.exe", b"MZ"))
    assert len(result["rejected"]) == 1
    assert finished(result["accepted"][0]["id"])["status"] == "ready"


def test_duplicate_is_refused_even_with_another_name(upload):
    upload(("a.txt", b"same"))
    assert "Already uploaded" in upload(("b.txt", b"same"))["rejected"][0]["reason"]


@pytest.mark.parametrize(
    ("name", "body", "message"),
    [
        ("locked.pdf", make_pdf("secret", password="pw"), "password-protected"),
        ("broken.pdf", b"%PDF-1.7 garbage", None),
        ("blank.pdf", make_pdf(""), "No readable text"),
        ("hollow.docx", office_zip("word/document.xml"), "damaged"),
    ],
)
def test_unreadable_files_fail_with_a_reason(upload, finished, name, body, message):
    document = finished(upload((name, body))["accepted"][0]["id"])
    assert document["status"] == "failed"
    assert document["error_message"]
    if message:
        assert message in document["error_message"]
    assert "Traceback" not in document["error_message"]


def test_path_in_filename_cannot_escape_the_upload_folder(settings, upload):
    document = upload(("../../../evil.txt", b"hi"))["accepted"][0]
    assert document["original_filename"] == "evil.txt"
    assert [f.stem for f in settings.upload_dir.iterdir()] == [document["id"]]
    assert not list(settings.data_dir.parent.glob("**/evil.txt"))


def test_other_websites_cannot_send_requests(client):
    files = [("files", ("a.txt", b"hi"))]
    blocked = client.post("/api/documents", files=files, headers={"Origin": "https://evil.test"})
    assert blocked.status_code == 403
    assert client.get("/api/documents", headers={"Host": "evil.test"}).status_code == 400
    allowed = client.post(
        "/api/documents", files=files, headers={"Origin": "http://localhost:4200"}
    )
    assert allowed.status_code == 202


def test_oversized_request_is_refused_before_reading_it(client):
    response = client.post("/api/documents", content=b"x" * (4 * 1024 * 1024 + 1))
    assert response.status_code == 413


def test_input_validation(client, upload):
    document = upload(("a.txt", b"hi"))["accepted"][0]
    url = f"/api/documents/{document['id']}"
    assert client.patch(url, json={"name": "   "}).status_code == 422
    assert client.patch(url, json={"status": "ready"}).status_code == 422
    assert client.patch(url, json={"folder_id": "missing"}).status_code == 404
    assert client.get("/api/documents/missing").status_code == 404
    client.post("/api/folders", json={"name": "Maths"})
    assert client.post("/api/folders", json={"name": "maths"}).status_code == 409


def test_interrupted_work_resumes_after_restart(settings, client, upload, finished):
    document_id = finished(upload(("a.txt", b"hello"))["accepted"][0]["id"])["id"]
    with SessionLocal() as db:  # pretend the server died half-way
        db.get(Document, document_id).status = DocumentStatus.PROCESSING
        db.commit()
    with TestClient(create_app(settings, FakeEmbedder()), base_url="http://localhost") as restarted:
        for _ in range(200):
            status = restarted.get(f"/api/documents/{document_id}").json()["status"]
            if status == "ready":
                break
        assert status == "ready"
        assert restarted.get(f"/api/documents/{document_id}/pages").json()["total"] == 1
