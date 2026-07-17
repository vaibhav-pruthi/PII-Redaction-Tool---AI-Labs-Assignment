"""
Demonstration script for PII Replacement Engine.
Redacts Red Herring Prospectus.docx, saves to output/redacted.docx, and prints a Replacement Report.
"""

import sys
import time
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

logging.basicConfig(level=logging.WARNING, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main() -> None:
    config_path = Path(__file__).parent / "config" / "config.yaml"
    docx_path = Path(r"C:\Users\haris\Downloads\New folder\Red Herring Prospectus.docx")
    output_path = Path(__file__).parent / "output" / "redacted.docx"

    print("=" * 80)
    print("PII REDACTION TOOL - END-TO-END REPLACEMENT DEMONSTRATION")
    print("=" * 80)
    print(f"Source DOCX: {docx_path}")
    print(f"Output Target: {output_path}\n")

    start_time = time.time()

    # 1. Load configuration and model
    settings = Settings.load_from_yaml(config_path)
    reader = DocxReader()
    try:
        doc_model = reader.read(docx_path)
    except Exception as e:
        print(f"Error loading document: {e}")
        return

    # Count of components
    total_paragraphs = len(doc_model.paragraphs)
    total_tables = len(doc_model.tables)
    total_headers = len(doc_model.headers)
    total_footers = len(doc_model.footers)

    # 2. Setup engines
    registry = DetectorRegistry()
    regex_threshold = settings.detection_thresholds.get("regex", 1.0)
    regex_detector = RegexDetector(patterns=settings.regex_patterns, threshold=regex_threshold)
    registry.register(regex_detector)

    ner_threshold = settings.detection_thresholds.get("ner", 0.6)
    ner_detector = NERDetector(model_name="en_core_web_sm", threshold=ner_threshold)
    registry.register(ner_detector)

    replacer = FakerReplacer(seed=settings.faker_seed, locale=settings.faker_locale)
    engine = RedactionEngine(config=settings, registry=registry, replacer=replacer)

    # 3. Detect PII
    print("Detecting PII in document...")
    try:
        detections = engine.detect_pii(doc_model)
    except Exception as e:
        print(f"PII Detection failed: {e}")
        return

    total_pii = len(detections)
    type_counts = Counter(entity.entity_type for entity in detections)

    # 4. Perform Redaction and save
    print("Executing run-splitting replacements and rebuilding document formatting structure...")
    errors = []
    try:
        engine.redact(docx_path, output_path)
    except Exception as e:
        errors.append(str(e))
        print(f"Redaction failed: {e}")

    end_time = time.time()
    elapsed = end_time - start_time

    # 5. Output report
    print("\n" + "=" * 80)
    print("PII REPLACEMENT ENGINE SUMMARY REPORT")
    print("=" * 80)
    print(f"Processing Time        : {elapsed:.2f} seconds")
    print(f"Total Paragraphs Flat  : {total_paragraphs}")
    print(f"Total Tables Flat      : {total_tables}")
    print(f"Total Headers/Footers  : {total_headers + total_footers}")
    print(f"Total Mapped Detections: {total_pii}")
    print(f"Document Save Status   : {'SUCCESS' if not errors else 'FAILED'}")
    if errors:
        print(f"Errors Encountered     : {errors}")
    print("-" * 80)
    print(f"{'PII Entity Type':<25} | {'Replacements Count':<20}")
    print("-" * 80)
    for entity_type, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"{entity_type:<25} | {count:<20}")
    print("-" * 80)
    print(f"Output saved to: {output_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
