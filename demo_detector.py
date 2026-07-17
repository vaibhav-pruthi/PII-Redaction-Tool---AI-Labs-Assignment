"""
Demonstration script for PII Detection Engine.
Loads the Red Herring Prospectus.docx, runs hybrid detection, and prints a summary report.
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
from src.core.engine import RedactionEngine

# Configure basic logging to see system logs
logging.basicConfig(level=logging.WARNING, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main() -> None:
    # 1. Define paths
    config_path = Path(__file__).parent / "config" / "config.yaml"
    docx_path = Path(r"C:\Users\haris\Downloads\New folder\Red Herring Prospectus.docx")

    print("=" * 70)
    print("PII REDACTION TOOL - HYBRID DETECTION DEMONSTRATION")
    print("=" * 70)
    print(f"Loading configuration: {config_path}")
    print(f"Loading test document: {docx_path}\n")

    # 2. Load settings and parse document
    settings = Settings.load_from_yaml(config_path)
    reader = DocxReader()
    try:
        doc_model = reader.read(docx_path)
    except Exception as e:
        print(f"Error loading document: {e}")
        return

    # 3. Initialize detector registry
    registry = DetectorRegistry()
    
    # 3.1 Register Regex Detector
    regex_threshold = settings.detection_thresholds.get("regex", 1.0)
    regex_detector = RegexDetector(patterns=settings.regex_patterns, threshold=regex_threshold)
    registry.register(regex_detector)

    # 3.2 Register NER Detector (Presidio + SpaCy)
    ner_threshold = settings.detection_thresholds.get("ner", 0.6)
    ner_detector = NERDetector(model_name="en_core_web_sm", threshold=ner_threshold)
    registry.register(ner_detector)

    # 4. Run Detection Pipeline
    engine = RedactionEngine(config=settings, registry=registry)
    
    print("\nScanning document for PII (Running hybrid Regex + Presidio + spaCy NER)...")
    try:
        detections = engine.detect_pii(doc_model)
    except Exception as e:
        print(f"PII detection failed: {e}")
        return

    # 5. Compile Detection Report
    total_detected = len(detections)
    entity_counts = Counter(d.entity_type for d in detections)
    
    # Group examples by entity type
    examples_by_type = {}
    for d in detections:
        examples_by_type.setdefault(d.entity_type, []).append(d)

    print("\n" + "=" * 70)
    print("PII DETECTION ENGINE SUMMARY REPORT")
    print("=" * 70)
    print(f"Total PII Entities Detected: {total_detected}")
    print("-" * 70)
    print(f"{'PII Entity Type':<25} | {'Detected Count':<15}")
    print("-" * 70)
    for entity_type, count in sorted(entity_counts.items(), key=lambda x: -x[1]):
        print(f"{entity_type:<25} | {count:<15}")
    print("-" * 70)
    
    print("\nFIRST FIVE DETECTED EXAMPLES BY PII TYPE:")
    for entity_type in sorted(examples_by_type.keys()):
        print(f"\nEntity Type: {entity_type} (Total detected: {len(examples_by_type[entity_type])})")
        print(f"  {'Value':<30} | {'Confidence':<10} | {'Source':<10} | {'Paragraph':<10} | {'Offsets':<10}")
        print("  " + "-" * 75)
        
        # Display first 5 examples
        for item in examples_by_type[entity_type][:5]:
            val_truncated = item.original_value[:28] + ".." if len(item.original_value) > 28 else item.original_value
            # Remove line breaks if any
            val_clean = val_truncated.replace("\n", " ").replace("\r", "")
            print(f"  {val_clean:<30} | {item.confidence_score:<10.2f} | {item.detection_source:<10} | {item.paragraph_index:<10} | {item.start_offset}:{item.end_offset}")
    print("=" * 70)


if __name__ == "__main__":
    main()
