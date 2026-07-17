"""
Domain-specific Exception classes for PII Redaction system.
Helps organize custom error types.
"""


class RedactionError(Exception):
    """Base exception class for all redaction system failures."""
    pass


class DocumentReadError(RedactionError):
    """Raised when reading or parsing the source document fails."""
    pass


class DocumentWriteError(RedactionError):
    """Raised when serializing or building the redacted output document fails."""
    pass


class DetectionError(RedactionError):
    """Raised when PII identification execution crashes."""
    pass
