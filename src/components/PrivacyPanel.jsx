import { LockKeyhole, ShieldCheck } from "lucide-react";

export default function PrivacyPanel({ episodes = [] }) {
  const storedCount = episodes.filter((item) => item.status === "stored").length;
  const discardedCount = episodes.length - storedCount;
  const total = episodes.length || 1;
  const storedPercent = (storedCount / total) * 100;
  const discardedPercent = (discardedCount / total) * 100;

  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-card">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-sm font-extrabold text-slate-900">
            Privacy transparency
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            See what stays local—and what does not
          </p>
        </div>
        <span className="rounded-lg bg-emerald-50 p-2 text-emerald-700">
          <LockKeyhole size={17} />
        </span>
      </div>

      <div className="px-5 pb-4 pt-4">
        <div className="mb-2 flex items-center justify-between">
          <p className="text-xs font-bold text-slate-700">
            Captured vs. discarded
          </p>
          <p className="text-[10px] text-slate-400">          {episodes.length} events</p>
        </div>
        <div
          className="flex h-2.5 overflow-hidden rounded-full bg-slate-100"
          role="img"
          aria-label={`${storedCount} stored and ${discardedCount} discarded activities`}
        >
          <div
            className="bg-emerald-500 transition-all duration-500"
            style={{ width: `${storedPercent}%` }}
          />
          <div
            className="bg-rose-400 transition-all duration-500"
            style={{ width: `${discardedPercent}%` }}
          />
        </div>
        <div className="mt-2.5 flex flex-wrap items-center gap-x-5 gap-y-1 text-[10px]">
          <span className="inline-flex items-center gap-1.5 text-slate-500">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            Captured / stored <strong className="text-slate-700">{storedCount}</strong>
          </span>
          <span className="inline-flex items-center gap-1.5 text-slate-500">
            <span className="h-2 w-2 rounded-full bg-rose-400" />
            Discarded <strong className="text-slate-700">{discardedCount}</strong>
          </span>
        </div>
      </div>

      <div className="border-t border-slate-100 px-5 py-4">
        <p className="flex items-center gap-2 text-xs font-bold text-emerald-700">
          <ShieldCheck size={14} />
          Raw screenshots retained: 0
        </p>
        <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
          Images are deleted immediately after OCR and vision extraction. This
          view contains only filtered, structured episode data.
        </p>
      </div>
    </section>
  );
}
