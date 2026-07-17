"""
Demonstration script for Document Reader module.
Loads the Red Herring Prospectus.docx file and prints summary statistics.
"""

import sys
import logging
from pathlib import Path

# Add project root to sys.path so we can import src
sys.path.append(str(Path(__file__).parent))

from src.io.docx_reader import DocxReader

# Configure basic logging to see reader logs
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def main() -> None:
    docx_path = Path(r"C:\Users\haris\Downloads\New folder\Red Herring Prospectus.docx")
    
    print("=" * 60)
    print("PII REDACTION TOOL - DOCUMENT READER DEMONSTRATION")
    print("=" * 60)
    print(f"Loading document: {docx_path}\n")

    reader = DocxReader()
    try:
        doc_model = reader.read(docx_path)
    except Exception as e:
        print(f"Error reading document: {e}")
        return

    # Calculate metrics
    # 1. Paragraph counts
    body_paragraphs = len(doc_model.paragraphs)
    table_paragraphs = sum(len(cell.paragraphs) for table in doc_model.tables for cell in table.cells)
    header_paragraphs = sum(len(header.paragraphs) for header in doc_model.headers)
    footer_paragraphs = sum(len(footer.paragraphs) for footer in doc_model.footers)
    total_paragraphs = body_paragraphs + table_paragraphs + header_paragraphs + footer_paragraphs

    # 2. Table counts
    body_tables = len(doc_model.tables)
    header_tables = sum(len(header.tables) for header in doc_model.headers)
    footer_tables = sum(len(footer.tables) for footer in doc_model.footers)
    total_tables = body_tables + header_tables + footer_tables

    # 3. Header/Footer counts
    total_headers = len(doc_model.headers)
    total_footers = len(doc_model.footers)

    # 4. Text Runs count
    body_runs = sum(len(p.runs) for p in doc_model.paragraphs)
    table_runs = sum(len(p.runs) for table in doc_model.tables for cell in table.cells for p in cell.paragraphs)
    header_runs = sum(len(p.runs) for header in doc_model.headers for p in header.paragraphs)
    footer_runs = sum(len(p.runs) for footer in doc_model.footers for p in footer.paragraphs)
    total_runs = body_runs + table_runs + header_runs + footer_runs

    # 5. Extracted Characters count
    body_chars = sum(len(p.text) for p in doc_model.paragraphs)
    table_chars = sum(len(cell.text) for table in doc_model.tables for cell in table.cells)
    header_chars = sum(len(p.text) for header in doc_model.headers for p in header.paragraphs)
    footer_chars = sum(len(p.text) for footer in doc_model.footers for p in footer.paragraphs)
    total_chars = body_chars + table_chars + header_chars + footer_chars

    # Print summary
    print("-" * 40)
    print("SUMMARY METRICS REPORT")
    print("-" * 40)
    print(f"Total Sections:           {doc_model.metadata.get('sections_count', 0)}")
    print(f"Total Unique Headers:     {total_headers}  (out of maximum {doc_model.metadata.get('sections_count', 0) * 3})")
    print(f"Total Unique Footers:     {total_footers}  (out of maximum {doc_model.metadata.get('sections_count', 0) * 3})")
    print()
    print(f"Total Paragraphs:         {total_paragraphs}")
    print(f"  - Body Paragraphs:      {body_paragraphs}")
    print(f"  - Table Paragraphs:     {table_paragraphs}")
    print(f"  - Header Paragraphs:    {header_paragraphs}")
    print(f"  - Footer Paragraphs:    {footer_paragraphs}")
    print()
    print(f"Total Tables:             {total_tables}")
    print(f"  - Body Tables:          {body_tables}")
    print(f"  - Header Tables:        {header_tables}")
    print(f"  - Footer Tables:        {footer_tables}")
    print()
    print(f"Total Text Runs:          {total_runs}")
    print(f"  - Body Runs:            {body_runs}")
    print(f"  - Table Cell Runs:      {table_runs}")
    print(f"  - Header Runs:          {header_runs}")
    print(f"  - Footer Runs:          {footer_runs}")
    print()
    print(f"Total Extracted Chars:    {total_chars}")
    print(f"  - Body Chars:           {body_chars}")
    print(f"  - Table Cell Chars:     {table_chars}")
    print(f"  - Header Chars:         {header_chars}")
    print(f"  - Footer Chars:         {footer_chars}")
    print("-" * 40)
    print("Document Title:          ", doc_model.metadata.get("title") or "N/A")
    print("Document Author:         ", doc_model.metadata.get("author") or "N/A")
    print("Document Created Date:   ", doc_model.metadata.get("created") or "N/A")
    print("Document Modified Date:  ", doc_model.metadata.get("modified") or "N/A")
    print("=" * 60)


if __name__ == "__main__":
    main()
