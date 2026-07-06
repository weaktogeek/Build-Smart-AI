"""Upload validation for BuildSmart AI.

Defense-in-depth checks applied to every uploaded file before its
content is ever extracted or handed to an LLM: extension whitelist,
size limit, and content-vs-extension sniffing (catching, for example, an
executable renamed to ``.txt`` to slip past the extension check).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import filetype

from utils.logging_config import get_logger

logger = get_logger(__name__)

# filetype.guess() has no magic-byte signature for plain text, so a None
# guess is the expected, correct outcome for these extensions.
_UNSNIFFABLE_EXTENSIONS = frozenset({".txt", ".md"})

# For extensions filetype CAN fingerprint, the sniffed extension must be
# in this set for the declared extension to be considered legitimate.
_EXPECTED_SNIFFED_EXTENSIONS: dict[str, frozenset[str]] = {
    ".pdf": frozenset({"pdf"}),
    ".docx": frozenset({"docx"}),
}


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating an uploaded file."""

    is_valid: bool
    error_message: str | None = None


def validate_upload(
    filename: str,
    content: bytes,
    *,
    max_size_mb: int,
    allowed_extensions: list[str],
) -> ValidationResult:
    """Validate an uploaded file's extension, size, and actual content type.

    Args:
        filename: The uploaded file's original name.
        content: The uploaded file's raw bytes.
        max_size_mb: Maximum allowed size, in megabytes.
        allowed_extensions: Whitelisted extensions (e.g. [".txt", ".pdf"]).

    Returns:
        A :class:`ValidationResult`. When invalid, ``error_message`` is
        safe to show directly to the end user.
    """
    extension = Path(filename).suffix.lower()

    if extension not in allowed_extensions:
        return ValidationResult(
            False,
            f"Unsupported file type '{extension}'. Allowed types: {', '.join(allowed_extensions)}.",
        )

    if not content:
        return ValidationResult(False, "The uploaded file is empty.")

    size_mb = len(content) / (1024 * 1024)
    if size_mb > max_size_mb:
        return ValidationResult(False, f"File is {size_mb:.1f} MB, which exceeds the {max_size_mb} MB limit.")

    sniff_error = _check_content_matches_extension(extension, content)
    if sniff_error:
        return ValidationResult(False, sniff_error)

    return ValidationResult(True)


def _check_content_matches_extension(extension: str, content: bytes) -> str | None:
    """Return an error message if the file's real content doesn't match its extension."""
    guessed = filetype.guess(content)

    if extension in _UNSNIFFABLE_EXTENSIONS:
        if guessed is not None:
            logger.warning("File declared as '%s' but content sniffed as '%s' - rejecting.", extension, guessed.mime)
            return (
                f"This file is declared as '{extension}' but its content looks like "
                f"'{guessed.mime}', not plain text. Rejected as a possible disguised file."
            )
        return None

    expected = _EXPECTED_SNIFFED_EXTENSIONS.get(extension)
    if expected is None:
        return None  # No sniffing rule defined for this extension; allow.

    if guessed is None or guessed.extension not in expected:
        sniffed_desc = guessed.mime if guessed else "an unrecognized/unknown format"
        logger.warning("File declared as '%s' but content sniffed as '%s' - rejecting.", extension, sniffed_desc)
        return (
            f"This file is declared as '{extension}' but its content looks like "
            f"{sniffed_desc}, not a valid '{extension}' file. Rejected as a possible disguised file."
        )
    return None
