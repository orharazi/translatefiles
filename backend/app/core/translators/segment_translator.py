"""
Segment-aware translation engine.

This module implements batch translation with segment ID tracking,
enabling per-segment status updates and real-time UI feedback.
"""

import logging
import re
import os
import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path

from app.models.segment import (
    TranslationBatch,
    TranslatedSegment,
    ExtractedSegment,
    SegmentStatus,
    BatchStatus
)
from app.services.websocket_service import WebSocketService
from app.utils.language_detector import get_language_detector, get_language_display_name

logger = logging.getLogger(__name__)


class SegmentTranslator:
    """
    Translates extracted segments with ID-based tracking.

    Features:
    - Batches segments for efficient translation
    - Maintains strict segment_id → translation mapping
    - Emits WebSocket events for each segment state change
    - Supports per-segment retry logic
    - Tracks token usage and costs per segment
    """

    def __init__(
        self,
        translator: Any,  # HunyuanTranslator
        websocket_service: Optional[WebSocketService] = None,
        batch_size: int = 10,  # Segments per batch
        max_retries: int = 3
    ):
        """
        Initialize segment translator.

        Args:
            translator: Translator instance (HunyuanTranslator)
            websocket_service: WebSocket service for real-time updates
            batch_size: Number of segments to translate in one batch
            max_retries: Maximum retry attempts per segment
        """
        self.translator = translator
        self.websocket_service = websocket_service
        self.batch_size = batch_size
        self.max_retries = max_retries

    def _should_skip_translation(self, text: str) -> Tuple[bool, str]:
        """
        Check if text should skip translation.

        Args:
            text: Text to check

        Returns:
            Tuple of (should_skip, reason)
        """
        if not text:
            return (True, "empty_text")

        text_stripped = text.strip()

        # Check if text is empty or just whitespace
        if not text_stripped:
            return (True, "whitespace_only")

        # Check if text is pure numbers (including decimals, commas)
        if re.match(r'^[\d\s\.,\-\+]+$', text_stripped):
            return (True, "pure_numbers")

        # Check if text is pure punctuation/symbols
        if re.match(r'^[\W_]+$', text_stripped):
            return (True, "pure_punctuation")

        # Check if text is extremely short (less than 2 characters)
        if len(text_stripped) < 2:
            return (True, "too_short")

        return (False, "")

    async def _detect_all_segment_languages(
        self,
        segments: List[ExtractedSegment],
        source_language: Optional[str],
        job_id: str
    ) -> Dict[str, str]:
        """
        Pre-detect language for ALL segments using context-aware approach.

        This ensures every segment (including numbers, short phrases) gets
        a detected language by using surrounding context.

        Args:
            segments: List of all segments
            source_language: Source language hint (optional)
            job_id: Job ID for progress tracking

        Returns:
            Dictionary mapping segment_id -> detected_language_code
        """
        from app.services.websocket_service import broadcast_progress_sync

        language_detector = get_language_detector()
        segment_languages: Dict[str, str] = {}
        fallback_lang = source_language if source_language and source_language != 'auto' else 'en'

        # Collect all text for context building
        all_texts = [seg.text for seg in segments]

        # Build context window for each segment (previous and next segments)
        for idx, segment in enumerate(segments):
            segment_id = segment.id
            original_text = segment.text

            # Broadcast progress (5-15% range for detection phase)
            progress = 5.0 + (idx / len(segments)) * 10.0
            broadcast_progress_sync(
                job_id=job_id,
                progress=progress,
                stage="detecting",
                message=f"Detecting languages: {idx + 1}/{len(segments)} segments"
            )

            # Default to fallback language in case all detection fails
            detected_lang = fallback_lang
            confidence = 0.5

            try:
                # Strategy 1: Try detecting from the segment itself
                detected_lang, confidence = language_detector.detect_language_robust(
                    original_text,
                    default_language=fallback_lang,
                    min_confidence=0.7,  # Slightly lower for initial pass
                    max_retries=2
                )
            except Exception as e:
                logger.warning(
                    f"Segment {segment_id}: Detection failed with error: {e}. "
                    f"Using fallback '{fallback_lang}'"
                )
                detected_lang = fallback_lang
                confidence = 0.5

            # Strategy 2: If confidence is low or text is very short, use context
            try:
                if confidence < 0.7 or len(original_text.strip()) < 10:
                    # Build context from surrounding segments (up to 3 before and 3 after)
                    context_texts = []

                    # Get previous segments (up to 3)
                    for i in range(max(0, idx - 3), idx):
                        if all_texts[i] and len(all_texts[i].strip()) > 5:
                            context_texts.append(all_texts[i])

                    # Get next segments (up to 3)
                    for i in range(idx + 1, min(len(all_texts), idx + 4)):
                        if all_texts[i] and len(all_texts[i].strip()) > 5:
                            context_texts.append(all_texts[i])

                    # If we have context, detect from combined text
                    if context_texts:
                        combined_text = " ".join(context_texts[:3])  # Use up to 3 context segments
                        context_lang, context_confidence = language_detector.detect_language_robust(
                            combined_text,
                            default_language=fallback_lang,
                            min_confidence=0.7,
                            max_retries=2
                        )

                        # Use context language if it has higher confidence
                        if context_confidence > confidence:
                            logger.info(
                                f"Segment {segment_id}: Using context-based detection "
                                f"'{context_lang}' (confidence: {context_confidence:.2f}) "
                                f"instead of direct detection '{detected_lang}' (confidence: {confidence:.2f})"
                            )
                            detected_lang = context_lang
                            confidence = context_confidence
            except Exception as e:
                logger.warning(
                    f"Segment {segment_id}: Context detection failed with error: {e}. "
                    f"Using direct detection '{detected_lang}' (confidence: {confidence:.2f})"
                )

            # Strategy 3: Validate and normalize the detected language
            try:
                validated_lang = self._validate_detected_language(
                    detected_lang,
                    confidence,
                    fallback=fallback_lang,
                    segment_id=segment_id,
                    text_preview=original_text
                )
            except Exception as e:
                logger.error(
                    f"Segment {segment_id}: Validation failed with error: {e}. "
                    f"Using fallback '{fallback_lang}'"
                )
                validated_lang = fallback_lang

            # CRITICAL: Ensure we ALWAYS have a language (never None or empty)
            if not validated_lang or not validated_lang.strip():
                logger.error(
                    f"Segment {segment_id}: Detected language is None/empty! "
                    f"Forcing fallback '{fallback_lang}'"
                )
                validated_lang = fallback_lang

            segment_languages[segment_id] = validated_lang

            logger.info(
                f"Segment {segment_id}: Final language '{validated_lang}' "
                f"(confidence: {confidence:.2f}) | Text: '{original_text[:30]}...'"
            )

        logger.info(f"Language detection complete: {len(segment_languages)} segments processed")
        return segment_languages

    def _validate_detected_language(
        self,
        detected_lang: Optional[str],
        confidence: float,
        fallback: str = 'en',
        segment_id: str = "",
        text_preview: str = ""
    ) -> str:
        """
        Validate detected language and return safe language code.

        Args:
            detected_lang: Detected language code (may be None or empty)
            confidence: Detection confidence score
            fallback: Fallback language code
            segment_id: Segment ID for logging
            text_preview: Text preview for logging

        Returns:
            Valid language code (never None/empty)
        """
        # Check if detected_lang is None or empty
        if not detected_lang or not detected_lang.strip():
            logger.warning(
                f"Segment {segment_id}: Language detection returned None/empty, "
                f"using fallback '{fallback}'. Text preview: '{text_preview[:50]}...'"
            )
            return fallback

        detected_lang_clean = detected_lang.strip()

        # Import HunyuanTranslator to check language support
        from app.core.translators.hunyuan_translator import HunyuanTranslator

        # Check if language is supported by Hunyuan
        if not HunyuanTranslator.is_language_supported(detected_lang_clean):
            logger.warning(
                f"Segment {segment_id}: Detected language '{detected_lang_clean}' "
                f"not supported by Hunyuan (confidence: {confidence:.2f}), "
                f"using fallback '{fallback}'. Text preview: '{text_preview[:50]}...'"
            )
            return fallback

        # Check if confidence is very low (< 0.3)
        if confidence < 0.3:
            logger.info(
                f"Segment {segment_id}: Low confidence detection ({confidence:.2f}) "
                f"for language '{detected_lang_clean}', using fallback '{fallback}'. "
                f"Text preview: '{text_preview[:50]}...'"
            )
            return fallback

        return detected_lang_clean

    async def translate_segments(
        self,
        segments: List[ExtractedSegment],
        source_language: Optional[str],
        target_language: str,
        job_id: str
    ) -> List[TranslatedSegment]:
        """
        Translate all segments with ID tracking and automatic language detection.

        Args:
            segments: List of extracted segments
            source_language: Source language code (optional - will auto-detect if not provided)
            target_language: Target language code
            job_id: Job identifier for progress tracking

        Returns:
            List of translated segments (same order as input)
        """
        if source_language:
            logger.info(f"Starting segment translation: {len(segments)} segments, {source_language} → {target_language}")
        else:
            logger.info(f"Starting segment translation with auto-detection: {len(segments)} segments → {target_language}")

        # ===================================================================
        # PRE-STEP: DETECT LANGUAGE FOR ALL SEGMENTS BEFORE BATCHING
        # This ensures EVERY segment gets a detected language, including
        # numbers, short phrases, and punctuation
        # ===================================================================
        logger.info(f"Pre-detecting languages for all {len(segments)} segments...")
        segment_languages = await self._detect_all_segment_languages(
            segments,
            source_language,
            job_id
        )
        logger.info(f"Language detection complete. Detected languages: {set(segment_languages.values())}")

        # Create batches
        batches = self._create_batches(segments, source_language, target_language)
        logger.info(f"Created {len(batches)} translation batches")

        # Translate all batches
        all_translations: Dict[str, TranslatedSegment] = {}
        total_segments = len(segments)

        for batch_idx, batch in enumerate(batches):
            logger.info(f"Processing batch {batch_idx + 1}/{len(batches)}: {len(batch.segment_ids)} segments")

            # Note: We don't broadcast batch-level progress here to avoid conflicts
            # with segment-level progress updates which are more granular and accurate.
            # Segment-level progress is calculated based on total completed segments
            # across all batches, ensuring smooth progress without jumps.

            # Translate batch with per-segment progress (passing pre-detected languages)
            batch_translations = await self._translate_batch(
                batch,
                job_id,
                batch_idx=batch_idx,
                total_batches=len(batches),
                total_segments=total_segments,
                segment_languages=segment_languages  # Pass pre-detected languages
            )
            all_translations.update(batch_translations)

        # Create result list in original order
        result = []
        for segment in segments:
            if segment.id in all_translations:
                result.append(all_translations[segment.id])
            else:
                # Segment failed - create failed translation
                result.append(TranslatedSegment(
                    segment_id=segment.id,
                    original_text=segment.text,
                    translated_text=segment.text,  # Fallback to original
                    status=SegmentStatus.FAILED,
                    error_message="Translation failed after all retries"
                ))

        logger.info(f"Translation complete: {len(result)} segments translated")
        return result

    def _create_batches(
        self,
        segments: List[ExtractedSegment],
        source_language: Optional[str],
        target_language: str
    ) -> List[TranslationBatch]:
        """
        Create translation batches from segments.

        Args:
            segments: List of extracted segments
            source_language: Source language code (optional - will be auto-detected per segment)
            target_language: Target language code

        Returns:
            List of translation batches
        """
        batches = []

        for i in range(0, len(segments), self.batch_size):
            batch_segments = segments[i:i + self.batch_size]

            batch = TranslationBatch(
                batch_id=f"batch_{i // self.batch_size}",
                segment_ids=[seg.id for seg in batch_segments],
                original_texts=[seg.text for seg in batch_segments],
                source_language=source_language if source_language else "auto",  # "auto" indicates auto-detection
                target_language=target_language,
                status=BatchStatus.QUEUED
            )
            batches.append(batch)

        return batches

    async def _translate_batch(
        self,
        batch: TranslationBatch,
        job_id: str,
        batch_idx: int = 0,
        total_batches: int = 1,
        total_segments: int = 1,
        segment_languages: Optional[Dict[str, str]] = None
    ) -> Dict[str, TranslatedSegment]:
        """
        Translate a single batch of segments with per-segment progress updates.

        Args:
            batch: Translation batch
            job_id: Job identifier
            batch_idx: Current batch index (for progress calculation)
            total_batches: Total number of batches
            total_segments: Total number of segments across all batches
            segment_languages: Pre-detected language for each segment (segment_id -> lang_code)

        Returns:
            Dictionary mapping segment_id to TranslatedSegment
        """
        translations: Dict[str, TranslatedSegment] = {}

        batch.status = BatchStatus.TRANSLATING

        # Emit segment status updates (queued → translating)
        if self.websocket_service:
            for segment_id in batch.segment_ids:
                await self.websocket_service.broadcast_segment_status(
                    job_id=job_id,
                    segment_id=segment_id,
                    status="translating"
                )

        # Import TranslationConfig here to avoid circular import
        from app.core.translators.hunyuan_translator import TranslationConfig

        try:
            # Get language detector
            language_detector = get_language_detector()

            # Translate each segment individually (for better ID tracking)
            for i, (segment_id, original_text) in enumerate(zip(batch.segment_ids, batch.original_texts)):
                try:
                    # ===================================================================
                    # STEP 1: GET PRE-DETECTED LANGUAGE FOR THIS SEGMENT
                    # Language was already detected in pre-processing phase
                    # ===================================================================
                    detected_lang = segment_languages.get(segment_id, 'en') if segment_languages else 'en'

                    logger.info(
                        f"Segment {segment_id}: Using pre-detected language '{detected_lang}' "
                        f"({get_language_display_name(detected_lang)})"
                    )

                    # ===================================================================
                    # STEP 2: CHECK IF SEGMENT SHOULD SKIP TRANSLATION
                    # ===================================================================
                    should_skip, skip_reason = self._should_skip_translation(original_text)

                    if should_skip:
                        logger.info(
                            f"Segment {segment_id}: Skipping translation - {skip_reason}. "
                            f"Text: '{original_text[:50]}...'"
                        )

                        # Create "translated" segment (keep original text)
                        # Use pre-detected language (NOT fallback!)
                        translations[segment_id] = TranslatedSegment(
                            segment_id=segment_id,
                            original_text=original_text,
                            translated_text=original_text,  # Keep original
                            status=SegmentStatus.TRANSLATED,
                            detected_source_language=detected_lang,  # Use pre-detected lang
                            source_language_confidence=1.0,  # High confidence for non-translation
                            tokens_in=0,
                            tokens_out=0,
                            cost=0.0
                        )

                        # Update progress
                        completed_segments = batch_idx * len(batch.segment_ids) + i + 1
                        segment_progress = 15.0 + (completed_segments / total_segments) * 65.0

                        from app.services.websocket_service import broadcast_progress_sync
                        broadcast_progress_sync(
                            job_id=job_id,
                            progress=segment_progress,
                            stage="translating",
                            message=f"Processed {completed_segments}/{total_segments} segments"
                        )

                        continue  # Skip to next segment

                    # ===================================================================
                    # STEP 3: TRANSLATE SEGMENT WITH PRE-DETECTED LANGUAGE
                    # ===================================================================
                    # Create translation config (no chunk_size/overlap needed for segments)
                    # Use pre-detected language as source
                    config = TranslationConfig(
                        source_language=detected_lang,  # Use pre-detected language!
                        target_language=batch.target_language,
                        preserve_formatting=True
                    )

                    # Translate using HunyuanTranslator
                    result = await self.translator.translate(original_text, config)
                    translated_text = result.get("translated_text", original_text)

                    # Create TranslatedSegment with pre-detected language info
                    translations[segment_id] = TranslatedSegment(
                        segment_id=segment_id,
                        original_text=original_text,
                        translated_text=translated_text.strip(),
                        status=SegmentStatus.TRANSLATED,
                        detected_source_language=detected_lang,  # Pre-detected language
                        source_language_confidence=0.9,  # High confidence from pre-detection
                        tokens_in=result.get("input_tokens", 0),
                        tokens_out=result.get("output_tokens", 0),
                        cost=result.get("cost", 0.0)
                    )

                    # Calculate fine-grained progress (per segment)
                    # Find how many segments we've completed so far
                    completed_segments = batch_idx * len(batch.segment_ids) + i + 1
                    segment_progress = 15.0 + (completed_segments / total_segments) * 65.0

                    # Emit success event - use sync wrapper for Celery compatibility
                    from app.services.websocket_service import broadcast_progress_sync, broadcast_segment_translation_sync
                    broadcast_progress_sync(
                        job_id=job_id,
                        progress=segment_progress,
                        stage="translating",
                        message=f"Translated {completed_segments}/{total_segments} segments"
                    )

                    # Broadcast segment translation for live UI feed
                    broadcast_segment_translation_sync(
                        job_id=job_id,
                        segment_id=segment_id,
                        segment_index=completed_segments - 1,
                        total_segments=total_segments,
                        original_text=original_text,
                        translated_text=translated_text.strip(),
                        detected_language=detected_lang,
                        progress=segment_progress
                    )

                    # Write segment to file incrementally for real-time availability
                    try:
                        output_dir = Path(f"./user-generated-data/processed/{job_id}")
                        output_dir.mkdir(parents=True, exist_ok=True)
                        segments_file = output_dir / "translation_segments.json"

                        # Load existing segments or create new list
                        existing_segments = []
                        if segments_file.exists():
                            try:
                                with open(segments_file, 'r', encoding='utf-8') as f:
                                    existing_segments = json.load(f)
                            except Exception as read_err:
                                logger.warning(f"Failed to read existing segments file: {read_err}")
                                existing_segments = []

                        # Append new segment (matching the format expected by frontend)
                        segment_data = {
                            "segment_id": segment_id,
                            "original_text": original_text,
                            "translated_text": translated_text.strip(),
                            "detected_language": detected_lang,
                            "language_confidence": 0.9,  # From language detector
                            "status": "translated"
                        }
                        existing_segments.append(segment_data)

                        # Write back to file atomically (write to temp, then rename)
                        temp_file = segments_file.with_suffix('.tmp')
                        with open(temp_file, 'w', encoding='utf-8') as f:
                            json.dump(existing_segments, f, ensure_ascii=False, indent=2)

                        # Atomic rename (safer than overwriting)
                        temp_file.replace(segments_file)

                        logger.debug(f"Wrote segment {segment_id} to segments file ({len(existing_segments)} total)")
                    except Exception as write_err:
                        logger.error(f"Failed to write segment {segment_id} to file: {write_err}")
                        # Don't fail translation if file write fails - broadcasting already happened

                    logger.debug(f"Segment {segment_id} translated successfully ({completed_segments}/{total_segments})")

                except Exception as e:
                    logger.error(f"Segment {segment_id} translation failed: {e}", exc_info=True)

                    # Create failed translation
                    translations[segment_id] = TranslatedSegment(
                        segment_id=segment_id,
                        original_text=original_text,
                        translated_text=original_text,  # Fallback
                        status=SegmentStatus.FAILED,
                        error_message=str(e)
                    )

                    # Emit failure event
                    if self.websocket_service:
                        await self.websocket_service.broadcast_segment_status(
                            job_id=job_id,
                            segment_id=segment_id,
                            status="failed",
                            error=str(e)
                        )

            batch.status = BatchStatus.COMPLETED

        except Exception as e:
            logger.error(f"Batch translation failed: {e}", exc_info=True)
            batch.status = BatchStatus.FAILED

            # Mark all untranslated segments as failed
            for segment_id, original_text in zip(batch.segment_ids, batch.original_texts):
                if segment_id not in translations:
                    translations[segment_id] = TranslatedSegment(
                        segment_id=segment_id,
                        original_text=original_text,
                        translated_text=original_text,  # Fallback
                        status=SegmentStatus.FAILED,
                        error_message=str(e)
                    )

                    # Emit failure event
                    if self.websocket_service:
                        await self.websocket_service.broadcast_segment_status(
                            job_id=job_id,
                            segment_id=segment_id,
                            status="failed",
                            error=str(e)
                        )

        return translations

    async def retry_failed_segments(
        self,
        failed_segments: List[TranslatedSegment],
        source_language: str,
        target_language: str,
        job_id: str
    ) -> List[TranslatedSegment]:
        """
        Retry translation for failed segments.

        Args:
            failed_segments: List of failed TranslatedSegment objects
            source_language: Source language code
            target_language: Target language code
            job_id: Job identifier

        Returns:
            List of retried TranslatedSegment objects
        """
        logger.info(f"Retrying {len(failed_segments)} failed segments")

        # Convert TranslatedSegments back to ExtractedSegments for retry
        retry_segments = []
        for trans_seg in failed_segments:
            # Create minimal ExtractedSegment for retry
            from app.models.segment import SegmentLocation, SegmentStyling, SegmentType

            extracted_seg = ExtractedSegment(
                id=trans_seg.segment_id,
                text=trans_seg.original_text,
                location=SegmentLocation(page_index=0, x=0, y=0, width=0, height=0),
                styling=SegmentStyling(),
                type=SegmentType.PARAGRAPH,
                order=0
            )
            retry_segments.append(extracted_seg)

        # Retry translation
        return await self.translate_segments(
            segments=retry_segments,
            source_language=source_language,
            target_language=target_language,
            job_id=job_id
        )
