import { CalendarClock, ChevronRight, LoaderCircle } from "lucide-react";
import { formatDuration } from "./WebsiteGist.jsx";

function formatDate(value) {
  if (!value) return "Session in progress";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Unknown date";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

export default function PastSessions({
  sessions = [],
  selectedSessionId,
  loading,
  onSelect,
}) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-card">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
        <div>
          <h2 className="text-sm font-extrabold text-slate-900">Past sessions</h2>
          <p className="mt-1 text-xs text-slate-500">
            Select a session to load its safe summary
          </p>
        </div>
        <CalendarClock size={17} className="text-indigo-500" />
      </div>
      {loading ? (
        <div className="flex items-center justify-center gap-2 px-5 py-8 text-xs text-slate-500">
          <LoaderCircle size={14} className="animate-spin" />
          Loading sessions...
        </div>
      ) : sessions.length ? (
        <ul className="divide-y divide-slate-100">
          {sessions.map((session) => (
            <li key={session.session_id}>
              <button
                type="button"
                onClick={() => onSelect(session.session_id)}
                className={`flex w-full items-center justify-between gap-4 px-5 py-3 text-left transition hover:bg-indigo-50/60 ${
                  selectedSessionId === session.session_id ? "bg-indigo-50/70" : ""
                }`}
              >
                <span className="min-w-0">
                  <span className="block truncate text-xs font-bold text-slate-700">
                    {formatDate(session.started_at)}
                    {session.is_seeded && (
                      <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-slate-500">
                        Demo
                      </span>
                    )}
                  </span>
                  <span className="mt-1 block text-[10px] text-slate-400">
                    {session.episode_count} episodes · {session.status}
                  </span>
                </span>
                <span className="flex shrink-0 items-center gap-2 text-xs font-semibold text-slate-500">
                  {formatDuration(session.active_time_seconds || 0)}
                  <ChevronRight size={14} />
                </span>
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="px-5 py-8 text-center text-xs text-slate-400">
          No activity yet. Start a capture session to create your first summary.
        </p>
      )}
    </section>
  );
}
