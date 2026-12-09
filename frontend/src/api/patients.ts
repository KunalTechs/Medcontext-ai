import { apiRequest } from "./client";
import type { Patient, PatientCreate, PatientHistoryResponse } from "../types/clinical";

export async function listPatients(search?: string): Promise<Patient[]> {
  const q = search?.trim() ? `?search=${encodeURIComponent(search.trim())}` : "";
  return apiRequest<Patient[]>(`/api/v1/patients${q}`);
}

export async function createPatient(payload: PatientCreate): Promise<Patient> {
  return apiRequest<Patient>("/api/v1/patients", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getPatientHistory(patientId: string): Promise<PatientHistoryResponse> {
  return apiRequest<PatientHistoryResponse>(`/api/v1/patients/${patientId}/history`);
}
