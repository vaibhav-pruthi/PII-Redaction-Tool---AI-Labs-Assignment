from typing import Dict, Tuple, Callable


class MappingRegistry:
    """
    Stores and manages a memory mapping of (original_text, entity_type) -> fake_text.
    Assures consistent pseudonymization across multiple references within a document.
    """

    def __init__(self) -> None:
        """Initialize empty mapping dictionary."""
        self._mappings: Dict[Tuple[str, str], str] = {}

    def get_or_create(self, original_text: str, entity_type: str, generator_func: Callable[[], str]) -> str:
        """
        Get existing mapping or create a new one using provider.
        
        Args:
            original_text (str): The raw identified PII text.
            entity_type (str): The entity class type (e.g. 'EMAIL').
            generator_func (Callable[[], str]): Callback function to generate a fake value if not already mapped.
            
        Returns:
            str: Deterministic pseudonym value.
        """
        key = (original_text.strip(), entity_type.upper())
        if key in self._mappings:
            return self._mappings[key]
            
        # Create a new mapping using the provided generator function
        fake_value = generator_func()
        self._mappings[key] = fake_value
        return fake_value

    def get_all_mappings(self) -> Dict[Tuple[str, str], str]:
        """
        Retrieve all stored mappings.
        
        Returns:
            Dict[Tuple[str, str], str]: Current mappings registry.
        """
        return self._mappings
