"""
DOCX File Writer.
Rebuilds DOCX structures with text replacements, preserving structural styles.
"""

import copy
import logging
from pathlib import Path
from typing import Dict, Any, List, Tuple
import docx
from docx.oxml.shared import OxmlElement
from src.core.exceptions import DocumentWriteError
from src.io.base import BaseWriter, DocumentModel

logger = logging.getLogger(__name__)


class DocxWriter(BaseWriter):
    """
    Writer implementation for rebuilding DOCX files.
    Applies the run-splitting replacement algorithm to preserve original styles.
    """

    def write(self, model: DocumentModel, mapped_spans: Dict[int, Any], output_path: Path) -> None:
        """
        Write replacements to output target .docx file.
        
        Args:
            model (DocumentModel): Extracted reference schema object.
            mapped_spans (Dict[int, Any]): Coordinates of matches and synthetic replacements.
            output_path (Path): Path to save the redacted file.
            
        Raises:
            DocumentWriteError: If rebuilding fails.
        """
        logger.info("Starting document reconstruction to target output: %s", output_path)
        
        source_path = model.metadata.get("source_path")
        if not source_path or not Path(source_path).exists():
            error_msg = f"Original source path not found in metadata or does not exist: {source_path}"
            logger.error(error_msg)
            raise DocumentWriteError(error_msg)

        try:
            # 1. Open original docx to modify in-place
            doc = docx.Document(str(source_path))
        except Exception as e:
            error_msg = f"Failed to load original template DOCX at {source_path}: {e}"
            logger.error(error_msg, exc_info=True)
            raise DocumentWriteError(error_msg) from e

        try:
            # 2. Get flattened list of docx paragraph elements matching reader's index order
            flat_paragraphs = self._get_docx_paragraphs_flat(doc)
            
            # 3. Apply split-run replacement algorithm for each paragraph with PII detections
            for paragraph_idx, spans in mapped_spans.items():
                if not spans:
                    continue
                if paragraph_idx >= len(flat_paragraphs):
                    logger.warning("Paragraph index %d is out of range for flat list (size %d)", paragraph_idx, len(flat_paragraphs))
                    continue
                    
                paragraph = flat_paragraphs[paragraph_idx]
                self._redact_paragraph(paragraph, spans)

            # 4. Save the redacted document to the output path
            output_path.parent.mkdir(parents=True, exist_ok=True)
            doc.save(str(output_path))
            logger.info("Redacted document saved successfully at %s", output_path)

        except Exception as e:
            error_msg = f"Failed to write redacted document at {output_path}: {e}"
            logger.error(error_msg, exc_info=True)
            raise DocumentWriteError(error_msg) from e

    def _redact_paragraph(self, paragraph: docx.text.paragraph.Paragraph, spans: List[Tuple[int, int, str]]) -> None:
        """
        Splits paragraph runs at detection boundaries and replaces PII values, preserving layout styling.
        """
        # Spans is list of (start_offset, end_offset, fake_value)
        # 1. Collect all boundaries to split runs
        boundaries = set()
        for start, end, _ in spans:
            boundaries.add(start)
            boundaries.add(end)

        # 2. Split runs at boundaries sequentially
        for boundary in sorted(boundaries):
            self._split_run_at_boundary(paragraph, boundary)

        # 3. Perform replacements (right-to-left to keep indices safe, though boundaries are already split,
        # sorting descending by start_offset is safest to prevent indexing mismatches)
        sorted_spans = sorted(spans, key=lambda x: x[0], reverse=True)
        for start, end, fake_value in sorted_spans:
            self._replace_aligned_span(paragraph, start, end, fake_value)

    def _split_run_at_boundary(self, paragraph: docx.text.paragraph.Paragraph, boundary: int) -> bool:
        """
        Identify the run covering the boundary offset and split it.
        """
        offsets = self._get_run_offsets(paragraph)
        for idx, (r_start, r_end) in enumerate(offsets):
            if r_start < boundary < r_end:
                run = paragraph.runs[idx]
                run_text = run.text
                split_idx = boundary - r_start
                
                part1 = run_text[:split_idx]
                part2 = run_text[split_idx:]
                
                # Update original run to only hold part1
                run.text = part1
                
                # Clone original run element to copy all styles
                # We use parse_xml(run._r.xml) instead of copy.deepcopy(run._r) which is extremely fast
                # and prevents copying the parent tree context.
                from docx.oxml import parse_xml
                new_r_elem = parse_xml(run._r.xml)
                
                # Wrap in Run to set text safely
                from docx.text.run import Run
                new_run = Run(new_r_elem, paragraph)
                new_run.text = part2
                    
                # Insert immediately after original run
                run._r.addnext(new_r_elem)
                return True
        return False

    def _replace_aligned_span(self, paragraph: docx.text.paragraph.Paragraph, start: int, end: int, fake_value: str) -> None:
        """
        Replaces text spanning from start to end offsets (which must align exactly to run borders).
        """
        offsets = self._get_run_offsets(paragraph)
        start_idx = None
        end_idx = None

        for idx, (r_start, r_end) in enumerate(offsets):
            if r_start == start:
                start_idx = idx
            if r_end == end:
                end_idx = idx

        if start_idx is None or end_idx is None:
            # Fallback alignment if splits didn't match perfectly due to edge cases
            logger.warning(
                "Detections bounds (%d, %d) did not align to run borders. Run offsets: %s. Fallback replacement applied.",
                start, end, offsets
            )
            orig_text = paragraph.text
            new_text = orig_text[:start] + fake_value + orig_text[end:]
            paragraph.text = new_text
            return

        # Replace text in start run, clear text in subsequent runs
        paragraph.runs[start_idx].text = fake_value
        for i in range(start_idx + 1, end_idx + 1):
            paragraph.runs[i].text = ""

    def _get_run_offsets(self, paragraph: docx.text.paragraph.Paragraph) -> List[Tuple[int, int]]:
        """
        Calculates character boundaries for all runs in the paragraph.
        """
        offsets = []
        current_offset = 0
        for run in paragraph.runs:
            length = len(run.text)
            offsets.append((current_offset, current_offset + length))
            current_offset += length
        return offsets

    def _get_docx_paragraphs_flat(self, doc: docx.document.Document) -> List[docx.text.paragraph.Paragraph]:
        """
        Flattens all paragraph elements in docx (body, tables, headers, footers) in the exact same traversal order.
        """
        flat_paragraphs: List[docx.text.paragraph.Paragraph] = []

        # 1. Body paragraphs
        for p in doc.paragraphs:
            flat_paragraphs.append(p)

        # 2. Table paragraphs
        for table in doc.tables:
            processed_tcs = set()
            for row in table.rows:
                for cell in row.cells:
                    tc_id = cell._tc
                    if tc_id in processed_tcs:
                        continue
                    processed_tcs.add(tc_id)
                    for p in cell.paragraphs:
                        flat_paragraphs.append(p)

        # 3. Header paragraphs
        for section in doc.sections:
            header_types = [
                section.header,
                section.first_page_header,
                section.even_page_header,
            ]
            for header in header_types:
                if header is None:
                    continue
                h_paragraphs = list(header.paragraphs)
                h_tables = list(header.tables)
                if h_paragraphs or h_tables:
                    for p in header.paragraphs:
                        flat_paragraphs.append(p)
                    for table in header.tables:
                        processed_tcs = set()
                        for row in table.rows:
                            for cell in row.cells:
                                tc_id = cell._tc
                                if tc_id in processed_tcs:
                                    continue
                                processed_tcs.add(tc_id)
                                for p in cell.paragraphs:
                                    flat_paragraphs.append(p)

        # 4. Footer paragraphs
        for section in doc.sections:
            footer_types = [
                section.footer,
                section.first_page_footer,
                section.even_page_footer,
            ]
            for footer in footer_types:
                if footer is None:
                    continue
                f_paragraphs = list(footer.paragraphs)
                f_tables = list(footer.tables)
                if f_paragraphs or f_tables:
                    for p in footer.paragraphs:
                        flat_paragraphs.append(p)
                    for table in footer.tables:
                        processed_tcs = set()
                        for row in table.rows:
                            for cell in row.cells:
                                tc_id = cell._tc
                                if tc_id in processed_tcs:
                                    continue
                                processed_tcs.add(tc_id)
                                for p in cell.paragraphs:
                                    flat_paragraphs.append(p)

        return flat_paragraphs
