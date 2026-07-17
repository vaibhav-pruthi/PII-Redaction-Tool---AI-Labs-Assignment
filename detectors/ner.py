"""
NER-based PII Detector.
Leverages Named Entity Recognition (SpaCy / Microsoft Presidio) for context-based extraction.
"""

import logging
from typing import List
import spacy
import spacy.cli
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from detectors.base import BaseDetector, PIIEntity

logger = logging.getLogger(__name__)


class NERDetector(BaseDetector):
    """
    Detector implementation using pre-trained NLP models.
    Identifies names, organizational names, and mailing addresses.
    """

    def __init__(self, model_name: str = "en_core_web_sm", threshold: float = 0.6):
        """
        Initialize the NERDetector with a model path.
        
        Args:
            model_name (str): SpaCy model configuration identifier.
            threshold (float): Confidence threshold to keep entities.
        """
        self.model_name = model_name
        self.threshold = threshold
        
        # 1. Load spaCy model
        try:
            logger.info("Loading spaCy model: %s", model_name)
            self.nlp = spacy.load(model_name)
        except Exception as e:
            logger.warning("Failed to load spaCy model via spacy.load. Downloading fallback... (Error: %s)", e)
            try:
                spacy.cli.download(model_name)
                self.nlp = spacy.load(model_name)
            except Exception as ex:
                logger.error("Failed to load or download spaCy model: %s", ex)
                raise ex

        # 2. Configure Presidio AnalyzerEngine to use the loaded spaCy model
        try:
            logger.info("Initializing Microsoft Presidio with NLP engine: %s", model_name)
            configuration = {
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "en", "model_name": model_name}]
            }
            provider = NlpEngineProvider(nlp_configuration=configuration)
            nlp_engine = provider.create_engine()
            self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
        except Exception as e:
            logger.error("Failed to initialize Microsoft Presidio AnalyzerEngine: %s", e)
            # Fallback to default AnalyzerEngine if engine configuration fails
            self.analyzer = AnalyzerEngine()

    def detect(self, text: str, paragraph_index: int) -> List[PIIEntity]:
        """
        Runs Named Entity Recognition on text to identify context-sensitive PII.
        
        Args:
            text (str): Input text block.
            paragraph_index (int): Index of the paragraph in the document layout.
            
        Returns:
            List[PIIEntity]: List of identified entities.
        """
        entities: List[PIIEntity] = []
        if not text or not text.strip():
            return entities

        # --- Detections via Microsoft Presidio ---
        try:
            presidio_results = self.analyzer.analyze(
                text=text,
                entities=["PERSON", "ORGANIZATION", "LOCATION"],
                language="en"
            )
            
            # Map Presidio classes to system PII classes
            presidio_mapping = {
                "PERSON": "FULL_NAME",
                "ORGANIZATION": "COMPANY_NAME",
                "LOCATION": "MAILING_ADDRESS"
            }

            for res in presidio_results:
                if res.score < self.threshold:
                    continue
                
                sys_type = presidio_mapping.get(res.entity_type)
                if sys_type:
                    val = text[res.start:res.end]
                    entities.append(
                        PIIEntity(
                            entity_type=sys_type,
                            original_value=val,
                            confidence_score=res.score,
                            detection_source="Presidio",
                            paragraph_index=paragraph_index,
                            start_offset=res.start,
                            end_offset=res.end
                        )
                    )
        except Exception as e:
            logger.error("Presidio detection crashed on text block: %s", e, exc_info=True)

        # --- Detections via raw spaCy NER ---
        try:
            doc = self.nlp(text)
            
            # Map spaCy label to system PII classes
            spacy_mapping = {
                "PERSON": "FULL_NAME",
                "ORG": "COMPANY_NAME",
                "GPE": "MAILING_ADDRESS",
                "LOC": "MAILING_ADDRESS",
                "FAC": "MAILING_ADDRESS"
            }

            for ent in doc.ents:
                sys_type = spacy_mapping.get(ent.label_)
                if sys_type:
                    # Assign threshold as a default score for spaCy NER
                    entities.append(
                        PIIEntity(
                            entity_type=sys_type,
                            original_value=ent.text,
                            confidence_score=self.threshold,
                            detection_source="spaCy",
                            paragraph_index=paragraph_index,
                            start_offset=ent.start_char,
                            end_offset=ent.end_char
                        )
                    )
        except Exception as e:
            logger.error("spaCy detection crashed on text block: %s", e, exc_info=True)

        return entities
