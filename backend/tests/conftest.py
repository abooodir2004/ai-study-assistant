import io
import json
import re
import time
import zlib

import docx
import numpy as np
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


class FakeEmbedder:
    """Counts words instead of understanding them: texts that share words get similar vectors.

    Fast, needs no download, and gives the same result on every computer.
    """

    name = "fake"
    dimensions = 512
    max_tokens = 256

    def is_downloaded(self):
        return True

    def load(self):
        pass

    def token_spans(self, text):
        return [m.span() for m in re.finditer(r"\w+|[^\w\s]", text)]

    def embed(self, texts):
        rows = np.full((len(texts), self.dimensions), 1e-6, np.float32)
        for row, text in zip(rows, texts, strict=True):
            for word in re.findall(r"\w{3,}", text.lower()):
                row[zlib.crc32(word.encode()) % self.dimensions] += 1
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)


@pytest.fixture
def settings(tmp_path):
    """A throwaway data folder per test, so tests never touch real documents."""
    return Settings(
        _env_file=None,
        data_dir=tmp_path,
        max_upload_mb=1,
        max_files_per_upload=3,
        # Keys set on this computer must never be used by a test.
        anthropic_api_key="",
        openai_api_key="",
        compatible_base_url="",
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings, FakeEmbedder()), base_url="http://localhost") as client:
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


@pytest.fixture
def ask(client):
    """Ask a question and return every streamed event. Starts a conversation if needed."""

    def _ask(question, conversation_id=None, **body):
        if conversation_id is None:
            new = client.post("/api/conversations", json={"title": question})
            conversation_id = new.json()["id"]
        url = f"/api/conversations/{conversation_id}/messages"
        response = client.post(url, json={"question": question, **body})
        assert response.status_code == 200, response.text
        return [json.loads(line) for line in response.text.splitlines()]

    return _ask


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
