"""
Base reconstructor interface for rebuilding translated files.

This module defines the abstract base class that all reconstructors must implement.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from pathlib import Path
from dataclasses import dataclass


@dataclass
class ReconstructedFile:
    """
    Container for reconstructed file information.

    Attributes:
        output_path: Path to the reconstructed file
        file_type: Type of the file (pptx, pdf, docx, audio)
        file_size: Size of the reconstructed file in bytes
        metadata: Additional metadata about the reconstruction
    """
    output_path: str
    file_type: str
    file_size: int
    metadata: Dict[str, Any]


class BaseReconstructor(ABC):
    """
    Abstract base class for all file reconstructors.

    All reconstructors must implement the reconstruct() method to rebuild
    files with translated content while preserving original formatting.
    """

    def __init__(self):
        """Initialize the reconstructor."""
        self.supported_types: List[str] = []

    @abstractmethod
    def reconstruct(
        self,
        translated_content: List[str],
        original_metadata: Dict[str, Any],
        output_path: str
    ) -> ReconstructedFile:
        """
        Reconstruct a file with translated content.

        Args:
            translated_content: List of translated text segments
            original_metadata: Metadata from the original parsed file
            output_path: Path where the reconstructed file should be saved

        Returns:
            ReconstructedFile object with output file information

        Raises:
            ReconstructionError: If reconstruction fails
            ValueError: If parameters are invalid
        """
        pass

    def validate_metadata(self, metadata: Dict[str, Any]) -> bool:
        """
        Validate that metadata contains required fields.

        Args:
            metadata: Metadata dictionary to validate

        Returns:
            True if metadata is valid, False otherwise
        """
        # Subclasses should override to add specific validation
        return metadata is not None and isinstance(metadata, dict)

    def validate_structure(self, structure_info: Dict[str, Any]) -> bool:
        """
        Validate that structure info contains required fields.

        Args:
            structure_info: Structure information dictionary to validate

        Returns:
            True if structure info is valid, False otherwise
        """
        # Subclasses should override to add specific validation
        return structure_info is not None and isinstance(structure_info, dict)

    def prepare_output_path(self, output_path: str) -> str:
        """
        Prepare the output path, ensuring directory exists.

        Args:
            output_path: Desired output file path

        Returns:
            Prepared output path
        """
        self.ensure_output_directory(output_path)
        return output_path

    def ensure_output_directory(self, output_path: str) -> None:
        """
        Ensure the output directory exists.

        Args:
            output_path: Path to the output file
        """
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

    def get_file_size(self, file_path: str) -> int:
        """
        Get the size of a file in bytes.

        Args:
            file_path: Path to the file

        Returns:
            File size in bytes
        """
        return Path(file_path).stat().st_size
