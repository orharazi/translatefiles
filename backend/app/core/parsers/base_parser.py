"""
Base parser interface for document and audio file parsing.

This module defines the abstract base class that all parsers must implement.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Any, List, Optional
from pathlib import Path


@dataclass
class ParsedContent:
    """
    Container for parsed content from any file type.

    Attributes:
        text_content: Extracted text content (list for segments/chunks)
        metadata: File-specific metadata (layout, fonts, timing, etc.)
        file_type: Type of the original file (pptx, pdf, docx, audio)
        original_path: Path to the original file
        additional_data: Any additional format-specific data
    """
    text_content: List[str]
    metadata: Dict[str, Any]
    file_type: str
    original_path: str
    additional_data: Optional[Dict[str, Any]] = None


class BaseParser(ABC):
    """
    Abstract base class for all file parsers.

    All parsers must implement the parse() method to extract content
    while preserving structure and formatting information.
    """

    def __init__(self):
        """Initialize the parser."""
        self.supported_extensions: List[str] = []

    @abstractmethod
    def parse(self, file_path: str) -> ParsedContent:
        """
        Parse a file and extract its content with metadata.

        Args:
            file_path: Path to the file to parse

        Returns:
            ParsedContent object containing extracted text and metadata

        Raises:
            FileNotFoundError: If the file doesn't exist
            ParseError: If parsing fails
            ValueError: If file format is not supported
        """
        pass

    def validate_file(self, file_path: str) -> bool:
        """
        Validate that the file exists and has a supported extension.

        Args:
            file_path: Path to the file to validate

        Returns:
            True if file is valid, False otherwise
        """
        path = Path(file_path)

        if not path.exists():
            return False

        if not path.is_file():
            return False

        if self.supported_extensions:
            extension = path.suffix.lower()
            return extension in self.supported_extensions

        return True

    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """
        Get basic file information.

        Args:
            file_path: Path to the file

        Returns:
            Dictionary with file information (name, size, extension)
        """
        path = Path(file_path)

        return {
            "name": path.name,
            "size": path.stat().st_size,
            "extension": path.suffix.lower(),
            "absolute_path": str(path.absolute())
        }
