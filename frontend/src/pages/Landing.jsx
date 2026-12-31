import { Link } from "react-router-dom";
import {
  Activity,
  UploadCloud,
  Cpu,
  ShieldCheck,
  BookOpen,
  ArrowRight,
  Lock,
  FileText,
  CheckCircle2,
  Bell,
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
        width: "42px",
        height: "42px",
        borderRadius: "10px",
        background: "#0f172a",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        boxShadow: "0 4px 12px rgba(15, 23, 42, 0.16)",
      }}
    >
      <svg
        width="24"
        height="24"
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
    <div style={{ lineHeight: 1.15 }}>
      <div
        style={{
          fontSize: "19px",
          fontWeight: "800",
          color: "#0f172a",
          letterSpacing: "-0.3px",
        }}
      >
        MindPulse
      </div>
      <div style={{ fontSize: "11px", color: "#64748b", fontWeight: "500" }}>
        Clinical EEG Screening System
      </div>
    </div>
  </Link>
);

const pipelineSteps = [
  {
    step: "01",
    icon: UploadCloud,
    title: "Anonymized EEG Upload",
    desc: "PMDC-verified clinicians create de-identified SUBJ-ID profiles and upload .edf, .bdf, .csv, or .txt recordings securely.",
  },
  {
    step: "02",
    icon: Cpu,
    title: "Signal QC & Preprocessing",
    desc: "Automated bandpass filtering (0.5–45 Hz), 50 Hz notch noise removal, and signal quality checks prepare clean brainwave epochs.",
  },
  {
    step: "03",
    icon: Activity,
    title: "AI Risk Screening & Report",
    desc: "Machine learning extracts spectral band-power features to deliver explainable risk scores (Low / Moderate / High) for clinician review.",
  },
];

const complianceItems = [
  { icon: ShieldCheck, label: "PMDC License Verification Gate" },
  { icon: Lock, label: "Single-Admin Separation of Duties" },
  { icon: FileText, label: "De-Identified SUBJ-ID Privacy" },
  { icon: Bell, label: "Real-Time Alerts & Audit Trail" },
];

function Landing() {
  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#f8fafc",
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        color: "#0f172a",
      }}
    >
      {/* Sticky Top Navbar */}
      <header
        style={{
          background: "rgba(255, 255, 255, 0.92)",
          backdropFilter: "blur(10px)",
          borderBottom: "1px solid #e2e8f0",
          position: "sticky",
          top: 0,
          zIndex: 30,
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
            flexWrap: "wrap",
            gap: "12px",
          }}
        >
          <MindPulseLogo />

          <nav
            style={{
              display: "flex",
              alignItems: "center",
              gap: "24px",
              flexWrap: "wrap",
            }}
          >
            <a href="#how-it-works" style={navLinkStyle}>
              How It Works
            </a>
            <a href="#compliance" style={navLinkStyle}>
              Security
            </a>
            <Link
              to="/guide"
              style={{
                ...navLinkStyle,
                display: "inline-flex",
                alignItems: "center",
                gap: "5px",
                color: "#0284c7",
              }}
            >
              <BookOpen size={14} /> EEG Guidebook
            </Link>
          </nav>

          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <Link to="/login" style={outlineBtnStyle}>
              Sign In
            </Link>
            <Link to="/register" style={primaryBtnStyle}>
              Get Started <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section
        style={{
          background:
            "radial-gradient(circle at top right, #e0f2fe 0%, #f8fafc 45%, #f1f5f9 100%)",
          borderBottom: "1px solid #e2e8f0",
          padding: "76px 24px 80px",
        }}
      >
        <div
          style={{
            maxWidth: "1000px",
            margin: "0 auto",
            textAlign: "center",
          }}
        >
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "6px",
              background: "#eff6ff",
              color: "#1d4ed8",
              border: "1px solid #bfdbfe",
              padding: "6px 14px",
              borderRadius: "999px",
              fontSize: "12px",
              fontWeight: "700",
              marginBottom: "22px",
              letterSpacing: "0.3px",
            }}
          >
            <CheckCircle2 size={14} /> CLINICAL-GRADE AI SCREENING PLATFORM
          </span>

          <h1
            style={{
              margin: "0 auto 18px",
              maxWidth: "820px",
              fontSize: "clamp(32px, 5vw, 52px)",
              fontWeight: "800",
              lineHeight: "1.12",
              letterSpacing: "-1px",
              color: "#0f172a",
            }}
          >
            AI-Assisted EEG Mental Health Screening for Modern Clinics
          </h1>

          <p
            style={{
              margin: "0 auto 32px",
              maxWidth: "660px",
              fontSize: "17px",
              color: "#475569",
              lineHeight: "1.65",
            }}
          >
            MindPulse streamlines raw EEG upload, automated artifact filtering,
            and explainable risk screening — built with PMDC license verification,
            role-based access control, and de-identified patient privacy.
          </p>

          <div
            style={{
              display: "flex",
              justifyContent: "center",
              gap: "14px",
              flexWrap: "wrap",
            }}
          >
            <Link
              to="/login"
              style={{
                ...primaryBtnStyle,
                padding: "13px 26px",
                fontSize: "15px",
              }}
            >
              Launch Clinical Portal <ArrowRight size={16} />
            </Link>
            <Link
              to="/guide"
              style={{
                ...outlineBtnStyle,
                padding: "13px 24px",
                fontSize: "15px",
              }}
            >
              <BookOpen size={16} /> Read EEG Guidebook
            </Link>
          </div>
        </div>
      </section>

      {/* Compliance & Trust Strip */}
      <section
        id="compliance"
        style={{
          background: "#ffffff",
          borderBottom: "1px solid #e2e8f0",
          padding: "22px 24px",
        }}
      >
        <div
          style={{
            maxWidth: "1100px",
            margin: "0 auto",
            display: "flex",
            justifyContent: "space-around",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "18px",
          }}
        >
          {complianceItems.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "8px",
                  fontSize: "13px",
                  fontWeight: "600",
                  color: "#334155",
                }}
              >
                <Icon size={17} color="#0284c7" />
                {item.label}
              </div>
            );
          })}
        </div>
      </section>

      {/* Guided 3-Step Pipeline Section */}
      <section
        id="how-it-works"
        style={{
          maxWidth: "1140px",
          margin: "0 auto",
          padding: "72px 24px",
        }}
      >
        <div style={{ textAlign: "center", marginBottom: "44px" }}>
          <h2
            style={{
              margin: "0 0 10px",
              fontSize: "30px",
              fontWeight: "800",
              letterSpacing: "-0.5px",
            }}
          >
            Guided Auto-Shift Screening Pipeline
          </h2>
          <p style={{ margin: 0, color: "#64748b", fontSize: "15px" }}>
            From raw brainwave recording to structured screening insight in three automated steps.
          </p>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(290px, 1fr))",
            gap: "24px",
          }}
        >
          {pipelineSteps.map((p) => {
            const Icon = p.icon;
            return (
              <div
                key={p.step}
                style={{
                  background: "#ffffff",
                  border: "1px solid #e2e8f0",
                  borderRadius: "14px",
                  padding: "28px",
                  boxShadow: "0 2px 10px rgba(15, 23, 42, 0.04)",
                }}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginBottom: "18px",
                  }}
                >
                  <div
                    style={{
                      width: "44px",
                      height: "44px",
                      borderRadius: "10px",
                      background: "#eff6ff",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                    }}
                  >
                    <Icon size={22} color="#0284c7" />
                  </div>
                  <span
                    style={{
                      fontSize: "24px",
                      fontWeight: "800",
                      color: "#e2e8f0",
                    }}
                  >
                    {p.step}
                  </span>
                </div>
                <h3 style={{ margin: "0 0 8px", fontSize: "18px", fontWeight: "700" }}>
                  {p.title}
                </h3>
                <p style={{ margin: 0, color: "#475569", fontSize: "14px", lineHeight: "1.6" }}>
                  {p.desc}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Bottom CTA Banner */}
      <section style={{ padding: "0 24px 72px" }}>
        <div
          style={{
            maxWidth: "1040px",
            margin: "0 auto",
            background: "#0f172a",
            color: "#ffffff",
            borderRadius: "16px",
            padding: "44px 32px",
            textAlign: "center",
          }}
        >
          <h2 style={{ margin: "0 0 10px", fontSize: "26px", fontWeight: "800" }}>
            Ready to explore MindPulse?
          </h2>
          <p
            style={{
              margin: "0 auto 24px",
              maxWidth: "560px",
              color: "#cbd5e1",
              fontSize: "14.5px",
              lineHeight: "1.6",
            }}
          >
            New to EEG analysis? Read our complete EEG Guidebook first, or sign in
            directly to access your role-based MindPulse workspace.
          </p>
          <div style={{ display: "flex", justifyContent: "center", gap: "12px", flexWrap: "wrap" }}>
            <Link
              to="/register"
              style={{
                padding: "11px 22px",
                borderRadius: "8px",
                background: "#38bdf8",
                color: "#0f172a",
                textDecoration: "none",
                fontWeight: "700",
                fontSize: "14px",
              }}
            >
              Create Account
            </Link>
            <Link
              to="/guide"
              style={{
                padding: "11px 22px",
                borderRadius: "8px",
                border: "1px solid #475569",
                color: "#f8fafc",
                textDecoration: "none",
                fontWeight: "600",
                fontSize: "14px",
              }}
            >
              Open Guidebook
            </Link>
          </div>
        </div>
      </section>

      {/* Footer with Medical Disclaimer */}
      <footer
        style={{
          background: "#ffffff",
          borderTop: "1px solid #e2e8f0",
          padding: "24px",
          textAlign: "center",
        }}
      >
        <p style={{ margin: "0 0 6px", fontSize: "12.5px", color: "#64748b" }}>
          <strong>Disclaimer:</strong> MindPulse is an AI clinical screening aid only
          and does not provide a final medical diagnosis. All results must be reviewed
          by a qualified clinician.
        </p>
        <p style={{ margin: 0, fontSize: "12px", color: "#94a3b8" }}>
          © {new Date().getFullYear()} MindPulse Clinical EEG Screening System.
        </p>
      </footer>
    </div>
  );
}

const navLinkStyle = {
  color: "#334155",
  textDecoration: "none",
  fontSize: "13.5px",
  fontWeight: "600",
};

const primaryBtnStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: "6px",
  padding: "9px 18px",
  borderRadius: "8px",
  background: "#0f172a",
  color: "#ffffff",
  textDecoration: "none",
  fontSize: "13.5px",
  fontWeight: "600",
};

const outlineBtnStyle = {
  display: "inline-flex",
  alignItems: "center",
  gap: "6px",
  padding: "9px 18px",
  borderRadius: "8px",
  background: "#ffffff",
  color: "#0f172a",
  border: "1px solid #cbd5e1",
  textDecoration: "none",
  fontSize: "13.5px",
  fontWeight: "600",
};

export default Landing;