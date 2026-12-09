"""Case ingestion, status polling, 4-panel workspace retrieval, file serving, and sign-off."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_doctor
from app.core.storage import StorageAdapter, get_storage_adapter
from app.db.models import CaseRun, Doctor, LabObservationRecord, Patient
from app.db.session import get_db
from app.schemas.case import (
    AuditLogResponse,
    CaseDetailResponse,
    CaseStatusResponse,
    ClinicianSignOffRequest,
    LabObservationSnapshot,
    LabTrendPoint,
    LabTrendSeriesResponse,
)
from app.services.audit_service import AuditService
from app.services.orchestrator import CaseOrchestrator

router = APIRouter(prefix="/cases", tags=["Cases"])

_ALLOWED_XRAY_EXTS = {".png", ".jpg", ".jpeg", ".dcm", ".dicom"}
_ALLOWED_LAB_EXTS = {".pdf", ".png", ".jpg", ".jpeg"}
_MAX_XRAY_BYTES = 15 * 1024 * 1024
_MAX_LAB_BYTES = 20 * 1024 * 1024


def get_orchestrator() -> CaseOrchestrator:
    """FastAPI dependency returning CaseOrchestrator (overridable in tests)."""
    return CaseOrchestrator()


async def _get_owned_case(
    case_id: str,
    doctor_id: str,
    db: AsyncSession,
) -> CaseRun:
    result = await db.execute(
        select(CaseRun).where(
            CaseRun.id == case_id,
            CaseRun.doctor_id == doctor_id,
        )
    )
    case_run = result.scalar_one_or_none()
    if case_run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Case run not found.",
        )
    return case_run


def _media_type_for_key(key: str) -> str:
    ext = Path(key).suffix.lower()
    if ext == ".pdf":
        return "application/pdf"
    if ext in {".jpg", ".jpeg"}:
        return "image/jpeg"
    if ext in {".dcm", ".dicom"}:
        return "application/dicom"
    return "image/png"


@router.post(
    "",
    response_model=CaseStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def create_case_run(
    background_tasks: BackgroundTasks,
    patient_id: str = Form(...),
    clinical_notes: Optional[str] = Form(None),
    visit_date: Optional[datetime] = Form(None),
    sync: bool = Form(False),
    xray_file: Optional[UploadFile] = File(None),
    lab_pdf: Optional[UploadFile] = File(None),
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
    storage: StorageAdapter = Depends(get_storage_adapter),
    orchestrator: CaseOrchestrator = Depends(get_orchestrator),
) -> CaseStatusResponse:
    """Ingest multimodal visit artifacts, store raw files, and trigger AI orchestration."""
    pat_res = await db.execute(
        select(Patient).where(
            Patient.id == patient_id,
            Patient.doctor_id == current_doctor.id,
        )
    )
    patient = pat_res.scalar_one_or_none()
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )

    notes_clean = clinical_notes.strip() if clinical_notes and clinical_notes.strip() else None
    has_xray = xray_file is not None and bool(xray_file.filename)
    has_lab = lab_pdf is not None and bool(lab_pdf.filename)

    if not any((has_xray, has_lab, notes_clean)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one modality (xray_file, lab_pdf, or clinical_notes) is required.",
        )

    case_id = str(uuid.uuid4())
    xray_key: Optional[str] = None
    lab_key: Optional[str] = None

    if has_xray and xray_file is not None:
        ext = Path(xray_file.filename or "xray.png").suffix.lower() or ".png"
        if ext not in _ALLOWED_XRAY_EXTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported X-ray format '{ext}'. Allowed: {sorted(_ALLOWED_XRAY_EXTS)}",
            )
        xray_bytes = await xray_file.read()
        if not xray_bytes or len(xray_bytes) > _MAX_XRAY_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="X-ray file is empty or exceeds 15 MB limit.",
            )
        xray_key = storage.save_bytes(
            f"cases/{current_doctor.id}/{patient.id}/{case_id}/xray{ext}",
            xray_bytes,
        )

    if has_lab and lab_pdf is not None:
        ext = Path(lab_pdf.filename or "report.pdf").suffix.lower() or ".pdf"
        if ext not in _ALLOWED_LAB_EXTS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported lab file format '{ext}'. Allowed: {sorted(_ALLOWED_LAB_EXTS)}",
            )
        lab_bytes = await lab_pdf.read()
        if not lab_bytes or len(lab_bytes) > _MAX_LAB_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Lab report file is empty or exceeds 20 MB limit.",
            )
        lab_key = storage.save_bytes(
            f"cases/{current_doctor.id}/{patient.id}/{case_id}/lab_report{ext}",
            lab_bytes,
        )

    case_run = CaseRun(
        id=case_id,
        doctor_id=current_doctor.id,
        patient_id=patient.id,
        status="PROCESSING",
        visit_date=visit_date or datetime.now(timezone.utc),
        has_vision=bool(xray_key),
        has_labs=bool(lab_key),
        has_notes=bool(notes_clean),
        xray_storage_key=xray_key,
        lab_pdf_storage_key=lab_key,
        clinical_notes=notes_clean,
    )
    db.add(case_run)
    await db.commit()
    await db.refresh(case_run)

    if sync:
        await orchestrator.process_case_run(case_run.id)
        await db.refresh(case_run)
    else:
        background_tasks.add_task(orchestrator.process_case_run, case_run.id)

    return CaseStatusResponse.model_validate(case_run)


@router.get("", response_model=list[CaseStatusResponse])
async def list_cases(
    patient_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> list[CaseStatusResponse]:
    """List recent case runs owned by the authenticated doctor."""
    stmt = select(CaseRun).where(CaseRun.doctor_id == current_doctor.id)
    if patient_id:
        stmt = stmt.where(CaseRun.patient_id == patient_id)
    stmt = stmt.order_by(CaseRun.visit_date.desc()).limit(limit)
    res = await db.execute(stmt)
    return [CaseStatusResponse.model_validate(c) for c in res.scalars().all()]


@router.get("/patients/{patient_id}/trends", response_model=LabTrendSeriesResponse)
async def get_patient_lab_trends(
    patient_id: str,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> LabTrendSeriesResponse:
    """Return multi-visit biomarker progression time-series for Recharts."""
    pat_res = await db.execute(
        select(Patient).where(
            Patient.id == patient_id,
            Patient.doctor_id == current_doctor.id,
        )
    )
    if pat_res.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )

    stmt = (
        select(LabObservationRecord, CaseRun.visit_date)
        .join(CaseRun, LabObservationRecord.case_run_id == CaseRun.id)
        .where(
            LabObservationRecord.patient_id == patient_id,
            LabObservationRecord.doctor_id == current_doctor.id,
        )
        .order_by(CaseRun.visit_date.asc())
    )
    rows = (await db.execute(stmt)).all()
    series: dict[str, list[LabTrendPoint]] = {}
    for obs, v_date in rows:
        point = LabTrendPoint(
            case_id=obs.case_run_id,
            visit_date=v_date,
            observed_date=obs.observed_date,
            test_name=obs.test_name,
            display_name=obs.display_name,
            value=obs.value,
            unit=obs.unit,
            ref_low=obs.ref_low,
            ref_high=obs.ref_high,
            flag=obs.flag,
        )
        series.setdefault(obs.test_name, []).append(point)

    return LabTrendSeriesResponse(patient_id=patient_id, series=series)


@router.get("/{case_id}/status", response_model=CaseStatusResponse)
async def get_case_status(
    case_id: str,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> CaseStatusResponse:
    """Poll processing status for a case run."""
    case_run = await _get_owned_case(case_id, current_doctor.id, db)
    return CaseStatusResponse.model_validate(case_run)


@router.get("/{case_id}", response_model=CaseDetailResponse)
async def get_case_detail(
    case_id: str,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> CaseDetailResponse:
    """Return full 4-panel clinical review payload for CaseWorkspace."""
    case_run = await _get_owned_case(case_id, current_doctor.id, db)

    obs_res = await db.execute(
        select(LabObservationRecord).where(
            LabObservationRecord.case_run_id == case_run.id,
            LabObservationRecord.doctor_id == current_doctor.id,
        )
    )
    labs = [
        LabObservationSnapshot(
            test_name=r.test_name,
            display_name=r.display_name,
            value=r.value,
            unit=r.unit,
            ref_low=r.ref_low,
            ref_high=r.ref_high,
            flag=r.flag,
            observed_date=r.observed_date,
            source_page=r.source_page,
        )
        for r in obs_res.scalars().all()
    ]

    # Locate most recent prior X-ray for side-by-side XRayComparisonViewer
    prior_xray_url: Optional[str] = None
    prior_res = await db.execute(
        select(CaseRun)
        .where(
            CaseRun.patient_id == case_run.patient_id,
            CaseRun.doctor_id == current_doctor.id,
            CaseRun.id != case_run.id,
            CaseRun.visit_date < case_run.visit_date,
            CaseRun.xray_storage_key.is_not(None),
        )
        .order_by(CaseRun.visit_date.desc())
        .limit(1)
    )
    prior_with_cxr = prior_res.scalar_one_or_none()
    if prior_with_cxr is not None:
        prior_xray_url = f"/api/v1/cases/{prior_with_cxr.id}/files/xray"

    audits = await AuditService.list_for_case(db, case_run.id, current_doctor.id)

    return CaseDetailResponse(
        id=case_run.id,
        patient_id=case_run.patient_id,
        doctor_id=case_run.doctor_id,
        status=case_run.status,
        visit_date=case_run.visit_date,
        has_vision=case_run.has_vision,
        has_labs=case_run.has_labs,
        has_notes=case_run.has_notes,
        xray_url=f"/api/v1/cases/{case_run.id}/files/xray" if case_run.xray_storage_key else None,
        prior_xray_url=prior_xray_url,
        gradcam_url=(
            f"/api/v1/cases/{case_run.id}/files/gradcam" if case_run.gradcam_storage_key else None
        ),
        lab_pdf_url=(
            f"/api/v1/cases/{case_run.id}/files/lab_pdf" if case_run.lab_pdf_storage_key else None
        ),
        clinical_notes=case_run.clinical_notes,
        labs=labs,
        vision_findings=case_run.vision_findings,
        diff_summary=case_run.diff_summary,
        evidence_brief=case_run.evidence_brief,
        risk_score=case_run.risk_score,
        error_message=case_run.error_message,
        audit_logs=[AuditLogResponse.model_validate(a) for a in audits],
        created_at=case_run.created_at,
        updated_at=case_run.updated_at,
    )


@router.get("/{case_id}/files/{artifact}")
async def download_case_artifact(
    case_id: str,
    artifact: Literal["xray", "gradcam", "lab_pdf"],
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
    storage: StorageAdapter = Depends(get_storage_adapter),
) -> Response:
    """Stream tenant-verified raw X-ray, Grad-CAM heatmap PNG, or Lab PDF."""
    case_run = await _get_owned_case(case_id, current_doctor.id, db)
    key_map = {
        "xray": case_run.xray_storage_key,
        "gradcam": case_run.gradcam_storage_key,
        "lab_pdf": case_run.lab_pdf_storage_key,
    }
    key = key_map.get(artifact)
    if not key or not storage.exists(key):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Artifact '{artifact}' not found for this case.",
        )

    content = storage.read_bytes(key)
    return Response(content=content, media_type=_media_type_for_key(key))


@router.post("/{case_id}/signoff", response_model=AuditLogResponse, status_code=status.HTTP_201_CREATED)
async def sign_off_case(
    case_id: str,
    payload: ClinicianSignOffRequest,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> AuditLogResponse:
    """Record clinician Approve / Edit / Flag decision into immutable audit_logs."""
    entry = await AuditService.record_signoff(
        db=db,
        case_run_id=case_id,
        doctor_id=current_doctor.id,
        action=payload.action,
        clinician_notes=payload.clinician_notes,
        edited_payload=payload.edited_payload,
    )
    return AuditLogResponse.model_validate(entry)
