"""
Demonstration script for Validation Engine.
Performs document structure, mapping, replacement text, and style validation checks
comparing Red Herring Prospectus.docx and output/redacted.docx.
"""

import sys
import logging
from pathlib import Path

# Add project root to sys.path
sys.path.append(str(Path(__file__).parent))

from config.settings import Settings
from src.io.docx_reader import DocxReader
from detectors.registry import DetectorRegistry
from detectors.regex import RegexDetector
from detectors.ner import NERDetector
from replacers.faker import FakerReplacer
from src.core.engine import RedactionEngine
from evaluation.validator import ValidationEngine, generate_validation_markdown_report

logging.basicConfig(level=logging.WARNING, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main() -> None:
    config_path = Path(__file__).parent / "config" / "config.yaml"
    docx_path = Path(r"C:\Users\haris\Downloads\New folder\Red Herring Prospectus.docx")
    redacted_path = Path(__file__).parent / "output" / "redacted.docx"
    report_path = Path(__file__).parent / "output" / "validation_report.md"

    print("=" * 80)
    print("PII REDACTION TOOL - VALIDATION ENGINE DEMONSTRATION")
    print("=" * 80)
    print(f"Source DOCX: {docx_path}")
    print(f"Redacted DOCX: {redacted_path}")
    print(f"Target Validation Report: {report_path}\n")

    if not redacted_path.exists():
        print(f"Error: Redacted document not found at {redacted_path}. Run demo_replacement.py first!")
        return

    # 1. Ingest document and configuration
    settings = Settings.load_from_yaml(config_path)
    reader = DocxReader()
    try:
        doc_model = reader.read(docx_path)
    except Exception as e:
        print(f"Error loading document: {e}")
        return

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

    # 3. Detect PII and populate mappings registry
    print("Detecting original PII list and building mapping manager keys...")
    try:
        detections = engine.detect_pii(doc_model)
    except Exception as e:
        print(f"PII Detection failed: {e}")
        return

    for entity in detections:
        replacer.replace(entity)

    # Get mappings
    mappings = replacer.mapping_registry.get_all_mappings()

    # 4. Invoke Validation Engine
    print("Executing Validation Engine checks (Paragraph Text Identity, Table/Header structures, styling)...")
    validator = ValidationEngine()
    report = validator.validate(
        original_path=docx_path,
        redacted_path=redacted_path,
        detections=detections,
        mappings=mappings
    )

    # 5. Output report to disk
    generate_validation_markdown_report(report, report_path)

    # 6. Print summary
    print("\n" + "=" * 80)
    print("VALIDATION ENGINE VERIFICATION SUMMARY")
    print("=" * 80)
    print(f"Validation Status      : {'PASS' if report.status == 'PASS' else 'FAIL'}")
    print(f"Total PII Verified     : {report.total_replaced} / {report.total_detected} replaced")
    print(f"Structure Issues       : {len(report.structure_issues)}")
    md_warn_cnt = len(report.warnings)
    print(f"Formatting Issues      : {len(report.formatting_issues)} (Warnings: {md_warn_cnt})")
    print(f"Mapping Errors         : {len(report.mapping_errors)}")
    print(f"Validation Errors      : {len(report.errors)}")
    print(f"Validation Duration    : {report.processing_time:.2f} seconds")
    print("-" * 80)
    print(f"{'PII Entity Type':<25} | {'Detected':<10} | {'Replaced':<10} | {'Status':<10}")
    print("-" * 80)
    for ent_type, counts in sorted(report.type_summaries.items()):
        status_str = "OK" if counts["replaced"] == counts["detected"] else "MISMATCH"
        print(f"{ent_type:<25} | {counts['detected']:<10} | {counts['replaced']:<10} | {status_str:<10}")
    print("-" * 80)
    print(f"Detailed Validation Report saved to: {report_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
