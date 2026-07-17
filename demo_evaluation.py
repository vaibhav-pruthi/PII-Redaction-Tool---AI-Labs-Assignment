"""
Demonstration script for the Evaluation Framework.
Runs the PII Detection Engine on the source DOCX, then evaluates detection
performance against the annotated ground truth file.

Usage
-----
    python demo_evaluation.py

Outputs
-------
    output/evaluation_report.md   — Full markdown evaluation report
"""

import sys
import logging
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

from config.settings import Settings
from src.io.docx_reader import DocxReader
from detectors.registry import DetectorRegistry
from detectors.regex import RegexDetector
from detectors.ner import NERDetector
from src.core.engine import RedactionEngine
from replacers.faker import FakerReplacer
from evaluation.evaluate import EvaluationEngine

# Suppress noisy third-party warnings from presidio during demo
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logging.getLogger("evaluation").setLevel(logging.INFO)


def main() -> None:
    config_path = Path(__file__).parent / "config" / "config.yaml"
    docx_path = Path(r"C:\Users\haris\Downloads\New folder\Red Herring Prospectus.docx")
    gt_path = Path(__file__).parent / "data" / "ground_truth.json"
    report_path = Path(__file__).parent / "output" / "evaluation_report.md"

    print("=" * 80)
    print("PII REDACTION TOOL — EVALUATION FRAMEWORK DEMONSTRATION")
    print("=" * 80)
    print(f"Source DOCX     : {docx_path}")
    print(f"Ground Truth    : {gt_path}")
    print(f"Evaluation Report: {report_path}")
    print()

    # ------------------------------------------------------------------
    # 1. Load document
    # ------------------------------------------------------------------
    settings = Settings.load_from_yaml(config_path)
    reader = DocxReader()

    try:
        doc_model = reader.read(docx_path)
    except Exception as e:
        print(f"[ERROR] Could not load document: {e}")
        return

    # ------------------------------------------------------------------
    # 2. Set up detection engine (same configuration as production)
    # ------------------------------------------------------------------
    registry = DetectorRegistry()
    registry.register(
        RegexDetector(
            patterns=settings.regex_patterns,
            threshold=settings.detection_thresholds.get("regex", 1.0),
        )
    )
    registry.register(
        NERDetector(
            model_name="en_core_web_sm",
            threshold=settings.detection_thresholds.get("ner", 0.6),
        )
    )

    replacer = FakerReplacer(seed=settings.faker_seed, locale=settings.faker_locale)
    engine = RedactionEngine(config=settings, registry=registry, replacer=replacer)

    # ------------------------------------------------------------------
    # 3. Detect PII
    # ------------------------------------------------------------------
    print("Detecting PII entities in document...")
    try:
        predictions = engine.detect_pii(doc_model)
    except Exception as e:
        print(f"[ERROR] Detection failed: {e}")
        return

    print(f"Total PII entities detected: {len(predictions)}")
    print()

    # ------------------------------------------------------------------
    # 4. Run Evaluation Framework
    # ------------------------------------------------------------------
    print("Running Evaluation Framework against ground truth annotations...")
    evaluator = EvaluationEngine(
        ground_truth_path=gt_path,
        report_path=report_path,
    )

    try:
        result = evaluator.run_evaluation(predictions)
    except Exception as e:
        print(f"[ERROR] Evaluation failed: {e}")
        import traceback
        traceback.print_exc()
        return

    # ------------------------------------------------------------------
    # 5. Print summary to console
    # ------------------------------------------------------------------
    print()
    print("=" * 80)
    print("EVALUATION RESULTS SUMMARY")
    print("=" * 80)
    print(f"Overall Accuracy   : {result.overall_accuracy * 100:.1f}%")
    print(f"Overall Precision  : {result.overall_precision * 100:.1f}%")
    print(f"Overall Recall     : {result.overall_recall * 100:.1f}%")
    print(f"Overall F1 Score   : {result.overall_f1 * 100:.1f}%")
    print(f"True Positives (TP): {result.overall_tp}")
    print(f"False Positives(FP): {result.overall_fp}")
    print(f"False Negatives(FN): {result.overall_fn}")
    print("-" * 80)
    print(f"{'Entity Type':<15} | {'Precision':>10} | {'Recall':>8} | {'F1':>8} | {'TP':>4} | {'FP':>4} | {'FN':>4}")
    print("-" * 80)
    for m in result.entity_metrics:
        if m.tp + m.fp + m.fn == 0:
            continue
        print(
            f"{m.entity_type:<15} | "
            f"{m.precision * 100:>9.1f}% | "
            f"{m.recall * 100:>7.1f}% | "
            f"{m.f1 * 100:>7.1f}% | "
            f"{m.tp:>4} | "
            f"{m.fp:>4} | "
            f"{m.fn:>4}"
        )
    print("-" * 80)

    if result.warnings:
        print()
        print("WARNINGS:")
        for w in result.warnings:
            print(f"  ! {w}")

    print()
    print(f"Full evaluation report saved to: {report_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
