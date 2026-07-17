"""
Evaluation Engine — Orchestrator.
Wires together ground truth loading, span matching, metric calculation,
and report generation into a single coherent pipeline.

Usage
-----
    engine = EvaluationEngine(ground_truth_path=Path("data/ground_truth.json"))
    result = engine.run_evaluation(predictions=pii_entities)
    # Report is saved automatically to output/evaluation_report.md

Ground Truth JSON format
------------------------
    [
      {
        "entity_type"    : "PERSON",         # required
        "text"           : "John Doe",       # required
        "paragraph_index": 5,               # required
        "start_offset"   : 12,              # optional
        "end_offset"     : 20,              # optional
        "note"           : "..."            # optional
      },
      ...
    ]
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

from detectors.base import PIIEntity
from evaluation.models import GroundTruthSpan, EvaluationResult, normalise_entity_type
from evaluation.span_matcher import SpanMatcher
from evaluation.metrics import MetricsCalculator
from evaluation.report_generator import EvaluationReportGenerator

logger = logging.getLogger(__name__)

# Default path for the evaluation output report
DEFAULT_REPORT_PATH = Path("output/evaluation_report.md")

# Sample ground truth template written when no GT file exists
_SAMPLE_GT_TEMPLATE = [
    {
        "entity_type": "PERSON",
        "text": "John Doe",
        "paragraph_index": 5,
        "start_offset": 12,
        "end_offset": 20,
        "note": "Director name in first paragraph",
    },
    {
        "entity_type": "EMAIL",
        "text": "john.doe@example.com",
        "paragraph_index": 7,
        "start_offset": 0,
        "end_offset": 20,
        "note": "Contact email in footer",
    },
    {
        "entity_type": "ORG",
        "text": "Acme Corporation",
        "paragraph_index": 1,
        "note": "Company name in header",
    },
    {
        "entity_type": "PHONE",
        "text": "+1-800-555-0199",
        "paragraph_index": 10,
        "note": "Helpline number",
    },
]


class EvaluationEngine:
    """
    End-to-end PII Detection Evaluation Engine.

    Responsibilities:
        1. Load and validate ground truth JSON.
        2. Convert raw predictions (PIIEntity list) to a compatible format.
        3. Match predictions against ground truths (SpanMatcher).
        4. Compute TP/FP/FN and derived metrics (MetricsCalculator).
        5. Generate and save a markdown report (EvaluationReportGenerator).

    Open/Closed Principle: Adding new entity types requires only updating
    ENTITY_TYPE_ALIASES and SUPPORTED_ENTITY_TYPES in models.py.
    """

    def __init__(
        self,
        ground_truth_path: Optional[Path] = None,
        report_path: Path = DEFAULT_REPORT_PATH,
    ) -> None:
        """
        Initialise the evaluation engine.

        Args:
            ground_truth_path : Path to the ground truth JSON file.
                                If None or missing, a sample template is created
                                and evaluation runs with zero GT spans.
            report_path       : Path where the markdown report is saved.
        """
        self.ground_truth_path = ground_truth_path
        self.report_path = report_path
        self._matcher = SpanMatcher()
        self._metrics = MetricsCalculator()
        self._reporter = EvaluationReportGenerator()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run_evaluation(
        self, predictions: List[PIIEntity]
    ) -> EvaluationResult:
        """
        Execute the full evaluation pipeline.

        Args:
            predictions : List of PIIEntity objects from the detection engine.

        Returns:
            EvaluationResult: Fully populated evaluation result.
        """
        logger.info("Starting evaluation pipeline.")

        # 1. Load ground truth
        ground_truths = self._load_ground_truth()

        # 2. Normalise predictions (entity types may use detector-native labels)
        normalised_preds = [
            PIIEntity(
                entity_type=normalise_entity_type(p.entity_type),
                original_value=p.original_value,
                confidence_score=p.confidence_score,
                detection_source=p.detection_source,
                paragraph_index=p.paragraph_index,
                start_offset=p.start_offset,
                end_offset=p.end_offset,
            )
            for p in predictions
        ]

        logger.info(
            "Loaded %d ground truth spans and %d predictions.",
            len(ground_truths),
            len(normalised_preds),
        )

        # 3. Match spans
        matched, unmatched_preds, unmatched_gts = self._matcher.match(
            normalised_preds, ground_truths
        )

        # 4. Compute metrics
        result = self._metrics.calculate(matched, unmatched_preds, unmatched_gts)

        # 5. Generate report
        self._reporter.generate(
            result=result,
            output_path=self.report_path,
            ground_truth_path=self.ground_truth_path,
            total_predictions=len(normalised_preds),
            total_ground_truths=len(ground_truths),
        )

        logger.info("Evaluation complete. Report saved to: %s", self.report_path)
        return result

    def load_predictions_from_json(self, predictions_path: Path) -> List[Dict[str, Any]]:
        """
        Load predictions from a JSON file (alternative to passing PIIEntity objects).

        Expected format: list of dicts with keys matching PIIEntity fields.

        Args:
            predictions_path: Path to predictions JSON file.

        Returns:
            List of raw prediction dicts.
        """
        if not predictions_path.exists():
            raise FileNotFoundError(f"Predictions file not found: {predictions_path}")
        with open(predictions_path, encoding="utf-8") as f:
            return json.load(f)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load_ground_truth(self) -> List[GroundTruthSpan]:
        """
        Load ground truth JSON from disk.

        If no file path was provided or the file does not exist, writes a
        sample template and returns an empty list (evaluation will show
        100% FP / 0% recall, prompting the user to annotate).

        Returns:
            List[GroundTruthSpan]: Parsed ground truth annotations.
        """
        if self.ground_truth_path is None or not self.ground_truth_path.exists():
            self._write_sample_template()
            logger.warning(
                "Ground truth file not found. "
                "A sample template has been written to data/ground_truth.json. "
                "Please annotate it and re-run the evaluation."
            )
            return []

        try:
            with open(self.ground_truth_path, encoding="utf-8") as f:
                raw_list: List[Dict[str, Any]] = json.load(f)
        except json.JSONDecodeError as e:
            logger.error("Failed to parse ground truth JSON: %s", e)
            raise ValueError(f"Invalid JSON in ground truth file: {e}") from e

        spans: List[GroundTruthSpan] = []
        for idx, item in enumerate(raw_list):
            try:
                span = GroundTruthSpan(
                    entity_type=item["entity_type"],
                    text=item["text"],
                    paragraph_index=int(item["paragraph_index"]),
                    start_offset=item.get("start_offset"),
                    end_offset=item.get("end_offset"),
                    note=item.get("note", ""),
                )
                spans.append(span)
            except (KeyError, TypeError, ValueError) as e:
                logger.warning("Skipping malformed ground truth entry %d: %s", idx, e)

        logger.info("Loaded %d ground truth spans from %s", len(spans), self.ground_truth_path)
        return spans

    def _write_sample_template(self) -> None:
        """Write a sample ground truth template to data/ground_truth.json."""
        template_path = Path("data/ground_truth.json")
        template_path.parent.mkdir(parents=True, exist_ok=True)
        if not template_path.exists():
            with open(template_path, "w", encoding="utf-8") as f:
                json.dump(_SAMPLE_GT_TEMPLATE, f, indent=2)
            logger.info("Sample ground truth template written to: %s", template_path)
