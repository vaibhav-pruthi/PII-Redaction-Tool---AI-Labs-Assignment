"""
Abstract IO interfaces and Document Domain models.
Standardizes document extraction data structures.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any


@dataclass
class RunModel:
    """
    Metadata representation of a docx formatting Run element.
    
    Attributes:
        text (str): Character content of the run.
        style_id (str): Reference styles formatting identifier.
        is_bold (bool): True if formatted as bold.
        is_italic (bool): True if formatted as italic.
        start_idx (int): Global character index offset in paragraph string.
        end_idx (int): Global end index offset (exclusive) in paragraph string.
    """
    text: str
    style_id: str
    is_bold: bool
    is_italic: bool
    start_idx: int
    end_idx: int


@dataclass
class ParagraphModel:
    """
    Metadata representation of a docx Paragraph element.
    
    Attributes:
        text (str): Complete concatenated text string.
        runs (List[RunModel]): Individual run objects inside paragraph.
        index (int): Paragraph collection index index.
    """
    text: str
    runs: List[RunModel] = field(default_factory=list)
    index: int = 0


@dataclass
class TableCellModel:
    """
    Metadata representation of a single cell in a Table.
    """
    text: str
    paragraphs: List[ParagraphModel] = field(default_factory=list)
    row_idx: int = 0
    col_idx: int = 0


@dataclass
class TableModel:
    """
    Metadata representation of a docx Table element.
    """
    cells: List[TableCellModel] = field(default_factory=list)
    index: int = 0


@dataclass
class HeaderModel:
    """
    Metadata representation of a docx Header element.
    """
    paragraphs: List[ParagraphModel] = field(default_factory=list)
    tables: List[TableModel] = field(default_factory=list)
    section_idx: int = 0
    header_type: str = "primary"  # "primary", "first_page", "even_page"


@dataclass
class FooterModel:
    """
    Metadata representation of a docx Footer element.
    """
    paragraphs: List[ParagraphModel] = field(default_factory=list)
    tables: List[TableModel] = field(default_factory=list)
    section_idx: int = 0
    footer_type: str = "primary"  # "primary", "first_page", "even_page"


@dataclass
class DocumentModel:
    """
    Complete parsed representation of a Word document.
    """
    paragraphs: List[ParagraphModel] = field(default_factory=list)
    tables: List[TableModel] = field(default_factory=list)
    headers: List[HeaderModel] = field(default_factory=list)
    footers: List[FooterModel] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseReader(ABC):
    """
    Abstract document parser/reader.
    Subclasses read files and serialize structure into DocumentModel objects.
    """

    @abstractmethod
    def read(self, path: Path) -> DocumentModel:
        """
        Parse target document structure.
        
        Args:
            path (Path): Path to source file.
            
        Returns:
            DocumentModel: Standard internal representation structure.
        """
        pass


class BaseWriter(ABC):
    """
    Abstract document serializer/writer.
    Subclasses rebuild document files while updating targeted text elements.
    """

    @abstractmethod
    def write(self, model: DocumentModel, mapped_spans: Dict[int, Any], output_path: Path) -> None:
        """
        Reconstruct and write file output while preserving original styles.
        
        Args:
            model (DocumentModel): Document structure reference.
            mapped_spans (Dict[int, Any]): Paragraph-indexed collections of resolved PII and replacements.
            output_path (Path): Outbound filepath destination.
        """
        pass
