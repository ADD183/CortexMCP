import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowUpRight,
  CalendarDays,
  CircleHelp,
  LoaderCircle,
  X,
} from "lucide-react";
import ActivityTable from "./components/ActivityTable.jsx";
import AdminDashboard from "./components/AdminDashboard.jsx";
import Navbar from "./components/Navbar.jsx";
import PastSessions from "./components/PastSessions.jsx";
import PipelineToggle from "./components/PipelineToggle.jsx";
import PrivacyPanel from "./components/PrivacyPanel.jsx";
import SummaryCards from "./components/SummaryCards.jsx";
import WebsiteGist from "./components/WebsiteGist.jsx";
import {
  getAdminStats,
  getHealth,
  getPipelineStatus,
  getSessionSummary,
  getUserSessions,
  getUsers,
  startPipeline,
  stopPipeline,
} from "./api.js";
import { formatDuration } from "./components/WebsiteGist.jsx";

function initialView() {
  return new URLSearchParams(window.location.search).get("as") || "aryan";
}

function formatToday() {
  return new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
  }).format(new Date());
}

function elapsedSince(value, now) {
  const start = value ? new Date(value).getTime() : now;
  const seconds = Math.max(0, Math.floor((now - start) / 1000));
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const remainderMinutes = minutes % 60;
  const remainderSeconds = seconds % 60;
  if (hours) return `${hours}h ${remainderMinutes}m`;
  if (minutes) return `${minutes}m ${remainderSeconds}s`;
  return `${remainderSeconds}s`;
}

function Toast({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="fixed bottom-4 right-4 z-50 flex max-w-[calc(100vw-2rem)] items-start gap-3 rounded-xl border border-rose-200 bg-white px-4 py-3 text-xs text-rose-800 shadow-lg"
    >
      <AlertTriangle size={16} className="mt-0.5 shrink-0 text-rose-600" />
      <span className="max-w-md leading-relaxed">{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        aria-label="Dismiss error"
        className="rounded p-0.5 text-rose-500 hover:bg-rose-50"
      >
        <X size={14} />
      </button>
    </div>
  );
}

export default function App() {
  const [users, setUsers] = useState([]);
  const [selectedAs, setSelectedAs] = useState(initialView);
  const [backendConnected, setBackendConnected] = useState(false);
  const [backendMessage, setBackendMessage] = useState(
    "Checking backend connection...",
  );
  const [pipelineStatus, setPipelineStatus] = useState({ running: false });
  const [requestBusy, setRequestBusy] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [sessions, setSessions] = useState([]);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [selectedSessionId, setSelectedSessionId] = useState(null);
  const [summaryResult, setSummaryResult] = useState(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [adminStats, setAdminStats] = useState(null);
  const [adminLoading, setAdminLoading] = useState(false);
  const [toast, setToast] = useState("");
  const [now, setNow] = useState(Date.now());

  const selectedUser = useMemo(
    () => users.find((user) => user.id === selectedAs),
    [users, selectedAs],
  );
  const summary =
    summaryResult?.userId === selectedAs ? summaryResult.data : null;
  const episodes = summary?.episodes || [];
  const isRunningForSelected =
    pipelineStatus.running && pipelineStatus.user_id === selectedAs;
  const isRunningForOther =
    pipelineStatus.running && pipelineStatus.user_id !== selectedAs;
  const stats = useMemo(() => {
    const stored = episodes.filter((episode) => episode.status === "stored");
    return {
      episodes: episodes.length,
      apps: new Set(stored.map((item) => item.website || item.app)).size,
      activeTime: formatDuration(
        stored.reduce((total, item) => total + item.duration_seconds, 0),
      ),
      redactions: episodes.reduce(
        (total, item) => total + item.redactions_applied,
        0,
      ),
      screenshots: 0,
    };
  }, [episodes]);

  const refreshPipelineStatus = useCallback(async () => {
    try {
      await getHealth();
      const status = await getPipelineStatus();
      setBackendConnected(true);
      setBackendMessage("");
      setPipelineStatus(status);
    } catch (error) {
      setBackendConnected(false);
      setBackendMessage(error.message || "Backend connection failed.");
    }
  }, []);

  const refreshUserSessions = useCallback(async (userId) => {
    setSessionsLoading(true);
    try {
      const data = await getUserSessions(userId);
      setSessions(data);
    } catch (error) {
      setSessions([]);
      setToast(error.message || "Could not load past sessions.");
    } finally {
      setSessionsLoading(false);
    }
  }, []);

  const refreshAdminStats = useCallback(async () => {
    setAdminLoading(true);
    try {
      setAdminStats(await getAdminStats());
    } catch (error) {
      setToast(error.message || "Could not load admin statistics.");
    } finally {
      setAdminLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getUsers()
      .then((data) => {
        if (active) setUsers(data);
      })
      .catch((error) => {
        if (active) setToast(error.message || "Could not load users.");
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    refreshPipelineStatus();
    const intervalId = window.setInterval(refreshPipelineStatus, 2000);
    return () => window.clearInterval(intervalId);
  }, [refreshPipelineStatus]);

  useEffect(() => {
    if (!users.length || selectedAs === "admin") return;
    if (!users.some((user) => user.id === selectedAs)) {
      setSelectedAs(users[0].id);
    }
  }, [users, selectedAs]);

  useEffect(() => {
    const url = new URL(window.location.href);
    url.searchParams.set("as", selectedAs);
    window.history.replaceState({}, "", url);
    setSummaryResult(null);
    setSelectedSessionId(null);
  }, [selectedAs]);

  useEffect(() => {
    if (selectedAs === "admin" || !selectedUser || !backendConnected) return;
    setSessions([]);
    refreshUserSessions(selectedAs);
  }, [backendConnected, refreshUserSessions, selectedAs, selectedUser]);

  useEffect(() => {
    if (selectedAs !== "admin") return;
    refreshAdminStats();
    const intervalId = window.setInterval(refreshAdminStats, 10000);
    return () => window.clearInterval(intervalId);
  }, [refreshAdminStats, selectedAs]);

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(intervalId);
  }, []);

  function selectView(value) {
    setToast("");
    setSessions([]);
    setSummaryResult(null);
    setSelectedSessionId(null);
    setSelectedAs(value);
  }

  async function togglePipeline() {
    if (!selectedUser || requestBusy || !backendConnected) return;
    setRequestBusy(true);
    setToast("");
    if (isRunningForSelected) setProcessing(true);
    try {
      if (isRunningForSelected) {
        const stopped = await stopPipeline();
        setPipelineStatus((current) => ({
          ...current,
          running: false,
          live_episode_count: stopped.episode_count,
        }));
        const data = await getSessionSummary(
          selectedUser.id,
          stopped.session_id,
        );
        setSummaryResult({ userId: selectedUser.id, data });
        setSelectedSessionId(stopped.session_id);
        await refreshUserSessions(selectedUser.id);
      } else {
        const started = await startPipeline(selectedUser.id);
        setSummaryResult(null);
        setSelectedSessionId(started.session_id);
        await refreshPipelineStatus();
      }
    } catch (error) {
      setToast(error.message || "The pipeline request failed.");
      refreshPipelineStatus();
    } finally {
      setProcessing(false);
      setRequestBusy(false);
    }
  }

  async function selectSession(sessionId) {
    if (!selectedUser) return;
    setSummaryResult(null);
    setSelectedSessionId(sessionId);
    setSummaryLoading(true);
    setToast("");
    try {
      const data = await getSessionSummary(selectedUser.id, sessionId);
      setSummaryResult({ userId: selectedUser.id, data });
    } catch (error) {
      setToast(error.message || "Could not load the session summary.");
    } finally {
      setSummaryLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Navbar
        users={users}
        selectedAs={selectedAs}
        onSelect={selectView}
        backendConnected={backendConnected}
      />
      {!backendConnected && (
        <div className="border-b border-rose-200 bg-rose-50 px-4 py-2.5 text-center text-xs font-semibold text-rose-800">
          <span className="inline-flex items-center gap-2">
            <AlertTriangle size={14} />
            {backendMessage || "Backend unavailable. Dashboard data is paused."}
          </span>
        </div>
      )}

      <main className="mx-auto max-w-[1600px] px-4 pb-10 pt-6 sm:px-6 lg:px-8 lg:pt-8">
        <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="mb-2 flex items-center gap-2 text-[10px] font-bold uppercase tracking-[0.15em] text-indigo-600">
              <span className="h-1.5 w-1.5 rounded-full bg-indigo-500" />
              {selectedAs === "admin"
                ? "Privacy-safe admin overview"
                : "Local memory workspace"}
            </div>
            <h1 className="text-2xl font-extrabold tracking-tight text-slate-950 sm:text-[28px]">
              {selectedAs === "admin"
                ? "Admin dashboard"
                : selectedUser
                  ? `${selectedUser.name}'s activity`
                  : "User activity"}
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-slate-500">
              {selectedAs === "admin"
                ? "Aggregated usage and privacy metrics across all demo profiles."
                : "A privacy-first view of safe, structured activity captured for AI-agent context."}
            </p>
          </div>
          <div className="flex items-center gap-2 self-start rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-600 shadow-sm sm:self-auto">
            <CalendarDays size={15} className="text-indigo-500" />
            {formatToday()}
          </div>
        </div>

        {selectedAs === "admin" ? (
          <AdminDashboard stats={adminStats} loading={adminLoading} />
        ) : selectedUser ? (
          <div className="space-y-5">
            <PipelineToggle
              isRunning={isRunningForSelected}
              isBusy={requestBusy || processing}
              disabled={
                !backendConnected ||
                isRunningForOther ||
                (!isRunningForSelected && pipelineStatus.running)
              }
              elapsed={elapsedSince(pipelineStatus.started_at, now)}
              episodeCount={pipelineStatus.live_episode_count || 0}
              isOtherRunning={isRunningForOther}
              onToggle={togglePipeline}
            />

            {pipelineStatus.running ? (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 px-5 py-8 text-center">
                <span className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                  <LoaderCircle size={20} className="animate-spin" />
                </span>
                <p className="mt-3 text-sm font-bold text-emerald-800">
                  {isRunningForSelected
                    ? "Capture is running"
                    : "Another profile's capture is running"}
                </p>
                <p className="mt-1 text-xs text-emerald-700">
                  Episode details stay hidden until the active pipeline stops
                  and session processing completes.
                </p>
              </div>
            ) : processing ? (
              <div className="flex items-center justify-center gap-2 rounded-2xl border border-indigo-100 bg-white px-5 py-10 text-sm font-semibold text-indigo-700 shadow-card">
                <LoaderCircle size={18} className="animate-spin" />
                Processing session...
              </div>
            ) : summaryLoading ? (
              <div className="flex items-center justify-center gap-2 rounded-2xl border border-slate-200 bg-white px-5 py-10 text-sm font-semibold text-slate-500 shadow-card">
                <LoaderCircle size={18} className="animate-spin" />
                Loading session summary...
              </div>
            ) : summary ? (
              <>
                <SummaryCards stats={stats} />
                <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(320px,0.9fr)]">
                  <WebsiteGist gists={summary.gist_per_app_website || []} />
                  <PrivacyPanel episodes={episodes} />
                </div>
                <ActivityTable
                  episodes={episodes}
                  userId={selectedUser.id}
                  sessionId={summary.session.session_id}
                />
              </>
            ) : (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white px-5 py-10 text-center">
                <p className="text-sm font-bold text-slate-700">
                  No activity loaded
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Start a capture session or select one from the past sessions
                  list.
                </p>
              </div>
            )}

            <PastSessions
              sessions={sessions}
              selectedSessionId={selectedSessionId}
              loading={sessionsLoading}
              onSelect={selectSession}
            />
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-200 bg-white px-5 py-12 text-center text-sm text-slate-500 shadow-card">
            {backendConnected
              ? "No users are available."
              : "Connect the backend to load users."}
          </div>
        )}

        <footer className="mt-8 flex flex-col items-start justify-between gap-2 border-t border-slate-200 pt-4 text-[10px] text-slate-400 sm:flex-row sm:items-center">
          <p>
            CortexMCP Demo · Live PostgreSQL data · Raw screenshots are never
            retained
          </p>
          <p className="inline-flex items-center gap-1">
            <CircleHelp size={12} />
            Tier-1 is measured · Tier-2 is locally inferred
            <ArrowUpRight size={11} />
          </p>
        </footer>
      </main>
      <Toast message={toast} onDismiss={() => setToast("")} />
    </div>
  );
}
