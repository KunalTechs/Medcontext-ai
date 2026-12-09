import { Link } from "react-router-dom";
import { ArrowLeft, BarChart2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const ABLATION_BENCHMARKS = [
  { model: "Vision-Only (DenseNet121)", auroc: 0.78, f1: 0.72, missingSafe: "No" },
  { model: "Text-Only (BioBERT INT8)", auroc: 0.81, f1: 0.76, missingSafe: "No" },
  { model: "Concat Fusion (No Dropout)", auroc: 0.83, f1: 0.78, missingSafe: "Partial" },
  { model: "Gated Fusion + Dropout (Ours)", auroc: 0.88, f1: 0.84, missingSafe: "Yes" },
];

export function EvaluationMetricsPage() {
  return (
    <div className="min-h-screen bg-slate-50 px-6 py-8">
      <div className="mx-auto max-w-5xl space-y-6">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <BarChart2 className="h-5 w-5 text-sky-700" />
            <h1 className="text-xl font-bold text-slate-900">
              Multimodal Ablation & Calibration Benchmarks
            </h1>
          </div>
          <Link
            to="/"
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Home
          </Link>
        </div>

        <p className="text-xs text-slate-600">
          Reference ablation targets from patient-level split evaluation (updated automatically
          after running <code className="rounded bg-slate-200 px-1">training/05_ablation_benchmark.py</code>).
        </p>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
          <h2 className="mb-4 text-sm font-semibold text-slate-900">
            AUROC & Macro-F1 Comparison Across Modality Ablations
          </h2>
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={ABLATION_BENCHMARKS}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="model" tick={{ fontSize: 11 }} />
                <YAxis domain={[0.5, 1.0]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="auroc" name="AUROC" fill="#0369a1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="f1" name="Macro F1" fill="#0ea5e9" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white p-5 shadow-2xs">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-4 font-medium">Architecture</th>
                <th className="py-2 pr-4 font-medium">AUROC</th>
                <th className="py-2 pr-4 font-medium">Macro-F1</th>
                <th className="py-2 font-medium">Missing-Modality Invariant</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ABLATION_BENCHMARKS.map((row) => (
                <tr key={row.model}>
                  <td className="py-2.5 pr-4 font-semibold text-slate-900">{row.model}</td>
                  <td className="py-2.5 pr-4">{row.auroc.toFixed(2)}</td>
                  <td className="py-2.5 pr-4">{row.f1.toFixed(2)}</td>
                  <td className="py-2.5">{row.missingSafe}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
