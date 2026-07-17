"""
Span Matcher.
Implements the two-pass strategy that maps each predicted PIIEntity
to a ground-truth GroundTruthSpan (or marks it as FP/FN).

Matching strategy (in priority order):
  1. Exact match  : same entity_type (normalised) AND same text (case-insensitive).
  2. Overlap match: same entity_type AND character spans overlap in the same paragraph.

Each GT span and each prediction can only be consumed once (greedy one-to-one).
"""

import logging
from typing import List, Set, Tuple

from detectors.base import PIIEntity
from evaluation.models import GroundTruthSpan, normalise_entity_type

logger = logging.getLogger(__name__)


class SpanMatcher:
    """
    Matches predicted PIIEntity objects against GroundTruthSpan annotations.

    Returns three disjoint lists:
        matched_pairs : List[(prediction, gt_span)] — True Positives
        unmatched_preds : List[PIIEntity]           — False Positives
        unmatched_gts   : List[GroundTruthSpan]     — False Negatives
    """

    def match(
        self,
        predictions: List[PIIEntity],
        ground_truths: List[GroundTruthSpan],
    ) -> Tuple[
        List[Tuple[PIIEntity, GroundTruthSpan]],
        List[PIIEntity],
        List[GroundTruthSpan],
    ]:
        """
        Perform two-pass greedy matching of predictions against ground truths.

        Args:
            predictions   : Detected PIIEntity objects from the detection engine.
            ground_truths : Annotated GroundTruthSpan objects.

        Returns:
            Tuple of (matched_pairs, unmatched_predictions, unmatched_ground_truths).
        """
        matched_pairs: List[Tuple[PIIEntity, GroundTruthSpan]] = []
        used_gt_indices: Set[int] = set()
        used_pred_indices: Set[int] = set()

        # ---- Pass 1: Exact text + type match (highest confidence) ----------
        for p_idx, pred in enumerate(predictions):
            pred_type = normalise_entity_type(pred.entity_type)
            for g_idx, gt in enumerate(ground_truths):
                if g_idx in used_gt_indices:
                    continue
                if gt.entity_type == pred_type and gt.text.lower() == pred.original_value.lower():
                    matched_pairs.append((pred, gt))
                    used_gt_indices.add(g_idx)
                    used_pred_indices.add(p_idx)
                    break

        # ---- Pass 2: Overlap match (same type, same paragraph, span overlap) -
        for p_idx, pred in enumerate(predictions):
            if p_idx in used_pred_indices:
                continue
            pred_type = normalise_entity_type(pred.entity_type)
            for g_idx, gt in enumerate(ground_truths):
                if g_idx in used_gt_indices:
                    continue
                if gt.entity_type != pred_type:
                    continue
                if gt.paragraph_index != pred.paragraph_index:
                    continue
                # Only attempt span overlap if GT has offset info
                if gt.start_offset is not None and gt.end_offset is not None:
                    pred_start = pred.start_offset
                    pred_end = pred.end_offset
                    gt_start = gt.start_offset
                    gt_end = gt.end_offset
                    # Spans overlap if max(starts) < min(ends)
                    if max(pred_start, gt_start) < min(pred_end, gt_end):
                        matched_pairs.append((pred, gt))
                        used_gt_indices.add(g_idx)
                        used_pred_indices.add(p_idx)
                        break

        # ---- Collect unmatched items ----------------------------------------
        unmatched_preds = [p for i, p in enumerate(predictions) if i not in used_pred_indices]
        unmatched_gts = [g for i, g in enumerate(ground_truths) if i not in used_gt_indices]

        logger.info(
            "SpanMatcher: TP=%d  FP=%d  FN=%d",
            len(matched_pairs),
            len(unmatched_preds),
            len(unmatched_gts),
        )
        return matched_pairs, unmatched_preds, unmatched_gts
