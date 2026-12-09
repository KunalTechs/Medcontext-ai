import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import type { DiffItem, LongitudinalDiffSummary } from "../../types/clinical";
import { CitationBadge } from "../common/CitationBadge";

interface HighlightedDiffBannerProps {
  diff: LongitudinalDiffSummary | null;
  onCitationClick?: (citation: string) => void;
}

function DiffColumn({
  title,
  items,
  tone,
  emptyText,
  onCitationClick,
}: {
  title: string;
  items: DiffItem[];
  tone: "red" | "amber" | "green";
  emptyText: string;
  onCitationClick?: (citation: string) => void;
}) {
  const styles = {
    red: {
      wrap: "border-rose-200 bg-rose-50/70",
      header: "text-rose-900",
      badge: "bg-rose-600 text-white",
      Icon: AlertTriangle,
    },
    amber: {
      wrap: "border-amber-200 bg-amber-50/70",
      header: "text-amber-900",
      badge: "bg-amber-600 text-white",
      Icon: Clock,
    },
    green: {
      wrap: "border-emerald-200 bg-emerald-50/70",
      header: "text-emerald-900",
      badge: "bg-emerald-600 text-white",
      Icon: CheckCircle2,
    },
  }[tone];

  const Icon = styles.Icon;

  return (
    <div className={`rounded-xl border p-4 ${styles.wrap}`}>
      <div className="mb-3 flex items-center justify-between">
        <div className={`flex items-center gap-2 text-sm font-semibold ${styles.header}`}>
          <Icon className="h-4 w-4" />
          <span>{title}</span>
        </div>
        <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${styles.badge}`}>
          {items.length}
        </span>
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-slate-500">{emptyText}</p>
      ) : (
        <ul className="space-y-2">
          {items.map((item) => (
            <li
              key={`${item.modality}-${item.key}`}
              className="rounded-lg border border-white/80 bg-white/90 p-2.5 text-xs shadow-2xs"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="font-semibold text-slate-900">{item.display_name}</span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                  {item.status.replace("_", " ")}
                </span>
              </div>
              <p className="mt-1 text-slate-700">{item.summary}</p>
              <div className="mt-1.5">
                <CitationBadge
                  label={item.citation}
                  onClick={() => onCitationClick?.(item.citation)}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function HighlightedDiffBanner({ diff, onCitationClick }: HighlightedDiffBannerProps) {
  if (!diff) {
    return null;
  }

  return (
    <section className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700">
          Longitudinal Visit Delta{" "}
          {diff.has_prior_visit && diff.prior_visit_date
            ? `(vs. ${new Date(diff.prior_visit_date).toLocaleDateString()})`
            : "(Baseline Visit)"}
        </h2>
        <span className="text-xs text-slate-500">
          {diff.counts.total_evaluated} biomarkers & imaging cues evaluated
        </span>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <DiffColumn
          title="Worsened / New Abnormal"
          items={diff.red_items}
          tone="red"
          emptyText="No worsened or new abnormal findings."
          onCitationClick={onCitationClick}
        />
        <DiffColumn
          title="Persistent Abnormal"
          items={diff.amber_items}
          tone="amber"
          emptyText="No persistent abnormal findings."
          onCitationClick={onCitationClick}
        />
        <DiffColumn
          title="Improved / Resolved"
          items={diff.green_items}
          tone="green"
          emptyText="No improved or resolved findings vs prior."
          onCitationClick={onCitationClick}
        />
      </div>
    </section>
  );
}
