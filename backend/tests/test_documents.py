"""The happy paths: upload each format, read it back, organise it."""

import io
import shutil

import pymupdf
import pytest
from pptx import Presentation

from tests.conftest import make_docx, make_pdf


def pages(client, document_id, **params):
    return client.get(f"/api/documents/{document_id}/pages", params=params).json()


def test_pdf_keeps_page_numbers(client, upload, finished):
    pdf = make_pdf("Alpha page", "Beta page", "Gamma page")
    document = finished(upload(("notes.pdf", pdf))["accepted"][0]["id"])

    assert document["status"] == "ready"
    assert (document["unit"], document["page_count"]) == ("page", 3)
    assert [s["status"] for s in document["steps"]] == ["done"] * 7
    assert all(s["duration_ms"] >= 0 for s in document["steps"])
    second = pages(client, document["id"], offset=1, limit=1)
    assert second["total"] == 3
    assert (second["items"][0]["number"], second["items"][0]["clean_text"]) == (2, "Beta page")


def test_docx_sections_tables_and_equation_warning(client, upload, finished):
    def build(d):
        d.add_heading("First", 1)
        d.add_paragraph("Hello world")
        d.add_heading("Second", 1)
        d.add_table(rows=1, cols=2).rows[0].cells[1].text = "cell"
        math = "http://schemas.openxmlformats.org/officeDocument/2006/math"
        paragraph = d.add_paragraph("see")._p
        paragraph.append(paragraph.makeelement(f"{{{math}}}oMath", {}))

    document = finished(upload(("a.docx", make_docx(build)))["accepted"][0]["id"])
    items = pages(client, document["id"])["items"]
    assert document["unit"] == "section"
    assert [p["title"] for p in items] == ["First", "Second"]
    assert "| cell" in items[1]["clean_text"]
    assert "1 Word equation" in document["warnings"][0]


def test_pptx_slides_include_notes(client, upload, finished):
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[1])
    slide.shapes.title.text = "Attention"
    slide.notes_slide.notes_text_frame.text = "remember this"
    buffer = io.BytesIO()
    deck.save(buffer)

    document = finished(upload(("deck.pptx", buffer.getvalue()))["accepted"][0]["id"])
    page = pages(client, document["id"])["items"][0]
    assert (document["unit"], page["title"]) == ("slide", "Attention")
    assert "Speaker notes: remember this" in page["clean_text"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_txt_encodings(client, upload, finished, encoding):
    document = finished(upload(("a.txt", "Café résumé".encode(encoding)))["accepted"][0]["id"])
    assert pages(client, document["id"])["items"][0]["clean_text"] == "Café résumé"


def scanned_pdf() -> bytes:
    with pymupdf.open("pdf", make_pdf("RECALL MATTERS")) as source, pymupdf.open() as pdf:
        picture = source[0].get_pixmap(dpi=200).tobytes("png")
        page = pdf.new_page()
        page.insert_image(page.rect, stream=picture)
        return pdf.tobytes(deflate=True)


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract is not installed")
def test_scanned_pdf_is_read_with_ocr(client, upload, finished):
    document = finished(upload(("scan.pdf", scanned_pdf()))["accepted"][0]["id"])
    page = pages(client, document["id"])["items"][0]
    assert document["ocr_page_count"] == 1 and page["used_ocr"]
    assert "RECALL MATTERS" in page["clean_text"]


def test_scanned_pdf_without_ocr_says_why(client, settings, upload, finished):
    settings.ocr_enabled = False
    document = finished(upload(("scan.pdf", scanned_pdf()))["accepted"][0]["id"])
    assert document["status"] == "failed"
    assert "OCR is not available" in document["error_message"]

    # Turning OCR on and pressing "Process again" must recover without a new upload.
    settings.ocr_enabled = True
    if shutil.which("tesseract"):
        assert client.post(f"/api/documents/{document['id']}/reprocess").status_code == 202
        assert finished(document["id"])["status"] == "ready"


def test_rename_move_filter_and_search(client, upload, finished):
    folder = client.post("/api/folders", json={"name": " Week 1 "}).json()
    assert folder["name"] == "Week 1"
    result = upload(("a.txt", b"one"), ("b.txt", b"two"), folder_id=folder["id"])
    first, second = (finished(d["id"])["id"] for d in result["accepted"])

    client.patch(f"/api/documents/{first}", json={"name": "50% done"})
    client.patch(f"/api/documents/{second}", json={"folder_id": None})

    def ids(**params):
        return [d["id"] for d in client.get("/api/documents", params=params).json()]

    assert ids(folder_id=folder["id"]) == [first]
    assert ids(folder_id="none") == [second]
    assert ids(search="50%") == [first]  # % must be literal, not an SQL wildcard
    assert ids(search="%") == [first]


def test_deleting_a_folder_keeps_its_documents(client, upload, finished):
    folder = client.post("/api/folders", json={"name": "Temp"}).json()
    document = upload(("a.txt", b"one"), folder_id=folder["id"])["accepted"][0]
    finished(document["id"])
    assert client.delete(f"/api/folders/{folder['id']}").status_code == 204
    assert client.get(f"/api/documents/{document['id']}").json()["folder_id"] is None


def test_delete_removes_record_pages_and_file(client, settings, upload, finished):
    document = finished(upload(("a.txt", b"one"))["accepted"][0]["id"])
    assert len(list(settings.upload_dir.iterdir())) == 1
    assert client.delete(f"/api/documents/{document['id']}").status_code == 204
    assert client.get(f"/api/documents/{document['id']}").status_code == 404
    assert list(settings.upload_dir.iterdir()) == []


def test_samples_load_once_and_all_process(client, finished):
    samples = client.post("/api/samples").json()
    assert len(samples) == 5 and all(d["is_sample"] for d in samples)
    assert {finished(d["id"])["file_type"] for d in samples} == {"pdf", "docx", "pptx", "txt"}
    assert client.post("/api/samples").json() == []
    if shutil.which("tesseract"):
        assert all(finished(d["id"])["status"] == "ready" for d in samples)


def test_dashboard_counts_real_data(client, upload, finished):
    empty = client.get("/api/dashboard").json()
    assert (empty["documents"], empty["pages"]) == (0, 0)
    assert empty["questions_asked"] == 0
    assert empty["quizzes_generated"] is None  # not built yet, so not a zero

    finished(upload(("a.pdf", make_pdf("one two", "three")))["accepted"][0]["id"])
    full = client.get("/api/dashboard").json()
    assert (full["documents"], full["pages"], full["words"]) == (1, 2, 3)
    assert full["pages_by_day"][-1]["pages"] == 2 and len(full["pages_by_day"]) == 14
    assert full["recent_activity"][0]["kind"] == "document_processed"
