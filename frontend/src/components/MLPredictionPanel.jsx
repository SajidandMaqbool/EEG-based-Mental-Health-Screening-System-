import { useState } from "react";
import API from "../api";

function MLPredictionPanel({ recordId }) {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  const handleRunPrediction = async () => {
    if (!recordId) {
      setError("Please select an EEG record from the dropdown above first.");
      return;
    }

    setLoading(true);
    setError("");
    setResult(null);

    try {
      const res = await API.post(`/ml/records/${recordId}/predict`);
      setResult(res.data);
    } catch (err) {
      const detail = err?.response?.data?.detail;
      setError(detail || "ML prediction failed. Make sure the backend and model files are running.");
    } finally {
      setLoading(false);
    }
  };

  const screening = result?.screening_result;
  const isMDD = screening?.prediction === 1;

  return (
    <div
      style={{
        marginTop: "18px",
        padding: "18px",
        borderRadius: "10px",
        border: "1px solid #e2e8f0",
        background: "#f8fafc",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "12px",
        }}
      >
        <div>
          <h3 style={{ margin: 0, color: "#0f172a", fontSize: "18px" }}>
            ML Screening & MDD Prediction (US-21+)
          </h3>
          <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: "13px" }}>
            XGBoost classifier trained on EEG band powers (Delta, Theta, Alpha, Beta, Gamma) • Selected Record ID:{" "}
            <strong>{recordId || "None"}</strong>
          </p>
        </div>

        <button
          type="button"
          onClick={handleRunPrediction}
          disabled={!recordId || loading}
          style={{
            background: !recordId || loading ? "#94a3b8" : "#0077cc",
            color: "#fff",
            border: "none",
            padding: "10px 18px",
            borderRadius: "8px",
            fontWeight: "600",
            cursor: !recordId || loading ? "not-allowed" : "pointer",
            fontSize: "14px",
          }}
        >
          {loading ? "Running Model..." : "Run MDD Prediction (US-21+)"}
        </button>
      </div>

      {error && (
        <div
          style={{
            marginTop: "12px",
            background: "#fee2e2",
            color: "#991b1b",
            padding: "10px 14px",
            borderRadius: "8px",
            fontSize: "13px",
          }}
        >
          {error}
        </div>
      )}

      {screening && (
        <div
          style={{
            marginTop: "16px",
            background: "#ffffff",
            borderRadius: "10px",
            padding: "16px",
            border: `1px solid ${isMDD ? "#fca5a5" : "#86efac"}`,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: "12px",
              marginBottom: "14px",
            }}
          >
            <div>
              <span
                style={{
                  background: isMDD ? "#fee2e2" : "#dcfce7",
                  color: isMDD ? "#991b1b" : "#166534",
                  border: `1px solid ${isMDD ? "#fca5a5" : "#86efac"}`,
                  padding: "5px 12px",
                  borderRadius: "999px",
                  fontWeight: "700",
                  fontSize: "13px",
                }}
              >
                {screening.label}
              </span>
              <div style={{ marginTop: "6px", fontSize: "13px", color: "#475569" }}>
                Subject: <strong>{result.subject_code}</strong> • Record ID: <strong>#{result.record_id}</strong>
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <div style={{ fontSize: "12px", color: "#64748b" }}>Model Confidence</div>
              <div style={{ fontSize: "24px", fontWeight: "700", color: isMDD ? "#dc2626" : "#16a34a" }}>
                {screening.confidence}%
              </div>
            </div>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: "12px",
            }}
          >
            <div style={{ background: "#f0fdf4", padding: "10px 14px", borderRadius: "8px", border: "1px solid #bbf7d0" }}>
              <div style={{ fontSize: "12px", color: "#166534" }}>Healthy Control Probability</div>
              <div style={{ fontSize: "18px", fontWeight: "700", color: "#15803d" }}>
                {screening.probabilities?.healthy}%
              </div>
            </div>
            <div style={{ background: "#fef2f2", padding: "10px 14px", borderRadius: "8px", border: "1px solid #fecaca" }}>
              <div style={{ fontSize: "12px", color: "#991b1b" }}>MDD Risk Probability</div>
              <div style={{ fontSize: "18px", fontWeight: "700", color: "#dc2626" }}>
                {screening.probabilities?.mdd}%
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default MLPredictionPanel;