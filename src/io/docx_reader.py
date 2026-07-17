"""
DOCX File Reader.
Parses python-docx document models into native domain models.
"""

import logging
from pathlib import Path
from typing import List, Tuple, Dict, Any
import docx
from docx.text.paragraph import Paragraph
from docx.table import Table
from docx.opc.exceptions import PackageNotFoundError

from src.core.exceptions import DocumentReadError
from src.io.base import (
    BaseReader,
    DocumentModel,
    ParagraphModel,
    RunModel,
    TableModel,
    TableCellModel,
    HeaderModel,
    FooterModel,
)

logger = logging.getLogger(__name__)


class DocxReader(BaseReader):
    """
    Reader implementation parsing .docx elements.
    Extracts text paragraphs, cell tables, runs, and indexes offset positions.
    """

    def read(self, path: Path) -> DocumentModel:
        """
        Extract DOCX content structure.
        
        Args:
            path (Path): Path to .docx file.
            
        Returns:
            DocumentModel: Extracted document data.
            
        Raises:
            DocumentReadError: If python-docx fails to open/read file.
        """
        logger.info("Attempting to parse document from path: %s", path)
        if not path.exists():
            error_msg = f"File not found at path: {path}"
            logger.error(error_msg)
            raise DocumentReadError(error_msg)

        try:
            doc = docx.Document(str(path))
        except PackageNotFoundError as e:
            error_msg = f"Specified file is not a valid DOCX package: {path}"
            logger.error(error_msg, exc_info=True)
            raise DocumentReadError(error_msg) from e
        except Exception as e:
            error_msg = f"Unexpected error reading DOCX file at {path}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise DocumentReadError(error_msg) from e

        try:
            # 1. Parse body paragraphs
            paragraphs_models: List[ParagraphModel] = []
            for idx, paragraph in enumerate(doc.paragraphs):
                p_model = self._parse_paragraph(paragraph, idx)
                paragraphs_models.append(p_model)

            # 2. Parse body tables
            tables_models: List[TableModel] = []
            for idx, table in enumerate(doc.tables):
                t_model = self._parse_table(table, idx)
                tables_models.append(t_model)

            # 3. Parse headers and footers
            headers_models, footers_models = self._parse_headers_footers(doc)

            # 4. Extract standard metadata
            core_properties = doc.core_properties
            metadata: Dict[str, Any] = {
                "source_path": str(path),
                "title": core_properties.title,
                "author": core_properties.author,
                "created": str(core_properties.created) if core_properties.created else None,
                "modified": str(core_properties.modified) if core_properties.modified else None,
                "sections_count": len(doc.sections),
            }

            logger.info(
                "Successfully parsed document %s. Counts - Paragraphs: %d, Tables: %d, Headers: %d, Footers: %d",
                path.name,
                len(paragraphs_models),
                len(tables_models),
                len(headers_models),
                len(footers_models),
            )

            return DocumentModel(
                paragraphs=paragraphs_models,
                tables=tables_models,
                headers=headers_models,
                footers=footers_models,
                metadata=metadata,
            )

        except Exception as e:
            error_msg = f"Failed to structure document data for {path.name}: {str(e)}"
            logger.error(error_msg, exc_info=True)
            raise DocumentReadError(error_msg) from e

    def _parse_paragraph(self, paragraph: Paragraph, index: int) -> ParagraphModel:
        """
        Convert a python-docx Paragraph element into a structured ParagraphModel.
        Maps exact start and end boundaries for each run within the paragraph text.
        """
        text = paragraph.text
        runs_models: List[RunModel] = []
        current_offset = 0

        for run in paragraph.runs:
            run_text = run.text
            start_idx = current_offset
            end_idx = start_idx + len(run_text)
            current_offset = end_idx

            style_id = run.style.name if run.style else ""
            is_bold = bool(run.bold)
            is_italic = bool(run.italic)

            runs_models.append(
                RunModel(
                    text=run_text,
                    style_id=style_id,
                    is_bold=is_bold,
                    is_italic=is_italic,
                    start_idx=start_idx,
                    end_idx=end_idx,
                )
            )

        return ParagraphModel(
            text=text,
            runs=runs_models,
            index=index,
        )

    def _parse_table(self, table: Table, index: int) -> TableModel:
        """
        Convert a python-docx Table element into a structured TableModel.
        Deduplicates visually merged cells using underlying XML IDs to prevent repeat parsing.
        """
        cells_models: List[TableCellModel] = []
        processed_tcs = set()

        for row_idx, row in enumerate(table.rows):
            for col_idx, cell in enumerate(row.cells):
                tc_id = cell._tc
                if tc_id in processed_tcs:
                    continue
                processed_tcs.add(tc_id)

                cell_paragraphs: List[ParagraphModel] = []
                for p_idx, p in enumerate(cell.paragraphs):
                    cell_paragraphs.append(self._parse_paragraph(p, p_idx))

                cells_models.append(
                    TableCellModel(
                        text=cell.text,
                        paragraphs=cell_paragraphs,
                        row_idx=row_idx,
                        col_idx=col_idx,
                    )
                )

        return TableModel(
            cells=cells_models,
            index=index,
        )

    def _parse_headers_footers(self, doc: docx.document.Document) -> Tuple[List[HeaderModel], List[FooterModel]]:
        """
        Scan sections across the document to parse all primary, first_page, and even_page headers/footers.
        Captures content inside headers and footers for thorough PII sanitization auditing.
        """
        headers_models: List[HeaderModel] = []
        footers_models: List[FooterModel] = []

        for section_idx, section in enumerate(doc.sections):
            header_types = {
                "primary": section.header,
                "first_page": section.first_page_header,
                "even_page": section.even_page_header,
            }
            footer_types = {
                "primary": section.footer,
                "first_page": section.first_page_footer,
                "even_page": section.even_page_footer,
            }

            for h_type, header in header_types.items():
                if header is None:
                    continue
                # Extract paragraphs and tables inside header
                h_paragraphs: List[ParagraphModel] = []
                for p_idx, p in enumerate(header.paragraphs):
                    h_paragraphs.append(self._parse_paragraph(p, p_idx))

                h_tables: List[TableModel] = []
                for t_idx, t in enumerate(header.tables):
                    h_tables.append(self._parse_table(t, t_idx))

                if h_paragraphs or h_tables:
                    headers_models.append(
                        HeaderModel(
                            paragraphs=h_paragraphs,
                            tables=h_tables,
                            section_idx=section_idx,
                            header_type=h_type,
                        )
                    )

            for f_type, footer in footer_types.items():
                if footer is None:
                    continue
                # Extract paragraphs and tables inside footer
                f_paragraphs: List[ParagraphModel] = []
                for p_idx, p in enumerate(footer.paragraphs):
                    f_paragraphs.append(self._parse_paragraph(p, p_idx))

                f_tables: List[TableModel] = []
                for t_idx, t in enumerate(footer.tables):
                    f_tables.append(self._parse_table(t, t_idx))

                if f_paragraphs or f_tables:
                    footers_models.append(
                        FooterModel(
                            paragraphs=f_paragraphs,
                            tables=f_tables,
                            section_idx=section_idx,
                            footer_type=f_type,
                        )
                    )

        return headers_models, footers_models
