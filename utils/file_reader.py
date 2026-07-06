"""Text extraction for uploaded construction report files.

Supports the extensions BuildSmart AI accepts by default (see
``config.settings.Settings.allowed_extensions``): plain text, Markdown,
PDF, and Word documents.
"""

from __future__ import annotations

import io
from pathlib import Path

from docx import Document
from pypdf import PdfReader

from utils.logging_config import get_logger

logger = get_logger(__name__)


class UnsupportedFileTypeError(ValueError):
    """Raised when a file extension has no registered text extractor."""


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Extract plain text from an uploaded report's raw bytes.

    Args:
        file_bytes: Raw contents of the uploaded file.
        filename: Original filename, used only to determine its extension.

    Returns:
        The extracted text content.

    Raises:
        UnsupportedFileTypeError: If the file extension is not one of
            ``.txt``, ``.md``, ``.pdf``, or ``.docx``.
    """
    extension = Path(filename).suffix.lower()
    logger.info("Extracting text from %s (%s, %d bytes)", filename, extension, len(file_bytes))

    if extension in (".txt", ".md"):
        return file_bytes.decode("utf-8", errors="replace")

    if extension == ".pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    if extension == ".docx":
        document = Document(io.BytesIO(file_bytes))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        return "\n".join(paragraphs)

    raise UnsupportedFileTypeError(f"No text extractor registered for '{extension}' files.")
