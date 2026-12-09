# Model Cards — MedContext AI

## 1. Chest X-Ray Highlighter (`DenseNet121` ONNX)
- **Intended Use:** Visual Region-of-Interest (Grad-CAM) cue highlighting and 256-d representation extraction for frontal chest radiographs. **Not a standalone diagnostic system.**
- **Training Split:** Patient-grouped split (`training/01_data_patient_split.py`) on IU X-Ray / NIH CXR to guarantee zero patient leakage.
- **Limitations:** Frontal PA/AP radiographs only; falls back cleanly (`model_mode="fallback"`) when ONNX weights are not deployed.

## 2. Clinical Note Encoder (`INT8 BioBERT` ONNX)
- **Intended Use:** Encodes OPD clinical notes and indications into 256-d cosine vectors for patient-isolated Qdrant RAG and Gated Fusion.
- **Safety:** Paired with deterministic negation-aware symptom extraction (`biobert_encoder.py`).

## 3. Gated Multimodal Fusion MLP (`gated_fusion.onnx`)
- **Intended Use:** Fuses `(z_v, z_t)` with binary masks `[m_v, m_t]` and temperature scaling (`T = 1.25`).
- **Missing-Modality Guarantee:** Zeroes out masked branches before gating so absent X-rays or notes never crash inference or leak noise.

## 4. Deterministic Lab Extractor & Rule Engine (`lab_pipeline/`)
- **Intended Use:** Parses digital PDFs (PyMuPDF) and scanned reports (RapidOCR ONNX) and flags values (`LOW`, `HIGH`, `CRITICAL_LOW`, `CRITICAL_HIGH`) strictly by age/sex clinical thresholds—zero LLM math.
