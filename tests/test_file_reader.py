"""Tests for utils.file_reader text extraction."""

from __future__ import annotations

import io

import pytest
from docx import Document

from utils.file_reader import UnsupportedFileTypeError, extract_text


def test_extract_text_from_txt() -> None:
    text = extract_text(b"Daily progress: on schedule.", "report.txt")
    assert text == "Daily progress: on schedule."


def test_extract_text_from_md() -> None:
    text = extract_text(b"# Report\n\nAll good.", "report.md")
    assert "All good." in text


def test_extract_text_from_docx() -> None:
    document = Document()
    document.add_paragraph("Concrete delivery delayed by two days.")
    document.add_paragraph("PPE compliance verified on site.")
    buffer = io.BytesIO()
    document.save(buffer)

    text = extract_text(buffer.getvalue(), "report.docx")

    assert "Concrete delivery delayed by two days." in text
    assert "PPE compliance verified on site." in text


def test_unsupported_extension_raises() -> None:
    with pytest.raises(UnsupportedFileTypeError):
        extract_text(b"whatever", "report.exe")
