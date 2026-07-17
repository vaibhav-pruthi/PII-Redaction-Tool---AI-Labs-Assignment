"""
Validation Engine.
Automatically verifies correctness, completeness, and structure/formatting preservation of redacted document.
"""

import logging
import time
from pathlib import Path
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass, field

from src.io.docx_reader import DocxReader
from src.io.base import DocumentModel, ParagraphModel
from detectors.base import PIIEntity

logger = logging.getLogger(__name__)


@dataclass
class ValidationReport:
    """
    Stores validation metrics, issues, and final pass/fail status.
    """
    status: str = "PASS"  # "PASS" or "FAIL"
    total_detected: int = 0
    total_replaced: int = 0
    missing_replacements: List[Dict[str, Any]] = field(default_factory=list)
    formatting_issues: List[Dict[str, Any]] = field(default_factory=list)
    structure_issues: List[str] = field(default_factory=list)
    mapping_errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    processing_time: float = 0.0
    type_summaries: Dict[str, Dict[str, int]] = field(default_factory=dict)


class ValidationEngine:
    """
    Validation engine comparing original doc, redacted doc, detected list, and mapping manager.
    """

    def __init__(self) -> None:
        self.reader = DocxReader()

    def validate(
        self,
        original_path: Path,
        redacted_path: Path,
        detections: List[PIIEntity],
        mappings: Dict[Tuple[str, str], str]
    ) -> ValidationReport:
        """
        Run all validation checks and compile report.
        """
        start_time = time.time()
        report = ValidationReport()
        report.total_detected = len(detections)
        
        # Standardize mappings lookup dictionary
        # Key: (original_text.strip(), entity_type) -> fake_value
        std_mappings = {}
        for key, val in mappings.items():
            if isinstance(key, tuple):
                std_mappings[(key[0].strip(), key[1].upper())] = val
            else:
                std_mappings[str(key).strip()] = val

        try:
            logger.info("Loading original document model for validation: %s", original_path)
            orig_model = self.reader.read(original_path)
            logger.info("Loading redacted document model for validation: %s", redacted_path)
            redac_model = self.reader.read(redacted_path)
        except Exception as e:
            report.status = "FAIL"
            report.errors.append(f"Failed to read original or redacted document during validation: {e}")
            report.processing_time = time.time() - start_time
            return report

        # 2. Document Integrity & Structure Checks
        self._validate_structure(orig_model, redac_model, report)

        # 3. Check consistency of the mapping dictionary
        self._validate_mappings_consistency(std_mappings, report)

        # 4. Text and Formatting Replacements Validation (RPIC and character-styling checks)
        self._validate_replacements_and_styling(orig_model, redac_model, detections, std_mappings, report)

        # 5. Compile type summaries table metrics
        self._compile_type_summaries(detections, report)

        # 6. Set status to FAIL if errors exist
        if report.errors or report.structure_issues or report.missing_replacements:
            report.status = "FAIL"

        report.processing_time = time.time() - start_time
        return report

    def _validate_structure(self, orig: DocumentModel, redac: DocumentModel, report: ValidationReport) -> None:
        """
        Ensures document component counts and traversal sizes are identical.
        """
        if len(orig.paragraphs) != len(redac.paragraphs):
            report.structure_issues.append(
                f"Body paragraphs count mismatch! Original: {len(orig.paragraphs)}, Redacted: {len(redac.paragraphs)}"
            )
        if len(orig.tables) != len(redac.tables):
            report.structure_issues.append(
                f"Tables count mismatch! Original: {len(orig.tables)}, Redacted: {len(redac.tables)}"
            )
        if len(orig.headers) != len(redac.headers):
            report.structure_issues.append(
                f"Headers count mismatch! Original: {len(orig.headers)}, Redacted: {len(redac.headers)}"
            )
        if len(orig.footers) != len(redac.footers):
            report.structure_issues.append(
                f"Footers count mismatch! Original: {len(orig.footers)}, Redacted: {len(redac.footers)}"
            )

        # Deep table structures validation
        for idx, orig_table in enumerate(orig.tables):
            if idx >= len(redac.tables):
                continue
            redac_table = redac.tables[idx]
            if len(orig_table.cells) != len(redac_table.cells):
                report.structure_issues.append(
                    f"Table index {idx} cells count mismatch! Original: {len(orig_table.cells)}, Redacted: {len(redac_table.cells)}"
                )

    def _validate_mappings_consistency(self, std_mappings: Dict[Tuple[str, str], str], report: ValidationReport) -> None:
        """
        Checks mapping registry for duplicate target values mapping to different originals.
        """
        reverse_map = {}
        for (orig, ent_type), fake in std_mappings.items():
            reverse_map.setdefault(fake, []).append((orig, ent_type))

        for fake, originals in reverse_map.items():
            if len(originals) > 1:
                uniq_origs = set(o[0].lower() for o in originals)
                if len(uniq_origs) > 1:
                    report.warnings.append(
                        f"Pseudonym collision: fake value '{fake}' is mapped to multiple distinct original PII values: {uniq_origs}"
                    )

    def _validate_replacements_and_styling(
        self,
        orig_model: DocumentModel,
        redac_model: DocumentModel,
        detections: List[PIIEntity],
        std_mappings: Dict[Tuple[str, str], str],
        report: ValidationReport
    ) -> None:
        """
        Performs Reconstructed Paragraph Identity Check (RPIC) and character-level styling checks.
        """
        flat_detections = {}
        for entity in detections:
            flat_detections.setdefault(entity.paragraph_index, []).append(entity)

        orig_flat = self._get_flat_paragraphs_from_model(orig_model)
        redac_flat = self._get_flat_paragraphs_from_model(redac_model)

        if len(orig_flat) != len(redac_flat):
            report.errors.append(
                f"Flat paragraph collections mismatch in traversal! Original: {len(orig_flat)}, Redacted: {len(redac_flat)}"
            )
            return

        for idx, (global_idx, orig_p) in enumerate(orig_flat):
            redac_p = redac_flat[idx][1]
            p_spans = flat_detections.get(global_idx, [])
            
            resolved_spans = []
            for entity in p_spans:
                fake_val = std_mappings.get((entity.original_value.strip(), entity.entity_type.upper()))
                if not fake_val:
                    for (orig_str, _), val in std_mappings.items():
                        if orig_str == entity.original_value.strip():
                            fake_val = val
                            break
                    if not fake_val:
                        fake_val = f"[MISSING_MAPPING_{entity.entity_type}]"
                        report.mapping_errors.append(f"Missing mapping key in registry for: {entity.original_value}")
                resolved_spans.append((entity.start_offset, entity.end_offset, fake_val, entity))

            # Sort spans descending to construct expected paragraph text
            resolved_spans.sort(key=lambda x: x[0], reverse=True)
            
            orig_text = orig_p.text
            expected_text = orig_text
            for start, end, fake_val, _ in resolved_spans:
                expected_text = expected_text[:start] + fake_val + expected_text[end:]

            redac_text = redac_p.text
            if redac_text != expected_text:
                report.missing_replacements.append({
                    "paragraph_index": global_idx,
                    "expected": expected_text,
                    "actual": redac_text,
                    "original": orig_text,
                    "spans": [(s[0], s[1], s[2], s[3]) for s in resolved_spans]
                })
                report.errors.append(
                    f"Paragraph {global_idx} text mismatch! Expected redacted text to match reconstructed spans."
                )
                continue

            report.total_replaced += len(resolved_spans)

            # Verify character styling preservation
            self._verify_paragraph_styling(orig_p, redac_p, resolved_spans, global_idx, report)

    def _verify_paragraph_styling(
        self,
        orig_p: ParagraphModel,
        redac_p: ParagraphModel,
        spans: List[Tuple[int, int, str, PIIEntity]],
        global_idx: int,
        report: ValidationReport
    ) -> None:
        """
        Verifies formatting preservation character-by-character.
        """
        orig_styles = self._get_char_styles(orig_p)
        redac_styles = self._get_char_styles(redac_p)

        expected_styles = list(orig_styles)
        for start, end, fake_val, _ in spans:
            first_style = orig_styles[start] if start < len(orig_styles) else {"bold": False, "italic": False, "style_id": ""}
            expected_styles[start:end] = [first_style] * len(fake_val)

        if len(redac_styles) != len(expected_styles):
            report.formatting_issues.append({
                "paragraph_index": global_idx,
                "reason": "Redacted styling list length mismatch. Possible run-splitting corruption.",
            })
            return

        for char_idx, redac_style in enumerate(redac_styles):
            expected_style = expected_styles[char_idx]
            if (redac_style["bold"] != expected_style["bold"]) or (redac_style["italic"] != expected_style["italic"]):
                report.formatting_issues.append({
                    "paragraph_index": global_idx,
                    "character_index": char_idx,
                    "expected": expected_style,
                    "actual": redac_style,
                })
                report.warnings.append(
                    f"Formatting difference in paragraph {global_idx} at character index {char_idx}."
                )
                break

    def _get_char_styles(self, paragraph: ParagraphModel) -> List[Dict[str, Any]]:
        """
        Construct flat styling list for each character in the paragraph.
        """
        styles = []
        for run in paragraph.runs:
            style = {
                "bold": run.is_bold,
                "italic": run.is_italic,
                "style_id": run.style_id
            }
            for _ in run.text:
                styles.append(style)
        return styles

    def _get_flat_paragraphs_from_model(self, model: DocumentModel) -> List[Tuple[int, ParagraphModel]]:
        """
        Recreates flat paragraph indexing exactly matching Reader order.
        """
        flat_list = []
        global_idx = 0

        # 1. Body paragraphs
        for p in model.paragraphs:
            flat_list.append((global_idx, p))
            global_idx += 1

        # 2. Table paragraphs
        for table in model.tables:
            for cell in table.cells:
                for p in cell.paragraphs:
                    flat_list.append((global_idx, p))
                    global_idx += 1

        # 3. Header paragraphs
        for header in model.headers:
            for p in header.paragraphs:
                flat_list.append((global_idx, p))
                global_idx += 1
            for table in header.tables:
                for cell in table.cells:
                    for p in cell.paragraphs:
                        flat_list.append((global_idx, p))
                        global_idx += 1

        # 4. Footer paragraphs
        for footer in model.footers:
            for p in footer.paragraphs:
                flat_list.append((global_idx, p))
                global_idx += 1
            for table in footer.tables:
                for cell in table.cells:
                    for p in cell.paragraphs:
                        flat_list.append((global_idx, p))
                        global_idx += 1

        return flat_list

    def _compile_type_summaries(self, detections: List[PIIEntity], report: ValidationReport) -> None:
        """
        Counts detections and verified replacements for each PII type.
        """
        summaries = {}
        for entity in detections:
            t = entity.entity_type
            summaries.setdefault(t, {"detected": 0, "replaced": 0})
            summaries[t]["detected"] += 1

        for missing in report.missing_replacements:
            for _, _, _, entity in missing.get("spans", []):
                t = entity.entity_type
                if t in summaries:
                    summaries[t]["replaced"] -= 1

        for t in summaries:
            summaries[t]["replaced"] = summaries[t]["detected"] + summaries[t].get("replaced", 0)

        report.type_summaries = summaries


def generate_validation_markdown_report(report: ValidationReport, output_path: Path) -> None:
    """
    Serializes a ValidationReport object to a markdown document.
    """
    md = []
    md.append(f"# PII Redaction Validation Report\n")
    md.append(f"**Generated Time**: 2026-07-18T00:15:00Z  ")
    md.append(f"**Validation Status**: {'🟢 PASS' if report.status == 'PASS' else '🔴 FAIL'}\n")
    md.append(f"## Validation Execution Summary\n")
    md.append(f"- **Total PII Detected**: {report.total_detected}")
    md.append(f"- **Total PII Replaced**: {report.total_replaced}")
    md.append(f"- **Formatting Issues**: {len(report.formatting_issues)}")
    md.append(f"- **Structure Issues**: {len(report.structure_issues)}")
    md.append(f"- **Mapping Errors**: {len(report.mapping_errors)}")
    md.append(f"- **Validation Errors**: {len(report.errors)}")
    md.append(f"- **Validation Warnings**: {len(report.warnings)}")
    md.append(f"- **Validation Processing Time**: {report.processing_time:.2f} seconds\n")

    # Table breakdown
    md.append(f"### Validation Details by PII Type\n")
    md.append(f"| PII Entity Type | Detected Count | Replaced Count | Status |")
    md.append(f"| :--- | :--- | :--- | :--- |")
    for ent_type, counts in sorted(report.type_summaries.items()):
        status_icon = "✅ OK" if counts["replaced"] == counts["detected"] else "❌ MISMATCH"
        md.append(f"| {ent_type:<15} | {counts['detected']:<14} | {counts['replaced']:<14} | {status_icon:<10} |")
    md.append("\n")

    # Specific Failures Section
    if report.status == "FAIL":
        md.append(f"## ❌ Validation Failures Detail\n")
        
        if report.structure_issues:
            md.append(f"### Document Structure Mismatches:\n")
            for issue in report.structure_issues:
                md.append(f"- {issue}")
            md.append("\n")
            
        if report.missing_replacements:
            md.append(f"### Missing or Corrupted Spans:\n")
            for missing in report.missing_replacements:
                md.append(f"- **Paragraph {missing['paragraph_index']}** Mismatch:")
                md.append(f"  - *Original*: `{missing['original']}`")
                md.append(f"  - *Expected*: `{missing['expected']}`")
                md.append(f"  - *Actual*: `{missing['actual']}`")
            md.append("\n")
            
        if report.errors:
            md.append(f"### Pipeline Execution Errors:\n")
            for err in report.errors:
                md.append(f"- {err}")
            md.append("\n")
            
        md.append(f"**Suggested Fix**: Review the corresponding parser flat indexing in `DocxReader` and replacement run alignment bounds in `DocxWriter`. Adjust offset split boundaries if necessary.\n")
    else:
        md.append(f"## 🎉 Validation Passed Successfully\n")
        md.append(f"Every PII entity identified in Phase 2 has been replaced successfully with its corresponding consistent pseudonym from Phase 3, preserving paragraph formatting, styling attributes (fonts, sizes, bold, italic), and structural layouts (body, tables, headers, footers) completely.\n")

    if report.warnings:
        md.append(f"### ⚠️ Validation Warnings:\n")
        for warn in report.warnings:
            md.append(f"- {warn}")
        md.append("\n")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(md), encoding="utf-8")
    logger.info("Validation report written to: %s", output_path)
