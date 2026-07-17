"""
Span Overlap Resolver.
Merges overlapping and nested entity spans detected by different extraction modules.
"""

from typing import List, Dict
from detectors.base import PIIEntity


class SpanResolver:
    """
    De-conflicts overlapping and nested text spans using sorting/interval-tree mechanics.
    """

    def resolve(self, spans: List[PIIEntity]) -> List[PIIEntity]:
        """
        Deduplicate and resolve nested or overlapping text segments.
        Resolves conflicts based on confidence score and longest-match priority.
        
        Args:
            spans (List[PIIEntity]): Raw list of detected entity bounds.
            
        Returns:
            List[PIIEntity]: Cleaned list of non-overlapping entities.
        """
        if not spans:
            return []

        # Group spans by paragraph_index to resolve locally per paragraph
        by_paragraph: Dict[int, List[PIIEntity]] = {}
        for span in spans:
            by_paragraph.setdefault(span.paragraph_index, []).append(span)

        resolved_spans: List[PIIEntity] = []

        for p_idx in sorted(by_paragraph.keys()):
            p_spans = by_paragraph[p_idx]
            
            # Sort by start_offset (ascending), then by length (descending)
            p_spans.sort(key=lambda x: (x.start_offset, -(x.end_offset - x.start_offset)))
            
            accepted: List[PIIEntity] = []
            for current in p_spans:
                if not accepted:
                    accepted.append(current)
                    continue
                
                last = accepted[-1]
                
                # Check for overlap
                # Two spans [s1, e1] and [s2, e2] overlap if s2 < e1
                if current.start_offset < last.end_offset:
                    # Resolve conflict:
                    # Choose the one with higher confidence score
                    if current.confidence_score > last.confidence_score:
                        accepted[-1] = current
                    elif current.confidence_score == last.confidence_score:
                        # If confidence is equal, choose the longer span
                        current_len = current.end_offset - current.start_offset
                        last_len = last.end_offset - last.start_offset
                        if current_len > last_len:
                            accepted[-1] = current
                    # Otherwise, keep 'last' and drop 'current'
                else:
                    accepted.append(current)
            
            resolved_spans.extend(accepted)

        # Sort final output by paragraph_index, then by start_offset
        resolved_spans.sort(key=lambda x: (x.paragraph_index, x.start_offset))
        return resolved_spans
