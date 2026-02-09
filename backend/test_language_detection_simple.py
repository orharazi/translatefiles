#!/usr/bin/env python3
"""
Simple test to verify language detection never returns None.
Tests only the language detector utility without full imports.
"""

import sys
import re
from typing import Tuple

# Add parent directory to path
sys.path.insert(0, '/Users/orharazi/traslateFiles/backend')


def test_should_skip_logic():
    """Test the skip translation logic (without SegmentTranslator class)."""
    print("\n" + "="*80)
    print("TEST 1: Skip translation logic")
    print("="*80)

    def should_skip_translation(text: str) -> Tuple[bool, str]:
        """Replicate the logic from SegmentTranslator._should_skip_translation."""
        if not text:
            return (True, "empty_text")

        text_stripped = text.strip()

        if not text_stripped:
            return (True, "whitespace_only")

        if re.match(r'^[\d\s\.,\-\+]+$', text_stripped):
            return (True, "pure_numbers")

        if re.match(r'^[\W_]+$', text_stripped):
            return (True, "pure_punctuation")

        if len(text_stripped) < 2:
            return (True, "too_short")

        return (False, "")

    test_cases = [
        ("", True, "empty_text"),
        ("   ", True, "whitespace_only"),
        ("123", True, "pure_numbers"),
        ("45.67", True, "pure_numbers"),
        ("2024", True, "pure_numbers"),
        ("...", True, "pure_punctuation"),
        ("---", True, "pure_punctuation"),
        ("a", True, "too_short"),
        ("Hello world", False, ""),
        ("Test 123", False, ""),
    ]

    passed = 0
    failed = 0

    for text, expected_skip, expected_reason in test_cases:
        should_skip, reason = should_skip_translation(text)

        if should_skip == expected_skip:
            status = "✅ PASS"
            passed += 1
        else:
            status = "❌ FAIL"
            failed += 1

        print(f"{status} | Text: '{text[:20]}...' | Skip: {should_skip} | Reason: {reason}")

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def test_language_detector():
    """Test language detector never returns None."""
    print("\n" + "="*80)
    print("TEST 2: Language detector never returns None")
    print("="*80)

    try:
        from app.utils.language_detector import get_language_detector
    except Exception as e:
        print(f"❌ FAIL | Could not import language detector: {e}")
        return False

    detector = get_language_detector()

    test_cases = [
        ("", "Empty string"),
        ("   ", "Whitespace only"),
        ("123", "Pure numbers"),
        ("...", "Pure punctuation"),
        ("a", "Single character"),
        ("Hello world", "Normal English text"),
        ("Test text", "Short English"),
        ("@#$%^&", "Special characters"),
    ]

    passed = 0
    failed = 0

    for text, description in test_cases:
        try:
            # Test detect_language
            lang_code, confidence = detector.detect_language(text, default_language='en')

            if lang_code is None or lang_code.strip() == '':
                print(f"❌ FAIL | {description}: detect_language returned None/empty")
                print(f"    Text: '{text}', Result: '{lang_code}'")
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
                print(f"    Text: '{text}', Result: '{lang_code}'")
                failed += 1
            else:
                print(f"✅ PASS | {description}: detect_language_robust '{lang_code}' (confidence: {confidence:.2f})")
                passed += 1

        except Exception as e:
            print(f"❌ FAIL | {description}: Exception occurred: {e}")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def test_pure_numbers_and_punctuation():
    """Test that pure numbers and punctuation are handled correctly."""
    print("\n" + "="*80)
    print("TEST 3: Pure numbers and punctuation handling")
    print("="*80)

    try:
        from app.utils.language_detector import get_language_detector
    except Exception as e:
        print(f"❌ FAIL | Could not import language detector: {e}")
        return False

    detector = get_language_detector()

    edge_cases = [
        "123",
        "456.78",
        "1,234",
        "2024",
        "...",
        "---",
        "•••",
        "***",
        "###",
        "   123   ",
        "  ...  ",
    ]

    passed = 0
    failed = 0

    print("\nTesting edge cases (should return 'en' default):")
    for text in edge_cases:
        try:
            lang_code, confidence = detector.detect_language(text, default_language='en')

            if lang_code and lang_code.strip():
                print(f"✅ PASS | Text: '{text[:20]}...' | Language: '{lang_code}' (confidence: {confidence:.2f})")
                passed += 1
            else:
                print(f"❌ FAIL | Text: '{text[:20]}...' | Language: '{lang_code}' (INVALID!)")
                failed += 1

        except Exception as e:
            print(f"❌ FAIL | Text: '{text[:20]}...' | Exception: {e}")
            failed += 1

    print(f"\nResults: {passed} passed, {failed} failed")
    return failed == 0


def main():
    """Run all tests."""
    print("\n" + "="*80)
    print("LANGUAGE DETECTION COVERAGE TEST SUITE (SIMPLE)")
    print("="*80)

    results = []

    # Run all tests
    results.append(("Skip translation logic", test_should_skip_logic()))
    results.append(("Language detector never returns None", test_language_detector()))
    results.append(("Pure numbers and punctuation", test_pure_numbers_and_punctuation()))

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
        print("\n🎉 ALL TESTS PASSED! Language detection is robust.")
        return 0
    else:
        print(f"\n❌ {total_failed} test suite(s) failed.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
