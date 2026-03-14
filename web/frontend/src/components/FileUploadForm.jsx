import { useState } from "react";
import FileUploadField from "./FileUploadField";
import ErrorAlert from "./ErrorAlert";

const FILE_FIELDS = [
  {
    name: "sales",
    label: "Sales History",
    hint: "item_id · month (YYYY-MM) · qty_sold",
  },
  {
    name: "fg_soh",
    label: "Finished Goods — Stock on Hand",
    hint: "item_id · qty_on_hand",
  },
  {
    name: "rm_soh",
    label: "Raw Materials — Stock on Hand",
    hint: "item_id · qty_on_hand",
  },
  {
    name: "on_order",
    label: "Stock on Order",
    hint: "item_id · qty_on_order",
  },
  {
    name: "backorders",
    label: "Backorders",
    hint: "item_id · qty_backordered",
  },
  {
    name: "bom",
    label: "Bill of Materials",
    hint: "fg_item_id · rm_item_id · qty_per_unit",
  },
  {
    name: "moq",
    label: "Supplier Price List (MOQs)",
    hint: "item_id · moq · country_of_origin",
  },
];

export default function FileUploadForm({ onSubmit, onSampleRun, step, error }) {
  const [files, setFiles] = useState({});
  const [runDate, setRunDate] = useState("");

  function handleFileChange(name, file) {
    setFiles((prev) => ({ ...prev, [name]: file }));
  }

  const allFilesSelected = FILE_FIELDS.every((f) => files[f.name]);
  const isLoading = step === "uploading" || step === "running";
  const remaining = FILE_FIELDS.filter((f) => !files[f.name]).length;

  function handleSubmit(e) {
    e.preventDefault();
    if (!allFilesSelected || isLoading) return;
    const formData = new FormData();
    FILE_FIELDS.forEach((f) => formData.append(f.name, files[f.name]));
    onSubmit(formData, runDate || null);
  }

  return (
    <form onSubmit={handleSubmit} className="max-w-4xl">

      {/* Intro bar */}
      <div className="flex items-start justify-between mb-6 gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-800">Upload Input Files</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Upload all 7 files (CSV or Excel) to run the monthly reorder analysis.
          </p>
        </div>
        <a
          href="/api/reorder/sample-data"
          download="reorder_sample_data.xlsx"
          className="shrink-0 inline-flex items-center gap-1.5 text-sm font-medium text-blue-600 hover:text-blue-800 hover:underline whitespace-nowrap"
        >
          <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
          </svg>
          Download all sample data
        </a>
      </div>

      {/* Error */}
      {error && <ErrorAlert message={error} />}

      {/* File grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-5">
        {FILE_FIELDS.map((field) => (
          <FileUploadField
            key={field.name}
            {...field}
            file={files[field.name]}
            onChange={handleFileChange}
          />
        ))}
      </div>

      {/* Run date */}
      <div className="flex items-center gap-3 mb-5">
        <label htmlFor="runDate" className="text-sm font-semibold text-slate-700 whitespace-nowrap">
          Run Date
          <span className="font-normal text-slate-400 ml-1">(optional — defaults to today)</span>
        </label>
        <input
          id="runDate"
          type="date"
          value={runDate}
          onChange={(e) => setRunDate(e.target.value)}
          className="px-3 py-1.5 text-sm border border-slate-300 rounded-lg text-slate-700
            focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
        />
      </div>

      {/* Submit */}
      <button
        type="submit"
        disabled={!allFilesSelected || isLoading}
        className="w-full py-3 px-6 rounded-xl text-base font-semibold text-white
          bg-blue-600 hover:bg-blue-700 active:bg-blue-800
          disabled:bg-blue-300 disabled:cursor-not-allowed
          transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
      >
        {step === "uploading"
          ? "Uploading files…"
          : step === "running"
          ? "Running analysis…"
          : "Run Reorder Analysis"}
      </button>

      {/* Remaining hint */}
      {!allFilesSelected && (
        <p className="text-center mt-2 text-sm text-slate-400">
          {remaining} file{remaining !== 1 ? "s" : ""} still needed
        </p>
      )}

      {/* Divider */}
      <div className="flex items-center gap-3 my-4">
        <div className="flex-1 h-px bg-slate-200" />
        <span className="text-xs text-slate-400 font-medium">or</span>
        <div className="flex-1 h-px bg-slate-200" />
      </div>

      {/* Sample data run */}
      <button
        type="button"
        disabled={isLoading}
        onClick={() => onSampleRun(runDate || null)}
        className="w-full py-2.5 px-6 rounded-xl text-sm font-semibold
          border-2 border-dashed border-slate-300 text-slate-500
          hover:border-blue-400 hover:text-blue-600 hover:bg-blue-50
          disabled:opacity-50 disabled:cursor-not-allowed
          transition-colors focus:outline-none focus:ring-2 focus:ring-blue-400 focus:ring-offset-2
          flex items-center justify-center gap-2"
      >
        <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round"
            d="M9.75 3.104v5.714a2.25 2.25 0 01-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 014.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15M14.25 3.104c.251.023.501.05.75.082M19.8 15a48.11 48.11 0 00-7.894-.538M19.8 15l-1.579 2.482M5 14.5L3.42 17M5 14.5a48.13 48.13 0 017.894-.538m0 0l-1.579 2.482m1.579-2.482L12 19.5m0 0l-1.421-2.518M12 19.5l1.421-2.518" />
        </svg>
        {isLoading ? "Running…" : "Run with sample data"}
      </button>
      <p className="text-center mt-1.5 text-xs text-slate-400">
        Uses built-in sample files — no upload required
      </p>
    </form>
  );
}
