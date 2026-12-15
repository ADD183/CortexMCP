import { Fragment, useEffect, useMemo, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Clipboard,
  Clock3,
  Filter,
  LoaderCircle,
  Search,
  ShieldCheck,
} from "lucide-react";
import { getEpisodeExtractedText } from "../api.js";
import { formatDuration } from "./WebsiteGist.jsx";

function formatTime(value) {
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

function formatCaptureTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Capture time unavailable";
  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
    second: "2-digit",
  }).format(date);
}

function TypeBadge({ episode }) {
  const tierOne = episode.tier === "Tier-1 Measured";
  const confidenceTone = {
    high: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    medium: "bg-amber-50 text-amber-700 ring-amber-200",
    speculative: "bg-rose-50 text-rose-700 ring-rose-200",
  };
  return (
    <div className="flex flex-col items-start gap-1">
      <span
        className={`inline-flex whitespace-nowrap rounded-md px-2 py-1 text-[10px] font-bold ring-1 ring-inset ${
          tierOne
            ? "bg-sky-50 text-sky-700 ring-sky-200"
            : "bg-violet-50 text-violet-700 ring-violet-200"
        }`}
      >
        {tierOne ? "Tier-1 Measured" : "Tier-2 Inferred"}
      </span>
      {episode.confidence && (
        <span
          className={`inline-flex rounded-md px-2 py-0.5 text-[9px] font-semibold capitalize ring-1 ring-inset ${
            confidenceTone[episode.confidence] ||
            "bg-slate-50 text-slate-600 ring-slate-200"
          }`}
        >
          {episode.confidence}
        </span>
      )}
    </div>
  );
}

function ExtractedTextPanel({ userId, sessionId, episodeId }) {
  const [segments, setSegments] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [copyMessage, setCopyMessage] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    getEpisodeExtractedText(userId, sessionId, episodeId)
      .then((data) => {
        if (active) setSegments(data);
      })
      .catch((requestError) => {
        if (active) {
          setError(requestError.message || "Could not load extracted text.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [episodeId, sessionId, userId]);

  async function copyExtractedText() {
    const text = segments.map((segment) => segment.text).join("\n\n");
    try {
      await navigator.clipboard.writeText(text);
      setCopyMessage("Copied");
    } catch {
      setCopyMessage("Copy failed; select the text to copy it manually.");
    }
  }

  return (
    <div className="border-t border-indigo-100 pt-4 sm:col-span-2">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-[0.1em] text-slate-600">
            Extracted text (redacted)
          </p>
          {!loading && !error && segments?.length > 0 && (
            <p className="mt-1 text-[10px] text-slate-400">
              {segments.length} captured text segments, oldest first
            </p>
          )}
        </div>
        {!loading && !error && segments?.length > 0 && (
          <button
            type="button"
            onClick={copyExtractedText}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-600 hover:border-indigo-200 hover:text-indigo-700"
          >
            {copyMessage === "Copied" ? (
              <Check size={13} />
            ) : (
              <Clipboard size={13} />
            )}
            {copyMessage === "Copied" ? "Copied" : "Copy text"}
          </button>
        )}
      </div>
      {loading ? (
        <p className="flex items-center gap-2 py-4 text-xs text-slate-500">
          <LoaderCircle size={14} className="animate-spin" />
          Loading extracted text...
        </p>
      ) : error ? (
        <p role="alert" className="py-2 text-xs font-medium text-rose-700">
          {error}
        </p>
      ) : segments.length ? (
        <div className="max-h-96 space-y-3 overflow-auto rounded-xl border border-slate-200 bg-white p-3">
          {segments.map((segment, index) => (
            <div
              key={`${segment.captured_at}-${index}`}
              className="border-b border-slate-100 pb-3 last:border-0 last:pb-0"
            >
              <p className="mb-1 text-[10px] font-semibold text-slate-400">
                {formatCaptureTime(segment.captured_at)}
              </p>
              <pre className="whitespace-pre-wrap break-words font-sans text-xs leading-relaxed text-slate-700">
                {segment.text}
              </pre>
            </div>
          ))}
        </div>
      ) : (
        <p className="py-2 text-xs text-slate-500">
          No extracted text was recorded for this episode.
        </p>
      )}
      {copyMessage && copyMessage !== "Copied" && (
        <p role="status" className="mt-2 text-xs text-rose-700">
          {copyMessage}
        </p>
      )}
    </div>
  );
}

export default function ActivityTable({
  episodes = [],
  userId,
  sessionId,
}) {
  const [query, setQuery] = useState("");
  const [appFilter, setAppFilter] = useState("all");
  const [sortOrder, setSortOrder] = useState("newest");
  const [expandedId, setExpandedId] = useState(null);
  const appOptions = useMemo(
    () => [...new Set(episodes.map((item) => item.app).filter(Boolean))].sort(),
    [episodes],
  );
  const filteredEpisodes = useMemo(() => {
    const normalizedQuery = query.trim().toLowerCase();
    return episodes
      .filter((item) => appFilter === "all" || item.app === appFilter)
      .filter((item) => {
        if (!normalizedQuery) return true;
        return [
          item.app,
          item.website,
          item.intent,
          item.tier2_summary,
          item.action_summary,
          item.discard_reason,
          ...(item.entities || []),
        ]
          .join(" ")
          .toLowerCase()
          .includes(normalizedQuery);
      })
      .sort((left, right) => {
        const difference =
          new Date(right.time).getTime() - new Date(left.time).getTime();
        return sortOrder === "newest" ? difference : -difference;
      });
  }, [episodes, appFilter, query, sortOrder]);

  function toggleExpanded(id) {
    setExpandedId((current) => (current === id ? null : id));
  }

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-card">
      <div className="flex flex-col gap-4 border-b border-slate-100 p-4 sm:flex-row sm:items-center sm:justify-between sm:px-5">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-extrabold text-slate-900">
              Session episodes
            </h2>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-500">
              {filteredEpisodes.length}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Safe, structured records produced by the local pipeline
          </p>
        </div>

        <div className="flex flex-col gap-2 min-[480px]:flex-row">
          <label className="relative min-w-0 flex-1 min-[480px]:w-52">
            <Search
              size={15}
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search episodes..."
              aria-label="Search episodes"
              className="h-9 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-xs text-slate-700 outline-none transition placeholder:text-slate-400 focus:border-indigo-400 focus:ring-4 focus:ring-indigo-50"
            />
          </label>
          <label className="relative">
            <Filter
              size={14}
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <select
              value={appFilter}
              onChange={(event) => setAppFilter(event.target.value)}
              aria-label="Filter by app"
              className="h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white pl-8 pr-8 text-xs font-medium text-slate-600 outline-none focus:border-indigo-400 focus:ring-4 focus:ring-indigo-50 min-[480px]:w-36"
            >
              <option value="all">All apps</option>
              {appOptions.map((app) => (
                <option key={app} value={app}>
                  {app}
                </option>
              ))}
            </select>
            <ChevronDown
              size={13}
              className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400"
            />
          </label>
          <label className="relative">
            <Clock3
              size={14}
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <select
              value={sortOrder}
              onChange={(event) => setSortOrder(event.target.value)}
              aria-label="Sort by time"
              className="h-9 w-full appearance-none rounded-lg border border-slate-200 bg-white pl-8 pr-8 text-xs font-medium text-slate-600 outline-none focus:border-indigo-400 focus:ring-4 focus:ring-indigo-50 min-[480px]:w-36"
            >
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
            <ChevronDown
              size={13}
              className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400"
            />
          </label>
        </div>
      </div>

      <div className="max-h-[560px] overflow-auto">
        <table className="w-full min-w-[980px] border-collapse text-left">
          <thead className="sticky top-0 z-10 bg-slate-50/95 backdrop-blur">
            <tr className="border-b border-slate-200 text-[10px] font-bold uppercase tracking-[0.09em] text-slate-500">
              <th className="px-4 py-3">Time</th>
              <th className="px-4 py-3">App / website</th>
              <th className="px-4 py-3">What you worked on</th>
              <th className="px-4 py-3">Intent</th>
              <th className="px-4 py-3">Duration</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {filteredEpisodes.map((episode, index) => {
              const expanded = expandedId === episode.id;
              const isStored = episode.status === "stored";
              return (
                <Fragment key={episode.id}>
                  <tr
                    tabIndex={0}
                    aria-expanded={expanded}
                    onClick={() => toggleExpanded(episode.id)}
                    onKeyDown={(event) => {
                      if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        toggleExpanded(episode.id);
                      }
                    }}
                    className={`cursor-pointer border-b border-slate-100 align-top transition-colors focus:outline-none focus-visible:bg-indigo-50 ${
                      index % 2 ? "bg-slate-50/40" : "bg-white"
                    } hover:bg-indigo-50/50`}
                  >
                    <td className="whitespace-nowrap px-4 py-3.5 text-xs font-semibold text-slate-700">
                      <span className="flex items-center gap-1.5">
                        {expanded ? (
                          <ChevronDown size={13} className="text-indigo-500" />
                        ) : (
                          <ChevronRight size={13} className="text-slate-400" />
                        )}
                        {formatTime(episode.time)}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="block whitespace-nowrap text-xs font-bold text-slate-700">
                        {episode.app}
                      </span>
                      <span className="mt-0.5 block whitespace-nowrap text-[10px] text-slate-400">
                        {episode.website || "—"}
                      </span>
                    </td>
                    <td className="max-w-[260px] px-4 py-3.5 text-xs leading-relaxed text-slate-600">
                      {episode.tier2_summary || episode.action_summary}
                    </td>
                    <td className="max-w-[180px] px-4 py-3.5 text-xs leading-relaxed text-slate-500">
                      {episode.intent}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-xs font-semibold text-slate-600">
                      {formatDuration(episode.duration_seconds)}
                    </td>
                    <td className="px-4 py-3.5">
                      <TypeBadge episode={episode} />
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[10px] font-bold ${
                          isStored
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {isStored ? (
                          <ShieldCheck size={11} />
                        ) : (
                          <span className="h-1.5 w-1.5 rounded-full bg-rose-500" />
                        )}
                        {isStored ? "Stored" : "Discarded"}
                      </span>
                    </td>
                  </tr>
                  {expanded && (
                    <tr className="border-b border-indigo-100 bg-indigo-50/50">
                      <td colSpan={7} className="px-6 py-4">
                        <div className="grid gap-4 sm:grid-cols-[1fr_auto]">
                          <div>
                            <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.1em] text-slate-500">
                              Safe entities
                            </p>
                            <div className="flex flex-wrap gap-1.5">
                              {(episode.entities || []).length ? (
                                episode.entities.map((entity) => (
                                  <span
                                    key={entity}
                                    className="rounded-md border border-slate-200 bg-white px-2 py-1 text-[10px] font-medium text-slate-600"
                                  >
                                    {entity}
                                  </span>
                                ))
                              ) : (
                                <span className="text-xs text-slate-400">
                                  No entities recorded
                                </span>
                              )}
                            </div>
                            {episode.discard_reason && (
                              <p className="mt-3 text-xs font-semibold text-rose-700">
                                {episode.discard_reason}
                              </p>
                            )}
                            {episode.evidence_frame_ids?.length > 0 && (
                              <p className="mt-3 text-[10px] text-slate-500">
                                Tier-2 evidence frames:{" "}
                                {episode.evidence_frame_ids.join(", ")}
                              </p>
                            )}
                          </div>
                          <div className="rounded-xl border border-white bg-white px-3 py-2 shadow-sm">
                            <p className="text-[10px] text-slate-400">
                              Sensitive items removed
                            </p>
                            <p className="mt-1 text-sm font-extrabold text-slate-800">
                              {episode.redactions_applied}
                            </p>
                          </div>
                          {isStored && (
                            <ExtractedTextPanel
                              userId={userId}
                              sessionId={sessionId}
                              episodeId={episode.id}
                            />
                          )}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
            {filteredEpisodes.length === 0 && (
              <tr>
                <td colSpan={7} className="px-6 py-16 text-center">
                  <p className="text-sm font-semibold text-slate-600">
                    No matching activity
                  </p>
                  <p className="mt-1 text-xs text-slate-400">
                    Try another app filter or search term.
                  </p>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex items-center justify-between border-t border-slate-100 px-4 py-3 text-[10px] text-slate-400 sm:px-5">
        <span>Click a row to inspect entities and redaction counts.</span>
        <span className="hidden items-center gap-1 sm:flex">
          <ShieldCheck size={12} className="text-emerald-600" />
          Redacted OCR text only; no screenshots shown
        </span>
      </div>
    </section>
  );
}
