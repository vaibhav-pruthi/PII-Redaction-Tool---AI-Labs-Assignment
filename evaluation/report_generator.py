"""
Evaluation Report Generator.
Converts an EvaluationResult object into a rich, human-readable Markdown
evaluation report and saves it to output/evaluation_report.md.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from evaluation.models import EvaluationResult, EntityMetrics

logger = logging.getLogger(__name__)

# Threshold below which a metric is considered "weak" and flagged
_WEAKNESS_THRESHOLD = 0.85
# Threshold above which a metric is considered "strong"
_STRENGTH_THRESHOLD = 0.95


def _pct(value: float) -> str:
    """Format a 0-1 float as a percentage string."""
    return f"{value * 100:.1f}%"


def _bar(value: float, width: int = 20) -> str:
    """Render a simple ASCII progress bar."""
    filled = int(round(value * width))
    return "[" + "█" * filled + "░" * (width - filled) + "]"


def _grade(value: float) -> str:
    """Assign a letter grade to a metric value."""
    if value >= 0.97:
        return "A+"
    if value >= 0.95:
        return "A"
    if value >= 0.90:
        return "B"
    if value >= 0.80:
        return "C"
    if value >= 0.70:
        return "D"
    return "F"


class EvaluationReportGenerator:
    """
    Serializes an EvaluationResult to a structured Markdown report file.

    Responsibilities (Single Responsibility Principle):
      - Formatting only. No metric computation happens here.
      - Easily swappable for an HTML or JSON renderer without changing
        any other evaluation code.
    """

    def generate(
        self,
        result: EvaluationResult,
        output_path: Path,
        ground_truth_path: Optional[Path] = None,
        total_predictions: int = 0,
        total_ground_truths: int = 0,
    ) -> None:
        """
        Generate and save the evaluation report.

        Args:
            result              : Populated EvaluationResult object.
            output_path         : Path where the markdown file is saved.
            ground_truth_path   : Source GT file path (for provenance).
            total_predictions   : Total number of predictions submitted.
            total_ground_truths : Total number of GT spans annotated.
        """
        lines = self._build_report(
            result, ground_truth_path, total_predictions, total_ground_truths
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("\n".join(lines), encoding="utf-8")
        logger.info("Evaluation report written to: %s", output_path)

    def _build_report(
        self,
        result: EvaluationResult,
        gt_path: Optional[Path],
        total_preds: int,
        total_gts: int,
    ) -> list[str]:
        """Build and return the full list of markdown lines."""
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        lines: list[str] = []

        # ------------------------------------------------------------------
        # Header
        # ------------------------------------------------------------------
        lines += [
            "# PII Detection — Evaluation Report",
            "",
            f"**Generated**: {ts}  ",
            f"**Ground Truth File**: `{gt_path or 'N/A'}`  ",
            f"**Total GT Spans**: {total_gts}  ",
            f"**Total Predictions**: {total_preds}",
            "",
        ]

        # ------------------------------------------------------------------
        # Overall Results
        # ------------------------------------------------------------------
        p  = result.overall_precision
        r  = result.overall_recall
        f1 = result.overall_f1
        ac = result.overall_accuracy

        lines += [
            "---",
            "",
            "## Overall Detection Performance",
            "",
            "| Metric    | Value        | Bar                        | Grade |",
            "| :-------- | :----------- | :------------------------- | :---- |",
            f"| Accuracy  | **{_pct(ac)}** | `{_bar(ac)}` | {_grade(ac)}  |",
            f"| Precision | **{_pct(p)}**  | `{_bar(p)}`  | {_grade(p)}   |",
            f"| Recall    | **{_pct(r)}**  | `{_bar(r)}`  | {_grade(r)}   |",
            f"| F1 Score  | **{_pct(f1)}** | `{_bar(f1)}` | {_grade(f1)}  |",
            "",
            "**Confusion Summary**",
            "",
            f"- True Positives (TP)  : {result.overall_tp}",
            f"- False Positives (FP) : {result.overall_fp}  ← Incorrect detections",
            f"- False Negatives (FN) : {result.overall_fn}  ← Missed PII",
            "",
        ]

        # ------------------------------------------------------------------
        # Per-Entity Table
        # ------------------------------------------------------------------
        lines += [
            "---",
            "",
            "## Entity-Wise Performance",
            "",
            "| Entity Type   | TP   | FP  | FN  | Precision | Recall   | F1       | Accuracy |",
            "| :------------ | :--- | :-- | :-- | :-------- | :------- | :------- | :------- |",
        ]
        for m in result.entity_metrics:
            if m.tp + m.fp + m.fn == 0:
                continue  # Skip types with no activity
            lines.append(
                f"| {m.entity_type:<13} "
                f"| {m.tp:<4} "
                f"| {m.fp:<3} "
                f"| {m.fn:<3} "
                f"| {_pct(m.precision):<9} "
                f"| {_pct(m.recall):<8} "
                f"| {_pct(m.f1):<8} "
                f"| {_pct(m.accuracy):<8} |"
            )
        lines.append("")

        # ------------------------------------------------------------------
        # Confusion Analysis per Entity
        # ------------------------------------------------------------------
        lines += [
            "---",
            "",
            "## Confusion Analysis by Entity Type",
            "",
        ]
        for m in result.entity_metrics:
            if m.tp + m.fp + m.fn == 0:
                continue
            lines += [
                f"### {m.entity_type}",
                "",
                f"- **Correct detections (TP)**: {m.tp}",
                f"- **Incorrect detections (FP)**: {m.fp}",
                f"- **Missed detections (FN)**: {m.fn}",
                "",
            ]
            if m.tp_examples:
                lines.append(f"  *Sample TP values*: `{'`, `'.join(m.tp_examples[:3])}`")
            if m.fp_examples:
                lines.append(f"  *Sample FP values*: `{'`, `'.join(m.fp_examples[:3])}`")
            if m.fn_examples:
                lines.append(f"  *Sample FN values*: `{'`, `'.join(m.fn_examples[:3])}`")
            lines.append("")

        # ------------------------------------------------------------------
        # Strengths
        # ------------------------------------------------------------------
        strong = [m for m in result.entity_metrics if m.f1 >= _STRENGTH_THRESHOLD and m.tp > 0]
        lines += ["---", "", "## Strengths", ""]
        if strong:
            for m in strong:
                lines.append(
                    f"- **{m.entity_type}**: F1 = {_pct(m.f1)}, "
                    f"Precision = {_pct(m.precision)}, Recall = {_pct(m.recall)}"
                )
        else:
            lines.append("- No entity type exceeded the 95% F1 strength threshold yet.")
        lines.append("")

        # ------------------------------------------------------------------
        # Weaknesses
        # ------------------------------------------------------------------
        weak = [
            m for m in result.entity_metrics
            if (m.tp + m.fp + m.fn > 0) and m.f1 < _WEAKNESS_THRESHOLD
        ]
        lines += ["---", "", "## Weaknesses", ""]
        if weak:
            for m in weak:
                diagnosis = []
                if m.fp > m.fn:
                    diagnosis.append("high false-positive rate — over-detection")
                elif m.fn > m.fp:
                    diagnosis.append("high false-negative rate — under-detection")
                diag_str = "; ".join(diagnosis) if diagnosis else "below threshold"
                lines.append(
                    f"- **{m.entity_type}**: F1 = {_pct(m.f1)} — {diag_str}"
                )
        else:
            lines.append("- No significant weaknesses detected.")
        lines.append("")

        # ------------------------------------------------------------------
        # Recommendations
        # ------------------------------------------------------------------
        lines += ["---", "", "## Recommendations", ""]
        recs = self._generate_recommendations(result)
        for rec in recs:
            lines.append(f"- {rec}")
        lines.append("")

        # ------------------------------------------------------------------
        # Warnings
        # ------------------------------------------------------------------
        if result.warnings:
            lines += ["---", "", "## Warnings", ""]
            for w in result.warnings:
                lines.append(f"> **WARNING**: {w}")
            lines.append("")

        # ------------------------------------------------------------------
        # Ground Truth Guide (always included)
        # ------------------------------------------------------------------
        lines += [
            "---",
            "",
            "## Ground Truth Annotation Guide",
            "",
            "If no ground truth file is available, create one manually using the",
            "following JSON format. Each object represents one annotated PII span.",
            "",
            "### Sample Ground Truth JSON (`data/ground_truth.json`)",
            "",
            "```json",
            "[",
            '  {',
            '    "entity_type": "PERSON",',
            '    "text": "John Doe",',
            '    "paragraph_index": 5,',
            '    "start_offset": 12,',
            '    "end_offset": 20,',
            '    "note": "Director name in first paragraph"',
            '  },',
            '  {',
            '    "entity_type": "EMAIL",',
            '    "text": "john.doe@example.com",',
            '    "paragraph_index": 7,',
            '    "start_offset": 0,',
            '    "end_offset": 20,',
            '    "note": "Contact email in footer"',
            '  },',
            '  {',
            '    "entity_type": "ORG",',
            '    "text": "Acme Corporation",',
            '    "paragraph_index": 1,',
            '    "note": "Company name — offsets optional"',
            '  }',
            "]",
            "```",
            "",
            "**Supported `entity_type` values**: `PERSON`, `EMAIL`, `PHONE`, `ORG`,",
            "`ADDRESS`, `SSN`, `CREDIT_CARD`, `DOB`, `IPV4`",
            "",
            "**Annotation Steps**:",
            "1. Run `demo_reader.py` to print each paragraph with its index.",
            "2. For every PII occurrence, record the `paragraph_index` and the exact text.",
            "3. Optionally record `start_offset` / `end_offset` for span-level precision.",
            "4. Save the JSON to `data/ground_truth.json`.",
            "5. Run `python demo_evaluation.py` to generate the evaluation report.",
            "",
        ]

        return lines

    def _generate_recommendations(self, result: EvaluationResult) -> list[str]:
        """Produce actionable, data-driven recommendations based on metric values."""
        recs: list[str] = []

        for m in result.entity_metrics:
            if m.tp + m.fp + m.fn == 0:
                continue
            # High FP → over-detection
            if m.fp > 0 and m.precision < 0.85:
                recs.append(
                    f"**{m.entity_type}** has low Precision ({_pct(m.precision)}). "
                    f"Consider raising the confidence threshold or adding negative "
                    f"keyword filters to the detector for this type."
                )
            # High FN → under-detection
            if m.fn > 0 and m.recall < 0.85:
                recs.append(
                    f"**{m.entity_type}** has low Recall ({_pct(m.recall)}). "
                    f"Consider expanding regex patterns, lowering the confidence "
                    f"threshold, or adding domain-specific NER training data."
                )

        if result.overall_f1 >= 0.95:
            recs.append(
                "Overall F1 is excellent. Continue expanding the annotated ground truth "
                "to cover more document types and edge cases."
            )
        elif result.overall_f1 >= 0.85:
            recs.append(
                "Overall F1 is good. Focus on the weakest entity types above to push "
                "past the 95% threshold."
            )
        else:
            recs.append(
                "Overall F1 needs improvement. Review the confusion analysis above "
                "to prioritise which entity types to address first."
            )

        if not recs:
            recs.append("All metrics are within acceptable ranges. No immediate action required.")

        return recs
