# PII Redaction Tool

> **Production-grade Personally Identifiable Information (PII) detection and redaction pipeline for Microsoft Word (`.docx`) documents.**

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Features](#2-features)
3. [Architecture](#3-architecture)
4. [Folder Structure](#4-folder-structure)
5. [Installation](#5-installation)
6. [Dependencies](#6-dependencies)
7. [Configuration](#7-configuration)
8. [How to Run](#8-how-to-run)
9. [Example Workflow](#9-example-workflow)
10. [Output Files](#10-output-files)
11. [Evaluation Metrics](#11-evaluation-metrics)
12. [Assumptions](#12-assumptions)
13. [Limitations](#13-limitations)
14. [Future Improvements](#14-future-improvements)
15. [License](#15-license)
16. [Author](#16-author)

---

## 1. Project Overview

The **PII Redaction Tool** is a modular, extensible Python application that automatically detects and replaces Personally Identifiable Information (PII) in Microsoft Word `.docx` documents. It is designed to be used as a pre-processing step before sharing sensitive documents externally, as part of a data anonymisation pipeline, or as a compliance tool.

The tool reads an input `.docx` file, identifies all PII using a hybrid detection strategy (regular expressions + Microsoft Presidio + spaCy NLP), generates realistic fake replacement values using the Faker library, and writes a fully redacted `.docx` file — **preserving all original formatting, tables, headers, footers, and paragraph order** — without ever modifying the source document.

A built-in validation engine verifies that every detected entity was replaced correctly, and an evaluation framework measures detection performance against manually annotated ground truth.

### Who is this for?

- Legal and compliance teams handling sensitive financial or personal documents
- Data engineering teams building anonymisation pipelines
- Researchers working with private datasets
- Developers evaluating PII detection performance

---

## 2. Features

| Feature | Description |
| :--- | :--- |
| **DOCX Processing** | Reads and writes `.docx` files via `python-docx`, including paragraphs, tables, headers, and footers |
| **Hybrid PII Detection** | Combines regex-based pattern matching with Microsoft Presidio (spaCy NER) for maximum coverage |
| **9 PII Entity Types** | Detects names, emails, phones, company names, addresses, SSNs, credit cards, dates of birth, and IPv4 addresses |
| **Realistic Fake Data** | Generates contextually appropriate synthetic replacements using the Faker library |
| **Consistent Mapping** | Deterministic `MappingRegistry` ensures the same original value is always replaced by the same fake value throughout the document |
| **Formatting Preservation** | Run-level XML reconstruction preserves bold, italic, font, size, and colour for every replaced span |
| **Table Support** | PII in table cells is detected and replaced with full formatting preservation |
| **Validation Engine** | Reconstructed Paragraph Identity Check (RPIC) verifies every replacement is correct and complete |
| **Evaluation Framework** | Computes Precision, Recall, F1 Score, and Accuracy against annotated ground truth using a two-pass span matcher |
| **Markdown Reports** | Generates structured, human-readable reports for replacement, validation, and evaluation results |
| **Clean Architecture** | SOLID principles, modular package structure, abstract base classes, dependency injection |

---

## 3. Architecture

The tool is implemented as a sequential pipeline where each phase has a single, well-defined responsibility.

```
┌─────────────────────────────────────────────────────────┐
│                    INPUT DOCX FILE                      │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│  PHASE 1 — Document Reader  (src/io/docx_reader.py)     │
│                                                         │
│  Traverses paragraphs, tables, headers, and footers.    │
│  Returns an immutable DocumentModel.                    │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│  PHASE 2 — PII Detection Engine  (detectors/)           │
│                                                         │
│  RegexDetector   → Email, Phone, SSN, Credit Card,      │
│                    IPv4, Date of Birth                  │
│  NERDetector     → Full Names, Company Names,           │
│                    Physical Addresses  (Presidio+spaCy) │
│  DetectorRegistry → Deduplicates and merges results     │
│  SpanResolver    → Resolves overlapping spans           │
│                                                         │
│  Returns: List[PIIEntity]                               │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│  PHASE 3 — Fake Data Generation  (replacers/)           │
│                                                         │
│  FakerReplacer   → Generates type-aware synthetic data  │
│  MappingRegistry → Stores (original → fake) pairs       │
│                    Ensures deterministic consistency     │
│                                                         │
│  Returns: MappingRegistry                               │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│  PHASE 4 — Replacement Engine  (src/io/docx_writer.py)  │
│                                                         │
│  Run-level XML reconstruction for formatting fidelity.  │
│  Replaces PII in paragraphs, tables, headers, footers.  │
│  Never modifies the original document.                  │
│                                                         │
│  Output: output/redacted.docx                           │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│  PHASE 5 — Validation Engine  (evaluation/validator.py) │
│                                                         │
│  RPIC: Reconstructed Paragraph Identity Check           │
│  Verifies every mapped entity is present in output.     │
│  Checks no original PII remains in redacted document.   │
│                                                         │
│  Output: output/validation_report.md                    │
└───────────────────────┬─────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│  PHASE 6 — Evaluation Framework  (evaluation/)          │
│                                                         │
│  SpanMatcher    → Two-pass exact + overlap matching     │
│  MetricsCalculator → TP/FP/FN → P / R / F1 / Accuracy  │
│  EvaluationReportGenerator → Markdown evaluation report │
│                                                         │
│  Output: output/evaluation_report.md                    │
└─────────────────────────────────────────────────────────┘
```

### Module Summary

| Module | Package | Responsibility |
| :--- | :--- | :--- |
| `DocxReader` | `src/io/docx_reader.py` | Reads `.docx` into `DocumentModel` |
| `DocxWriter` | `src/io/docx_writer.py` | Writes redacted `.docx` with formatting preserved |
| `RegexDetector` | `detectors/regex.py` | Regex-based pattern matching for structured PII |
| `NERDetector` | `detectors/ner.py` | NER-based detection via Microsoft Presidio + spaCy |
| `DetectorRegistry` | `detectors/registry.py` | Registers and orchestrates all detectors |
| `SpanResolver` | `detectors/span_resolver.py` | Resolves overlapping detection spans |
| `FakerReplacer` | `replacers/faker.py` | Generates realistic fake values using Faker |
| `MappingRegistry` | `replacers/mapping.py` | Stores and retrieves (original → fake) mappings |
| `RedactionEngine` | `src/core/engine.py` | Orchestrates detection + replacement |
| `ValidationEngine` | `evaluation/validator.py` | Verifies correctness of redacted document |
| `EvaluationEngine` | `evaluation/evaluate.py` | Computes metrics against ground truth |
| `SpanMatcher` | `evaluation/span_matcher.py` | Two-pass GT↔prediction span matching |
| `MetricsCalculator` | `evaluation/metrics.py` | Computes TP/FP/FN → P/R/F1/Accuracy |
| `EvaluationReportGenerator` | `evaluation/report_generator.py` | Serialises `EvaluationResult` to Markdown |

---

## 4. Folder Structure

```
pii-redaction-tool/
│
├── config/
│   ├── config.yaml              # Detection thresholds, regex patterns, Faker settings
│   └── settings.py              # Pydantic settings loader
│
├── data/
│   └── ground_truth.json        # Annotated PII spans for evaluation
│
├── detectors/
│   ├── __init__.py
│   ├── base.py                  # PIIEntity dataclass + BaseDetector ABC
│   ├── ner.py                   # Microsoft Presidio + spaCy NER detector
│   ├── regex.py                 # Regex pattern-based detector
│   ├── registry.py              # Detector registry + orchestrator
│   └── span_resolver.py         # Overlapping span resolution
│
├── evaluation/
│   ├── __init__.py
│   ├── evaluate.py              # EvaluationEngine orchestrator
│   ├── metrics.py               # MetricsCalculator (TP/FP/FN → P/R/F1)
│   ├── models.py                # GroundTruthSpan, EntityMetrics, EvaluationResult
│   ├── report_generator.py      # Markdown report generator
│   ├── span_matcher.py          # Two-pass span matching strategy
│   └── validator.py             # ValidationEngine (RPIC checks)
│
├── output/                      # All generated output files (git-ignored)
│   ├── redacted.docx
│   ├── replacement_report.md
│   ├── validation_report.md
│   └── evaluation_report.md
│
├── replacers/
│   ├── __init__.py
│   ├── base.py                  # BaseReplacer ABC
│   ├── faker.py                 # FakerReplacer (type-aware fake data generation)
│   └── mapping.py               # MappingRegistry (deterministic consistency)
│
├── src/
│   ├── core/
│   │   └── engine.py            # RedactionEngine (detection + replacement)
│   ├── io/
│   │   ├── base.py              # DocumentModel, ParagraphModel, RunModel
│   │   ├── docx_reader.py       # DocxReader
│   │   └── docx_writer.py       # DocxWriter (run-level XML reconstruction)
│   └── main.py                  # Entry point
│
├── tests/
│   ├── conftest.py
│   ├── unit/
│   │   ├── test_detectors.py
│   │   ├── test_reader_writer.py
│   │   └── test_replacers.py
│   └── integration/
│
├── demo_reader.py               # Phase 1 demo: reads DOCX and prints summary
├── demo_detector.py             # Phase 2 demo: runs PII detection
├── demo_generator.py            # Phase 3 demo: generates fake replacements
├── demo_replacement.py          # Phase 4 demo: produces redacted.docx
├── demo_validation.py           # Phase 5 demo: runs validation checks
├── demo_evaluation.py           # Phase 6 demo: runs evaluation framework
│
├── requirements.txt
└── README.md
```

---

## 5. Installation

### Prerequisites

- **Python 3.11 or higher**
- `pip` package manager
- Internet connection (for downloading the spaCy language model)

### Step 1 — Clone the repository

```bash
git clone https://github.com/<your-username>/pii-redaction-tool.git
cd pii-redaction-tool
```

### Step 2 — Create and activate a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### Step 3 — Install Python dependencies

```bash
pip install -r requirements.txt
```

### Step 4 — Download the spaCy language model

Microsoft Presidio requires the `en_core_web_sm` spaCy model for Named Entity Recognition:

```bash
python -m spacy download en_core_web_sm
```

### Step 5 — (Optional) Install Presidio NLP engine

If Presidio NLP engine is not automatically installed with `presidio-analyzer`:

```bash
pip install presidio-nlp-engine
```

---

## 6. Dependencies

| Library | Version | Purpose |
| :--- | :--- | :--- |
| `python-docx` | ≥ 0.8.11 | Read and write `.docx` files; run-level XML manipulation |
| `presidio-analyzer` | ≥ 2.2.0 | Microsoft's PII detection framework; orchestrates NER entities |
| `spacy` | ≥ 3.5.0 | NLP backbone for Presidio; provides `en_core_web_sm` NER model |
| `faker` | ≥ 18.0.0 | Generates realistic synthetic PII values (names, emails, addresses, etc.) |
| `pydantic` | ≥ 2.0.0 | Data validation and typed settings models |
| `pydantic-settings` | ≥ 2.0.0 | Environment variable and YAML configuration loading |
| `pyyaml` | ≥ 6.0 | Parses `config/config.yaml` configuration file |
| `pytest` | ≥ 7.0.0 | Unit and integration test runner |

---

## 7. Configuration

All runtime configuration is defined in [`config/config.yaml`](config/config.yaml).

```yaml
# config/config.yaml

detection:
  confidence_thresholds:
    regex: 1.0       # Regex matches are treated as certain (score = 1.0)
    ner:   0.8       # Only accept NER entities with confidence ≥ 0.8

  regex_patterns:
    email:         "[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}"
    ip:            "\\b(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\\.){3}..."
    ssn:           "\\b\\d{3}-\\d{2}-\\d{4}\\b"
    credit_card:   "\\b(?:\\d{4}[ -]?){3}\\d{4}\\b"
    phone:         "\\+?\\b(?:\\d{1,4}[ -]?)?\\(?\\d{3}\\)?[ -]?\\d{3}[ -]?\\d{4}\\b"
    date_of_birth: "\\b\\d{2}[-/]\\d{2}[-/]\\d{4}\\b"

faker:
  seed:   42        # Fixed seed ensures reproducible fake values across runs
  locale: "en_US"   # Locale for generated names, addresses, phone numbers, etc.
```

### Key Configuration Parameters

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `detection.confidence_thresholds.regex` | `1.0` | Minimum confidence score for regex detections |
| `detection.confidence_thresholds.ner` | `0.8` | Minimum confidence score for Presidio NER detections |
| `faker.seed` | `42` | Random seed — change to generate different (but still consistent) fake values |
| `faker.locale` | `en_US` | Faker locale — change to `en_GB`, `de_DE`, etc. for localised fake data |

---

## 8. How to Run

Place your input `.docx` file in an accessible path and update the `docx_path` variable in the relevant demo script, or pass it as an argument if using `src/main.py`.

### Phase 1 — Read and inspect the document

```bash
python demo_reader.py
```

Prints a summary of total paragraphs, tables, headers, footers, text runs, and characters extracted.

### Phase 2 — Detect PII entities

```bash
python demo_detector.py
```

Runs the hybrid detector and prints all detected PII entities grouped by type with confidence scores.

### Phase 3 — Generate fake replacements

```bash
python demo_generator.py
```

Displays sample fake values generated for each PII entity type and the populated MappingRegistry.

### Phase 4 — Produce the redacted document

```bash
python demo_replacement.py
```

Reads the original document, applies all replacements, and writes the redacted file to:

```
output/redacted.docx
```

Also generates:

```
output/replacement_report.md
```

### Phase 5 — Validate the redacted document

```bash
python demo_validation.py
```

Compares the original and redacted documents against the MappingRegistry. Verifies every PII entity was replaced and no original PII remains. Generates:

```
output/validation_report.md
```

### Phase 6 — Evaluate detection performance

```bash
python demo_evaluation.py
```

Loads `data/ground_truth.json`, matches predictions against annotated spans, and generates:

```
output/evaluation_report.md
```

### Run all unit tests

```bash
pytest tests/ -v
```

---

## 9. Example Workflow

The following describes what happens when a user provides a `.docx` file to the tool:

1. **DocxReader** opens the file with `python-docx` and traverses every element — paragraphs, table cells, headers, and footers — assembling an immutable `DocumentModel` containing structured `ParagraphModel` and `RunModel` objects. The source file is never modified.

2. **RegexDetector** scans each paragraph's text using compiled regular expressions for structured patterns: email addresses, phone numbers, Social Security Numbers, credit card numbers, IPv4 addresses, and dates of birth.

3. **NERDetector** passes each paragraph's text through Microsoft Presidio's `AnalyzerEngine`, which is backed by spaCy's `en_core_web_sm` model. This identifies free-form PII: full names, company names, and physical addresses.

4. **DetectorRegistry** collects results from all detectors, deduplicates overlapping spans using `SpanResolver`, and returns a consolidated `List[PIIEntity]`.

5. **FakerReplacer** receives each `PIIEntity` and generates a contextually appropriate synthetic replacement (e.g., a `PERSON` entity gets a plausible fake full name; an `EMAIL` gets a structured fake email address). Results are stored in `MappingRegistry`.

6. **MappingRegistry** ensures that if the same original value (e.g., `"John Doe"`) appears 47 times in the document, it is always replaced by the exact same fake value (e.g., `"Michael Brown"`), maintaining internal consistency.

7. **DocxWriter** iterates over the document's XML, identifies each text run containing PII, splits runs at PII boundaries, clones run nodes to preserve all XML formatting attributes, and substitutes the text content with fake values. The output is saved as `output/redacted.docx`.

8. **ValidationEngine** reads both the original and redacted documents, reconstructs paragraph text, and performs the RPIC check — verifying character-for-character that every mapped entity was replaced and no original PII string remains in the output.

9. **EvaluationEngine** loads manually annotated ground truth spans from `data/ground_truth.json`, uses `SpanMatcher` to match them against predictions using exact-text and span-overlap strategies, and computes per-entity and overall Precision, Recall, F1 Score, and Accuracy.

---

## 10. Output Files

All output is written to the `output/` directory. The original source document is never modified.

| File | Description |
| :--- | :--- |
| `output/redacted.docx` | The fully redacted Word document with all PII replaced by fake values. Formatting, tables, headers, and footers are preserved identically. |
| `output/replacement_report.md` | Markdown report listing every (original → fake) substitution made, the entity type, source paragraph index, and detection confidence. |
| `output/validation_report.md` | Markdown report confirming that all replacements passed the RPIC validation check. Lists any failed checks with details. |
| `output/evaluation_report.md` | Markdown evaluation report with per-entity and overall Accuracy, Precision, Recall, and F1 Score, plus a confusion analysis, strengths/weaknesses, and actionable recommendations. |

---

## 11. Evaluation Metrics

The evaluation framework compares detected PII entities against manually annotated ground truth spans and computes the following standard information-retrieval metrics:

### Definitions

| Term | Definition |
| :--- | :--- |
| **True Positive (TP)** | A PII entity was detected **and** it correctly matches an annotated ground truth span (same type + text or overlapping span). |
| **False Positive (FP)** | A PII entity was detected but has **no matching** ground truth span — an incorrect or phantom detection. |
| **False Negative (FN)** | A ground truth span was annotated but was **not detected** by the engine — a missed PII instance. |

### Formulas

| Metric | Formula | Interpretation |
| :--- | :--- | :--- |
| **Precision** | `TP / (TP + FP)` | Of all entities the tool flagged, what fraction were genuinely PII? |
| **Recall** | `TP / (TP + FN)` | Of all actual PII in the document, what fraction did the tool find? |
| **F1 Score** | `2 × P × R / (P + R)` | Harmonic mean of Precision and Recall — balances both concerns. |
| **Accuracy** | `TP / (TP + FP + FN)` | Overall ratio of correct detections to total unique entity comparisons. |

### Important Note on Ground Truth Coverage

Metric quality is directly proportional to **annotation coverage**. The evaluation framework ships with a seed `ground_truth.json` file containing only a small number of example annotations. To obtain meaningful, production-grade scores:

1. Run `demo_reader.py` to print each paragraph with its index.
2. Manually inspect the document for PII and record each occurrence in `data/ground_truth.json`.
3. Re-run `demo_evaluation.py` to generate updated metrics.

---

## 12. Assumptions

1. **Input format is `.docx`** — The tool does not support `.doc`, PDF, or plain-text files in the current version.
2. **English-language documents** — The spaCy NER model (`en_core_web_sm`) and Faker locale (`en_US`) are configured for English content.
3. **Paragraph-level indexing** — PII detection operates on reconstructed flat paragraph text. The paragraph index is used as the primary positional reference; sub-paragraph character offsets are available but optional for GT annotation.
4. **Ground truth must be manually annotated** — The tool does not auto-generate ground truth. A human annotator must label all PII occurrences in `data/ground_truth.json` for meaningful evaluation.
5. **Faker seed is fixed** — `seed=42` is set by default to ensure reproducibility. Changing the seed produces different fake values.
6. **Original document is read-only** — The tool opens the source `.docx` in read mode only and always writes output to `output/redacted.docx`.
7. **Confidence threshold filtering** — Presidio detections below the configured `ner` threshold (default 0.8) are discarded to reduce false positives.

---

## 13. Limitations

1. **NER over-detection** — The `en_core_web_sm` spaCy model is a general-purpose model. It frequently labels non-PII tokens (e.g., legal terms, financial figures, place names used as context rather than addresses) as PII, producing false positives. A domain-fine-tuned model would improve precision significantly.

2. **Address detection is imprecise** — Physical addresses have enormous format variability. The current implementation relies on Presidio's `LOCATION` entity, which captures partial addresses but often misses multi-line addresses spanning table cells.

3. **Context-free regex matching** — Regex patterns match structural patterns without surrounding context, which can produce false positives (e.g., a 16-digit product code matched as a credit card number).

4. **No cross-run name resolution** — If the same person is referenced as both `"John Doe"` and `"Mr. Doe"` in the document, both are detected independently and may receive different fake replacements.

5. **No PDF support** — PDF, `.doc` (legacy Word), or scanned image documents are not supported.

6. **No multilingual support** — Detection and generation are limited to English (`en_US`) in the current configuration.

7. **Table header PII may be missed** — Complex nested tables or merged cells may not be fully traversed depending on `python-docx` limitations.

8. **Evaluation requires manual annotation** — There is no automated ground truth generation. Metric quality depends entirely on the completeness of the human-annotated `data/ground_truth.json`.

---

## 14. Future Improvements

1. **PDF support** — Integrate `pdfminer` or `PyMuPDF` to extract text from PDF files and apply the same detection/replacement pipeline.

2. **OCR for scanned documents** — Add an OCR preprocessing layer using `Tesseract` or `pytesseract` to handle scanned image PDFs and image-only Word documents.

3. **Fine-tuned NER model** — Train a domain-specific spaCy or HuggingFace `transformers` model on labelled financial or legal documents to improve NER Precision and Recall.

4. **Coreference resolution** — Implement coreference chains (e.g., link `"John Doe"` → `"Mr. Doe"` → `"he"`) to ensure all references to the same entity receive the same fake replacement.

5. **Additional PII types** — Extend detection to cover: passport numbers, driving licence numbers, bank account numbers, IBAN/SWIFT codes, national insurance numbers, and custom domain-specific identifiers.

6. **Multilingual support** — Add spaCy models and Faker locales for other languages (e.g., `de_DE`, `fr_FR`, `hi_IN`) and make the pipeline locale-configurable.

7. **Active Learning annotation tool** — Build a lightweight web interface that presents detected entities to a human reviewer for quick accept/reject labelling, feeding corrections back into the ground truth.

8. **REST API** — Expose the pipeline as a REST API using FastAPI, accepting `.docx` file uploads and returning the redacted document.

9. **Web interface** — Build a drag-and-drop browser UI for non-technical users to upload and download redacted documents without running command-line scripts.

10. **Batch processing** — Add support for processing an entire directory of `.docx` files in a single run with a consolidated summary report.

---

## 15. License

This project is licensed under the **MIT License**.

```
MIT License

Copyright (c) 2026 [Author Name]

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

---

## 16. Author

| Field | Details |
| :--- | :--- |
| **Name** | [Your Full Name] |
| **Email** | [your.email@example.com] |
| **Institution** | [Your University / Organisation] |
| **Programme** | [Your Degree / Course Name] |
| **Submission** | Scaler AI Labs — Assignment |
| **Date** | July 2026 |

---

*Built with Python 3.11+ · Microsoft Presidio · spaCy · python-docx · Faker*
