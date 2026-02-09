"""
Text chunking utilities for batch processing.

Provides functions to split large texts into manageable chunks with overlap
for context preservation, estimate token counts, and merge translated chunks.
"""

import re
from typing import List, Tuple, Optional
import structlog

logger = structlog.get_logger(__name__)


class TextChunk:
    """
    Represents a chunk of text with metadata.
    """

    def __init__(
        self,
        text: str,
        index: int,
        start_pos: int,
        end_pos: int,
        estimated_tokens: int
    ):
        """
        Initialize a text chunk.

        Args:
            text: The chunk text
            index: Chunk index (0-based)
            start_pos: Start position in original text
            end_pos: End position in original text
            estimated_tokens: Estimated token count
        """
        self.text = text
        self.index = index
        self.start_pos = start_pos
        self.end_pos = end_pos
        self.estimated_tokens = estimated_tokens

        # Will be populated after translation
        self.translated_text: Optional[str] = None
        self.summary: Optional[str] = None


def estimate_tokens(text: str) -> int:
    """
    Estimate the number of tokens in text.

    Uses a simple heuristic: ~4 characters per token for English,
    adjusted for other languages. This is an approximation.

    Args:
        text: Text to estimate tokens for

    Returns:
        Estimated number of tokens
    """
    if not text:
        return 0

    # Count words and characters
    words = len(text.split())
    chars = len(text)

    # Heuristic: average of word count and char count / 4
    # This approximates the actual token count reasonably well
    estimated = int((words + chars / 4) / 2)

    return max(1, estimated)  # At least 1 token


def chunk_text(
    text: str,
    chunk_size: int = 1500,
    overlap_size: int = 100,
    preserve_paragraphs: bool = True
) -> List[TextChunk]:
    """
    Split text into chunks with overlap for context preservation.

    Attempts to split at natural boundaries (paragraphs, sentences)
    rather than mid-sentence for better translation quality.

    Args:
        text: Text to chunk
        chunk_size: Target size of each chunk in tokens
        overlap_size: Overlap between chunks in tokens
        preserve_paragraphs: Try to split at paragraph boundaries

    Returns:
        List of TextChunk objects
    """
    if not text or not text.strip():
        logger.warning("chunk_text_called_with_empty_text")
        return []

    text = text.strip()
    total_tokens = estimate_tokens(text)

    logger.info(
        "chunking_text",
        text_length=len(text),
        estimated_tokens=total_tokens,
        chunk_size=chunk_size,
        overlap_size=overlap_size
    )

    # If text is small enough, return as single chunk
    if total_tokens <= chunk_size:
        logger.info("text_fits_in_single_chunk")
        return [TextChunk(
            text=text,
            index=0,
            start_pos=0,
            end_pos=len(text),
            estimated_tokens=total_tokens
        )]

    chunks = []

    if preserve_paragraphs:
        chunks = _chunk_by_paragraphs(text, chunk_size, overlap_size)
    else:
        chunks = _chunk_by_tokens(text, chunk_size, overlap_size)

    logger.info(
        "chunking_completed",
        chunk_count=len(chunks),
        avg_chunk_size=sum(c.estimated_tokens for c in chunks) / len(chunks) if chunks else 0
    )

    return chunks


def _chunk_by_paragraphs(
    text: str,
    chunk_size: int,
    overlap_size: int
) -> List[TextChunk]:
    """
    Chunk text by paragraph boundaries.

    Args:
        text: Text to chunk
        chunk_size: Target chunk size in tokens
        overlap_size: Overlap size in tokens

    Returns:
        List of TextChunk objects
    """
    # Split into paragraphs (double newline or single newline)
    paragraphs = re.split(r'\n\s*\n|\n', text)

    chunks = []
    current_chunk_paragraphs = []
    current_chunk_tokens = 0
    current_pos = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        para_tokens = estimate_tokens(para)

        # If single paragraph is larger than chunk size, split it
        if para_tokens > chunk_size:
            # First, flush current chunk if any
            if current_chunk_paragraphs:
                chunk_text = "\n\n".join(current_chunk_paragraphs)
                chunks.append(TextChunk(
                    text=chunk_text,
                    index=len(chunks),
                    start_pos=current_pos - len(chunk_text),
                    end_pos=current_pos,
                    estimated_tokens=current_chunk_tokens
                ))
                current_chunk_paragraphs = []
                current_chunk_tokens = 0

            # Split large paragraph by sentences
            sentences = _split_into_sentences(para)
            sentence_chunk = []
            sentence_tokens = 0

            for sentence in sentences:
                sent_tokens = estimate_tokens(sentence)

                if sentence_tokens + sent_tokens > chunk_size and sentence_chunk:
                    # Create chunk from accumulated sentences
                    chunk_text = " ".join(sentence_chunk)
                    chunks.append(TextChunk(
                        text=chunk_text,
                        index=len(chunks),
                        start_pos=current_pos,
                        end_pos=current_pos + len(chunk_text),
                        estimated_tokens=sentence_tokens
                    ))
                    current_pos += len(chunk_text)

                    # Keep overlap
                    overlap_sentences = _get_overlap_sentences(
                        sentence_chunk,
                        overlap_size
                    )
                    sentence_chunk = overlap_sentences + [sentence]
                    sentence_tokens = sum(estimate_tokens(s) for s in sentence_chunk)
                else:
                    sentence_chunk.append(sentence)
                    sentence_tokens += sent_tokens

            # Add remaining sentences as chunk
            if sentence_chunk:
                chunk_text = " ".join(sentence_chunk)
                chunks.append(TextChunk(
                    text=chunk_text,
                    index=len(chunks),
                    start_pos=current_pos,
                    end_pos=current_pos + len(chunk_text),
                    estimated_tokens=sentence_tokens
                ))
                current_pos += len(chunk_text)

        # Paragraph fits, try to add to current chunk
        elif current_chunk_tokens + para_tokens <= chunk_size:
            current_chunk_paragraphs.append(para)
            current_chunk_tokens += para_tokens
            current_pos += len(para) + 2  # +2 for \n\n

        # Current chunk is full, start new one
        else:
            if current_chunk_paragraphs:
                chunk_text = "\n\n".join(current_chunk_paragraphs)
                chunks.append(TextChunk(
                    text=chunk_text,
                    index=len(chunks),
                    start_pos=current_pos - len(chunk_text),
                    end_pos=current_pos,
                    estimated_tokens=current_chunk_tokens
                ))

                # Add overlap from end of previous chunk
                overlap_text = _get_overlap_text(chunk_text, overlap_size)
                current_chunk_paragraphs = [overlap_text, para] if overlap_text else [para]
                current_chunk_tokens = estimate_tokens(overlap_text) + para_tokens if overlap_text else para_tokens
            else:
                current_chunk_paragraphs = [para]
                current_chunk_tokens = para_tokens

            current_pos += len(para) + 2

    # Add remaining chunk
    if current_chunk_paragraphs:
        chunk_text = "\n\n".join(current_chunk_paragraphs)
        chunks.append(TextChunk(
            text=chunk_text,
            index=len(chunks),
            start_pos=current_pos - len(chunk_text),
            end_pos=current_pos,
            estimated_tokens=current_chunk_tokens
        ))

    return chunks


def _chunk_by_tokens(
    text: str,
    chunk_size: int,
    overlap_size: int
) -> List[TextChunk]:
    """
    Chunk text by token count without preserving structure.

    Args:
        text: Text to chunk
        chunk_size: Target chunk size in tokens
        overlap_size: Overlap size in tokens

    Returns:
        List of TextChunk objects
    """
    words = text.split()
    chunks = []

    # Approximate: 1.5 words per token
    words_per_chunk = int(chunk_size * 1.5)
    words_overlap = int(overlap_size * 1.5)

    start_idx = 0

    while start_idx < len(words):
        end_idx = min(start_idx + words_per_chunk, len(words))
        chunk_words = words[start_idx:end_idx]
        chunk_text = " ".join(chunk_words)

        chunks.append(TextChunk(
            text=chunk_text,
            index=len(chunks),
            start_pos=start_idx,
            end_pos=end_idx,
            estimated_tokens=estimate_tokens(chunk_text)
        ))

        # Move forward by chunk size minus overlap
        start_idx = end_idx - words_overlap

        # Prevent infinite loop
        if start_idx >= end_idx:
            start_idx = end_idx

    return chunks


def _split_into_sentences(text: str) -> List[str]:
    """
    Split text into sentences.

    Args:
        text: Text to split

    Returns:
        List of sentences
    """
    # Simple sentence splitting (can be improved with NLP libraries)
    sentences = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sentences if s.strip()]


def _get_overlap_sentences(sentences: List[str], overlap_tokens: int) -> List[str]:
    """
    Get sentences from end of list that fit in overlap size.

    Args:
        sentences: List of sentences
        overlap_tokens: Target overlap size in tokens

    Returns:
        List of sentences for overlap
    """
    overlap = []
    tokens = 0

    for sentence in reversed(sentences):
        sent_tokens = estimate_tokens(sentence)
        if tokens + sent_tokens > overlap_tokens:
            break
        overlap.insert(0, sentence)
        tokens += sent_tokens

    return overlap


def _get_overlap_text(text: str, overlap_tokens: int) -> str:
    """
    Get text from end that fits in overlap size.

    Args:
        text: Full text
        overlap_tokens: Target overlap size in tokens

    Returns:
        Overlap text
    """
    sentences = _split_into_sentences(text)
    overlap_sentences = _get_overlap_sentences(sentences, overlap_tokens)
    return " ".join(overlap_sentences)


def merge_chunks(chunks: List[TextChunk]) -> str:
    """
    Merge translated chunks back into single text.

    Removes overlapping sections to avoid duplication.

    Args:
        chunks: List of translated TextChunk objects

    Returns:
        Merged translated text
    """
    if not chunks:
        return ""

    if len(chunks) == 1:
        return chunks[0].translated_text or ""

    logger.info("merging_chunks", chunk_count=len(chunks))

    merged_parts = []

    for i, chunk in enumerate(chunks):
        if chunk.translated_text is None:
            logger.warning("chunk_missing_translation", chunk_index=i)
            continue

        # For first chunk, use full translation
        if i == 0:
            merged_parts.append(chunk.translated_text)
        else:
            # For subsequent chunks, try to remove overlap
            # This is approximate - we remove a portion from the beginning
            prev_chunk = chunks[i - 1]

            if prev_chunk.translated_text:
                # Estimate overlap based on original overlap ratio
                overlap_ratio = 0.1  # ~10% overlap
                skip_chars = int(len(chunk.translated_text) * overlap_ratio)

                # Find a good break point (sentence, paragraph)
                skip_text = chunk.translated_text[skip_chars:]

                # Try to find sentence boundary
                match = re.search(r'^[^.!?]*[.!?]\s*', skip_text)
                if match:
                    skip_text = skip_text[match.end():]

                merged_parts.append(skip_text)
            else:
                merged_parts.append(chunk.translated_text)

    merged_text = "\n\n".join(merged_parts)

    logger.info(
        "chunks_merged",
        original_chunks=len(chunks),
        merged_length=len(merged_text)
    )

    return merged_text


def get_chunking_stats(chunks: List[TextChunk]) -> dict:
    """
    Get statistics about chunks.

    Args:
        chunks: List of TextChunk objects

    Returns:
        Dictionary with statistics
    """
    if not chunks:
        return {
            "total_chunks": 0,
            "total_tokens": 0,
            "avg_tokens": 0,
            "min_tokens": 0,
            "max_tokens": 0
        }

    token_counts = [c.estimated_tokens for c in chunks]

    return {
        "total_chunks": len(chunks),
        "total_tokens": sum(token_counts),
        "avg_tokens": sum(token_counts) / len(token_counts),
        "min_tokens": min(token_counts),
        "max_tokens": max(token_counts)
    }
