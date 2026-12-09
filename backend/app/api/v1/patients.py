"""Doctor-isolated patient CRUD and longitudinal history endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_doctor
from app.db.models import CaseRun, Doctor, Patient
from app.db.session import get_db
from app.schemas.patient import (
    CaseRunSummary,
    PatientCreate,
    PatientHistoryResponse,
    PatientResponse,
    PatientUpdate,
)

router = APIRouter(prefix="/patients", tags=["Patients"])


async def _get_owned_patient(
    patient_id: str,
    doctor_id: str,
    db: AsyncSession,
) -> Patient:
    """Fetch a patient only if owned by the authenticated doctor_id."""
    result = await db.execute(
        select(Patient).where(
            Patient.id == patient_id,
            Patient.doctor_id == doctor_id,
        )
    )
    patient = result.scalar_one_or_none()
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found.",
        )
    return patient


@router.post(
    "",
    response_model=PatientResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_patient(
    payload: PatientCreate,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> PatientResponse:
    """Create a new patient record scoped strictly to current_doctor.id."""
    patient = Patient(
        doctor_id=current_doctor.id,
        full_name=payload.full_name.strip(),
        mrn=payload.mrn.strip() if payload.mrn else None,
        age=payload.age,
        sex=payload.sex,
        phone=payload.phone.strip() if payload.phone else None,
        clinical_summary_notes=payload.clinical_summary_notes,
    )
    db.add(patient)
    await db.commit()
    await db.refresh(patient)
    return PatientResponse.model_validate(patient)


@router.get("", response_model=list[PatientResponse])
async def list_patients(
    search: Optional[str] = Query(None, max_length=120),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> list[PatientResponse]:
    """List patients owned by the authenticated doctor with optional name/MRN search."""
    stmt = select(Patient).where(Patient.doctor_id == current_doctor.id)
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Patient.full_name.ilike(pattern),
                Patient.mrn.ilike(pattern),
            )
        )
    stmt = stmt.order_by(Patient.updated_at.desc()).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return [PatientResponse.model_validate(p) for p in result.scalars().all()]


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
    patient_id: str,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> PatientResponse:
    """Retrieve a single patient owned by the authenticated doctor."""
    patient = await _get_owned_patient(patient_id, current_doctor.id, db)
    return PatientResponse.model_validate(patient)


@router.patch("/{patient_id}", response_model=PatientResponse)
async def update_patient(
    patient_id: str,
    payload: PatientUpdate,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> PatientResponse:
    """Update demographic/clinical notes for an owned patient."""
    patient = await _get_owned_patient(patient_id, current_doctor.id, db)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if isinstance(value, str) and field in {"full_name", "mrn", "phone"}:
            value = value.strip()
        setattr(patient, field, value)

    await db.commit()
    await db.refresh(patient)
    return PatientResponse.model_validate(patient)


@router.delete("/{patient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(
    patient_id: str,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete an owned patient and cascade their visit records."""
    patient = await _get_owned_patient(patient_id, current_doctor.id, db)
    await db.delete(patient)
    await db.commit()


@router.get("/{patient_id}/history", response_model=PatientHistoryResponse)
async def get_patient_history(
    patient_id: str,
    current_doctor: Doctor = Depends(get_current_doctor),
    db: AsyncSession = Depends(get_db),
) -> PatientHistoryResponse:
    """Return patient details along with chronological visit summaries."""
    patient = await _get_owned_patient(patient_id, current_doctor.id, db)
    runs_result = await db.execute(
        select(CaseRun)
        .where(
            CaseRun.patient_id == patient.id,
            CaseRun.doctor_id == current_doctor.id,
        )
        .order_by(CaseRun.visit_date.desc())
    )
    visits = [
        CaseRunSummary(
            id=run.id,
            status=run.status,
            visit_date=run.visit_date,
            has_vision=run.has_vision,
            has_labs=run.has_labs,
            has_notes=run.has_notes,
            risk_score=run.risk_score,
            diff_counts=(run.diff_summary or {}).get("counts") if run.diff_summary else None,
        )
        for run in runs_result.scalars().all()
    ]
    return PatientHistoryResponse(
        patient=PatientResponse.model_validate(patient),
        visits=visits,
    )
