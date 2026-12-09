import { useEffect, useState } from "react";
import { Eye, Layers } from "lucide-react";
import { fetchProtectedBlobUrl } from "../../api/client";

interface XRayComparisonViewerProps {
  xrayUrl: string | null;
  priorXrayUrl: string | null;
  gradcamUrl: string | null;
  visionFindings: {
    findings?: Record<string, number>;
    top_finding?: string;
    top_probability?: number;
    quality_warnings?: string[];
    model_mode?: string;
  } | null;
}

export function XRayComparisonViewer({
  xrayUrl,
  priorXrayUrl,
  gradcamUrl,
  visionFindings,
}: XRayComparisonViewerProps) {
  const [overlayOpacity, setOverlayOpacity] = useState(0.55);
  const [currentSrc, setCurrentSrc] = useState<string | null>(null);
  const [priorSrc, setPriorSrc] = useState<string | null>(null);
  const [gradcamSrc, setGradcamSrc] = useState<string | null>(null);

  useEffect(() => {
    const urls: string[] = [];
    let cancelled = false;

    async function loadImages() {
      setCurrentSrc(null);
      setPriorSrc(null);
      setGradcamSrc(null);

      if (xrayUrl) {
        try {
          const u = await fetchProtectedBlobUrl(xrayUrl);
          if (!cancelled) {
            urls.push(u);
            setCurrentSrc(u);
          }
        } catch {
          // Handled via empty state
        }
      }
      if (priorXrayUrl) {
        try {
          const u = await fetchProtectedBlobUrl(priorXrayUrl);
          if (!cancelled) {
            urls.push(u);
            setPriorSrc(u);
          }
        } catch {
          // Optional prior
        }
      }
      if (gradcamUrl) {
        try {
          const u = await fetchProtectedBlobUrl(gradcamUrl);
          if (!cancelled) {
            urls.push(u);
            setGradcamSrc(u);
          }
        } catch {
          // Optional overlay
        }
      }
    }

    loadImages();
    return () => {
      cancelled = true;
      urls.forEach((u) => URL.revokeObjectURL(u));
    };
  }, [xrayUrl, priorXrayUrl, gradcamUrl]);

  const sortedFindings = Object.entries(visionFindings?.findings || {}).sort(
    (a, b) => b[1] - a[1]
  );

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Eye className="h-4 w-4 text-sky-700" />
          <h3 className="text-sm font-semibold text-slate-900">
            Chest X-Ray & Grad-CAM ROI Viewer
          </h3>
        </div>
        {visionFindings?.model_mode && (
          <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
            Vision mode: {visionFindings.model_mode}
          </span>
        )}
      </div>

      {!xrayUrl ? (
        <div className="flex h-48 items-center justify-center rounded-lg border border-dashed border-slate-300 bg-slate-50 text-xs text-slate-500">
          No Chest X-Ray uploaded for this visit (gracefully skipped by Gated Fusion).
        </div>
      ) : (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {/* Prior X-Ray */}
            <div className="rounded-lg border border-slate-200 bg-slate-950 p-2">
              <div className="mb-1 text-[11px] font-medium text-slate-300">Prior Visit X-Ray</div>
              <div className="flex h-52 items-center justify-center overflow-hidden rounded">
                {priorSrc ? (
                  <img
                    src={priorSrc}
                    alt="Prior chest radiograph"
                    className="h-full w-full object-contain"
                  />
                ) : (
                  <span className="text-xs text-slate-500">No prior radiograph on record</span>
                )}
              </div>
            </div>

            {/* Current X-Ray + Grad-CAM Slider Overlay */}
            <div className="rounded-lg border border-slate-200 bg-slate-950 p-2">
              <div className="mb-1 flex items-center justify-between text-[11px] font-medium text-slate-300">
                <span>Current X-Ray + Grad-CAM</span>
                <span>{Math.round(overlayOpacity * 100)}% heatmap</span>
              </div>
              <div className="relative flex h-52 items-center justify-center overflow-hidden rounded">
                {currentSrc ? (
                  <>
                    <img
                      src={currentSrc}
                      alt="Current chest radiograph"
                      className="h-full w-full object-contain"
                    />
                    {gradcamSrc && (
                      <img
                        src={gradcamSrc}
                        alt="Grad-CAM ROI overlay"
                        style={{ opacity: overlayOpacity }}
                        className="pointer-events-none absolute inset-0 h-full w-full object-contain transition-opacity"
                      />
                    )}
                  </>
                ) : (
                  <span className="text-xs text-slate-400">Loading radiograph...</span>
                )}
              </div>
            </div>
          </div>

          {gradcamSrc && (
            <div className="flex items-center gap-3 rounded-lg bg-slate-50 px-3 py-2">
              <Layers className="h-4 w-4 text-slate-600" />
              <label className="text-xs font-medium text-slate-700" htmlFor="gradcam-slider">
                Grad-CAM Overlay Opacity
              </label>
              <input
                id="gradcam-slider"
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={overlayOpacity}
                onChange={(e) => setOverlayOpacity(parseFloat(e.target.value))}
                className="flex-1 accent-sky-600"
              />
            </div>
          )}

          {sortedFindings.length > 0 && (
            <div className="space-y-1.5">
              <div className="text-xs font-semibold text-slate-700">
                Pathology ROI Cue Scores (Non-Diagnostic)
              </div>
              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {sortedFindings.map(([label, prob]) => (
                  <div key={label} className="rounded bg-slate-50 px-2.5 py-1.5 text-xs">
                    <div className="flex justify-between font-medium text-slate-800">
                      <span className="capitalize">{label.replace(/_/g, " ")}</span>
                      <span>{(prob * 100).toFixed(1)}%</span>
                    </div>
                    <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className={`h-full rounded-full ${
                          prob >= 0.5 ? "bg-rose-500" : "bg-sky-500"
                        }`}
                        style={{ width: `${Math.min(100, prob * 100)}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
