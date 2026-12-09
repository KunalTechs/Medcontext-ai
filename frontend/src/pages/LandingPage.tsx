import { Link } from "react-router-dom";
import { Activity, BarChart3, FileSearch, ShieldCheck, Sparkles } from "lucide-react";
import { ClinicalDisclaimerBanner } from "../components/common/ClinicalDisclaimerBanner";

export function LandingPage() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-50 to-sky-50/40">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2 text-lg font-bold text-slate-900">
          <Activity className="h-6 w-6 text-sky-700" />
          <span>MedContext AI</span>
        </div>
        <div className="flex items-center gap-3 text-sm">
          <Link to="/metrics" className="font-medium text-slate-700 hover:text-sky-700">
            Ablation Metrics
          </Link>
          <Link
            to="/auth"
            className="rounded-lg bg-sky-700 px-4 py-2 font-semibold text-white hover:bg-sky-800"
          >
            Clinician Sign In
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-12">
        <ClinicalDisclaimerBanner />

        <div className="mt-10 max-w-3xl">
          <span className="inline-block rounded-full bg-sky-100 px-3 py-1 text-xs font-semibold text-sky-800">
            Multimodal OPD Decision Support · Zero-Cost Open Architecture
          </span>
          <h1 className="mt-4 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Longitudinal Labs, Chest X-Ray Cues & Grounded Clinical Briefs
          </h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600">
            MedContext AI parses digital and scanned lab PDFs deterministically, overlays Chest
            X-Ray Grad-CAM regions of interest, retrieves patient-isolated visit history, and
            surfaces Red / Amber / Green changes since the patient&apos;s last appointment.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to="/auth"
              className="rounded-xl bg-sky-700 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-sky-800"
            >
              Launch Doctor Workspace
            </Link>
            <Link
              to="/metrics"
              className="rounded-xl border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              View Evaluation & Ablations
            </Link>
          </div>
        </div>

        <div className="mt-14 grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-4">
          {[
            {
              icon: FileSearch,
              title: "Deterministic Lab Flagging",
              desc: "PyMuPDF + RapidOCR table parsing with Indian unit conversion and zero LLM math.",
            },
            {
              icon: Sparkles,
              title: "Red / Amber / Green Diffs",
              desc: "Instant visit-to-visit biomarker & X-ray delta classification for rapid OPD review.",
            },
            {
              icon: ShieldCheck,
              title: "Multi-Doctor Isolation",
              desc: "Strict doctor_id isolation in PostgreSQL & Qdrant plus immutable clinician sign-off logs.",
            },
            {
              icon: BarChart3,
              title: "Missing-Modality Resilient",
              desc: "Gated Fusion operates cleanly even when X-rays or clinical notes are absent.",
            },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs"
              >
                <Icon className="h-5 w-5 text-sky-700" />
                <h3 className="mt-3 text-sm font-semibold text-slate-900">{f.title}</h3>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </main>
    </div>
  );
}
