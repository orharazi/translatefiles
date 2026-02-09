"""
Segment data models for ID-based translation pipeline.

These models represent the core data structures for the 3-stage pipeline:
1. Extraction: Text segments with IDs and styling
2. Translation: ID → translated text mapping
3. Reconstruction: ID-based reinsertion

All models are designed to be deterministic, reversible, and JSON-serializable.
"""

from typing import Optional, Dict, Any, List, Literal
from datetime import datetime
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid


class SegmentType(str, Enum):
    """Type of text segment."""
    PARAGRAPH = "paragraph"
    HEADING = "heading"
    LIST_ITEM = "list_item"
    TABLE_CELL = "table_cell"
    HEADER = "header"
    FOOTER = "footer"
    CAPTION = "caption"
    TEXT_BOX = "text_box"
    OTHER = "other"


class SegmentStatus(str, Enum):
    """Status of a segment in the pipeline."""
    EXTRACTED = "extracted"
    QUEUED = "queued"
    TRANSLATING = "translating"
    TRANSLATED = "translated"
    FAILED = "failed"
    RETRYING = "retrying"
    INSERTED = "inserted"


class BatchStatus(str, Enum):
    """Status of a translation batch."""
    QUEUED = "queued"
    TRANSLATING = "translating"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class SegmentLocation:
    """
    Precise location information for a text segment.

    Stores enough information to recreate the exact position
    and size of the segment in the reconstructed document.
    """
    page_index: int                    # 0-based page number
    x: float                           # Left coordinate
    y: float                           # Top coordinate
    width: float                       # Segment width
    height: float                      # Segment height
    container_type: str = "text_box"   # Type of container
    z_index: int = 0                   # Layering order (0 = bottom)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SegmentLocation':
        """Create from dictionary."""
        return cls(**data)


@dataclass
class SegmentStyling:
    """
    Complete styling information for a text segment.

    Captures all visual properties needed to recreate the segment
    with identical appearance in the reconstructed document.
    """
    font_family: str = "Helvetica"     # Font name
    font_size: float = 12.0            # Font size in points
    font_weight: str = "normal"        # normal, bold
    font_style: str = "normal"         # normal, italic
    color: str = "#000000"             # Hex color code
    alignment: str = "left"            # left, center, right, justify
    rtl: bool = False                  # Right-to-left text direction
    line_height: Optional[float] = None  # Line height (points)
    letter_spacing: Optional[float] = None  # Letter spacing (points)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SegmentStyling':
        """Create from dictionary."""
        return cls(**data)


@dataclass
class ExtractedSegment:
    """
    A single text segment extracted from a document.

    This is the fundamental unit of the translation pipeline.
    Every segment has a unique ID that is preserved through
    extraction → translation → reconstruction.
    """
    id: str                                    # Unique identifier (UUID or structured ID)
    text: str                                  # Original text content
    location: SegmentLocation                  # Position and size
    styling: SegmentStyling                    # Visual styling
    type: SegmentType                          # Segment type
    order: int                                 # Insertion order (for sorting)
    parent_id: Optional[str] = None            # Parent segment ID (for nested structures)
    metadata: Dict[str, Any] = field(default_factory=dict)  # Additional metadata
    status: SegmentStatus = SegmentStatus.EXTRACTED  # Current status

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'text': self.text,
            'location': self.location.to_dict(),
            'styling': self.styling.to_dict(),
            'type': self.type.value,
            'order': self.order,
            'parent_id': self.parent_id,
            'metadata': self.metadata,
            'status': self.status.value
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ExtractedSegment':
        """Create from dictionary."""
        return cls(
            id=data['id'],
            text=data['text'],
            location=SegmentLocation.from_dict(data['location']),
            styling=SegmentStyling.from_dict(data['styling']),
            type=SegmentType(data['type']),
            order=data['order'],
            parent_id=data.get('parent_id'),
            metadata=data.get('metadata', {}),
            status=SegmentStatus(data.get('status', 'extracted'))
        )

    def get_user_friendly_label(self) -> str:
        """Get a user-friendly label for UI display."""
        page_num = self.location.page_index + 1
        type_label = self.type.value.replace('_', ' ').title()
        return f"Page {page_num}, {type_label} (ID: {self.id[:8]}...)"


@dataclass
class ExtractionManifest:
    """
    Complete manifest of extracted segments from a document.

    This is the output of Stage 1 (Extraction) and serves as
    the input for Stage 2 (Translation).
    """
    job_id: str                                # Associated job ID
    segments: List[ExtractedSegment]           # All extracted segments
    total_segments: int                        # Count of segments
    total_chars: int                           # Total character count
    file_type: str                             # Original file type (pdf, docx, etc.)
    original_metadata: Dict[str, Any]          # Original file metadata
    extraction_timestamp: str                  # ISO timestamp

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'job_id': self.job_id,
            'segments': [seg.to_dict() for seg in self.segments],
            'total_segments': self.total_segments,
            'total_chars': self.total_chars,
            'file_type': self.file_type,
            'original_metadata': self.original_metadata,
            'extraction_timestamp': self.extraction_timestamp
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ExtractionManifest':
        """Create from dictionary."""
        return cls(
            job_id=data['job_id'],
            segments=[ExtractedSegment.from_dict(seg) for seg in data['segments']],
            total_segments=data['total_segments'],
            total_chars=data['total_chars'],
            file_type=data['file_type'],
            original_metadata=data['original_metadata'],
            extraction_timestamp=data['extraction_timestamp']
        )

    def get_segment_by_id(self, segment_id: str) -> Optional[ExtractedSegment]:
        """Lookup segment by ID."""
        for seg in self.segments:
            if seg.id == segment_id:
                return seg
        return None

    def validate(self) -> tuple[bool, List[str]]:
        """
        Validate the manifest for completeness and consistency.

        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []

        # Check all segments have unique IDs
        ids = [seg.id for seg in self.segments]
        if len(ids) != len(set(ids)):
            errors.append("Duplicate segment IDs found")

        # Check all segments have text
        empty_segments = [seg.id for seg in self.segments if not seg.text.strip()]
        if empty_segments:
            errors.append(f"Empty text in segments: {empty_segments[:5]}")

        # Check total counts match
        if len(self.segments) != self.total_segments:
            errors.append(f"Segment count mismatch: {len(self.segments)} vs {self.total_segments}")

        actual_chars = sum(len(seg.text) for seg in self.segments)
        if abs(actual_chars - self.total_chars) > 10:  # Allow small tolerance
            errors.append(f"Character count mismatch: {actual_chars} vs {self.total_chars}")

        return (len(errors) == 0, errors)


@dataclass
class TranslationBatch:
    """
    A batch of segments to be translated together.

    Batching improves performance while maintaining the
    strict ID → translation mapping.
    """
    batch_id: str                              # Unique batch identifier
    segment_ids: List[str]                     # IDs of segments in this batch
    original_texts: List[str]                  # Original texts (for context)
    source_language: str                       # Source language code
    target_language: str                       # Target language code
    status: BatchStatus = BatchStatus.QUEUED   # Current status
    retry_count: int = 0                       # Number of retry attempts
    created_at: Optional[datetime] = None      # Creation timestamp

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'batch_id': self.batch_id,
            'segment_ids': self.segment_ids,
            'original_texts': self.original_texts,
            'source_language': self.source_language,
            'target_language': self.target_language,
            'status': self.status.value,
            'retry_count': self.retry_count,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


@dataclass
class TranslatedSegment:
    """
    Translation result for a single segment.

    Maintains the critical ID → translation mapping that
    enables deterministic reconstruction.
    """
    segment_id: str                            # MUST match ExtractedSegment.id
    original_text: str                         # Original text (for verification)
    translated_text: str                       # Translated text
    status: SegmentStatus = SegmentStatus.TRANSLATED  # Translation status
    detected_source_language: Optional[str] = None    # Auto-detected source language code
    source_language_confidence: float = 0.0    # Detection confidence (0.0-1.0)
    error_message: Optional[str] = None        # Error message if failed
    tokens_in: int = 0                         # Input tokens used
    tokens_out: int = 0                        # Output tokens generated
    cost: float = 0.0                          # Cost in USD
    timestamp: Optional[datetime] = None       # Translation timestamp

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'segment_id': self.segment_id,
            'original_text': self.original_text,
            'translated_text': self.translated_text,
            'status': self.status.value,
            'detected_source_language': self.detected_source_language,
            'source_language_confidence': self.source_language_confidence,
            'error_message': self.error_message,
            'tokens_in': self.tokens_in,
            'tokens_out': self.tokens_out,
            'cost': self.cost,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TranslatedSegment':
        """Create from dictionary."""
        timestamp = None
        if data.get('timestamp'):
            timestamp = datetime.fromisoformat(data['timestamp'].replace('Z', '+00:00'))

        return cls(
            segment_id=data['segment_id'],
            original_text=data['original_text'],
            translated_text=data['translated_text'],
            status=SegmentStatus(data.get('status', 'translated')),
            detected_source_language=data.get('detected_source_language'),
            source_language_confidence=data.get('source_language_confidence', 0.0),
            error_message=data.get('error_message'),
            tokens_in=data.get('tokens_in', 0),
            tokens_out=data.get('tokens_out', 0),
            cost=data.get('cost', 0.0),
            timestamp=timestamp
        )


@dataclass
class ReconstructionPlan:
    """
    Plan for reconstructing a document from translated segments.

    This is the input for Stage 3 (Reconstruction) and contains
    everything needed to rebuild the document with translated text.
    """
    job_id: str                                # Associated job ID
    original_manifest: ExtractionManifest      # Original extraction manifest
    translations: List[TranslatedSegment]      # All translated segments
    output_path: str                           # Path for output file
    preserve_layout: bool = True               # Whether to preserve exact layout
    validate_ids: bool = True                  # Whether to enforce strict ID matching

    def get_translation_map(self) -> Dict[str, TranslatedSegment]:
        """Create a lookup map from segment ID to translation."""
        return {trans.segment_id: trans for trans in self.translations}

    def validate(self) -> tuple[bool, List[str]]:
        """
        Validate the reconstruction plan.

        Returns:
            Tuple of (is_valid, list_of_errors)
        """
        errors = []

        translation_map = self.get_translation_map()

        # Check all segments have translations
        missing_translations = []
        for seg in self.original_manifest.segments:
            if seg.id not in translation_map:
                missing_translations.append(seg.id)

        if missing_translations:
            errors.append(f"Missing translations for segments: {missing_translations[:5]}")

        # Check no duplicate translation IDs
        trans_ids = [t.segment_id for t in self.translations]
        if len(trans_ids) != len(set(trans_ids)):
            errors.append("Duplicate segment IDs in translations")

        # Check translation count matches segment count
        if len(self.translations) != self.original_manifest.total_segments:
            errors.append(
                f"Translation count mismatch: {len(self.translations)} vs "
                f"{self.original_manifest.total_segments}"
            )

        return (len(errors) == 0, errors)


def generate_segment_id(job_id: str, page_index: int, segment_index: int) -> str:
    """
    Generate a structured segment ID.

    Format: seg_{job_id_prefix}_{page_index}_{segment_index}
    Example: seg_abc123_0_5 (page 0, segment 5)

    Args:
        job_id: Job identifier
        page_index: 0-based page number
        segment_index: 0-based segment number within page

    Returns:
        Structured segment ID
    """
    job_prefix = job_id[:8] if len(job_id) > 8 else job_id
    return f"seg_{job_prefix}_{page_index}_{segment_index}"


def generate_uuid_segment_id() -> str:
    """
    Generate a UUID-based segment ID.

    Returns:
        UUID segment ID
    """
    return f"seg_{uuid.uuid4().hex[:16]}"
