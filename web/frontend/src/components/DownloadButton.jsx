import { getDownloadUrl } from "../api/reorderApi";

export default function DownloadButton({ sessionId, filename }) {
  function handleDownload() {
    window.location.href = getDownloadUrl(sessionId);
  }

  return (
    <button
      onClick={handleDownload}
      className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold
        bg-blue-600 text-white hover:bg-blue-700 active:bg-blue-800
        transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
    >
      <svg className="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
        <path strokeLinecap="round" strokeLinejoin="round" d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5 5-5M12 15V3" />
      </svg>
      Download {filename}
    </button>
  );
}
