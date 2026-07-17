"""
Detector Registry.
Manages dynamic registration and execution of multiple PII detectors.
"""

from typing import List
from detectors.base import BaseDetector


class DetectorRegistry:
    """
    Registry collection storing enabled detectors.
    Allows dynamic attachment of new detection strategies (Strategy Pattern).
    """

    def __init__(self) -> None:
        """Initialize empty registry."""
        self._detectors: List[BaseDetector] = []

    def register(self, detector: BaseDetector) -> None:
        """
        Add a detector strategy to the registry.
        
        Args:
            detector (BaseDetector): The detector implementation instance.
        """
        self._detectors.append(detector)

    def get_active_detectors(self) -> List[BaseDetector]:
        """
        Get all currently registered detectors.
        
        Returns:
            List[BaseDetector]: Registered detectors.
        """
        return self._detectors
