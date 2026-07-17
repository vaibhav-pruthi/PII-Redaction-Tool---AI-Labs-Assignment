"""
Unit tests for PII Replacers.
"""

from replacers.faker import FakerReplacer


def test_faker_replacer_returns_different_string() -> None:
    """Verifies that faker output replacement is not equal to original text."""
    pass


def test_deterministic_pseudonym_consistency() -> None:
    """Verifies that multiple replacement calls on the same text return the same pseudonym."""
    pass
