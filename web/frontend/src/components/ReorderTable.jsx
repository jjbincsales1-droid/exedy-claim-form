import { useState, useMemo } from "react";
import StatusBadge from "./StatusBadge";

function formatCell(value, format) {
  if (value === null || value === undefined) return <span className="text-slate-300">—</span>;
  if (format === "badge") return <StatusBadge status={value} />;
  if (format === "number") return typeof value === "number" ? value.toLocaleString() : value;
  if (format === "spike") {
    const count = typeof value === "number" ? value : parseInt(value, 10);
    if (!count || count === 0) return <span className="text-slate-300">—</span>;
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold
        bg-amber-100 text-amber-700 ring-1 ring-inset ring-amber-200">
        ⚡ {count}
      </span>
    );
  }
  if (format === "seasonal") {
    // Teal badge for seasonal (expected) spikes
    const count = typeof value === "number" ? value : parseInt(value, 10);
    if (!count || count === 0) return <span className="text-slate-300">—</span>;
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold
        bg-teal-100 text-teal-700 ring-1 ring-inset ring-teal-200">
        📅 {count}
      </span>
    );
  }
  if (format === "random_spike") {
    // Red badge for random (unexpected) spikes — these warrant investigation
    const count = typeof value === "number" ? value : parseInt(value, 10);
    if (!count || count === 0) return <span className="text-slate-300">—</span>;
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold
        bg-red-100 text-red-700 ring-1 ring-inset ring-red-200">
        ❗ {count}
      </span>
    );
  }
  if (format === "can_build") {
    // Can-build qty: colour indicates how well RM stock covers the immediate need
    const qty = typeof value === "number" ? value : parseInt(value, 10);
    if (isNaN(qty)) return <span className="text-slate-300">—</span>;
    if (qty === 0) return (
      <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold
        bg-red-100 text-red-700 ring-1 ring-inset ring-red-200">
        0
      </span>
    );
    return (
      <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold
        bg-emerald-100 text-emerald-700 ring-1 ring-inset ring-emerald-200">
        {qty.toLocaleString()}
      </span>
    );
  }
  if (format === "factor") {
    // Seasonal factor: colour-coded multiplier badge
    const v = typeof value === "number" ? value : parseFloat(value);
    if (isNaN(v)) return <span className="text-slate-300">—</span>;
    const label = v.toFixed(2) + "×";
    if (v > 1.1) return (
      <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold
        bg-orange-100 text-orange-700 ring-1 ring-inset ring-orange-200">{label}</span>
    );
    if (v < 0.9) return (
      <span className="inline-flex px-2 py-0.5 rounded-full text-xs font-semibold
        bg-sky-100 text-sky-700 ring-1 ring-inset ring-sky-200">{label}</span>
    );
    return <span className="text-slate-500 text-xs">{label}</span>;
  }
  return String(value);
}

export default function ReorderTable({ title, columns, data, actions }) {
  const [sortKey, setSortKey] = useState(null);
  const [sortDir, setSortDir] = useState("asc");

  function handleSort(key) {
    if (sortKey === key) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  }

  const sorted = useMemo(() => {
    if (!sortKey) return data;
    return [...data].sort((a, b) => {
      const va = a[sortKey];
      const vb = b[sortKey];
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      const cmp = va > vb ? 1 : va < vb ? -1 : 0;
      return sortDir === "asc" ? cmp : -cmp;
    });
  }, [data, sortKey, sortDir]);

  return (
    <div className="mb-10">
      <div className="flex items-center justify-between gap-3 mb-3">
        <div className="flex items-baseline gap-3">
          <h2 className="text-base font-bold text-slate-800">{title}</h2>
          <span className="text-xs text-slate-400 bg-slate-100 px-2 py-0.5 rounded-full font-medium">
            {data.length} items
          </span>
        </div>
        {actions && <div className="shrink-0">{actions}</div>}
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 shadow-sm">
        <table className="w-full border-collapse text-sm">
          <thead>
            <tr className="bg-slate-50 border-b border-slate-200">
              {columns.map((col) => (
                <th
                  key={col.key}
                  onClick={() => handleSort(col.key)}
                  title="Click to sort"
                  className={`px-4 py-3 text-left text-xs font-semibold whitespace-nowrap cursor-pointer select-none
                    transition-colors hover:bg-slate-100
                    ${sortKey === col.key ? "text-blue-700 bg-blue-50" : "text-slate-500"}`}
                >
                  {col.label}
                  {sortKey === col.key && (
                    <span className="ml-1 text-blue-500">
                      {sortDir === "asc" ? "▲" : "▼"}
                    </span>
                  )}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sorted.map((row, i) => (
              <tr
                key={i}
                className={`border-b border-slate-100 last:border-0 hover:bg-blue-50/40 transition-colors
                  ${i % 2 === 0 ? "bg-white" : "bg-slate-50/50"}`}
              >
                {columns.map((col) => (
                  <td key={col.key} className="px-4 py-2.5 text-slate-700 whitespace-nowrap">
                    {formatCell(row[col.key], col.format)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
