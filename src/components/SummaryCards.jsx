import {
  Activity,
  Clock3,
  Globe,
  ShieldCheck,
  Sparkles,
} from "lucide-react";

const cardDetails = [
  {
    key: "episodes",
    label: "Episodes captured",
    icon: Activity,
    iconStyle: "bg-indigo-50 text-indigo-600",
    note: "Stored and privacy-excluded activity",
  },
  {
    key: "apps",
    label: "Apps / sites used",
    icon: Globe,
    iconStyle: "bg-sky-50 text-sky-600",
    note: "Unique locations in this session",
  },
  {
    key: "activeTime",
    label: "Total active time",
    icon: Clock3,
    iconStyle: "bg-violet-50 text-violet-600",
    note: "From stored episodes",
  },
  {
    key: "redactions",
    label: "Sensitive items redacted",
    icon: Sparkles,
    iconStyle: "bg-amber-50 text-amber-600",
    note: "Local filter + regex backstop",
  },
  {
    key: "screenshots",
    label: "Raw screenshots retained",
    icon: ShieldCheck,
    iconStyle: "bg-emerald-100 text-emerald-700",
    note: "Deleted immediately after extraction",
  },
];

export default function SummaryCards({ stats }) {
  return (
    <section
      className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5"
      aria-label="Activity summary"
    >
      {cardDetails.map((card) => {
        const Icon = card.icon;
        const isPrivate = card.key === "screenshots";
        return (
          <article
            key={card.key}
            className={`rounded-2xl border bg-white p-4 shadow-card sm:p-5 ${
              isPrivate
                ? "border-emerald-200 ring-1 ring-emerald-50"
                : "border-slate-200"
            }`}
          >
            <div className="mb-4 flex items-start justify-between gap-2">
              <div className={`rounded-xl p-2.5 ${card.iconStyle}`}>
                <Icon size={18} strokeWidth={2} />
              </div>
              {isPrivate && (
                <span className="rounded-full bg-emerald-50 px-2 py-1 text-[10px] font-bold text-emerald-700">
                  ZERO
                </span>
              )}
            </div>
            <p
              className={`text-2xl font-extrabold tracking-tight ${
                isPrivate ? "text-emerald-700" : "text-slate-900"
              }`}
            >
              {stats?.[card.key] ?? "—"}
            </p>
            <p className="mt-1 text-xs font-bold text-slate-700">{card.label}</p>
            <p
              className={`mt-1 text-[11px] ${
                isPrivate ? "font-medium text-emerald-700" : "text-slate-400"
              }`}
            >
              {card.note}
            </p>
          </article>
        );
      })}
    </section>
  );
}
