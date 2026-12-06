"""Loader tests: build small files of each type on the fly, then load them."""

import shutil

import pytest

from app.loaders import LoaderError, load_document

KM = "ប្រទេសកម្ពុជា"


def test_txt_with_bom(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes("﻿".encode() + f"{KM}\r\nline2".encode())
    doc = load_document(p)
    assert doc.pages[0].text == f"{KM}\nline2"


def test_unsupported(tmp_path):
    p = tmp_path / "a.xyz"
    p.write_text("x")
    with pytest.raises(LoaderError, match="Unsupported"):
        load_document(p)


def test_docx(tmp_path):
    import docx

    d = docx.Document()
    d.add_paragraph(f"Hello {KM}")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Province", "Takeo"
    d.save(tmp_path / "a.docx")
    text = load_document(tmp_path / "a.docx").pages[0].text
    assert KM in text and "Province | Takeo" in text


def test_pptx(tmp_path):
    from pptx import Presentation

    prs = Presentation()
    for title in ["First", KM]:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        s.shapes.title.text = title
        s.notes_slide.notes_text_frame.text = "speaker note"
    prs.save(tmp_path / "a.pptx")
    doc = load_document(tmp_path / "a.pptx")
    assert [p.label for p in doc.pages] == ["slide 1", "slide 2"]
    assert KM in doc.pages[1].text and "Notes: speaker note" in doc.pages[1].text


def test_xlsx_and_csv(tmp_path):
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Rice"
    ws.append(["Province", "Yield"])
    ws.append([KM, 3.0])
    wb.save(tmp_path / "a.xlsx")
    doc = load_document(tmp_path / "a.xlsx")
    assert doc.pages[0].label == "sheet Rice"
    assert f"Province: {KM} | Yield: 3" in doc.pages[0].text

    (tmp_path / "a.csv").write_text("Province;Yield\n" + f"{KM};3.2\n" * 120, encoding="utf-8")
    doc = load_document(tmp_path / "a.csv")
    assert len(doc.pages) == 3  # 120 rows / 50 per block
    assert doc.pages[0].label == "rows 2–51"
    assert f"Province: {KM} | Yield: 3.2" in doc.pages[0].text


needs_tesseract = pytest.mark.skipif(shutil.which("tesseract") is None, reason="no tesseract")


@needs_tesseract
def test_image_and_scanned_pdf_ocr(tmp_path):
    import pymupdf

    # Make a "scanned" page: render English text to an image, then wrap the
    # image in a PDF that has no text layer.
    src = pymupdf.open()
    page = src.new_page()
    page.insert_text((72, 100), "Retrieval Augmented Generation", fontsize=24)
    png = tmp_path / "scan.png"
    page.get_pixmap(dpi=200).save(png)

    assert "Retrieval" in load_document(png).pages[0].text

    scanned = pymupdf.open()
    img_page = scanned.new_page()
    img_page.insert_image(img_page.rect, filename=str(png))
    scanned.save(tmp_path / "scan.pdf")
    assert "Retrieval" in load_document(tmp_path / "scan.pdf").pages[0].text


def test_code_file_keeps_indentation(tmp_path):
    p = tmp_path / "main.py"
    p.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    doc = load_document(p)
    assert doc.file_type == "py"
    assert "\n    return a + b" in doc.pages[0].text
