import { FlaskConical } from "lucide-react";
import type { LabObservationSnapshot } from "../../types/clinical";
import { CitationBadge } from "../common/CitationBadge";

interface AbnormalLabTableProps {
  labs: LabObservationSnapshot[];
  onCitationClick?: (citation: string) => void;
}

function flagBadgeStyle(flag: string): string {
  switch (flag.toUpperCase()) {
    case "CRITICAL_HIGH":
    case "CRITICAL_LOW":
      return "bg-rose-600 text-white font-bold";
    case "HIGH":
    case "LOW":
      return "bg-amber-100 text-amber-900 font-semibold border border-amber-300";
    case "NORMAL":
      return "bg-emerald-50 text-emerald-800 border border-emerald-200";
    default:
      return "bg-slate-100 text-slate-700";
  }
}

export function AbnormalLabTable({ labs, onCitationClick }: AbnormalLabTableProps) {
  const sorted = [...labs].sort((a, b) => {
    const score = (f: string) =>
      f.startsWith("CRITICAL") ? 0 : f === "HIGH" || f === "LOW" ? 1 : 2;
    return score(a.flag.toUpperCase()) - score(b.flag.toUpperCase());
  });

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <FlaskConical className="h-4 w-4 text-sky-700" />
          <h3 className="text-sm font-semibold text-slate-900">
            Normalized Lab Observations ({labs.length})
          </h3>
        </div>
        <span className="text-[11px] text-slate-500">Deterministic Rule Engine</span>
      </div>

      {labs.length === 0 ? (
        <p className="py-6 text-center text-xs text-slate-500">
          No lab report extracted for this visit.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-3 font-medium">Biomarker</th>
                <th className="py-2 pr-3 font-medium">Value</th>
                <th className="py-2 pr-3 font-medium">Reference</th>
                <th className="py-2 pr-3 font-medium">Flag</th>
                <th className="py-2 font-medium">Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sorted.map((obs) => {
                const cite = `[Lab PDF p.${obs.source_page || 1}]`;
                const refText =
                  obs.ref_low != null && obs.ref_high != null
                    ? `${obs.ref_low} – ${obs.ref_high}`
                    : obs.ref_high != null
                    ? `< ${obs.ref_high}`
                    : "—";
                return (
                  <tr key={`${obs.test_name}-${obs.source_page}`} className="hover:bg-slate-50">
                    <td className="py-2 pr-3 font-medium text-slate-900">{obs.display_name}</td>
                    <td className="py-2 pr-3 font-semibold text-slate-800">
                      {obs.value} <span className="font-normal text-slate-500">{obs.unit}</span>
                    </td>
                    <td className="py-2 pr-3 text-slate-600">{refText}</td>
                    <td className="py-2 pr-3">
                      <span
                        className={`inline-block rounded px-2 py-0.5 text-[10px] ${flagBadgeStyle(
                          obs.flag
                        )}`}
                      >
                        {obs.flag}
                      </span>
                    </td>
                    <td className="py-2">
                      <CitationBadge label={cite} onClick={() => onCitationClick?.(cite)} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
