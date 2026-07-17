"""
Regex-based PII Detector.
Identifies structured patterns (SSN, credit card, email, IP address, etc.).
"""

import re
import logging
from typing import List, Dict
from detectors.base import BaseDetector, PIIEntity

logger = logging.getLogger(__name__)


class RegexDetector(BaseDetector):
    """
    Detector implementation using regular expression matching.
    Includes Luhn check validation for credit cards.
    """

    def __init__(self, patterns: Dict[str, str], threshold: float = 1.0):
        """
        Initialize the RegexDetector with search patterns.
        
        Args:
            patterns (Dict[str, str]): Dictionary mapping entity types to regex patterns.
            threshold (float): Confidence score assigned to matches.
        """
        self.patterns: Dict[str, re.Pattern] = {}
        for entity_type, pat in patterns.items():
            try:
                self.patterns[entity_type.upper()] = re.compile(pat)
            except re.error as e:
                logger.error("Invalid regex pattern for type %s: %s (Error: %s)", entity_type, pat, e)
        self.threshold = threshold

    def detect(self, text: str, paragraph_index: int) -> List[PIIEntity]:
        """
        Scan text for matches against pre-configured regex patterns.
        
        Args:
            text (str): Input text block.
            paragraph_index (int): Index of the paragraph in the document layout.
            
        Returns:
            List[PIIEntity]: List of matching entities.
        """
        entities: List[PIIEntity] = []
        if not text:
            return entities

        for entity_type, compiled_regex in self.patterns.items():
            for match in compiled_regex.finditer(text):
                val = match.group()
                
                # Validation post-match checks
                if entity_type == "CREDIT_CARD" and not self._validate_luhn(val):
                    logger.debug("Dropped CC candidate due to failed Luhn checksum: %s", val)
                    continue

                entities.append(
                    PIIEntity(
                        entity_type=entity_type,
                        original_value=val,
                        confidence_score=self.threshold,
                        detection_source="Regex",
                        paragraph_index=paragraph_index,
                        start_offset=match.start(),
                        end_offset=match.end(),
                    )
                )

        return entities

    def _validate_luhn(self, card_number: str) -> bool:
        """
        Algorithmic verification of credit card numbers using Luhn's Algorithm.
        
        Args:
            card_number (str): The candidate credit card number string.
            
        Returns:
            bool: True if card number passes the Luhn checksum, False otherwise.
        """
        digits = [int(char) for char in card_number if char.isdigit()]
        if not digits or len(digits) < 12 or len(digits) > 19:
            return False

        checksum = 0
        reverse_digits = digits[::-1]
        for idx, num in enumerate(reverse_digits):
            if idx % 2 == 1:
                doubled = num * 2
                if doubled > 9:
                    doubled -= 9
                checksum += doubled
            else:
                checksum += num

        return checksum % 10 == 0
