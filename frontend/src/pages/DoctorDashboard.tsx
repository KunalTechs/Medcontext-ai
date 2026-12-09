import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity, LogOut, Plus, Search, UserPlus } from "lucide-react";
import { listCases } from "../api/cases";
import { createPatient, listPatients } from "../api/patients";
import { ClinicalDisclaimerBanner } from "../components/common/ClinicalDisclaimerBanner";
import { CaseUploadModal } from "../components/upload/CaseUploadModal";
import { DeptSimulatorTab } from "../components/upload/DeptSimulatorTab";
import { useAuth } from "../context/AuthContext";
import type { CaseStatusResponse, Patient, Sex } from "../types/clinical";

export function DoctorDashboard() {
  const { doctor, logout } = useAuth();
  const navigate = useNavigate();

  const [patients, setPatients] = useState<Patient[]>([]);
  const [cases, setCases] = useState<CaseStatusResponse[]>([]);
  const [search, setSearch] = useState("");
  const [uploadOpen, setUploadOpen] = useState(false);

  // Quick patient creation state
  const [newName, setNewName] = useState("");
  const [newMrn, setNewMrn] = useState("");
  const [newAge, setNewAge] = useState("");
  const [newSex, setNewSex] = useState<Sex>("unknown");
  const [creatingPatient, setCreatingPatient] = useState(false);

  const loadData = async (q?: string) => {
    const [patList, caseList] = await Promise.all([listPatients(q), listCases()]);
    setPatients(patList);
    setCases(caseList);
  };

  useEffect(() => {
    loadData().catch(() => undefined);
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    loadData(search).catch(() => undefined);
  };

  const handleCreatePatient = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setCreatingPatient(true);
    try {
      await createPatient({
        full_name: newName.trim(),
        mrn: newMrn.trim() || undefined,
        age: newAge ? parseInt(newAge, 10) : undefined,
        sex: newSex,
      });
      setNewName("");
      setNewMrn("");
      setNewAge("");
      await loadData(search);
    } finally {
      setCreatingPatient(false);
    }
  };

  const patientNameMap = Object.fromEntries(patients.map((p) => [p.id, p.full_name]));

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-4">
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <Activity className="h-5 w-5 text-sky-700" />
            <span>MedContext AI</span>
            <span className="rounded bg-sky-50 px-2 py-0.5 text-xs font-medium text-sky-800">
              {doctor?.full_name} ({doctor?.account_tier})
            </span>
          </div>

          <div className="flex items-center gap-3 text-xs">
            <Link to="/metrics" className="font-medium text-slate-600 hover:text-sky-700">
              Ablation Metrics
            </Link>
            <button
              type="button"
              onClick={() => setUploadOpen(true)}
              disabled={patients.length === 0}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-700 px-3.5 py-2 font-semibold text-white hover:bg-sky-800 disabled:opacity-50"
            >
              <Plus className="h-3.5 w-3.5" />
              New Case Upload
            </button>
            <button
              type="button"
              onClick={logout}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-2 font-medium text-slate-700 hover:bg-slate-50"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 px-6 py-6">
        <ClinicalDisclaimerBanner />

        <DeptSimulatorTab onCaseCreated={(caseId) => navigate(`/cases/${caseId}`)} />

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Patient Queue */}
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs lg:col-span-1">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">
              My Patients ({patients.length})
            </h2>

            <form onSubmit={handleSearch} className="mb-3 flex gap-2 text-xs">
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search name or MRN..."
                className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <button
                type="submit"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-slate-700 hover:bg-slate-50"
              >
                <Search className="h-3.5 w-3.5" />
              </button>
            </form>

            <form
              onSubmit={handleCreatePatient}
              className="mb-4 space-y-2 rounded-lg bg-slate-50 p-3 text-xs"
            >
              <div className="flex items-center gap-1.5 font-semibold text-slate-700">
                <UserPlus className="h-3.5 w-3.5" />
                <span>Quick Add Patient</span>
              </div>
              <input
                type="text"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="Full name"
                required
                className="w-full rounded border border-slate-300 bg-white px-2.5 py-1.5"
              />
              <div className="flex gap-1.5">
                <input
                  type="text"
                  value={newMrn}
                  onChange={(e) => setNewMrn(e.target.value)}
                  placeholder="MRN"
                  className="w-24 rounded border border-slate-300 bg-white px-2 py-1.5"
                />
                <input
                  type="number"
                  value={newAge}
                  onChange={(e) => setNewAge(e.target.value)}
                  placeholder="Age"
                  className="w-16 rounded border border-slate-300 bg-white px-2 py-1.5"
                />
                <select
                  value={newSex}
                  onChange={(e) => setNewSex(e.target.value as Sex)}
                  className="flex-1 rounded border border-slate-300 bg-white px-2 py-1.5"
                >
                  <option value="unknown">Sex</option>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                </select>
              </div>
              <button
                type="submit"
                disabled={creatingPatient}
                className="w-full rounded bg-slate-900 py-1.5 font-semibold text-white hover:bg-slate-800"
              >
                Add Patient
              </button>
            </form>

            <ul className="max-h-72 space-y-1.5 overflow-y-auto text-xs">
              {patients.map((p) => (
                <li
                  key={p.id}
                  className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 hover:bg-slate-50"
                >
                  <div>
                    <div className="font-semibold text-slate-900">{p.full_name}</div>
                    <div className="text-[11px] text-slate-500">
                      {p.mrn || "No MRN"} · {p.age ? `${p.age}y` : "Age —"} · {p.sex}
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </section>

          {/* Recent Case Runs */}
          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs lg:col-span-2">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">
              Recent Multimodal Case Runs ({cases.length})
            </h2>

            {cases.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-300 py-12 text-center text-xs text-slate-500">
                No case runs yet. Use the Hospital Simulator above or click &ldquo;New Case Upload&rdquo;.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500">
                      <th className="py-2 pr-3 font-medium">Patient</th>
                      <th className="py-2 pr-3 font-medium">Visit Date</th>
                      <th className="py-2 pr-3 font-medium">Modalities</th>
                      <th className="py-2 pr-3 font-medium">Risk</th>
                      <th className="py-2 pr-3 font-medium">Status</th>
                      <th className="py-2 font-medium">Workspace</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {cases.map((c) => (
                      <tr key={c.id} className="hover:bg-slate-50">
                        <td className="py-2.5 pr-3 font-semibold text-slate-900">
                          {patientNameMap[c.patient_id] || c.patient_id.slice(0, 8)}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-600">
                          {new Date(c.visit_date).toLocaleString()}
                        </td>
                        <td className="py-2.5 pr-3">
                          <div className="flex gap-1 text-[10px]">
                            {c.has_labs && (
                              <span className="rounded bg-sky-100 px-1.5 py-0.5 text-sky-800">
                                Labs
                              </span>
                            )}
                            {c.has_vision && (
                              <span className="rounded bg-purple-100 px-1.5 py-0.5 text-purple-800">
                                CXR
                              </span>
                            )}
                            {c.has_notes && (
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700">
                                Notes
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="py-2.5 pr-3 font-semibold text-slate-800">
                          {c.risk_score != null ? `${(c.risk_score * 100).toFixed(0)}%` : "—"}
                        </td>
                        <td className="py-2.5 pr-3">
                          <span className="rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800">
                            {c.status}
                          </span>
                        </td>
                        <td className="py-2.5">
                          <Link
                            to={`/cases/${c.id}`}
                            className="font-semibold text-sky-700 hover:underline"
                          >
                            Open Review →
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      </main>

      <CaseUploadModal
        open={uploadOpen}
        patients={patients}
        onClose={() => setUploadOpen(false)}
        onCompleted={(caseId) => {
          setUploadOpen(false);
          navigate(`/cases/${caseId}`);
        }}
      />
    </div>
  );
}
