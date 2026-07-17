"""
Configuration management module using Pydantic Settings.
Loads and validates settings from configuration files and environment variables.
"""

from typing import Dict
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
import yaml


class Settings(BaseSettings):
    """
    Application Settings class.
    Parses and holds validation thresholds, model endpoints, and local resources.
    """
    model_config = SettingsConfigDict(
        env_prefix="PII_",
        env_file=".env",
        extra="ignore"
    )

    # Config directory references
    config_dir: Path = Path(__file__).parent
    
    # Placeholders for structured settings
    detection_thresholds: Dict[str, float] = {}
    regex_patterns: Dict[str, str] = {}
    faker_seed: int = 42
    faker_locale: str = "en_US"

    @classmethod
    def load_from_yaml(cls, yaml_path: Path) -> "Settings":
        """
        Loads configurations from a YAML file to initialize Settings.
        
        Args:
            yaml_path (Path): Path to the config.yaml file.
            
        Returns:
            Settings: Loaded settings instance.
        """
        if not yaml_path.exists():
            return cls()
            
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            
        detect_data = data.get("detection", {})
        thresholds = detect_data.get("confidence_thresholds", {})
        patterns = detect_data.get("regex_patterns", {})
        faker_data = data.get("faker", {})
        
        return cls(
            detection_thresholds=thresholds,
            regex_patterns=patterns,
            faker_seed=faker_data.get("seed", 42),
            faker_locale=faker_data.get("locale", "en_US")
        )
