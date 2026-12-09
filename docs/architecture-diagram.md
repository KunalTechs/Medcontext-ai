# MedContext AI — System Architecture & Data Flow

## End-to-End 8-Stage Pipeline

```mermaid
flowchart TB
    UI["React + TypeScript + Recharts UI<br/>(Cloudflare Pages / Vercel)"] -->|"Bearer JWT (doctor_id)"| GW["FastAPI Core Gateway<br/>(backend/app/main.py)"]

    GW -->|"Phase A: asyncio.gather"| LAB["Lab Pipeline<br/>PyMuPDF + RapidOCR + Rules"]
    GW -->|"Phase A: asyncio.gather"| VIS["Vision Highlighter<br/>CLAHE + ONNX DenseNet121 + CAM"]
    GW -->|"Phase A: asyncio.gather"| NLP["Clinical NLP & RAG<br/>INT8 BioBERT + Scoped Qdrant"]

    LAB --> DIFF["Longitudinal Diff Engine<br/>(Red / Amber / Green Deltas)"]
    VIS --> DIFF
    DB[(PostgreSQL / Neon<br/>Doctors, Patients, CaseRuns,<br/>LabObservations, AuditLogs)] <--> DIFF

    VIS -->|"z_v, m_v"| FUS["Gated Fusion + Calibration"]
    NLP -->|"z_t, m_t, RAG chunks"| FUS
    DIFF -->|"Diff Summary"| SYN["Grounded Synthesizer<br/>Gemini / Groq Free -> Jinja2 Fallback"]
    FUS --> SYN

    SYN -->|"Cited Brief + Risk Score"| GW
    GW -->|"Approve / Edit / Flag"| AUDIT[(Immutable Audit Ledger)]
    ST[(Local Volume / MinIO S3<br/>Raw PDFs, X-Rays, Grad-CAM PNGs)] <--> GW
    QD[(Qdrant Free 1GB<br/>doctor_id + patient_id filtered)] <--> NLP
```
