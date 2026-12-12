import { Fragment, useState } from "react";
import {
  Activity,
  Clock3,
  Globe,
  ShieldCheck,
  UsersRound,
} from "lucide-react";
import { formatDuration } from "./WebsiteGist.jsx";

const cards = [
  { key: "total_users", title: "Total users", icon: UsersRound, color: "indigo" },
  { key: "total_episodes", title: "Total episodes", icon: Activity, color: "sky" },
  {
    key: "total_active_time_seconds",
    title: "Total active time",
    icon: Clock3,
    color: "violet",
    duration: true,
  },
  {
    key: "total_redactions_applied",
    title: "Sensitive items redacted",
    icon: ShieldCheck,
    color: "amber",
  },
  {
    key: "raw_screenshots_retained",
    title: "Raw screenshots retained",
    icon: ShieldCheck,
    color: "emerald",
  },
];

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
}

function MetricCard({ card, value }) {
  const Icon = card.icon;
  const tones = {
    indigo: "bg-indigo-50 text-indigo-600",
    sky: "bg-sky-50 text-sky-600",
    violet: "bg-violet-50 text-violet-600",
    amber: "bg-amber-50 text-amber-600",
    emerald: "bg-emerald-100 text-emerald-700",
  };
  const displayValue = card.duration
    ? formatDuration(value || 0)
    : (value ?? "—");
  return (
    <article
      className={`rounded-2xl border bg-white p-4 shadow-card sm:p-5 ${
        card.color === "emerald" ? "border-emerald-200" : "border-slate-200"
      }`}
    >
      <div className={`mb-4 inline-flex rounded-xl p-2.5 ${tones[card.color]}`}>
        <Icon size={18} />
      </div>
      <p
        className={`text-2xl font-extrabold tracking-tight ${
          card.color === "emerald" ? "text-emerald-700" : "text-slate-900"
        }`}
      >
        {displayValue}
      </p>
      <p className="mt-1 text-xs font-bold text-slate-700">{card.title}</p>
      {card.color === "emerald" && (
        <p className="mt-1 text-[11px] text-emerald-700">
          Deleted immediately after extraction
        </p>
      )}
    </article>
  );
}

function UsageBars({ title, items, metric }) {
  const max = Math.max(1, ...items.map((item) => item[metric] || 0));
  return (
    <div>
      <h3 className="mb-3 text-xs font-bold text-slate-700">{title}</h3>
      {items.length ? (
        <ul className="space-y-3">
          {items.map((item) => (
            <li key={item.app_site}>
              <div className="mb-1 flex items-center justify-between gap-3 text-[10px]">
                <span className="truncate font-semibold text-slate-600">
                  {item.app_site}
                </span>
                <span className="shrink-0 text-slate-400">
                  {metric === "total_time_seconds"
                    ? formatDuration(item[metric])
                    : `${item[metric]} visits`}
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-indigo-500"
                  style={{
                    width: `${Math.max(3, (item[metric] / max) * 100)}%`,
                  }}
                />
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-[11px] text-slate-400">No activity yet.</p>
      )}
    </div>
  );
}

export default function AdminDashboard({ stats, loading }) {
  const [expandedUserId, setExpandedUserId] = useState(null);
  if (loading && !stats) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white px-5 py-12 text-center text-sm text-slate-500 shadow-card">
        Loading privacy-safe statistics...
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <section
        className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5"
        aria-label="Admin summary"
      >
        {cards.map((card) => (
          <MetricCard key={card.key} card={card} value={stats?.[card.key]} />
        ))}
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-card">
        <div className="border-b border-slate-100 px-5 py-4">
          <h2 className="text-sm font-extrabold text-slate-900">User activity</h2>
          <p className="mt-1 text-xs text-slate-500">
            Aggregated metrics only. Select a row for app and website breakdowns.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] border-collapse text-left">
            <thead className="bg-slate-50">
              <tr className="border-b border-slate-200 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                <th className="px-5 py-3">User</th>
                <th className="px-4 py-3">Episodes</th>
                <th className="px-4 py-3">Active time</th>
                <th className="px-4 py-3">Most-used app / site</th>
                <th className="px-4 py-3">Last session</th>
              </tr>
            </thead>
            <tbody>
              {(stats?.per_user || []).map((user, index) => {
                const expanded = expandedUserId === user.user_id;
                return (
                  <Fragment key={user.user_id}>
                    <tr
                      onClick={() =>
                        setExpandedUserId(expanded ? null : user.user_id)
                      }
                      className={`cursor-pointer border-b border-slate-100 ${
                        index % 2 ? "bg-slate-50/40" : "bg-white"
                      } hover:bg-indigo-50/50`}
                    >
                      <td className="px-5 py-3.5">
                        <button
                          type="button"
                          className="text-left"
                          aria-expanded={expanded}
                          onClick={(event) => {
                            event.stopPropagation();
                            setExpandedUserId(expanded ? null : user.user_id);
                          }}
                        >
                          <span className="block text-xs font-bold text-slate-700">
                            {user.name}
                          </span>
                          <span className="mt-0.5 block text-[10px] text-slate-400">
                            {user.role}
                          </span>
                        </button>
                      </td>
                      <td className="px-4 py-3.5 text-xs font-semibold text-slate-600">
                        {user.episodes}
                      </td>
                      <td className="px-4 py-3.5 text-xs font-semibold text-slate-600">
                        {formatDuration(user.active_time_seconds)}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-600">
                        {user.most_used_app_site || "—"}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-500">
                        {formatDate(user.last_session?.started_at)}
                      </td>
                    </tr>
                    {expanded && (
                      <tr
                        className="border-b border-indigo-100 bg-indigo-50/40"
                      >
                        <td colSpan={5} className="px-5 py-5">
                          <div className="grid gap-6 md:grid-cols-2">
                            <UsageBars
                              title="Top apps / sites by time"
                              items={user.top_by_time || []}
                              metric="total_time_seconds"
                            />
                            <UsageBars
                              title="Top apps / sites by visits"
                              items={user.top_by_visits || []}
                              metric="visits"
                            />
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                );
              })}
              {!stats?.per_user?.length && (
                <tr>
                  <td
                    colSpan={5}
                    className="px-5 py-10 text-center text-xs text-slate-400"
                  >
                    No activity yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <div className="grid gap-5 xl:grid-cols-2">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
          <div className="mb-5 flex items-center gap-2">
            <Globe size={16} className="text-indigo-500" />
            <h2 className="text-sm font-extrabold text-slate-900">
              Most used apps / websites by time
            </h2>
          </div>
          <UsageBars
            title="Overall activity"
            items={stats?.overall_top_apps_sites || []}
            metric="total_time_seconds"
          />
        </section>
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
          <div className="mb-5 flex items-center gap-2">
            <Activity size={16} className="text-indigo-500" />
            <h2 className="text-sm font-extrabold text-slate-900">
              Most visited apps / websites
            </h2>
          </div>
          <UsageBars
            title="Overall visits"
            items={stats?.overall_top_apps_sites_by_visits || []}
            metric="visits"
          />
        </section>
      </div>
    </div>
  );
}
