/**
 * API client for the reorder backend.
 * All paths are proxied by Vite to http://localhost:8000.
 */

const BASE = "/api/reorder";

async function handleResponse(res) {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore JSON parse errors on error responses
    }
    throw new Error(detail);
  }
  return res.json();
}

/**
 * Upload all 6 input files.
 * @param {FormData} formData - Must contain fields: sales, fg_soh, rm_soh, orders, bom, moq
 * @returns {Promise<{ session_id: string }>}
 */
export async function uploadFiles(formData) {
  const res = await fetch(`${BASE}/upload`, {
    method: "POST",
    body: formData,
  });
  return handleResponse(res);
}

/**
 * Run the reorder analysis for an uploaded session.
 * @param {string} sessionId
 * @param {string|null} runDate - "YYYY-MM-DD" or null for today
 * @returns {Promise<RunResponse>}
 */
export async function runAnalysis(sessionId, runDate) {
  const res = await fetch(`${BASE}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      run_date: runDate || null,
    }),
  });
  return handleResponse(res);
}

/**
 * Create a session pre-loaded with built-in sample data (no file upload required).
 * @returns {Promise<{ session_id: string }>}
 */
export async function uploadSampleData() {
  const res = await fetch(`${BASE}/upload-sample`, { method: "POST" });
  return handleResponse(res);
}

/**
 * Get the download URL for the full Excel workbook (FG + RM + country sheets).
 * Intended for use with window.location.href to trigger browser download.
 * @param {string} sessionId
 * @returns {string}
 */
export function getDownloadUrl(sessionId) {
  return `${BASE}/download/${sessionId}`;
}

/**
 * Get the download URL for just the FG Production Plan sheet.
 * Intended for use with window.location.href to trigger browser download.
 * @param {string} sessionId
 * @returns {string}
 */
export function getFgDownloadUrl(sessionId) {
  return `${BASE}/download-fg/${sessionId}`;
}

/**
 * Get the download URL for just the RM Purchase Orders sheet.
 * Intended for use with window.location.href to trigger browser download.
 * @param {string} sessionId
 * @returns {string}
 */
export function getRmDownloadUrl(sessionId) {
  return `${BASE}/download-rm/${sessionId}`;
}
