import { Link } from "react-router-dom";
import {
  ArrowLeft,
  BookOpen,
  Activity,
  UploadCloud,
  ShieldCheck,
  HelpCircle,
  Cpu,
  Lock,
} from "lucide-react";

const MindPulseLogo = () => (
  <Link
    to="/"
    style={{
      display: "flex",
      alignItems: "center",
      gap: "12px",
      textDecoration: "none",
    }}
  >
    <div
      style={{
        width: "40px",
        height: "40px",
        borderRadius: "10px",
        background: "#0f172a",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <svg
        width="22"
        height="22"
        viewBox="0 0 24 24"
        fill="none"
        stroke="#38bdf8"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M2 12h3l2.5-7 4 14 3-10 2.5 3h5" />
      </svg>
    </div>
    <div>
      <div style={{ fontSize: "18px", fontWeight: "800", color: "#0f172a" }}>
        MindPulse
      </div>
      <div style={{ fontSize: "11px", color: "#64748b", fontWeight: "500" }}>
        EEG Guidebook & Docs
      </div>
    </div>
  </Link>
);

const sections = [
  { id: "what-is-eeg", label: "1. What is EEG?" },
  { id: "how-it-works", label: "2. How MindPulse Works" },
  { id: "file-formats", label: "3. Supported File Formats" },
  { id: "privacy", label: "4. Privacy & Compliance" },
  { id: "faq", label: "5. FAQ" },
];

const brainwaves = [
  {
    name: "Delta (δ)",
    freq: "0.5 – 4 Hz",
    state: "Deep sleep & restorative rest",
    color: "#6366f1",
  },
  {
    name: "Theta (θ)",
    freq: "4 – 8 Hz",
    state: "Drowsiness, light sleep, emotional processing",
    color: "#0ea5e9",
  },
  {
    name: "Alpha (α)",
    freq: "8 – 13 Hz",
    state: "Relaxed wakefulness (eyes closed); key marker in depression screening",
    color: "#10b981",
  },
  {
    name: "Beta (β)",
    freq: "13 – 30 Hz",
    state: "Active thinking, focus, alertness & anxiety states",
    color: "#f59e0b",
  },
  {
    name: "Gamma (γ)",
    freq: "30 – 45+ Hz",
    state: "High-level cognitive processing & information binding",
    color: "#ef4444",
  },
];

function Guide() {
  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#f8fafc",
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        color: "#0f172a",
      }}
    >
      {/* Top Navbar */}
      <header
        style={{
          background: "#ffffff",
          borderBottom: "1px solid #e2e8f0",
          position: "sticky",
          top: 0,
          zIndex: 20,
        }}
      >
        <div
          style={{
            maxWidth: "1200px",
            margin: "0 auto",
            padding: "14px 24px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "12px",
          }}
        >
          <MindPulseLogo />
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <Link
              to="/"
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "6px",
                padding: "8px 14px",
                borderRadius: "8px",
                border: "1px solid #cbd5e1",
                color: "#334155",
                textDecoration: "none",
                fontSize: "13px",
                fontWeight: "600",
                background: "#fff",
              }}
            >
              <ArrowLeft size={14} /> Home
            </Link>
            <Link
              to="/login"
              style={{
                padding: "8px 16px",
                borderRadius: "8px",
                background: "#0f172a",
                color: "#ffffff",
                textDecoration: "none",
                fontSize: "13px",
                fontWeight: "600",
              }}
            >
              Sign In
            </Link>
          </div>
        </div>
      </header>

      {/* Main Layout */}
      <div
        style={{
          maxWidth: "1200px",
          margin: "0 auto",
          padding: "36px 24px 72px",
          display: "grid",
          gridTemplateColumns: "240px 1fr",
          gap: "32px",
          alignItems: "start",
        }}
      >
        {/* Sidebar Table of Contents */}
        <aside
          style={{
            position: "sticky",
            top: "88px",
            background: "#ffffff",
            border: "1px solid #e2e8f0",
            borderRadius: "12px",
            padding: "18px",
          }}
        >
          <div
            style={{
              fontSize: "12px",
              fontWeight: "700",
              textTransform: "uppercase",
              color: "#64748b",
              letterSpacing: "0.5px",
              marginBottom: "12px",
              display: "flex",
              alignItems: "center",
              gap: "6px",
            }}
          >
            <BookOpen size={14} /> Contents
          </div>
          <nav style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            {sections.map((s) => (
              <a
                key={s.id}
                href={`#${s.id}`}
                style={{
                  fontSize: "13px",
                  color: "#334155",
                  textDecoration: "none",
                  padding: "6px 8px",
                  borderRadius: "6px",
                  fontWeight: "500",
                }}
              >
                {s.label}
              </a>
            ))}
          </nav>
        </aside>

        {/* Documentation Content */}
        <article style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
          <div style={cardStyle}>
            <span
              style={{
                display: "inline-block",
                background: "#eff6ff",
                color: "#1d4ed8",
                fontSize: "11px",
                fontWeight: "700",
                padding: "4px 10px",
                borderRadius: "999px",
                marginBottom: "10px",
              }}
            >
              DOCUMENTATION & CLINICAL GUIDE
            </span>
            <h1 style={{ margin: "0 0 10px", fontSize: "30px", fontWeight: "800" }}>
              MindPulse & EEG Screening Guidebook
            </h1>
            <p style={{ margin: 0, color: "#475569", fontSize: "15px", lineHeight: "1.65" }}>
              Everything clinicians, researchers, and reviewers need to know about
              Electroencephalography (EEG), signal preprocessing, AI-assisted risk
              screening, and data privacy in MindPulse.
            </p>
          </div>

          {/* Section 1 */}
          <section id="what-is-eeg" style={cardStyle}>
            <h2 style={h2Style}>
              <Activity size={20} color="#0284c7" /> 1. What is EEG?
            </h2>
            <p style={pStyle}>
              Electroencephalography (EEG) is a non-invasive clinical method that
              records electrical activity produced by the brain using small sensors
              (electrodes) placed on the scalp. These signals are grouped into five
              standard frequency bands:
            </p>
            <div style={{ overflowX: "auto", marginTop: "14px" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
                <thead>
                  <tr style={{ background: "#f8fafc", borderBottom: "1px solid #e2e8f0", fontSize: "12px", color: "#475569" }}>
                    <th style={thStyle}>Band</th>
                    <th style={thStyle}>Frequency Range</th>
                    <th style={thStyle}>Associated Brain State</th>
                  </tr>
                </thead>
                <tbody>
                  {brainwaves.map((b) => (
                    <tr key={b.name} style={{ borderBottom: "1px solid #f1f5f9", fontSize: "13px" }}>
                      <td style={{ ...tdStyle, fontWeight: "700", color: b.color }}>{b.name}</td>
                      <td style={{ ...tdStyle, fontWeight: "600" }}>{b.freq}</td>
                      <td style={{ ...tdStyle, color: "#475569" }}>{b.state}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Section 2 */}
          <section id="how-it-works" style={cardStyle}>
            <h2 style={h2Style}>
              <Cpu size={20} color="#0284c7" /> 2. How MindPulse Works
            </h2>
            <p style={pStyle}>
              MindPulse uses a guided 3-stage pipeline to turn raw EEG recordings into
              structured screening insights:
            </p>
            <div style={{ display: "grid", gap: "12px", marginTop: "14px" }}>
              <div style={stepBox}>
                <strong>Step 1 — Anonymized Upload:</strong> Verified clinicians create a
                de-identified <code>SUBJ-XXXX</code> profile and upload raw EEG files. No
                patient names or CNIC/contact info are ever stored.
              </div>
              <div style={stepBox}>
                <strong>Step 2 — Signal QC & Preprocessing:</strong> Automatic bandpass
                filtering (<strong>0.5–45 Hz</strong>), <strong>50 Hz notch</strong>{" "}
                power-line removal, and artifact checks prepare clean epochs for feature
                extraction.
              </div>
              <div style={stepBox}>
                <strong>Step 3 — AI Screening & Report:</strong> Band power,
                asymmetry, Hjorth and coherence features are passed to our trained models to produce a risk indicator
                (Low / Moderate / High) with confidence scores for clinician review.
              </div>
            </div>
          </section>

          {/* Section 3 */}
          <section id="file-formats" style={cardStyle}>
            <h2 style={h2Style}>
              <UploadCloud size={20} color="#0284c7" /> 3. Supported File Formats
            </h2>
            <ul style={{ margin: "10px 0 0", paddingLeft: "20px", color: "#334155", fontSize: "14px", lineHeight: "1.8" }}>
              <li><strong>.edf</strong> — European Data Format (standard clinical EEG)</li>
              <li><strong>.bdf</strong> — BioSemi 24-bit Data Format</li>
              <li><strong>.csv / .txt</strong> — Tabular multi-channel EEG time-series exports</li>
              <li><strong>Max File Size:</strong> 50 MB per recording (batch upload supported)</li>
            </ul>
          </section>

          {/* Section 4 */}
          <section id="privacy" style={cardStyle}>
            <h2 style={h2Style}>
              <ShieldCheck size={20} color="#16a34a" /> 4. Privacy & Compliance
            </h2>
            <div style={{ display: "grid", gap: "10px", marginTop: "12px" }}>
              <div style={stepBox}>
                <Lock size={14} style={{ marginRight: "6px", verticalAlign: "middle" }} />
                <strong>PMDC License Verification Gate:</strong> Only Admin-approved
                clinicians can upload patient EEG recordings.
              </div>
              <div style={stepBox}>
                <strong>Separation of Duties (Single-Admin RBAC):</strong> Admin accounts
                manage user approvals and notifications only — they cannot run clinical
                EEG screenings.
              </div>
              <div style={stepBox}>
                <strong>Audit Trail & Notifications:</strong> Every license upload,
                approval, rejection, or suspension generates a timestamped notification
                and audit entry.
              </div>
            </div>
          </section>

          {/* Section 5 */}
          <section id="faq" style={cardStyle}>
            <h2 style={h2Style}>
              <HelpCircle size={20} color="#0284c7" /> 5. Frequently Asked Questions
            </h2>
            <div style={{ display: "grid", gap: "14px", marginTop: "12px" }}>
              <div>
                <div style={{ fontWeight: "700", fontSize: "14px" }}>
                  Is MindPulse a replacement for a psychiatrist or doctor?
                </div>
                <p style={{ ...pStyle, marginTop: "4px" }}>
                  No. MindPulse is strictly an AI clinical screening aid designed to
                  support qualified professionals. It does not provide a final medical
                  diagnosis.
                </p>
              </div>
              <div>
                <div style={{ fontWeight: "700", fontSize: "14px" }}>
                  Why is my clinician account locked after registration?
                </div>
                <p style={{ ...pStyle, marginTop: "4px" }}>
                  For safety and compliance, new clinician accounts start as{" "}
                  <strong>Pending</strong>. Once you upload your PMDC license and the
                  Admin approves it, you will receive a notification and full access will
                  unlock automatically.
                </p>
              </div>
            </div>
          </section>
        </article>
      </div>
    </div>
  );
}

const cardStyle = {
  background: "#ffffff",
  border: "1px solid #e2e8f0",
  borderRadius: "12px",
  padding: "24px",
  boxShadow: "0 1px 4px rgba(15, 23, 42, 0.04)",
};

const h2Style = {
  margin: "0 0 10px",
  fontSize: "19px",
  fontWeight: "700",
  display: "flex",
  alignItems: "center",
  gap: "8px",
};

const pStyle = {
  margin: 0,
  color: "#475569",
  fontSize: "14px",
  lineHeight: "1.65",
};

const thStyle = { padding: "10px 12px" };
const tdStyle = { padding: "10px 12px" };

const stepBox = {
  background: "#f8fafc",
  border: "1px solid #e2e8f0",
  borderRadius: "8px",
  padding: "12px 14px",
  fontSize: "13.5px",
  color: "#334155",
  lineHeight: "1.6",
};

export default Guide;