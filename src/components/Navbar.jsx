import { BrainCircuit, ChevronDown, Server, ShieldCheck } from "lucide-react";

export default function Navbar({
  users,
  selectedAs,
  onSelect,
  backendConnected,
}) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur">
      <div className="mx-auto flex min-h-[72px] max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm shadow-indigo-200">
            <BrainCircuit size={22} strokeWidth={2.1} />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="truncate text-base font-extrabold tracking-tight text-slate-900">
                CortexMCP
              </span>
              <span className="hidden rounded-md bg-indigo-50 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-indigo-700 sm:inline">
                Demo
              </span>
            </div>
            <p className="truncate text-xs font-medium text-slate-500">
              Episodic Memory for AI Agents
            </p>
          </div>
        </div>

        <div className="ml-auto flex items-center gap-3 sm:gap-5">
          <label className="flex items-center gap-2">
            <span className="hidden text-xs font-semibold text-slate-500 sm:inline">
              Viewing as
            </span>
            <span className="relative">
              <select
                value={selectedAs}
                onChange={(event) => onSelect(event.target.value)}
                aria-label="Viewing as"
                className="h-10 min-w-36 appearance-none rounded-xl border border-slate-200 bg-white pl-3 pr-9 text-xs font-bold text-slate-700 outline-none transition focus:border-indigo-400 focus:ring-4 focus:ring-indigo-50"
              >
                {users.map((user) => (
                  <option key={user.id} value={user.id}>
                    {user.name}
                  </option>
                ))}
                <option value="admin">Admin</option>
              </select>
              <ChevronDown
                size={14}
                className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-slate-400"
              />
            </span>
          </label>
          <div
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-2 text-[11px] font-bold ${
              backendConnected
                ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                : "border-rose-200 bg-rose-50 text-rose-700"
            }`}
            aria-live="polite"
          >
            <Server size={13} />
            <span
              className={`h-2 w-2 rounded-full ${
                backendConnected ? "bg-emerald-500" : "bg-rose-500"
              }`}
            />
            {backendConnected ? "Backend connected" : "Backend offline"}
          </div>
          <div className="hidden items-center gap-1.5 text-xs font-medium text-slate-500 xl:flex">
            <ShieldCheck size={15} className="text-emerald-600" />
            On-device · Privacy-first
          </div>
        </div>
      </div>
    </header>
  );
}
