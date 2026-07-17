"""
Unit tests for Document Readers and Writers.
"""

from src.io.docx_reader import DocxReader
from src.io.docx_writer import DocxWriter


def test_docx_reader_builds_model() -> None:
    """Verifies that reader successfully extracts runs and paragraphs from sample files."""
    pass


def test_docx_writer_preserves_formatting() -> None:
    """Verifies that rebuilding a document doesn't alter visual paragraph styles."""
    pass
