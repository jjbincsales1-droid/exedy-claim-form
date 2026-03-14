export default function ErrorAlert({ message, onDismiss }) {
  if (!message) return null;
  return (
    <div className="flex items-start gap-3 px-4 py-3 mb-5 bg-red-50 border border-red-200 rounded-xl text-sm text-red-800">
      <span className="text-red-500 text-base shrink-0 mt-0.5">⚠</span>
      <span className="flex-1">{message}</span>
      {onDismiss && (
        <button
          onClick={onDismiss}
          aria-label="Dismiss"
          className="shrink-0 text-red-400 hover:text-red-600 text-base leading-none font-bold transition-colors"
        >
          ✕
        </button>
      )}
    </div>
  );
}
