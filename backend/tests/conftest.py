import io
import time

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path):
    """A throwaway data folder per test, so tests never touch real documents."""
    return Settings(_env_file=None, data_dir=tmp_path, max_upload_mb=1, max_files_per_upload=3)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), base_url="http://localhost") as client:
        yield client


@pytest.fixture
def upload(client):
    """upload(("a.txt", b"..."), ...) -> response JSON"""

    def _upload(*files, **data):
        response = client.post(
            "/api/documents", files=[("files", (name, body)) for name, body in files], data=data
        )
        assert response.status_code == 202, response.text
        return response.json()

    return _upload


@pytest.fixture
def finished(client):
    """Wait until the background worker is done with a document."""

    def _finished(document_id):
        deadline = time.time() + 20
        while time.time() < deadline:
            document = client.get(f"/api/documents/{document_id}").json()
            if document["status"] in ("ready", "failed"):
                return document
            time.sleep(0.02)
        raise AssertionError("processing did not finish")

    return _finished


def make_pdf(*page_texts, password=None) -> bytes:
    with pymupdf.open() as pdf:
        for text in page_texts:
            pdf.new_page().insert_text((72, 72), text)
        if password:
            return pdf.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password
            )
        return pdf.tobytes()


def make_docx(build) -> bytes:
    document = docx.Document()
    build(document)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
