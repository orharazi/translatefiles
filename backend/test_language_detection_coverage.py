#!/usr/bin/env python3
"""
Test script to verify 100% language detection coverage.

Tests edge cases that previously caused missing language detection:
- Empty strings
- Pure numbers
- Pure punctuation
- Very short text
- Special characters
- Whitespace-only text
"""

import sys
import asyncio
from typing import List, Tuple

# Add parent directory to path
sys.path.insert(0, '/Users/orharazi/traslateFiles/backend')

from app.core.translators.segment_translator import SegmentTranslator
from app.utils.language_detector import get_language_detector


def test_should_skip_translation():
    """Test _should_skip_translation helper method."""
    print("\n" + "="*80)
    print("TEST 1: _should_skip_translation() method")
    print("="*80)

    # Create dummy translator for testing
    class DummyTranslator:
        pass

    translator = SegmentTranslator(
        translator=DummyTranslator(),
        websocket_service=None,
        batch_size=10
    )

    test_cases = [
        ("", "empty_text", True),
        ("   ", "whitespace_only", True),
        ("123", "pure_numbers", True),
        ("45.67", "pure_numbers", True),
        ("2024", "pure_numbers", True),
        ("1,234.56", "pure_numbers", True),
        ("...", "pure_punctuation", True),
        ("---", "pure_punctuation", True),
        ("•••", "pure_punctuation", True),
        ("@#$%", "pure_punctuation", True),
        ("a", "too_short", True),
        ("Hello world", "", False),
        ("Test 123", "", False),
        ("עברית", "", False),
        ("مرحبا", "", False),
    ]

    passed = 0
    failed = 0

    for text, expected_reason, expected_skip in test_cases:
        should_skip, reason = translator._should_skip_translation(text)

        status = "✅ PASS" if should_skip == expected_skip else "❌ FAIL"
        if should_skip == expected_skip:
            passed += 1
        else:
            failed += 1

        print(f"{status} | Text: '{text[:20]}...' | Skip: {should_skip} | Reason: {reason}")

        if should_skip != expected_skip:
            print(f"    Expected skip={expected_skip}, got {should_skip}")

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def test_validate_detected_language():
    """Test _validate_detected_language helper method."""
    print("\n" + "="*80)
    print("TEST 2: _validate_detected_language() method")
    print("="*80)

    class DummyTranslator:
        pass

    translator = SegmentTranslator(
        translator=DummyTranslator(),
        websocket_service=None,
        batch_size=10
    )

    test_cases = [
        (None, 0.9, "en", "en", "None should return fallback"),
        ("", 0.9, "en", "en", "Empty string should return fallback"),
        ("   ", 0.9, "en", "en", "Whitespace should return fallback"),
        ("xyz", 0.9, "en", "en", "Unsupported language should return fallback"),
        ("en", 0.9, "en", "en", "Valid language should pass"),
        ("he", 0.85, "en", "he", "Valid Hebrew should pass"),
        ("en", 0.1, "en", "en", "Low confidence should return fallback"),
    ]

    passed = 0
    failed = 0

    for detected, confidence, fallback, expected, description in test_cases:
        result = translator._validate_detected_language(
            detected,
            confidence,
            fallback=fallback,
            segment_id="test_seg",
            text_preview="test text"
        )

        status = "✅ PASS" if result == expected else "❌ FAIL"
        if result == expected:
            passed += 1
        else:
            failed += 1

        print(f"{status} | {description}")
        print(f"    Input: detected='{detected}', confidence={confidence}, fallback='{fallback}'")
        print(f"    Result: '{result}' (expected: '{expected}')")

        if result != expected:
            print(f"    ❌ MISMATCH!")

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def test_language_detector_never_returns_none():
    """Test that language detector NEVER returns None."""
    print("\n" + "="*80)
    print("TEST 3: Language detector never returns None")
    print("="*80)

    detector = get_language_detector()

    test_cases = [
        ("", "Empty string"),
        ("   ", "Whitespace only"),
        ("123", "Pure numbers"),
        ("...", "Pure punctuation"),
        ("a", "Single character"),
        ("Hello world", "Normal English text"),
        ("שלום עולם", "Hebrew text"),
        ("مرحبا بك", "Arabic text"),
        ("2024年", "Mixed numbers and characters"),
        ("@#$%^&", "Special characters"),
    ]

    passed = 0
    failed = 0

    for text, description in test_cases:
        # Test detect_language
        lang_code, confidence = detector.detect_language(text, default_language='en')

        if lang_code is None or lang_code.strip() == '':
            print(f"❌ FAIL | {description}: detect_language returned None/empty")
            print(f"    Text: '{text}', Result: '{lang_code}', Confidence: {confidence}")
            failed += 1
        else:
            print(f"✅ PASS | {description}: '{lang_code}' (confidence: {confidence:.2f})")
            passed += 1

        # Test detect_language_robust
        lang_code, confidence = detector.detect_language_robust(
            text,
            default_language='en',
            min_confidence=0.8,
            max_retries=3
        )

        if lang_code is None or lang_code.strip() == '':
            print(f"❌ FAIL | {description}: detect_language_robust returned None/empty")
            print(f"    Text: '{text}', Result: '{lang_code}', Confidence: {confidence}")
            failed += 1
        else:
            print(f"✅ PASS | {description}: detect_language_robust '{lang_code}' (confidence: {confidence:.2f})")
            passed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def test_edge_cases_integration():
    """Test edge cases with full integration."""
    print("\n" + "="*80)
    print("TEST 4: Edge cases integration test")
    print("="*80)

    detector = get_language_detector()

    class DummyTranslator:
        pass

    translator = SegmentTranslator(
        translator=DummyTranslator(),
        websocket_service=None,
        batch_size=10
    )

    # Test edge cases end-to-end
    edge_cases = [
        "",
        "   ",
        "123",
        "2024",
        "...",
        "---",
        "•",
        "@",
        "a",
        "Test",
        "Hello world this is a test",
    ]

    print("\nTesting edge cases end-to-end:")
    passed = 0
    failed = 0

    for text in edge_cases:
        # Step 1: Check if should skip
        should_skip, reason = translator._should_skip_translation(text)

        if should_skip:
            print(f"✅ SKIP | Text: '{text[:30]}...' | Reason: {reason}")
            passed += 1
        else:
            # Step 2: Detect language
            detected_lang, confidence = detector.detect_language_robust(
                text,
                default_language='en',
                min_confidence=0.8
            )

            # Step 3: Validate detected language
            validated_lang = translator._validate_detected_language(
                detected_lang,
                confidence,
                fallback='en',
                segment_id='test',
                text_preview=text
            )

            if validated_lang and validated_lang.strip():
                print(f"✅ PASS | Text: '{text[:30]}...' | Language: '{validated_lang}' (confidence: {confidence:.2f})")
                passed += 1
            else:
                print(f"❌ FAIL | Text: '{text[:30]}...' | Language: '{validated_lang}' (INVALID!)")
                failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def main():
    """Run all tests."""
    print("\n" + "="*80)
    print("LANGUAGE DETECTION 100% COVERAGE TEST SUITE")
    print("="*80)

    results = []

    # Run all tests
    results.append(("_should_skip_translation", test_should_skip_translation()))
    results.append(("_validate_detected_language", test_validate_detected_language()))
    results.append(("Language detector never returns None", test_language_detector_never_returns_none()))
    results.append(("Edge cases integration", test_edge_cases_integration()))

    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)

    total_passed = sum(1 for _, passed in results if passed)
    total_failed = len(results) - total_passed

    for test_name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{status} | {test_name}")

    print(f"\nOverall: {total_passed}/{len(results)} test suites passed")

    if total_failed == 0:
        print("\n🎉 ALL TESTS PASSED! 100% language detection coverage achieved.")
        return 0
    else:
        print(f"\n❌ {total_failed} test suite(s) failed. Please review.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
