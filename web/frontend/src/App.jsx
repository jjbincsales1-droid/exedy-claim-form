import useReorderAnalysis from "./hooks/useReorderAnalysis";
import FileUploadForm from "./components/FileUploadForm";
import ResultsPanel from "./components/ResultsPanel";

export default function App() {
  const { state, uploadAndRun, runSampleData, reset } = useReorderAnalysis();

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-slate-900 shadow-lg">
        <div className="max-w-7xl mx-auto px-6 py-5 flex items-center gap-4">
          <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center shrink-0">
            <svg className="w-5 h-5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2.5}>
              <path strokeLinecap="round" strokeLinejoin="round" d="M3 7h18M3 12h18M3 17h18" />
            </svg>
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">
              Monthly Reorder Analysis
            </h1>
            <p className="text-slate-400 text-sm mt-0.5">
              ABC/D classification · BOM explosion · MOQ-adjusted order recommendations
            </p>
          </div>
        </div>
        <div className="h-0.5 bg-gradient-to-r from-blue-600 via-blue-400 to-transparent" />
      </header>

      {/* Main */}
      <main className="max-w-7xl mx-auto px-6 py-8">
        {state.step !== "results" ? (
          <FileUploadForm
            onSubmit={uploadAndRun}
            onSampleRun={runSampleData}
            step={state.step}
            error={state.error}
          />
        ) : (
          <ResultsPanel
            results={state.results}
            sessionId={state.sessionId}
            onReset={reset}
          />
        )}
      </main>
    </div>
  );
}
