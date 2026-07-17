"""
Evaluation Framework Data Models.
Dataclasses representing ground truth spans, per-entity metrics, and the
full evaluation result container. All models are immutable and serialization-friendly.
"""

from dataclasses import dataclass, field
from typing import List, Optional


# ---------------------------------------------------------------------------
# Entity type normalisation map
# Maps detector-native labels to canonical evaluation labels.
# Extend this dict to support new aliases without changing any other logic.
# ---------------------------------------------------------------------------
ENTITY_TYPE_ALIASES: dict[str, str] = {
    # Names
    "FULL_NAME": "PERSON",
    "PERSON": "PERSON",
    "PER": "PERSON",
    # Email
    "EMAIL_ADDRESS": "EMAIL",
    "EMAIL": "EMAIL",
    # Phone
    "PHONE_NUMBER": "PHONE",
    "PHONE": "PHONE",
    # Organisation
    "COMPANY_NAME": "ORG",
    "ORGANIZATION": "ORG",
    "ORG": "ORG",
    # Address
    "MAILING_ADDRESS": "ADDRESS",
    "LOCATION": "ADDRESS",
    "ADDRESS": "ADDRESS",
    # Identifiers
    "SSN": "SSN",
    "CREDIT_CARD": "CREDIT_CARD",
    "DATE_OF_BIRTH": "DOB",
    "DOB": "DOB",
    "IPV4": "IPV4",
    "IP_ADDRESS": "IPV4",
    "IP": "IPV4",
}

# Canonical list of supported entity categories
SUPPORTED_ENTITY_TYPES: List[str] = [
    "PERSON",
    "EMAIL",
    "PHONE",
    "ORG",
    "ADDRESS",
    "SSN",
    "CREDIT_CARD",
    "DOB",
    "IPV4",
]


def normalise_entity_type(raw_type: str) -> str:
    """
    Map a raw detector entity type string to its canonical evaluation label.

    Args:
        raw_type (str): Raw entity type string from a detector or GT JSON.

    Returns:
        str: Canonical entity type string, or the raw type uppercased if unknown.
    """
    return ENTITY_TYPE_ALIASES.get(raw_type.upper(), raw_type.upper())


@dataclass
class GroundTruthSpan:
    """
    A single annotated PII span in the ground-truth dataset.

    Attributes:
        entity_type     : Canonical entity type (e.g. 'PERSON', 'EMAIL').
        text            : Exact surface text of the PII value.
        paragraph_index : Sequential flat paragraph index in the document.
        start_offset    : Character start offset within the paragraph (optional).
        end_offset      : Character end offset within the paragraph (optional).
        note            : Free-text annotation note for the human annotator.
    """
    entity_type: str
    text: str
    paragraph_index: int
    start_offset: Optional[int] = None
    end_offset: Optional[int] = None
    note: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "entity_type", normalise_entity_type(self.entity_type))


@dataclass
class EntityMetrics:
    """
    Per-entity-type evaluation metrics.

    Attributes:
        entity_type : Canonical entity type label.
        tp          : True positives count.
        fp          : False positives count.
        fn          : False negatives count.
        precision   : TP / (TP + FP).
        recall      : TP / (TP + FN).
        f1          : 2 * P * R / (P + R).
        accuracy    : TP / (TP + FP + FN).
        tp_examples : Sample correctly detected values (up to 5).
        fp_examples : Sample incorrectly detected values (up to 5).
        fn_examples : Sample missed ground-truth values (up to 5).
    """
    entity_type: str
    tp: int = 0
    fp: int = 0
    fn: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    accuracy: float = 0.0
    tp_examples: List[str] = field(default_factory=list)
    fp_examples: List[str] = field(default_factory=list)
    fn_examples: List[str] = field(default_factory=list)


@dataclass
class EvaluationResult:
    """
    Complete evaluation result container.

    Attributes:
        overall_tp        : Sum of TP across all entity types.
        overall_fp        : Sum of FP across all entity types.
        overall_fn        : Sum of FN across all entity types.
        overall_precision : Macro-averaged precision.
        overall_recall    : Macro-averaged recall.
        overall_f1        : Macro-averaged F1 score.
        overall_accuracy  : Overall accuracy (TP / total comparisons).
        entity_metrics    : Per-entity-type breakdown.
        warnings          : Non-fatal diagnostic messages.
    """
    overall_tp: int = 0
    overall_fp: int = 0
    overall_fn: int = 0
    overall_precision: float = 0.0
    overall_recall: float = 0.0
    overall_f1: float = 0.0
    overall_accuracy: float = 0.0
    entity_metrics: List[EntityMetrics] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
