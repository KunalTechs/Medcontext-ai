import { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { LabTrendPoint } from "../../types/clinical";

interface LabTrendChartProps {
  series: Record<string, LabTrendPoint[]>;
}

export function LabTrendChart({ series }: LabTrendChartProps) {
  const keys = Object.keys(series);
  const [selectedTest, setSelectedTest] = useState<string>(keys[0] || "");

  useEffect(() => {
    if (keys.length > 0 && !keys.includes(selectedTest)) {
      setSelectedTest(keys[0]);
    }
  }, [keys, selectedTest]);

  if (keys.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-4 text-xs text-slate-500 shadow-2xs">
        No longitudinal biomarker trend points recorded yet.
      </div>
    );
  }

  const points = (series[selectedTest] || []).map((pt) => ({
    ...pt,
    label: new Date(pt.visit_date).toLocaleDateString(),
  }));
  const first = points[0];

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-sky-700" />
          <h3 className="text-sm font-semibold text-slate-900">
            Multi-Visit Biomarker Progression
          </h3>
        </div>
        {first && (
          <span className="text-xs text-slate-500">
            Unit: {first.unit || "—"}
          </span>
        )}
      </div>

      <div className="mb-3 flex flex-wrap gap-1.5">
        {keys.map((key) => {
          const active = key === selectedTest;
          return (
            <button
              key={key}
              type="button"
              onClick={() => setSelectedTest(key)}
              className={`rounded-full px-2.5 py-1 text-xs font-medium transition ${
                active
                  ? "bg-sky-700 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {series[key][0]?.display_name || key}
            </button>
          );
        })}
      </div>

      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis dataKey="label" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} domain={["auto", "auto"]} />
            <Tooltip />
            {first?.ref_high != null && (
              <ReferenceLine
                y={first.ref_high}
                stroke="#ef4444"
                strokeDasharray="4 4"
                label={{ value: `Upper ${first.ref_high}`, position: "right", fontSize: 10 }}
              />
            )}
            {first?.ref_low != null && (
              <ReferenceLine
                y={first.ref_low}
                stroke="#0ea5e9"
                strokeDasharray="4 4"
                label={{ value: `Lower ${first.ref_low}`, position: "right", fontSize: 10 }}
              />
            )}
            <Line
              type="monotone"
              dataKey="value"
              stroke="#0369a1"
              strokeWidth={2.5}
              dot={{ r: 4 }}
              activeDot={{ r: 6 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
