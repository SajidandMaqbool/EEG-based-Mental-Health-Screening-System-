import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { GoogleLogin } from "@react-oauth/google";
import {
  Eye,
  EyeOff,
  Lock,
  Mail,
  ShieldCheck,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  KeyRound,
} from "lucide-react";
import API from "../api";

function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [googleRole, setGoogleRole] = useState("clinician");
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [loading, setLoading] = useState(false);

  // 2FA State
  const [requires2FA, setRequires2FA] = useState(false);
  const [otpCode, setOtpCode] = useState("");

  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setLoading(true);

    try {
      const formData = new URLSearchParams();
      formData.append("username", email);
      formData.append("password", password);

      const res = await API.post("/auth/login", formData, {
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
      });

      // If backend triggers 2FA, switch to OTP screen
      if (res.data?.requires_2fa) {
        setRequires2FA(true);
        setInfo(
          res.data.message ||
            "A 6-digit verification code has been sent to your email."
        );
        return;
      }

      localStorage.setItem("mindpulse_token", res.data.access_token);
      if (res.data.user) {
        localStorage.setItem("mindpulse_user", JSON.stringify(res.data.user));
      }
      navigate("/dashboard");
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Login failed. Please check your credentials."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleVerify2FA = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const res = await API.post("/auth/verify-2fa", {
        email,
        otp_code: otpCode.trim(),
      });

      localStorage.setItem("mindpulse_token", res.data.access_token);
      if (res.data.user) {
        localStorage.setItem("mindpulse_user", JSON.stringify(res.data.user));
      }
      navigate("/dashboard");
    } catch (err) {
      setError(
        err.response?.data?.detail || "Invalid or expired verification code."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleSuccess = async (credentialResponse) => {
    setError("");
    setInfo("");
    setLoading(true);

    try {
      const res = await API.post("/auth/google", {
        credential: credentialResponse.credential,
        role: googleRole,
      });

      if (res.data?.requires_2fa) {
        setEmail(res.data.email || "");
        setRequires2FA(true);
        setInfo(
          res.data.message ||
            "A 6-digit verification code has been sent to your email."
        );
        return;
      }

      localStorage.setItem("mindpulse_token", res.data.access_token);
      if (res.data.user) {
        localStorage.setItem("mindpulse_user", JSON.stringify(res.data.user));
      }
      navigate("/dashboard");
    } catch (err) {
      setError(
        err.response?.data?.detail || "Google login failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.page}>
      {/* LEFT PANEL: Dark Navy Brand & Trust */}
      <div style={styles.leftPanel}>
        <div style={styles.leftGlow} />

        <div style={{ position: "relative", zIndex: 2 }}>
          <Link to="/" style={styles.brandLink}>
            <div style={styles.logoBox}>
              <svg
                width="26"
                height="26"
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
              <div style={{ fontSize: "22px", fontWeight: "800", color: "#fff" }}>
                MindPulse
              </div>
              <div style={{ fontSize: "12px", color: "#94a3b8" }}>
                Clinical EEG Screening System
              </div>
            </div>
          </Link>

          <h2 style={styles.leftHeading}>
            Precision EEG Screening, Built for Clinical Trust.
          </h2>
          <p style={styles.leftSubtext}>
            Unified portal for PMDC-verified clinicians, neuroscience researchers,
            and system administrators.
          </p>

          <div style={styles.trustList}>
            <div style={styles.trustItem}>
              <CheckCircle2 size={18} color="#38bdf8" />
              <span>De-Identified SUBJ-ID Patient Privacy</span>
            </div>
            <div style={styles.trustItem}>
              <CheckCircle2 size={18} color="#38bdf8" />
              <span>PMDC License Verification Gate</span>
            </div>
            <div style={styles.trustItem}>
              <CheckCircle2 size={18} color="#38bdf8" />
              <span>Single-Admin RBAC & 2FA Ready</span>
            </div>
          </div>
        </div>

        {/* Faint SVG EEG Waveform Decoration */}
        <svg
          viewBox="0 0 600 80"
          fill="none"
          style={styles.waveSvg}
        >
          <path
            d="M0 40 H110 L130 15 L155 68 L180 25 L200 50 L220 40 H320 L345 10 L370 72 L395 28 L415 48 L435 40 H600"
            stroke="#38bdf8"
            strokeOpacity="0.22"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>

        <div style={styles.leftFooter}>
          <Link to="/" style={styles.leftFooterLink}>
            <ArrowLeft size={14} /> Back to Home
          </Link>
          <Link to="/guide" style={styles.leftFooterLink}>
            <BookOpen size={14} /> EEG Guidebook
          </Link>
        </div>
      </div>

      {/* RIGHT PANEL: Clean Login / 2FA Form */}
      <div style={styles.rightPanel}>
        <div style={styles.card}>
          {!requires2FA ? (
            <>
              <div style={{ marginBottom: "22px" }}>
                <span style={styles.roleBadge}>
                  Clinician • Researcher • Admin
                </span>
                <h1 style={styles.heading}>Sign in to your workspace</h1>
                <p style={styles.subtext}>
                  Enter your credentials to access the MindPulse portal.
                </p>
              </div>

              {error && <div style={styles.errorBox}>{error}</div>}

              <form onSubmit={handleSubmit}>
                <div style={styles.fieldGroup}>
                  <label style={styles.label}>Email Address</label>
                  <div style={styles.inputWrapper}>
                    <Mail size={16} color="#64748b" style={styles.inputIcon} />
                    <input
                      type="email"
                      placeholder="doctor@mindpulse.com"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      required
                      style={styles.input}
                    />
                  </div>
                </div>

                <div style={styles.fieldGroup}>
                  <label style={styles.label}>Password</label>
                  <div style={styles.inputWrapper}>
                    <Lock size={16} color="#64748b" style={styles.inputIcon} />
                    <input
                      type={showPassword ? "text" : "password"}
                      placeholder="Enter your password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      required
                      style={{ ...styles.input, paddingRight: "40px" }}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((prev) => !prev)}
                      style={styles.eyeBtn}
                      aria-label="Toggle password visibility"
                    >
                      {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                </div>

                <button type="submit" disabled={loading} style={styles.primaryBtn}>
                  {loading ? "Signing in..." : "Sign In"}
                </button>
              </form>

              <div style={styles.divider}>
                <span style={styles.dividerLine} />
                <span style={styles.dividerText}>OR</span>
                <span style={styles.dividerLine} />
              </div>

              <div style={{ marginBottom: "12px" }}>
                <label style={styles.label}>
                  Select Role (for new Google accounts)
                </label>
                <select
                  value={googleRole}
                  onChange={(e) => setGoogleRole(e.target.value)}
                  style={{ ...styles.input, paddingLeft: "12px" }}
                >
                  <option value="clinician">Clinician</option>
                  <option value="technician">Lab Technician</option>
                  <option value="researcher">Researcher</option>
                  <option value="admin">Admin</option>
                </select>
              </div>

              <div style={{ display: "flex", justifyContent: "center" }}>
                <GoogleLogin
                  onSuccess={handleGoogleSuccess}
                  onError={() =>
                    setError("Google login was cancelled or failed.")
                  }
                />
              </div>

              <div style={styles.switchLink}>
                Don&apos;t have an account?{" "}
                <Link to="/register" style={styles.link}>
                  Register here
                </Link>
              </div>
            </>
          ) : (
            /* STEP 2: 2FA OTP VERIFICATION SCREEN */
            <>
              <div style={{ textAlign: "center", marginBottom: "22px" }}>
                <div style={styles.otpIconBox}>
                  <KeyRound size={24} color="#0284c7" />
                </div>
                <h1 style={{ ...styles.heading, fontSize: "22px" }}>
                  Two-Factor Verification
                </h1>
                <p style={styles.subtext}>
                  Enter the 6-digit code sent to <strong>{email}</strong>
                </p>
              </div>

              {info && <div style={styles.infoBox}>{info}</div>}
              {error && <div style={styles.errorBox}>{error}</div>}

              <form onSubmit={handleVerify2FA}>
                <div style={styles.fieldGroup}>
                  <label style={styles.label}>6-Digit Security Code</label>
                  <input
                    type="text"
                    maxLength={6}
                    placeholder="123456"
                    value={otpCode}
                    onChange={(e) =>
                      setOtpCode(e.target.value.replace(/\D/g, ""))
                    }
                    required
                    style={{
                      ...styles.input,
                      paddingLeft: "14px",
                      textAlign: "center",
                      fontSize: "20px",
                      letterSpacing: "6px",
                      fontWeight: "700",
                    }}
                  />
                </div>

                <button type="submit" disabled={loading} style={styles.primaryBtn}>
                  {loading ? "Verifying..." : "Verify & Continue"}
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setRequires2FA(false);
                    setOtpCode("");
                    setError("");
                    setInfo("");
                  }}
                  style={styles.secondaryBtn}
                >
                  ← Back to Sign In
                </button>
              </form>
            </>
          )}

          {/* Security Strip */}
          <div style={styles.securityStrip}>
            <span>
              <ShieldCheck size={12} style={{ verticalAlign: "middle" }} /> TLS
              Encrypted
            </span>
            <span>•</span>
            <span>RBAC Protected</span>
            <span>•</span>
            <span>Audit Logged</span>
          </div>
        </div>
      </div>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))",
    fontFamily:
      "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
  },
  leftPanel: {
    position: "relative",
    background: "#0f172a",
    color: "#ffffff",
    padding: "48px 44px",
    display: "flex",
    flexDirection: "column",
    justifyContent: "space-between",
    overflow: "hidden",
  },
  leftGlow: {
    position: "absolute",
    top: "-100px",
    right: "-100px",
    width: "340px",
    height: "340px",
    borderRadius: "50%",
    background:
      "radial-gradient(circle, rgba(56,189,248,0.18) 0%, rgba(15,23,42,0) 70%)",
  },
  brandLink: {
    display: "inline-flex",
    alignItems: "center",
    gap: "12px",
    textDecoration: "none",
    marginBottom: "44px",
  },
  logoBox: {
    width: "46px",
    height: "46px",
    borderRadius: "12px",
    background: "#1e293b",
    border: "1px solid #334155",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
  },
  leftHeading: {
    fontSize: "30px",
    fontWeight: "800",
    lineHeight: "1.2",
    margin: "0 0 14px",
    letterSpacing: "-0.5px",
  },
  leftSubtext: {
    color: "#94a3b8",
    fontSize: "14.5px",
    lineHeight: "1.6",
    margin: "0 0 28px",
    maxWidth: "400px",
  },
  trustList: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
  },
  trustItem: {
    display: "flex",
    alignItems: "center",
    gap: "10px",
    fontSize: "13.5px",
    color: "#e2e8f0",
    fontWeight: "500",
  },
  waveSvg: {
    width: "100%",
    height: "64px",
    margin: "24px 0",
  },
  leftFooter: {
    position: "relative",
    zIndex: 2,
    display: "flex",
    gap: "20px",
    flexWrap: "wrap",
  },
  leftFooterLink: {
    display: "inline-flex",
    alignItems: "center",
    gap: "6px",
    color: "#cbd5e1",
    textDecoration: "none",
    fontSize: "13px",
    fontWeight: "500",
  },
  rightPanel: {
    background: "#f8fafc",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "36px 24px",
  },
  card: {
    width: "100%",
    maxWidth: "430px",
    background: "#ffffff",
    border: "1px solid #e2e8f0",
    borderRadius: "14px",
    padding: "32px 28px",
    boxShadow: "0 8px 28px rgba(15, 23, 42, 0.06)",
  },
  roleBadge: {
    display: "inline-block",
    background: "#eff6ff",
    color: "#1d4ed8",
    fontSize: "11px",
    fontWeight: "700",
    padding: "4px 10px",
    borderRadius: "999px",
    marginBottom: "10px",
  },
  heading: {
    margin: "0 0 6px",
    fontSize: "24px",
    fontWeight: "800",
    color: "#0f172a",
  },
  subtext: {
    margin: 0,
    fontSize: "13.5px",
    color: "#64748b",
  },
  fieldGroup: {
    marginBottom: "16px",
  },
  label: {
    display: "block",
    fontSize: "12.5px",
    fontWeight: "600",
    color: "#334155",
    marginBottom: "6px",
  },
  inputWrapper: {
    position: "relative",
    display: "flex",
    alignItems: "center",
  },
  inputIcon: {
    position: "absolute",
    left: "12px",
    pointerEvents: "none",
  },
  input: {
    width: "100%",
    padding: "10px 12px 10px 38px",
    borderRadius: "8px",
    border: "1px solid #cbd5e1",
    fontSize: "13.5px",
    color: "#0f172a",
    background: "#ffffff",
    boxSizing: "border-box",
    outline: "none",
  },
  eyeBtn: {
    position: "absolute",
    right: "10px",
    background: "transparent",
    border: "none",
    color: "#64748b",
    cursor: "pointer",
    padding: "4px",
    display: "flex",
  },
  primaryBtn: {
    width: "100%",
    padding: "11px 16px",
    background: "#0f172a",
    color: "#ffffff",
    border: "none",
    borderRadius: "8px",
    fontSize: "14px",
    fontWeight: "600",
    cursor: "pointer",
  },
  secondaryBtn: {
    width: "100%",
    marginTop: "10px",
    padding: "10px 16px",
    background: "#f1f5f9",
    color: "#334155",
    border: "1px solid #cbd5e1",
    borderRadius: "8px",
    fontSize: "13px",
    fontWeight: "600",
    cursor: "pointer",
  },
  divider: {
    display: "flex",
    alignItems: "center",
    gap: "12px",
    margin: "20px 0 16px",
  },
  dividerLine: {
    flex: 1,
    height: "1px",
    background: "#e2e8f0",
  },
  dividerText: {
    fontSize: "11px",
    fontWeight: "700",
    color: "#94a3b8",
  },
  switchLink: {
    marginTop: "20px",
    textAlign: "center",
    fontSize: "13px",
    color: "#475569",
  },
  link: {
    color: "#0284c7",
    fontWeight: "600",
    textDecoration: "none",
  },
  errorBox: {
    background: "#fef2f2",
    color: "#b91c1c",
    border: "1px solid #fecaca",
    padding: "10px 12px",
    borderRadius: "8px",
    fontSize: "12.5px",
    marginBottom: "14px",
  },
  infoBox: {
    background: "#eff6ff",
    color: "#1e40af",
    border: "1px solid #bfdbfe",
    padding: "10px 12px",
    borderRadius: "8px",
    fontSize: "12.5px",
    marginBottom: "14px",
  },
  otpIconBox: {
    width: "52px",
    height: "52px",
    borderRadius: "12px",
    background: "#eff6ff",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    margin: "0 auto 12px",
  },
  securityStrip: {
    marginTop: "22px",
    paddingTop: "14px",
    borderTop: "1px solid #f1f5f9",
    display: "flex",
    justifyContent: "center",
    gap: "8px",
    fontSize: "11px",
    color: "#64748b",
  },
};

export default Login;