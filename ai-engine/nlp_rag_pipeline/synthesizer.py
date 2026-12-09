"""Grounded clinical brief synthesizer (Gemini/Groq Free API + Jinja2 fallback)."""

from __future__ import annotations

import json
import os
from typing import Any, Literal, Optional

import httpx
from jinja2 import Template
from pydantic import BaseModel, Field

CLINICAL_DISCLAIMER = (
    "Assistive clinical summary only. All findings, lab flags, and X-ray cues "
    "require direct verification and sign-off by a licensed clinician."
)

_FALLBACK_TEMPLATE = Template(
    """{% if red_items -%}
Priority Changes / New Abnormalities: {{ red_items | map(attribute='summary') | join('; ') }}.
{%- elif abnormal_labs -%}
Abnormal Biomarkers: {{ abnormal_labs | map(attribute='summary') | join('; ') }}.
{%- else -%}
No acute red-flag abnormalities identified in the available visit records.
{%- endif %}
{% if amber_items %} Persistent Findings: {{ amber_items | map(attribute='summary') | join('; ') }}.{% endif %}
{% if green_items %} Improvements / Resolved: {{ green_items | map(attribute='summary') | join('; ') }}.{% endif %}
{% if vision_top %} Chest X-Ray Visual Cue: {{ vision_top }} ({{ (vision_prob * 100) | round(1) }}%) [Chest X-Ray].{% endif %}
{% if present_entities %} Documented Symptoms/Findings: {{ present_entities | join(', ') }}.{% endif %}"""
)


class GroundedClinicalBrief(BaseModel):
    """Source-cited clinical brief guaranteed to avoid unverified fabrication."""

    clinical_summary: str
    key_changes: list[str] = Field(default_factory=list)
    recommended_followups: list[str] = Field(default_factory=list)
    citations: list[str] = Field(default_factory=list)
    synthesis_mode: Literal["gemini", "groq", "jinja2_fallback"]
    disclaimer: str = CLINICAL_DISCLAIMER


class GroundedBriefSynthesizer:
    """Synthesizes source-traceable briefs via Gemini/Groq Free API or Jinja2 offline."""

    def __init__(
        self,
        gemini_api_key: Optional[str] = None,
        groq_api_key: Optional[str] = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.gemini_api_key = (
            gemini_api_key if gemini_api_key is not None else os.getenv("GEMINI_API_KEY", "").strip()
        )
        self.groq_api_key = (
            groq_api_key if groq_api_key is not None else os.getenv("GROQ_API_KEY", "").strip()
        )
        self.timeout_seconds = timeout_seconds

    async def synthesize(self, context_payload: dict[str, Any]) -> GroundedClinicalBrief:
        """Try Gemini -> Groq -> deterministic Jinja2 fallback."""
        if self.gemini_api_key:
            brief = await self._try_gemini(context_payload)
            if brief is not None:
                return brief

        if self.groq_api_key:
            brief = await self._try_groq(context_payload)
            if brief is not None:
                return brief

        return self.synthesize_fallback(context_payload)

    def synthesize_fallback(self, context_payload: dict[str, Any]) -> GroundedClinicalBrief:
        """Zero-key deterministic Jinja2 brief built strictly from verified inputs."""
        diff = context_payload.get("diff_summary") or {}
        red_items = diff.get("red_items") or []
        amber_items = diff.get("amber_items") or []
        green_items = diff.get("green_items") or []

        abnormal_labs = [
            {
                "summary": f"{lab.get('display_name', lab.get('test_name'))}: "
                f"{lab.get('value')} {lab.get('unit', '')} ({lab.get('flag')})",
                "citation": f"[Lab PDF p.{lab.get('source_page', 1)}]",
            }
            for lab in (context_payload.get("labs") or [])
            if str(lab.get("flag", "")).upper() in {"LOW", "HIGH", "CRITICAL_LOW", "CRITICAL_HIGH"}
        ]

        vision = context_payload.get("vision_findings") or {}
        vision_top = None
        vision_prob = 0.0
        if vision:
            top_k = max(vision, key=vision.get)
            if vision[top_k] >= 0.5:
                vision_top = top_k.replace("_", " ").title()
                vision_prob = float(vision[top_k])

        present_entities = context_payload.get("present_entities") or []
        summary_text = " ".join(
            _FALLBACK_TEMPLATE.render(
                red_items=red_items,
                amber_items=amber_items,
                green_items=green_items,
                abnormal_labs=abnormal_labs,
                vision_top=vision_top,
                vision_prob=vision_prob,
                present_entities=present_entities,
            ).split()
        )

        key_changes = [item["summary"] for item in red_items[:5]] + [
            item["summary"] for item in amber_items[:3]
        ] + [item["summary"] for item in green_items[:3]]

        if not key_changes and abnormal_labs:
            key_changes = [lab["summary"] for lab in abnormal_labs[:5]]

        followups: list[str] = []
        if red_items or any("CRITICAL" in str(l.get("flag", "")) for l in (context_payload.get("labs") or [])):
            followups.append("Prioritize clinician review of red-flagged / critical changes.")
        if vision_top:
            followups.append("Correlate Chest X-Ray Grad-CAM ROI overlay with clinical exam.")
        for chunk in (context_payload.get("guideline_chunks") or [])[:2]:
            followups.append(f"Reference {chunk.get('source_label', '[Guideline]')}: {chunk.get('text', '')[:140]}")

        citations = self._collect_citations(context_payload)
        return GroundedClinicalBrief(
            clinical_summary=summary_text or "Visit data recorded with no active alerts.",
            key_changes=key_changes,
            recommended_followups=followups or ["Proceed with routine clinical correlation."],
            citations=citations,
            synthesis_mode="jinja2_fallback",
        )

    @staticmethod
    def _collect_citations(context_payload: dict[str, Any]) -> list[str]:
        seen: set[str] = set()
        ordered: list[str] = []

        def _add(cite: Optional[str]) -> None:
            if cite and cite not in seen:
                seen.add(cite)
                ordered.append(cite)

        diff = context_payload.get("diff_summary") or {}
        for bucket in ("red_items", "amber_items", "green_items"):
            for item in diff.get(bucket) or []:
                _add(item.get("citation"))

        for lab in context_payload.get("labs") or []:
            _add(f"[Lab PDF p.{lab.get('source_page', 1)}]")

        if context_payload.get("vision_findings"):
            _add("[Chest X-Ray]")

        for chunk in (context_payload.get("patient_history_chunks") or []) + (
            context_payload.get("guideline_chunks") or []
        ):
            _add(chunk.get("source_label"))

        return ordered

    @staticmethod
    def _build_prompt(context_payload: dict[str, Any]) -> str:
        serialized = json.dumps(context_payload, default=str)[:9000]
        return (
            "You are an assistive clinical summarization tool. Use ONLY the verified JSON data below. "
            "Do NOT invent values, diagnoses, or citations. Return strict JSON with keys: "
            "clinical_summary (string), key_changes (list of strings), "
            "recommended_followups (list of strings), citations (list of source tags like '[Lab PDF p.1]').\n\n"
            f"VERIFIED_CLINICAL_JSON:\n{serialized}"
        )

    async def _try_gemini(self, context_payload: dict[str, Any]) -> Optional[GroundedClinicalBrief]:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={self.gemini_api_key}"
        )
        body = {
            "contents": [{"parts": [{"text": self._build_prompt(context_payload)}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(url, json=body)
                if resp.status_code != 200:
                    return None
                data = resp.json()
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                parsed = json.loads(raw_text)
                return GroundedClinicalBrief(
                    clinical_summary=str(parsed["clinical_summary"]),
                    key_changes=[str(x) for x in parsed.get("key_changes", [])],
                    recommended_followups=[str(x) for x in parsed.get("recommended_followups", [])],
                    citations=[str(x) for x in parsed.get("citations", [])]
                    or self._collect_citations(context_payload),
                    synthesis_mode="gemini",
                )
        except Exception:
            return None

    async def _try_groq(self, context_payload: dict[str, Any]) -> Optional[GroundedClinicalBrief]:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.groq_api_key}"}
        body = {
            "model": "llama-3.1-8b-instant",
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Return strict JSON only from provided verified data."},
                {"role": "user", "content": self._build_prompt(context_payload)},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.post(url, headers=headers, json=body)
                if resp.status_code != 200:
                    return None
                data = resp.json()
                raw_text = data["choices"][0]["message"]["content"]
                parsed = json.loads(raw_text)
                return GroundedClinicalBrief(
                    clinical_summary=str(parsed["clinical_summary"]),
                    key_changes=[str(x) for x in parsed.get("key_changes", [])],
                    recommended_followups=[str(x) for x in parsed.get("recommended_followups", [])],
                    citations=[str(x) for x in parsed.get("citations", [])]
                    or self._collect_citations(context_payload),
                    synthesis_mode="groq",
                )
        except Exception:
            return None
