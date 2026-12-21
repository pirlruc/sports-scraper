"""Read a small regulamento PDF after a signature check."""

import io
import logging

from pypdf import PdfReader

# Broken fonts are common in these files and do not stop the text.
logging.getLogger("pypdf").setLevel(logging.ERROR)

MAX_PAGES = 20
MAX_BYTES = 2_000_000


class PdfRejectedError(Exception):
    """The bytes are not a bounded PDF document."""


def extract_pdf_text(body: bytes, *, max_bytes: int = MAX_BYTES, max_pages: int = MAX_PAGES) -> str:
    """Extract text from a PDF that starts with the PDF signature.

    Args:
        body: Document bytes.
        max_bytes: Largest document that is read.
        max_pages: Pages after these are left out.

    Returns:
        Joined page text.

    Raises:
        PdfRejectedError: The document is not a PDF or exceeds a cap.
    """
    if not body.startswith(b"%PDF") or len(body) > max_bytes:
        raise PdfRejectedError("pdf rejected")
    try:
        document = PdfReader(io.BytesIO(body))
        pages = document.pages[:max_pages]
        return "\n".join(page.extract_text() or "" for page in pages)
    except Exception as exc:
        raise PdfRejectedError("pdf rejected") from exc
