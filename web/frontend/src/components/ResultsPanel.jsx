import ReorderTable from "./ReorderTable";
import DownloadButton from "./DownloadButton";
import { getFgDownloadUrl, getRmDownloadUrl } from "../api/reorderApi";

const FG_COLUMNS = [
  { key: "item_id",            label: "Item ID" },
  { key: "country_of_origin",  label: "Country" },
  { key: "abc_class",          label: "Class" },
  { key: "avg_monthly_demand", label: "Avg Monthly Demand", format: "number" },
  { key: "spike_count",          label: "Spikes",             format: "spike" },
  { key: "seasonal_spike_count", label: "Seasonal",           format: "seasonal" },
  { key: "random_spike_count",   label: "Random",             format: "random_spike" },
  { key: "max_monthly_sales",    label: "Max Month Sales",    format: "number" },
  { key: "spike_months",         label: "Spike Months" },
  { key: "seasonal_factor",      label: "Seasonal ×",         format: "factor" },
  { key: "seasonal_target_stock", label: "Seasonal Target",  format: "number" },
  { key: "can_build_qty",         label: "Can Build",         format: "can_build" },
  { key: "stock_multiplier",     label: "Multiplier",         format: "number" },
  { key: "target_stock",       label: "Target Stock",       format: "number" },
  { key: "fg_qty_on_hand",     label: "On Hand (FG)",       format: "number" },
  { key: "qty_on_order",       label: "On Order",           format: "number" },
  { key: "qty_backordered",    label: "Backordered",        format: "number" },
  { key: "net_reorder_qty",    label: "Net Reorder",        format: "number" },
  { key: "moq",                label: "MOQ",                format: "number" },
  { key: "final_order_qty",    label: "Production Qty",     format: "number" },
  { key: "status",             label: "Status",             format: "badge" },
];

const RM_COLUMNS = [
  { key: "rm_item_id",         label: "RM Item ID" },
  { key: "country_of_origin",  label: "Country" },
  { key: "total_rm_required",  label: "Total Required",     format: "number" },
  { key: "rm_qty_on_hand",     label: "On Hand (RM)",       format: "number" },
  { key: "rm_qty_on_order",    label: "On Order",           format: "number" },
  { key: "rm_net_reorder",     label: "Net Reorder",        format: "number" },
  { key: "moq",                label: "MOQ",                format: "number" },
  { key: "final_order_qty",    label: "Final Order Qty",    format: "number" },
  { key: "status",             label: "Status",             format: "badge" },
  { key: "source_fg_items",    label: "Driven By" },
];

const STAT_CONFIG = [
  { key: "fg_production_required", label: "FG Production Required", color: "text-blue-600" },
  { key: "fg_spikes",              label: "Items w/ Spikes",        color: "text-amber-600" },
  { key: "fg_seasonal_adj",        label: "Seasonal Uplift",        color: "text-orange-500" },
  { key: "fg_excess",              label: "FG Excess Stock",        color: "text-emerald-600" },
  { key: "fg_no_demand",           label: "No Demand History",      color: "text-slate-400" },
  { key: "rm_order_required",      label: "RM Purchase Required",   color: "text-red-600" },
];

function SummaryBar({ summary }) {
  return (
    <div className="flex flex-wrap gap-6 mt-3">
      {STAT_CONFIG.map(({ key, label, color }) => (
        summary[key] !== undefined && (
          <div key={key} className="flex flex-col">
            <span className={`text-2xl font-bold leading-none ${color}`}>
              {summary[key]}
            </span>
            <span className="text-xs text-slate-400 mt-1 whitespace-nowrap">{label}</span>
          </div>
        )
      ))}
    </div>
  );
}

export default function ResultsPanel({ results, sessionId, onReset }) {
  const { fg_data, rm_data, summary, run_date, output_filename } = results;

  return (
    <div>
      {/* Results header card */}
      <div className="bg-white border border-slate-200 rounded-2xl shadow-sm p-5 mb-7 flex flex-col sm:flex-row sm:items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-slate-800">
            Reorder Analysis
            <span className="ml-2 text-sm font-normal text-slate-400">{run_date}</span>
          </h2>
          <SummaryBar summary={summary} />
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <DownloadButton sessionId={sessionId} filename={output_filename} />
          <button
            onClick={onReset}
            className="px-4 py-2 rounded-lg text-sm font-semibold text-slate-600
              border border-slate-200 hover:border-slate-300 hover:bg-slate-50
              transition-colors focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2"
          >
            Start Over
          </button>
        </div>
      </div>

      {/* Tables */}
      <ReorderTable
        title="FG Production Plan"
        columns={FG_COLUMNS}
        data={fg_data}
        actions={
          <button
            onClick={() => { window.location.href = getFgDownloadUrl(sessionId); }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold
              border border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-slate-50
              transition-colors focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-1"
          >
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
            </svg>
            Download FG Plan
          </button>
        }
      />

      <ReorderTable
        title="RM Purchase Orders"
        columns={RM_COLUMNS}
        data={rm_data}
        actions={
          <button
            onClick={() => { window.location.href = getRmDownloadUrl(sessionId); }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold
              border border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-slate-50
              transition-colors focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-1"
          >
            <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
            </svg>
            Download RM Orders
          </button>
        }
      />
    </div>
  );
}
