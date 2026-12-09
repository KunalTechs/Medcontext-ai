"""Async HTTP client communicating with the AI Engine microservice."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

import httpx

from app.core.config import get_settings


class AIServiceError(RuntimeError):
    """Raised when an AI Engine branch call fails."""


class AIEngineClient:
    """Async httpx wrapper around AI Engine endpoints with optional ASGI transport."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        timeout_seconds: float = 45.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.AI_ENGINE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout_seconds,
            transport=self.transport,
        )

    async def extract_labs(
        self,
        file_bytes: bytes,
        filename: str,
        patient_age: Optional[int] = None,
        patient_sex: str = "unknown",
        fallback_date: Optional[date] = None,
    ) -> dict[str, Any]:
        """Call Stage 2 /api/ai/v1/labs/extract."""
        data: dict[str, str] = {"patient_sex": patient_sex}
        if patient_age is not None:
            data["patient_age"] = str(patient_age)
        if fallback_date is not None:
            data["fallback_date"] = fallback_date.isoformat()

        async with self._build_client() as client:
            resp = await client.post(
                "/api/ai/v1/labs/extract",
                files={"file": (filename, file_bytes, "application/pdf")},
                data=data,
            )
            if resp.status_code != 200:
                raise AIServiceError(f"Lab extraction failed ({resp.status_code}): {resp.text}")
            return resp.json()

    async def analyze_xray(self, file_bytes: bytes, filename: str) -> dict[str, Any]:
        """Call Stage 3 /api/ai/v1/vision/analyze."""
        async with self._build_client() as client:
            resp = await client.post(
                "/api/ai/v1/vision/analyze",
                files={"file": (filename, file_bytes, "application/octet-stream")},
            )
            if resp.status_code != 200:
                raise AIServiceError(f"Vision analysis failed ({resp.status_code}): {resp.text}")
            return resp.json()

    async def analyze_nlp_rag(
        self,
        doctor_id: str,
        patient_id: str,
        case_id: str,
        clinical_notes: str,
        visit_date: Optional[str] = None,
        event_summary: Optional[str] = None,
    ) -> dict[str, Any]:
        """Call Stage 4 /api/ai/v1/nlp/analyze-rag."""
        payload = {
            "doctor_id": doctor_id,
            "patient_id": patient_id,
            "case_id": case_id,
            "clinical_notes": clinical_notes,
            "visit_date": visit_date,
            "event_summary": event_summary,
        }
        async with self._build_client() as client:
            resp = await client.post("/api/ai/v1/nlp/analyze-rag", json=payload)
            if resp.status_code != 200:
                raise AIServiceError(f"NLP/RAG failed ({resp.status_code}): {resp.text}")
            return resp.json()

    async def fuse_and_synthesize(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Call Stages 5 & 7 /api/ai/v1/fusion/synthesize."""
        async with self._build_client() as client:
            resp = await client.post("/api/ai/v1/fusion/synthesize", json=payload)
            if resp.status_code != 200:
                raise AIServiceError(f"Fusion/Synthesis failed ({resp.status_code}): {resp.text}")
            return resp.json()
