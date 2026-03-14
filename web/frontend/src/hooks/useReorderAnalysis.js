/**
 * State machine hook for the upload → run → results flow.
 *
 * States: idle | uploading | running | results | error
 */

import { useState, useCallback } from "react";
import { uploadFiles as apiUpload, uploadSampleData as apiUploadSample, runAnalysis as apiRun } from "../api/reorderApi";

export default function useReorderAnalysis() {
  const [state, setState] = useState({
    step: "idle",       // idle | uploading | running | results | error
    sessionId: null,
    results: null,
    error: null,
  });

  /**
   * Upload files then immediately run the analysis.
   * @param {FormData} formData
   * @param {string|null} runDate
   */
  const uploadAndRun = useCallback(async (formData, runDate) => {
    // Step 1: Upload
    setState({ step: "uploading", sessionId: null, results: null, error: null });
    let sessionId;
    try {
      const uploadResult = await apiUpload(formData);
      sessionId = uploadResult.session_id;
    } catch (err) {
      setState({ step: "error", sessionId: null, results: null, error: err.message });
      return;
    }

    // Step 2: Run analysis
    setState((s) => ({ ...s, step: "running", sessionId }));
    try {
      const results = await apiRun(sessionId, runDate);
      setState({ step: "results", sessionId, results, error: null });
    } catch (err) {
      setState({ step: "error", sessionId, results: null, error: err.message });
    }
  }, []);

  /**
   * Skip the file upload step — use built-in sample data instead.
   * Hits /upload-sample, then runs the analysis exactly like uploadAndRun.
   * @param {string|null} runDate
   */
  const runSampleData = useCallback(async (runDate) => {
    setState({ step: "uploading", sessionId: null, results: null, error: null });
    let sessionId;
    try {
      const uploadResult = await apiUploadSample();
      sessionId = uploadResult.session_id;
    } catch (err) {
      setState({ step: "error", sessionId: null, results: null, error: err.message });
      return;
    }

    setState((s) => ({ ...s, step: "running", sessionId }));
    try {
      const results = await apiRun(sessionId, runDate);
      setState({ step: "results", sessionId, results, error: null });
    } catch (err) {
      setState({ step: "error", sessionId, results: null, error: err.message });
    }
  }, []);

  const reset = useCallback(() => {
    setState({ step: "idle", sessionId: null, results: null, error: null });
  }, []);

  return { state, uploadAndRun, runSampleData, reset };
}
