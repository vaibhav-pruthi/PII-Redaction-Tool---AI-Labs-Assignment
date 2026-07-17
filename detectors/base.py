"""
Abstract base classes and dataclasses for PII detection.
This module defines the common contracts and models that all detectors must implement and output.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class PIIEntity:
    """
    Represents a detected Personally Identifiable Information (PII) entity.
    
    Attributes:
        entity_type (str): The type of PII (e.g., 'FULL_NAME', 'EMAIL').
        original_value (str): The raw text value detected as PII.
        confidence_score (float): Confidence score between 0.0 and 1.0.
        detection_source (str): The identifier of the detector ('Regex', 'Presidio', etc.).
        paragraph_index (int): Index of the containing paragraph.
        start_offset (int): 0-based start index within the paragraph text.
        end_offset (int): 0-based end index (exclusive) within the paragraph text.
    """
    entity_type: str
    original_value: str
    confidence_score: float
    detection_source: str
    paragraph_index: int
    start_offset: int
    end_offset: int


class BaseDetector(ABC):
    """
    Abstract Base Class representing a generic PII detector.
    All custom detection strategies (Regex, NER, etc.) must subclass this.
    """

    @abstractmethod
    def detect(self, text: str, paragraph_index: int) -> List[PIIEntity]:
        """
        Scan a block of text and return all identified PII entities.
        
        Args:
            text (str): Raw string to analyze.
            paragraph_index (int): Layout index of the paragraph.
            
        Returns:
            List[PIIEntity]: A list of detected PII entities.
        """
        pass
