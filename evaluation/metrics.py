"""
Metrics Calculator.
Computes TP, FP, FN, Precision, Recall, F1, and Accuracy from matched span pairs.
All computation is entity-type-aware and also produces macro-averaged overall scores.

Formulas
--------
    Precision = TP / (TP + FP)        [of all flagged, how many are real]
    Recall    = TP / (TP + FN)        [of all real, how many were found]
    F1        = 2 * P * R / (P + R)   [harmonic mean]
    Accuracy  = TP / (TP + FP + FN)   [overall correctness ratio]

Safe division returns 0.0 whenever the denominator is zero.
"""

import logging
from typing import List, Tuple

from detectors.base import PIIEntity
from evaluation.models import (
    EvaluationResult,
    EntityMetrics,
    GroundTruthSpan,
    SUPPORTED_ENTITY_TYPES,
    normalise_entity_type,
)

logger = logging.getLogger(__name__)

_MAX_EXAMPLES = 5  # Maximum sample strings stored per bucket (TP/FP/FN)


def _safe_div(numerator: float, denominator: float) -> float:
    """Return numerator / denominator, or 0.0 if denominator is zero."""
    return numerator / denominator if denominator > 0 else 0.0


class MetricsCalculator:
    """
    Computes per-entity and overall evaluation metrics from matcher output.

    This class is stateless; all state is encapsulated in the returned
    EvaluationResult object and the intermediate EntityMetrics objects.
    """

    def calculate(
        self,
        matched_pairs: List[Tuple[PIIEntity, GroundTruthSpan]],
        unmatched_preds: List[PIIEntity],
        unmatched_gts: List[GroundTruthSpan],
    ) -> EvaluationResult:
        """
        Build a complete EvaluationResult from SpanMatcher output.

        Args:
            matched_pairs    : True positive pairs (prediction, ground_truth).
            unmatched_preds  : False positive predictions.
            unmatched_gts    : False negative ground truths.

        Returns:
            EvaluationResult: Fully populated result container.
        """
        # Initialise per-entity accumulators for every supported type
        entity_buckets: dict[str, dict] = {
            etype: {"tp": 0, "fp": 0, "fn": 0, "tp_ex": [], "fp_ex": [], "fn_ex": []}
            for etype in SUPPORTED_ENTITY_TYPES
        }

        # ---- True Positives ------------------------------------------------
        for pred, gt in matched_pairs:
            etype = normalise_entity_type(pred.entity_type)
            bucket = entity_buckets.setdefault(
                etype,
                {"tp": 0, "fp": 0, "fn": 0, "tp_ex": [], "fp_ex": [], "fn_ex": []},
            )
            bucket["tp"] += 1
            if len(bucket["tp_ex"]) < _MAX_EXAMPLES:
                bucket["tp_ex"].append(pred.original_value)

        # ---- False Positives -----------------------------------------------
        for pred in unmatched_preds:
            etype = normalise_entity_type(pred.entity_type)
            bucket = entity_buckets.setdefault(
                etype,
                {"tp": 0, "fp": 0, "fn": 0, "tp_ex": [], "fp_ex": [], "fn_ex": []},
            )
            bucket["fp"] += 1
            if len(bucket["fp_ex"]) < _MAX_EXAMPLES:
                bucket["fp_ex"].append(pred.original_value)

        # ---- False Negatives -----------------------------------------------
        for gt in unmatched_gts:
            etype = gt.entity_type  # already normalised by GroundTruthSpan.__post_init__
            bucket = entity_buckets.setdefault(
                etype,
                {"tp": 0, "fp": 0, "fn": 0, "tp_ex": [], "fp_ex": [], "fn_ex": []},
            )
            bucket["fn"] += 1
            if len(bucket["fn_ex"]) < _MAX_EXAMPLES:
                bucket["fn_ex"].append(gt.text)

        # ---- Build EntityMetrics objects ------------------------------------
        entity_metrics_list: List[EntityMetrics] = []
        for etype, b in entity_buckets.items():
            tp, fp, fn = b["tp"], b["fp"], b["fn"]
            precision = _safe_div(tp, tp + fp)
            recall    = _safe_div(tp, tp + fn)
            f1        = _safe_div(2 * precision * recall, precision + recall)
            accuracy  = _safe_div(tp, tp + fp + fn)

            em = EntityMetrics(
                entity_type=etype,
                tp=tp,
                fp=fp,
                fn=fn,
                precision=precision,
                recall=recall,
                f1=f1,
                accuracy=accuracy,
                tp_examples=b["tp_ex"],
                fp_examples=b["fp_ex"],
                fn_examples=b["fn_ex"],
            )
            entity_metrics_list.append(em)

        # Sort by entity type name for consistent report ordering
        entity_metrics_list.sort(key=lambda m: m.entity_type)

        # ---- Overall aggregated metrics (micro-average) --------------------
        total_tp = sum(m.tp for m in entity_metrics_list)
        total_fp = sum(m.fp for m in entity_metrics_list)
        total_fn = sum(m.fn for m in entity_metrics_list)

        overall_precision = _safe_div(total_tp, total_tp + total_fp)
        overall_recall    = _safe_div(total_tp, total_tp + total_fn)
        overall_f1        = _safe_div(
            2 * overall_precision * overall_recall,
            overall_precision + overall_recall,
        )
        overall_accuracy  = _safe_div(total_tp, total_tp + total_fp + total_fn)

        # ---- Warnings for pathological cases --------------------------------
        warnings: list[str] = []
        if total_tp + total_fn == 0:
            warnings.append(
                "Ground truth contains zero annotated spans. "
                "Recall is undefined. Please annotate the document."
            )
        if total_tp + total_fp == 0:
            warnings.append(
                "No predictions were made. "
                "Precision is undefined. Check detector configuration."
            )

        result = EvaluationResult(
            overall_tp=total_tp,
            overall_fp=total_fp,
            overall_fn=total_fn,
            overall_precision=overall_precision,
            overall_recall=overall_recall,
            overall_f1=overall_f1,
            overall_accuracy=overall_accuracy,
            entity_metrics=entity_metrics_list,
            warnings=warnings,
        )

        logger.info(
            "Evaluation complete — Precision: %.1f%%  Recall: %.1f%%  F1: %.1f%%  Accuracy: %.1f%%",
            overall_precision * 100,
            overall_recall    * 100,
            overall_f1        * 100,
            overall_accuracy  * 100,
        )
        return result
