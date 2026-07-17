"""
Abstract base class for PII replacements.
Defines interface contracts for synthetic text generation.
"""

from abc import ABC, abstractmethod
from detectors.base import PIIEntity


class BaseReplacer(ABC):
    """
    Abstract Base Class representing a replacement strategy.
    Classes implementing this generate synthetic alternatives for detected PII.
    """

    @abstractmethod
    def replace(self, entity: PIIEntity) -> str:
        """
        Generate a synthetic replacement value based on PII entity type.
        
        Args:
            entity (PIIEntity): The detected PII entity context.
            
        Returns:
            str: Realistic fake value to substitute.
        """
        pass
