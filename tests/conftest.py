"""
Pytest configuration file.
Defines mock fixtures and environment structures shared across testing modules.
"""

import pytest


@pytest.fixture
def sample_raw_text() -> str:
    """Provides standard mock text with typical PII fields."""
    return (
        "Hello, my name is John Doe. Reach me at john.doe@example.com or call 555-0199. "
        "My SSN is 000-12-3456. I live at 123 Maple Street, Anytown, CA."
    )
