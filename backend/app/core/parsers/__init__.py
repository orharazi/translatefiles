"""Document parsers - PPTX, PDF, DOCX only (no audio)."""

from app.core.parsers.base_parser import BaseParser
from app.core.parsers.pptx_parser import PPTXParser
from app.core.parsers.pdf_parser import PDFParser
from app.core.parsers.docx_parser import DOCXParser

__all__ = [
    "BaseParser",
    "PPTXParser",
    "PDFParser",
    "DOCXParser"
]
