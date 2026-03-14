export default function FileUploadField({ name, label, hint, onChange, file }) {
  return (
    <div className="flex flex-col gap-2 p-4 bg-white border border-slate-200 rounded-xl shadow-sm hover:border-blue-300 transition-colors">

      {/* Header: label + sample download */}
      <div className="flex justify-between items-baseline gap-2">
        <label htmlFor={name} className="text-sm font-semibold text-slate-800 leading-tight">
          {label}
          <span className="text-red-500 ml-0.5">*</span>
        </label>
        <a
          href={`/api/reorder/sample-data/${name}`}
          download={`sample_${name}.xlsx`}
          title={`Download sample ${label} file`}
          className="shrink-0 text-xs font-medium text-blue-500 hover:text-blue-700 hover:underline opacity-70 hover:opacity-100 transition-opacity"
        >
          ↓ sample
        </a>
      </div>

      {/* Column hint */}
      <p className="text-xs text-slate-400 font-mono m-0 leading-snug">{hint}</p>

      {/* File picker */}
      <input
        id={name}
        type="file"
        accept=".csv,.xlsx,.xls"
        onChange={(e) => onChange(name, e.target.files[0] || null)}
        className="mt-1 text-sm text-slate-600 cursor-pointer
          file:mr-3 file:py-1 file:px-3
          file:rounded-lg file:border-0
          file:text-xs file:font-semibold
          file:bg-blue-50 file:text-blue-700
          hover:file:bg-blue-100 file:cursor-pointer file:transition-colors"
      />

      {/* Selected filename */}
      {file && (
        <span className="flex items-center gap-1 text-xs font-medium text-emerald-600">
          <svg className="w-3.5 h-3.5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
          </svg>
          {file.name}
        </span>
      )}
    </div>
  );
}
