import { useEffect, useState } from "react";
import API from "../api";

const METHODS = [
  { key: "stft", name: "STFT spectrogram" },
  { key: "cwt", name: "CWT scalogram" },
];

/* US-31 to US-35: time-frequency images and the CNN result of one recording */
export default function EEGImagesPanel({ recordId }) {
  const [open, setOpen] = useState(false);
  const [method, setMethod] = useState("stft");
  const [epoch, setEpoch] = useState(0);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loaded, setLoaded] = useState("");
  const wanted = `${method}-${epoch}`;
  const loading = loaded !== wanted;

  useEffect(() => {
    if (!open || !recordId) return undefined;
    const request = new AbortController();
    API.get(`/ml/records/${recordId}/images`, { params: { method, epoch }, signal: request.signal })
      .then((res) => {
        setData(res.data);
        setError("");
        setLoaded(wanted);
      })
      .catch((err) => {
        if (request.signal.aborted) return;
        setData(null);
        setError(err.response?.data?.detail || "The images could not be loaded.");
        setLoaded(wanted);
      });
    return () => request.abort();
  }, [open, recordId, method, epoch, wanted]);

  const cnn = data?.cnn;
  const seconds = data?.settings?.epoch_seconds ?? 4;

  return (
    <section style={styles.card} aria-label="EEG images and CNN result">
      <div style={styles.row}>
        <div>
          <h3 style={styles.heading}>EEG Images & CNN Result (US-31 to US-35)</h3>
          <p style={styles.text}>Frontal and temporal channels, 0.5–45 Hz</p>
        </div>
        <button type="button" style={styles.button} disabled={!recordId} onClick={() => setOpen(!open)}>
          {open ? "Hide images" : "Show images"}
        </button>
      </div>

      {open && (
        <>
          <div style={{ ...styles.row, justifyContent: "flex-start", marginTop: "14px" }}>
            {METHODS.map((m) => (
              <button
                key={m.key}
                type="button"
                aria-pressed={method === m.key}
                onClick={() => setMethod(m.key)}
                style={{ ...styles.tab, ...(method === m.key ? styles.tabActive : {}) }}
              >
                {m.name}
              </button>
            ))}
            <span role="status" style={styles.text}>{loading ? "Loading..." : ""}</span>
          </div>

          {error && <div role="alert" style={styles.error}>{error}</div>}

          {data && (
            <div style={styles.content}>
              <div style={{ flex: "0 1 420px", minWidth: "260px" }}>
                <div style={styles.picture}>
                  <img src={data.image} alt={`${method.toUpperCase()} images of ${data.channels.length} channels`} style={styles.image} />
                  {data.channels.map((name, i) => (
                    <span key={name} style={{ ...styles.channel, left: `${(i % 3) * 33.33}%`, top: `${Math.floor(i / 3) * 33.33}%` }}>
                      {name}
                    </span>
                  ))}
                </div>
                <label style={{ ...styles.text, display: "block", marginTop: "10px" }}>
                  Clean section {data.epoch + 1} of {data.epochs} ({seconds} s each)
                  <input
                    type="range" min="0" max={data.epochs - 1} value={epoch}
                    onChange={(e) => setEpoch(Number(e.target.value))}
                    style={{ width: "100%" }}
                  />
                </label>
                <p style={styles.text}>
                  In each image, time runs from left to right and frequency from bottom to top. Yellow means more power.
                  {data.settings.epochs_rejected > 0 && ` ${data.settings.epochs_rejected} section(s) with artifacts were left out.`}
                </p>
              </div>

              <div style={styles.result}>
                <div style={styles.text}>CNN result (ResNet18)</div>
                {cnn.available ? (
                  <>
                    <div style={styles.score}>{(cnn.probability * 100).toFixed(1)}%</div>
                    <p style={styles.text}>Depression probability, average of {cnn.epochs} sections</p>
                    <p style={styles.text}>Model: {cnn.version}</p>
                    <p style={styles.text}>AI screening aid only. A clinician must review this result.</p>
                  </>
                ) : (
                  <>
                    <div style={{ ...styles.score, fontSize: "18px" }}>{cnn.message}</div>
                    <p style={styles.text}>No score is shown until a tested model is approved.</p>
                  </>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}

const styles = {
  card: { marginTop: "18px", padding: "18px", borderRadius: "10px", border: "1px solid #e2e8f0", background: "#f8fafc" },
  row: { display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px" },
  heading: { margin: 0, color: "#0f172a", fontSize: "18px" },
  text: { margin: "4px 0 0", color: "#475569", fontSize: "13px", lineHeight: 1.5 },
  button: { background: "#0077cc", color: "#fff", border: "none", padding: "10px 18px", borderRadius: "8px", fontWeight: 600, cursor: "pointer", fontSize: "14px" },
  tab: { background: "#fff", color: "#334155", border: "1px solid #cbd5e1", padding: "8px 14px", borderRadius: "8px", cursor: "pointer", fontSize: "13px", fontWeight: 600 },
  tabActive: { background: "#e0f2fe", borderColor: "#0369a1", color: "#0369a1" },
  error: { marginTop: "12px", background: "#fee2e2", color: "#991b1b", padding: "10px 14px", borderRadius: "8px", fontSize: "13px" },
  content: { display: "flex", flexWrap: "wrap", gap: "20px", marginTop: "14px", alignItems: "flex-start" },
  picture: { position: "relative" },
  image: { width: "100%", display: "block", borderRadius: "8px" },
  channel: { position: "absolute", margin: "4px", padding: "1px 6px", borderRadius: "4px", background: "rgba(15, 23, 42, 0.75)", color: "#fff", fontSize: "12px" },
  result: { flex: "1 1 220px", background: "#fff", border: "1px solid #e2e8f0", borderRadius: "10px", padding: "16px" },
  score: { fontSize: "28px", fontWeight: 700, color: "#0f172a", marginTop: "6px" },
};
