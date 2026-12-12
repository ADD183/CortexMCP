import { ArrowUpRight, Globe } from "lucide-react";

export function formatDuration(seconds) {
  const minutes = Math.floor((seconds || 0) / 60);
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  if (!hours) return `${remainingMinutes}m`;
  return remainingMinutes ? `${hours}h ${remainingMinutes}m` : `${hours}h`;
}

export default function WebsiteGist({ gists = [] }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-card">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-sm font-extrabold text-slate-900">Gist per app / website</h2>
          <p className="mt-1 text-xs text-slate-500">
            Where useful work happened
          </p>
        </div>
        <span className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
          <Globe size={17} />
        </span>
      </div>

      <div className="max-h-[360px] overflow-auto">
        <table className="w-full border-collapse text-left">
          <thead className="sticky top-0 z-10 bg-slate-50/95">
            <tr className="border-b border-slate-100 text-[9px] font-bold uppercase tracking-[0.09em] text-slate-400">
              <th className="px-4 py-2.5 font-bold sm:px-5">Website / App</th>
              <th className="whitespace-nowrap px-2 py-2.5 font-bold">Visits</th>
              <th className="whitespace-nowrap px-2 py-2.5 font-bold">Time</th>
              <th className="hidden px-4 py-2.5 font-bold sm:table-cell">
                Gist
              </th>
            </tr>
          </thead>
          <tbody>
            {gists.map((row) => (
              <tr
                key={row.app_site}
                className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70"
              >
                <td className="whitespace-nowrap px-4 py-3 sm:px-5">
                  <span className="flex items-center gap-2 text-xs font-bold text-slate-700">
                    <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
                      <Globe size={13} />
                    </span>
                    {row.app_site}
                  </span>
                </td>
                <td className="whitespace-nowrap px-2 py-3 text-xs font-semibold text-slate-600">
                  {row.visits}
                </td>
                <td className="whitespace-nowrap px-2 py-3 text-xs font-semibold text-slate-600">
                  {formatDuration(row.total_time_seconds)}
                </td>
                <td className="hidden max-w-[280px] px-4 py-3 text-[11px] leading-relaxed text-slate-500 sm:table-cell">
                  {row.gist}
                </td>
              </tr>
            ))}
            {gists.length === 0 && (
              <tr>
                <td
                  colSpan={4}
                  className="px-5 py-10 text-center text-xs text-slate-400"
                >
                  No activity yet for this session.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center gap-1.5 border-t border-slate-100 px-5 py-3 text-[10px] font-medium text-slate-400">
        <ArrowUpRight size={12} />
        Grouped from stored episodes only
      </div>
    </section>
  );
}
