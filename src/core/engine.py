from pathlib import Path
from typing import List, Tuple, Dict, Any
from config.settings import Settings
from detectors.registry import DetectorRegistry
from detectors.base import PIIEntity
from replacers.base import BaseReplacer


class RedactionEngine:
    """
    Main orchestration class. Coordinates workflow steps:
    1. Read input document.
    2. Traverse paragraphs and tables.
    3. Run PII detection pipelines.
    4. Resolve overlap conflicts.
    5. Replace matched values consistently.
    6. Write formatting-preserved document to output.
    """

    def __init__(self, config: Settings, registry: DetectorRegistry, replacer: BaseReplacer = None) -> None:
        """
        Initialize the Redaction Engine with required settings and strategies.
        
        Args:
            config (Settings): Loaded Pydantic settings.
            registry (DetectorRegistry): Collection of active detectors.
            replacer (BaseReplacer, optional): Pseudo-replacement engine. Defaults to None.
        """
        self.config = config
        self.registry = registry
        self.replacer = replacer

    def redact(self, input_path: Path, output_path: Path) -> None:
        """
        Execute the end-to-end redaction pipeline.
        
        Args:
            input_path (Path): Path to original document.
            output_path (Path): Destination for redacted document.
            
        Raises:
            RedactionError: On read/write errors or detection execution failures.
        """
        import logging
        from src.core.exceptions import RedactionError
        from src.io.docx_reader import DocxReader
        from src.io.docx_writer import DocxWriter

        logger = logging.getLogger(__name__)
        logger.info("Starting end-to-end redaction process: %s -> %s", input_path, output_path)

        try:
            # 1. Read document model
            reader = DocxReader()
            doc_model = reader.read(input_path)
            
            # 2. Run detection and resolve overlapping spans
            entities = self.detect_pii(doc_model)
            
            # 3. Generate fake values and map them
            mapped_spans = {}
            if self.replacer is None:
                from replacers.faker import FakerReplacer
                self.replacer = FakerReplacer(seed=self.config.faker_seed, locale=self.config.faker_locale)
                
            for entity in entities:
                fake_value = self.replacer.replace(entity)
                span_item = (entity.start_offset, entity.end_offset, fake_value)
                mapped_spans.setdefault(entity.paragraph_index, []).append(span_item)
                
            # 4. Write new redacted file preserving style formatting
            writer = DocxWriter()
            writer.write(doc_model, mapped_spans, output_path)
            logger.info("End-to-end redaction process completed successfully.")

        except Exception as e:
            error_msg = f"Redaction workflow failed: {e}"
            logger.error(error_msg, exc_info=True)
            raise RedactionError(error_msg) from e

    def detect_pii(self, doc_model) -> List[PIIEntity]:
        """
        Scans all text blocks in the document model (body, tables, headers, footers) for PII.
        De-conflicts overlapping spans and returns a sorted, deduplicated list of PIIEntity detections.
        
        Args:
            doc_model (DocumentModel): Structured representation of document text.
            
        Returns:
            List[PIIEntity]: Sorted list of resolved PIIEntity detections.
        """
        import logging
        from detectors.span_resolver import SpanResolver

        logger = logging.getLogger(__name__)
        logger.info("Initializing PII detection engine across document sections.")

        raw_detections: List[PIIEntity] = []
        flat_paragraphs = self.get_all_paragraphs_flat(doc_model)

        active_detectors = self.registry.get_active_detectors()
        logger.info("Active detectors running: %s", [d.__class__.__name__ for d in active_detectors])

        # Run each registered detector over every text block
        for global_idx, text, _ in flat_paragraphs:
            if not text or not text.strip():
                continue

            for detector in active_detectors:
                try:
                    detections = detector.detect(text, global_idx)
                    raw_detections.extend(detections)
                except Exception as e:
                    logger.error(
                        "Detector %s failed on paragraph %d: %s",
                        detector.__class__.__name__,
                        global_idx,
                        e,
                        exc_info=True,
                    )

        # Merge overlapping/nested spans
        resolver = SpanResolver()
        resolved_detections = resolver.resolve(raw_detections)

        logger.info(
            "PII Detection run finished. Raw matches: %d. Resolved non-overlapping matches: %d.",
            len(raw_detections),
            len(resolved_detections),
        )
        return resolved_detections

    def get_all_paragraphs_flat(self, doc_model) -> List[Tuple[int, str, Dict[str, Any]]]:
        """
        Flattens paragraphs from body, tables, headers, and footers in a deterministic traversal order.
        
        Returns:
            List[Tuple[int, str, Dict[str, Any]]]: List of (global_index, text, location_metadata) tuples.
        """
        flat_list: List[Tuple[int, str, Dict[str, Any]]] = []
        global_idx = 0

        # 1. Body paragraphs
        for idx, p in enumerate(doc_model.paragraphs):
            flat_list.append((global_idx, p.text, {"type": "body", "index": idx}))
            global_idx += 1

        # 2. Table paragraphs
        for t_idx, table in enumerate(doc_model.tables):
            for cell_idx, cell in enumerate(table.cells):
                for p_idx, p in enumerate(cell.paragraphs):
                    flat_list.append(
                        (
                            global_idx,
                            p.text,
                            {
                                "type": "table",
                                "table_idx": t_idx,
                                "cell_idx": cell_idx,
                                "paragraph_idx": p_idx,
                            },
                        )
                    )
                    global_idx += 1

        # 3. Header paragraphs
        for h_idx, header in enumerate(doc_model.headers):
            for p_idx, p in enumerate(header.paragraphs):
                flat_list.append(
                    (
                        global_idx,
                        p.text,
                        {
                            "type": "header",
                            "header_idx": h_idx,
                            "paragraph_idx": p_idx,
                        },
                    )
                )
                global_idx += 1

        # 4. Footer paragraphs
        for f_idx, footer in enumerate(doc_model.footers):
            for p_idx, p in enumerate(footer.paragraphs):
                flat_list.append(
                    (
                        global_idx,
                        p.text,
                        {
                            "type": "footer",
                            "footer_idx": f_idx,
                            "paragraph_idx": p_idx,
                        },
                    )
                )
                global_idx += 1

        return flat_list
