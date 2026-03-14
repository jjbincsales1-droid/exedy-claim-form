const BADGE_CLASSES = {
  "Order Required":               "bg-red-100 text-red-700 ring-red-200",
  "Order Required - MOQ Missing": "bg-amber-100 text-amber-700 ring-amber-200",
  "Excess Stock":                 "bg-emerald-100 text-emerald-700 ring-emerald-200",
  "No Demand History":            "bg-slate-100 text-slate-500 ring-slate-200",
};

export default function StatusBadge({ status }) {
  const cls = BADGE_CLASSES[status] ?? "bg-slate-100 text-slate-500 ring-slate-200";
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-semibold ring-1 whitespace-nowrap ${cls}`}>
      {status}
    </span>
  );
}
