import { LoaderCircle, LockKeyhole, Pause, Play, ShieldCheck } from "lucide-react";

export default function PipelineToggle({
  isRunning,
  isBusy,
  disabled,
  elapsed,
  episodeCount,
  isOtherRunning,
  onToggle,
}) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card sm:p-6">
      <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-base font-extrabold text-slate-900">
              On-device capture pipeline
            </h2>
            {isRunning && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2.5 py-1 text-[10px] font-bold text-emerald-700">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-500" />
                Pipeline running
              </span>
            )}
          </div>
          <p className="mt-1.5 max-w-xl text-xs leading-relaxed text-slate-500">
            Start a real capture session. Screenshots are processed locally and
            deleted immediately after extraction.
          </p>
          {isRunning && (
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="rounded-lg bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700">
                Elapsed <span className="ml-1 text-indigo-700">{elapsed}</span>
              </span>
              <span className="rounded-lg bg-slate-50 px-3 py-2 text-xs font-bold text-slate-700">
                Live episodes{" "}
                <span className="ml-1 text-indigo-700">{episodeCount}</span>
              </span>
            </div>
          )}
          {isOtherRunning && (
            <p className="mt-3 text-xs font-semibold text-amber-700">
              Another profile has an active session. Switch to that profile to
              stop it.
            </p>
          )}
          <p className="mt-4 inline-flex items-center gap-1.5 text-[11px] font-semibold text-emerald-700">
            <ShieldCheck size={14} />
            Raw screenshots are deleted immediately after extraction
          </p>
        </div>
        <button
          type="button"
          disabled={disabled || isBusy}
          onClick={onToggle}
          className={`inline-flex min-h-12 shrink-0 items-center justify-center gap-2 rounded-xl px-5 text-sm font-bold text-white shadow-sm transition focus:outline-none focus:ring-4 disabled:cursor-not-allowed disabled:opacity-50 ${
            isRunning
              ? "bg-rose-600 hover:bg-rose-700 focus:ring-rose-100"
              : "bg-indigo-600 hover:bg-indigo-700 focus:ring-indigo-100"
          }`}
        >
          {isBusy ? (
            <LoaderCircle size={17} className="animate-spin" />
          ) : isOtherRunning ? (
            <LockKeyhole size={17} />
          ) : isRunning ? (
            <Pause size={16} />
          ) : (
            <Play size={16} />
          )}
          {isBusy
            ? "Please wait..."
            : isRunning
              ? "Stop capture"
              : isOtherRunning
                ? "Capture in use"
                : "Start capture"}
        </button>
      </div>
    </section>
  );
}
