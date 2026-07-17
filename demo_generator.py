"""
Demonstration script for Fake Data Generation module.
Detects PII inside Red Herring Prospectus.docx and maps all entities to consistent fake pseudonyms.
"""

import sys
import logging
from pathlib import Path
from collections import Counter

# Add project root to sys.path
sys.path.append(str(Path(__file__).parent))

from config.settings import Settings
from src.io.docx_reader import DocxReader
from detectors.registry import DetectorRegistry
from detectors.regex import RegexDetector
from detectors.ner import NERDetector
from replacers.faker import FakerReplacer
from src.core.engine import RedactionEngine

# Configure basic logging to see system logs
logging.basicConfig(level=logging.WARNING, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main() -> None:
    # 1. Define paths
    config_path = Path(__file__).parent / "config" / "config.yaml"
    docx_path = Path(r"C:\Users\haris\Downloads\New folder\Red Herring Prospectus.docx")

    print("=" * 80)
    print("PII REDACTION TOOL - FAKE DATA GENERATION DEMONSTRATION")
    print("=" * 80)
    print(f"Loading configuration: {config_path}")
    print(f"Loading test document: {docx_path}\n")

    # 2. Ingest document and settings
    settings = Settings.load_from_yaml(config_path)
    reader = DocxReader()
    try:
        doc_model = reader.read(docx_path)
    except Exception as e:
        print(f"Error loading document: {e}")
        return

    # 3. Setup detectors
    registry = DetectorRegistry()
    regex_threshold = settings.detection_thresholds.get("regex", 1.0)
    regex_detector = RegexDetector(patterns=settings.regex_patterns, threshold=regex_threshold)
    registry.register(regex_detector)

    ner_threshold = settings.detection_thresholds.get("ner", 0.6)
    ner_detector = NERDetector(model_name="en_core_web_sm", threshold=ner_threshold)
    registry.register(ner_detector)

    # 4. Initialize replacer (Fake generator engine)
    seed = settings.faker_seed
    locale = settings.faker_locale
    replacer = FakerReplacer(seed=seed, locale=locale)

    # 5. Extract PII Detections
    engine = RedactionEngine(config=settings, registry=registry, replacer=replacer)
    print("Scanning document for PII and executing replacements lookup mappings...")
    try:
        detections = engine.detect_pii(doc_model)
    except Exception as e:
        print(f"Detection failed: {e}")
        return

    # 6. Apply Faker replacements to construct mappings
    for entity in detections:
        # Calling replace will look up or generate a consistent fake value
        replacer.replace(entity)

    # 7. Collect mappings from registry
    mappings = replacer.mapping_registry.get_all_mappings()
    total_mappings = len(mappings)

    # Calculate count of mappings by entity type
    type_counts = Counter(key[1] for key in mappings.keys())

    print("\n" + "=" * 80)
    print("PII VALUE PSEUDONYMIZATION MAPPING REPORT")
    print("=" * 80)
    print(f"Total Unique Mappings Created: {total_mappings}")
    print("-" * 80)
    print(f"{'PII Entity Type':<25} | {'Unique Mapped Count':<20}")
    print("-" * 80)
    for entity_type, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"{entity_type:<25} | {count:<20}")
    print("-" * 80)

    print("\nFIRST 20 VALUE MAPPINGS CREATED:")
    print(f"  {'Entity Type':<20} | {'Original Value':<30} | {'Fake Pseudonym':<30}")
    print("  " + "-" * 85)

    # Display first 20 items in sorted order
    sorted_mappings = sorted(mappings.items(), key=lambda x: x[0][1])
    for key, fake_value in sorted_mappings[:20]:
        original_text, entity_type = key
        # Truncate strings if too long
        orig_trunc = original_text[:28] + ".." if len(original_text) > 28 else original_text
        fake_trunc = fake_value[:28] + ".." if len(fake_value) > 28 else fake_value
        
        # Clean line breaks
        orig_clean = orig_trunc.replace("\n", " ").replace("\r", "")
        fake_clean = fake_trunc.replace("\n", " ").replace("\r", "")
        
        print(f"  {entity_type:<20} | {orig_clean:<30} | {fake_clean:<30}")
    print("=" * 80)


if __name__ == "__main__":
    main()
