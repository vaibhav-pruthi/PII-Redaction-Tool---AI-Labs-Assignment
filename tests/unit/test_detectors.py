"""
Unit tests for PII Detectors.
"""

from detectors.regex import RegexDetector
from detectors.ner import NERDetector


def test_regex_detector_matches(sample_raw_text: str) -> None:
    """Verifies that RegexDetector correctly extracts structured patterns."""
    pass


def test_ner_detector_matches(sample_raw_text: str) -> None:
    """Verifies that NERDetector extracts context-sensitive values."""
    pass


def test_luhn_algorithm_validation() -> None:
    """Validates Luhn checker filters valid and invalid credit cards."""
    pass
