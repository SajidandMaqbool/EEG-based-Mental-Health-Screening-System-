import { useState } from "react";
import API from "../api";

const BAND_LABELS = [
  { key: "delta", name: "Delta", range: "0.5–4 Hz" },
  { key: "theta", name: "Theta", range: "4–8 Hz" },
  { key: "alpha", name: "Alpha", range: "8–13 Hz" },
  { key: "beta", name: "Beta", range: "13–30 Hz" },
  { key: "gamma", name: "Gamma", range: "30–45 Hz" },
];

function formatActivity(val) {
  if (val === undefined || val === null) return "—";
  return Math.abs(val) < 0.001 ? val.toExponential(2) : val.toFixed(6);
}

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
      setError(
        detail ||
          "ML prediction failed. Make sure the backend and model files are running."
      );
    } finally {
      setLoading(false);
    }
  };

  const screening = result?.screening_result;
  const isMDD = screening?.prediction === 1;
  const deFeatures = screening?.differential_entropy;
  const hjorth = screening?.hjorth_parameters;
  const faa = screening?.frontal_alpha_asymmetry;
  const coherence = screening?.spectral_coherence;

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
            ML Screening & MDD Prediction (US-21+ to US-25)
          </h3>
          <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: "13px" }}>
            XGBoost and SVM classifiers with Band Powers, Differential Entropy, Hjorth Parameters, FAA & Spectral Coherence • Selected Record ID:{" "}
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
                Subject: <strong>{result.subject_code}</strong> • Record ID:{" "}
                <strong>#{result.record_id}</strong>
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <div style={{ fontSize: "12px", color: "#64748b" }}>
                Model Confidence
              </div>
              <div
                style={{
                  fontSize: "24px",
                  fontWeight: "700",
                  color: isMDD ? "#dc2626" : "#16a34a",
                }}
              >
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
            <div
              style={{
                background: "#f0fdf4",
                padding: "10px 14px",
                borderRadius: "8px",
                border: "1px solid #bbf7d0",
              }}
            >
              <div style={{ fontSize: "12px", color: "#166534" }}>
                Healthy Control Probability
              </div>
              <div
                style={{
                  fontSize: "18px",
                  fontWeight: "700",
                  color: "#15803d",
                }}
              >
                {screening.probabilities?.healthy}%
              </div>
            </div>
            <div
              style={{
                background: "#fef2f2",
                padding: "10px 14px",
                borderRadius: "8px",
                border: "1px solid #fecaca",
              }}
            >
              <div style={{ fontSize: "12px", color: "#991b1b" }}>
                MDD Risk Probability
              </div>
              <div
                style={{
                  fontSize: "18px",
                  fontWeight: "700",
                  color: "#dc2626",
                }}
              >
                {screening.probabilities?.mdd}%
              </div>
            </div>
          </div>

          {/* US-36: probability of each classifier and its recorded evaluation */}
          {screening.models && (
            <div style={{ marginTop: "14px", overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px", textAlign: "left" }}>
                <thead>
                  <tr style={{ background: "#f8fafc", color: "#475569" }}>
                    <th style={{ padding: "8px 12px" }}>Model (US-36)</th>
                    <th style={{ padding: "8px 12px" }}>MDD probability</th>
                    <th style={{ padding: "8px 12px" }}>Balanced accuracy in evaluation (95% interval)</th>
                  </tr>
                </thead>
                <tbody>
                  {[["xgboost", "XGBoost"], ["svm", "SVM"]].map(([key, name]) => {
                    const { probability, balanced_accuracy: score } = screening.models[key];
                    return (
                      <tr key={key} style={{ borderTop: "1px solid #e2e8f0" }}>
                        <td style={{ padding: "8px 12px", fontWeight: "600" }}>{name}</td>
                        <td style={{ padding: "8px 12px" }}>{(100 * probability).toFixed(1)}%</td>
                        <td style={{ padding: "8px 12px" }}>
                          {(100 * score.value).toFixed(1)}% ({(100 * score.low).toFixed(0)}–{(100 * score.high).toFixed(0)}%)
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              <p style={{ margin: "6px 0 0", fontSize: "12px", color: "#64748b" }}>
                The risk result above uses XGBoost. Evaluation: 61 people from one hospital.
              </p>
            </div>
          )}

          {/* US-30: AI release and disclaimer this result was produced with */}
          <p style={{ margin: "14px 0 0", fontSize: "12px", color: "#475569", lineHeight: "1.5" }}>
            <strong>AI release:</strong> {screening.model_version || "not recorded"}
            {screening.model_checksum && ` (model file ${screening.model_checksum})`}
            {screening.disclaimer && <><br /><strong>Disclaimer:</strong> {screening.disclaimer}</>}
          </p>

          {/* US-21: Absolute & Relative PSD Table */}
          {screening.psd_table && (
            <div style={{ marginTop: "16px", paddingTop: "14px", borderTop: "1px solid #e2e8f0", overflowX: "auto" }}>
              <h4 style={{ margin: "0 0 10px", fontSize: "15px", color: "#0f172a" }}>
                Power Spectral Density — Welch (US-21)
              </h4>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px", textAlign: "left" }}>
                <thead>
                  <tr style={{ background: "#f8fafc", color: "#475569" }}>
                    <th style={{ padding: "8px 12px" }}>Band</th>
                    <th style={{ padding: "8px 12px" }}>Range (Hz)</th>
                    <th style={{ padding: "8px 12px" }}>Absolute power (µV²)</th>
                    <th style={{ padding: "8px 12px" }}>Relative power</th>
                  </tr>
                </thead>
                <tbody>
                  {screening.psd_table.map((row) => (
                    <tr key={row.band} style={{ borderTop: "1px solid #e2e8f0" }}>
                      <td style={{ padding: "8px 12px", textTransform: "capitalize", fontWeight: "600" }}>{row.band}</td>
                      <td style={{ padding: "8px 12px" }}>{row.range_hz}</td>
                      <td style={{ padding: "8px 12px" }}>{row.absolute_uv2}</td>
                      <td style={{ padding: "8px 12px" }}>{row.relative_percent}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* US-22: Differential Entropy Section */}
          {deFeatures && (
            <div
              style={{
                marginTop: "16px",
                paddingTop: "14px",
                borderTop: "1px solid #e2e8f0",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "8px",
                  marginBottom: "10px",
                }}
              >
                <h4 style={{ margin: 0, fontSize: "15px", color: "#0f172a" }}>
                  Differential Entropy (DE) by Frequency Band (US-22)
                </h4>
                <span
                  style={{
                    fontSize: "11px",
                    fontWeight: "600",
                    color: "#0369a1",
                    background: "#e0f2fe",
                    padding: "3px 10px",
                    borderRadius: "999px",
                  }}
                >
                  DE = ½ ln(2πeσ²)
                </span>
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
                  gap: "10px",
                }}
              >
                {BAND_LABELS.map((band) => {
                  const meanVal = deFeatures[`${band.key}_de_mean`];
                  const stdVal = deFeatures[`${band.key}_de_std`];
                  return (
                    <div
                      key={band.key}
                      style={{
                        background: "#f8fafc",
                        border: "1px solid #e2e8f0",
                        borderRadius: "8px",
                        padding: "10px 12px",
                      }}
                    >
                      <div
                        style={{
                          fontSize: "12px",
                          fontWeight: "700",
                          color: "#334155",
                        }}
                      >
                        {band.name}
                      </div>
                      <div
                        style={{
                          fontSize: "11px",
                          color: "#64748b",
                          marginBottom: "6px",
                        }}
                      >
                        {band.range}
                      </div>
                      <div
                        style={{
                          fontSize: "15px",
                          fontWeight: "700",
                          color: "#0284c7",
                        }}
                      >
                        {meanVal !== undefined ? meanVal : "—"}
                      </div>
                      <div
                        style={{
                          fontSize: "11px",
                          color: "#475569",
                          marginTop: "2px",
                        }}
                      >
                        std: {stdVal !== undefined ? stdVal : "—"}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* US-23: Hjorth Parameters Section */}
          {hjorth && (
            <div
              style={{
                marginTop: "16px",
                paddingTop: "14px",
                borderTop: "1px solid #e2e8f0",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "8px",
                  marginBottom: "10px",
                }}
              >
                <h4 style={{ margin: 0, fontSize: "15px", color: "#0f172a" }}>
                  Hjorth Parameters — Time-Domain Dynamics (US-23)
                </h4>
                <span
                  style={{
                    fontSize: "11px",
                    fontWeight: "600",
                    color: "#6d28d9",
                    background: "#ede9fe",
                    padding: "3px 10px",
                    borderRadius: "999px",
                  }}
                >
                  {hjorth.channel_count} Channels Analyzed
                </span>
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
                  gap: "10px",
                }}
              >
                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    padding: "10px 12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "12px",
                      fontWeight: "700",
                      color: "#334155",
                    }}
                  >
                    Activity
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#64748b",
                      marginBottom: "6px",
                    }}
                  >
                    Signal Variance (µV²)
                  </div>
                  <div
                    style={{
                      fontSize: "15px",
                      fontWeight: "700",
                      color: "#7c3aed",
                    }}
                  >
                    {formatActivity(hjorth.activity_mean)}
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#475569",
                      marginTop: "2px",
                    }}
                  >
                    std: {formatActivity(hjorth.activity_std)}
                  </div>
                </div>

                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    padding: "10px 12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "12px",
                      fontWeight: "700",
                      color: "#334155",
                    }}
                  >
                    Mobility
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#64748b",
                      marginBottom: "6px",
                    }}
                  >
                    Mean Frequency Estimate
                  </div>
                  <div
                    style={{
                      fontSize: "15px",
                      fontWeight: "700",
                      color: "#7c3aed",
                    }}
                  >
                    {hjorth.mobility_mean ?? "—"}
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#475569",
                      marginTop: "2px",
                    }}
                  >
                    std: {hjorth.mobility_std ?? "—"}
                  </div>
                </div>

                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    padding: "10px 12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "12px",
                      fontWeight: "700",
                      color: "#334155",
                    }}
                  >
                    Complexity
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#64748b",
                      marginBottom: "6px",
                    }}
                  >
                    Waveform Bandwidth Ratio
                  </div>
                  <div
                    style={{
                      fontSize: "15px",
                      fontWeight: "700",
                      color: "#7c3aed",
                    }}
                  >
                    {hjorth.complexity_mean ?? "—"}
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#475569",
                      marginTop: "2px",
                    }}
                  >
                    std: {hjorth.complexity_std ?? "—"}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* US-24: Frontal Alpha Asymmetry Section */}
          {faa && (
            <div
              style={{
                marginTop: "16px",
                paddingTop: "14px",
                borderTop: "1px solid #e2e8f0",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "8px",
                  marginBottom: "10px",
                }}
              >
                <h4 style={{ margin: 0, fontSize: "15px", color: "#0f172a" }}>
                  Frontal Alpha Asymmetry — FAA (US-24)
                </h4>
                <span
                  style={{
                    fontSize: "11px",
                    fontWeight: "600",
                    color: "#0f766e",
                    background: "#ccfbf1",
                    padding: "3px 10px",
                    borderRadius: "999px",
                  }}
                >
                  FAA = ln(Right) − ln(Left)
                </span>
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
                  gap: "10px",
                }}
              >
                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    padding: "10px 12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "12px",
                      fontWeight: "700",
                      color: "#334155",
                    }}
                  >
                    F3 / F4 Pair
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#64748b",
                      marginBottom: "6px",
                    }}
                  >
                    Mid-Frontal Alpha
                  </div>
                  <div
                    style={{
                      fontSize: "15px",
                      fontWeight: "700",
                      color: "#0d9488",
                    }}
                  >
                    {faa.F3_F4 !== null && faa.F3_F4 !== undefined
                      ? faa.F3_F4
                      : "N/A"}
                  </div>
                </div>

                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    padding: "10px 12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "12px",
                      fontWeight: "700",
                      color: "#334155",
                    }}
                  >
                    F7 / F8 Pair
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#64748b",
                      marginBottom: "6px",
                    }}
                  >
                    Lateral-Frontal Alpha
                  </div>
                  <div
                    style={{
                      fontSize: "15px",
                      fontWeight: "700",
                      color: "#0d9488",
                    }}
                  >
                    {faa.F7_F8 !== null && faa.F7_F8 !== undefined
                      ? faa.F7_F8
                      : "N/A"}
                  </div>
                </div>

                <div
                  style={{
                    background: "#f0fdfa",
                    border: "1px solid #99f6e4",
                    borderRadius: "8px",
                    padding: "10px 12px",
                  }}
                >
                  <div
                    style={{
                      fontSize: "12px",
                      fontWeight: "700",
                      color: "#115e59",
                    }}
                  >
                    Mean FAA Index
                  </div>
                  <div
                    style={{
                      fontSize: "11px",
                      color: "#0f766e",
                      marginBottom: "6px",
                    }}
                  >
                    Clinical Biomarker
                  </div>
                  <div
                    style={{
                      fontSize: "15px",
                      fontWeight: "700",
                      color: "#0f766e",
                    }}
                  >
                    {faa.mean_faa !== null && faa.mean_faa !== undefined
                      ? faa.mean_faa
                      : "N/A"}
                  </div>
                </div>
              </div>

              <div
                style={{ marginTop: "8px", fontSize: "12px", color: "#475569" }}
              >
                <strong>Interpretation:</strong> {faa.interpretation}
              </div>
            </div>
          )}

          {/* US-25: Inter-Hemispheric Spectral Coherence Section */}
          {coherence && (
            <div
              style={{
                marginTop: "16px",
                paddingTop: "14px",
                borderTop: "1px solid #e2e8f0",
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "8px",
                  marginBottom: "10px",
                }}
              >
                <h4 style={{ margin: 0, fontSize: "15px", color: "#0f172a" }}>
                  Inter-Hemispheric Spectral Coherence (US-25)
                </h4>
                <span
                  style={{
                    fontSize: "11px",
                    fontWeight: "600",
                    color: "#9a3412",
                    background: "#ffedd5",
                    padding: "3px 10px",
                    borderRadius: "999px",
                  }}
                >
                  {coherence.pair_count} Hemisphere Pairs • Overall:{" "}
                  {coherence.overall_coherence ?? "N/A"}
                </span>
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))",
                  gap: "10px",
                }}
              >
                {BAND_LABELS.map((band) => {
                  const val = coherence.bands?.[band.key];
                  return (
                    <div
                      key={band.key}
                      style={{
                        background: "#fff7ed",
                        border: "1px solid #fed7aa",
                        borderRadius: "8px",
                        padding: "10px 12px",
                      }}
                    >
                      <div
                        style={{
                          fontSize: "12px",
                          fontWeight: "700",
                          color: "#7c2d12",
                        }}
                      >
                        {band.name}
                      </div>
                      <div
                        style={{
                          fontSize: "11px",
                          color: "#9a3412",
                          marginBottom: "6px",
                        }}
                      >
                        {band.range}
                      </div>
                      <div
                        style={{
                          fontSize: "15px",
                          fontWeight: "700",
                          color: "#c2410c",
                        }}
                      >
                        {val !== null && val !== undefined ? val : "—"}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div
                style={{ marginTop: "8px", fontSize: "12px", color: "#475569" }}
              >
                <strong>Connectivity Status:</strong> {coherence.interpretation}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default MLPredictionPanel;
