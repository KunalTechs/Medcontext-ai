"""Seed WHO / ICMR clinical reference passages into Qdrant clinical_guidelines."""

from __future__ import annotations

import sys
from pathlib import Path

import fitz  # PyMuPDF

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "ai-engine"))

from nlp_rag_pipeline import BioBERTEncoder, PatientQdrantStore, chunk_clinical_text  # noqa: E402

_BUILTIN_GUIDELINES = [
    (
        "icmr_anemia_cbc",
        "[Guideline: ICMR Hematology]",
        (
            "Hemoglobin below 13.0 g/dL in adult males or 12.0 g/dL in non-pregnant adult females "
            "indicates anemia. Values below 7.0 g/dL are critical and require urgent clinical review, "
            "reticulocyte/MCV workup, and hemodynamic assessment."
        ),
    ),
    (
        "who_pneumonia_cxr",
        "[Guideline: WHO Thoracic Care]",
        (
            "New focal consolidation or pleural effusion on chest radiograph paired with elevated "
            "leukocyte count (> 11.0 x10^3/uL), elevated CRP, fever, or dyspnea warrants prompt "
            "clinical evaluation for lower respiratory tract infection or fluid overload."
        ),
    ),
    (
        "icmr_diabetes_renal",
        "[Guideline: ICMR Diabetes & CKD]",
        (
            "Fasting plasma glucose >= 126 mg/dL or HbA1c >= 6.5% requires glycemic follow-up. "
            "Concurrent serum creatinine elevation above reference bounds or potassium > 5.5 mmol/L "
            "(critical > 6.0 mmol/L) warrants immediate renal and ECG monitoring."
        ),
    ),
]


def main() -> None:
    encoder = BioBERTEncoder()
    store = PatientQdrantStore()
    guidelines_dir = ROOT_DIR / "sample-data" / "guidelines"

    total_chunks = 0
    for g_id, source_label, text in _BUILTIN_GUIDELINES:
        for idx, chunk in enumerate(chunk_clinical_text(text)):
            vec = encoder.encode(chunk).embedding_256
            store.upsert_guideline_chunk(g_id, idx, chunk, vec, source_label)
            total_chunks += 1

    if guidelines_dir.exists():
        for pdf_path in sorted(guidelines_dir.glob("*.pdf")):
            with fitz.open(str(pdf_path)) as doc:
                full_text = "\n".join(page.get_text("text") for page in doc)
            for idx, chunk in enumerate(chunk_clinical_text(full_text)):
                vec = encoder.encode(chunk).embedding_256
                store.upsert_guideline_chunk(
                    pdf_path.stem,
                    idx,
                    chunk,
                    vec,
                    f"[Guideline: {pdf_path.stem}]",
                )
                total_chunks += 1

    print(f"Indexed {total_chunks} guideline chunks into Qdrant ({store.mode} mode).")


if __name__ == "__main__":
    main()
