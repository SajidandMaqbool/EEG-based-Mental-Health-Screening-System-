import { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";
import API from "../api";

const cell = { padding: "10px 12px" };
const title = { margin: "0 0 4px", fontSize: "17px", fontWeight: "700" };
const hint = { color: "#64748b", fontSize: "13px", margin: "0 0 16px" };
const label = { display: "grid", gap: "5px", fontSize: "12px", fontWeight: "600", color: "#334155" };
const errorText = (err, fallback) => {
  const detail = err.response?.data?.detail;
  return Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail || fallback;
};

const Notice = ({ text }) =>
  text ? <p role="status" style={{ fontSize: "13px", color: "#334155" }}>{text}</p> : null;

const Table = ({ heads, children }) => (
  <div style={{ overflowX: "auto", border: "1px solid #e2e8f0", borderRadius: "8px", background: "#fff" }}>
    <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left", fontSize: "13px" }}>
      <thead>
        <tr style={{ background: "#f8fafc", fontSize: "12px", color: "#475569" }}>
          {heads.map((head) => <th key={head} style={cell}>{head}</th>)}
        </tr>
      </thead>
      <tbody>{children}</tbody>
    </table>
  </div>
);

const row = { borderTop: "1px solid #f1f5f9", verticalAlign: "top" };

function formatBytes(bytes) {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(unit ? 1 : 0)} ${units[unit]}`;
}

// US-27: live counters, refreshed every 15 seconds
export function AnalyticsPanel({ styles }) {
  const [data, setData] = useState(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    const load = () =>
      API.get("/admin/analytics", { headers: { "X-Background": "1" } })
        .then((res) => {
          setData(res.data);
          setNotice("");
        })
        .catch(() => setNotice("Could not load analytics."));
    load();
    const timer = setInterval(load, 15000);
    return () => clearInterval(timer);
  }, []);

  const cards = data && [
    ["Clinicians registered", data.clinicians_registered, `${data.clinicians_approved} approved`],
    ["Active clinics / labs", data.clinics_active, "US-29 clinics"],
    ["EEG screenings processed", data.screenings_processed, `${data.recordings_total} uploaded, ${data.screenings_failed} failed`],
    ["Storage used", formatBytes(data.storage_bytes), "EEG files and licenses"],
  ];
  return (
    <div style={{ marginBottom: "22px" }}>
      <Notice text={notice} />
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: "16px" }}>
        {cards?.map(([name, value, note]) => (
          <div key={name} style={styles.card}>
            <div style={{ fontSize: "12px", fontWeight: "600", color: "#64748b" }}>{name}</div>
            <div style={{ fontSize: "28px", fontWeight: "800", marginTop: "6px" }}>{value}</div>
            <div style={{ fontSize: "12px", color: "#64748b" }}>{note}</div>
          </div>
        ))}
      </div>
    </div>
  );
}

// US-28: read-only audit trail
export function AuditLogPanel({ styles }) {
  const empty = { action: "", email: "", start_date: "", end_date: "", failed_only: false };
  const [filters, setFilters] = useState(empty);
  const [page, setPage] = useState(1);
  const [data, setData] = useState(null);
  const [notice, setNotice] = useState("");
  const params = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
  const query = JSON.stringify({ ...params, page });

  useEffect(() => {
    const timer = setTimeout(() => {
      API.get("/admin/audit-logs", { params: JSON.parse(query) })
        .then((res) => {
          setData(res.data);
          setNotice("");
        })
        .catch((err) => setNotice(errorText(err, "Could not load audit logs.")));
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);

  const change = (name) => (e) => {
    const value = e.target.type === "checkbox" ? e.target.checked : e.target.value;
    setFilters((prev) => ({ ...prev, [name]: value }));
    setPage(1);
  };

  const download = async () => {
    try {
      const res = await API.get("/admin/audit-logs/export", { params, responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "audit_logs.csv";
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      setNotice("Export failed.");
    }
  };

  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  return (
    <div style={styles.card}>
      <h3 style={title}>Security Audit Logs (US-28)</h3>
      <p style={hint}>Entries cannot be edited or deleted. Exports are logged too.</p>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: "12px", alignItems: "end", marginBottom: "14px" }}>
        <label style={label}>
          User email
          <input value={filters.email} onChange={change("email")} style={styles.input} />
        </label>
        <label style={label}>
          Action
          <select value={filters.action} onChange={change("action")} style={styles.input}>
            <option value="">All actions</option>
            {data?.actions.map((action) => <option key={action}>{action}</option>)}
          </select>
        </label>
        <label style={label}>
          From
          <input type="date" value={filters.start_date} onChange={change("start_date")} style={styles.input} />
        </label>
        <label style={label}>
          To
          <input type="date" value={filters.end_date} onChange={change("end_date")} style={styles.input} />
        </label>
        <label style={{ fontSize: "13px", paddingBottom: "10px" }}>
          <input type="checkbox" checked={filters.failed_only} onChange={change("failed_only")} /> Failed logins only
        </label>
        <button type="button" onClick={download} style={styles.secondary}>
          <Download size={14} /> Export CSV
        </button>
      </div>
      <Notice text={notice} />
      <Table heads={["Time", "User", "Action", "Details"]}>
        {data?.logs.length === 0 && (
          <tr><td colSpan="4" style={{ ...cell, textAlign: "center", color: "#64748b" }}>No matching entries.</td></tr>
        )}
        {data?.logs.map((log) => (
          <tr key={log.id} style={row}>
            <td style={{ ...cell, whiteSpace: "nowrap" }}>
              {new Date(/Z|[+-]\d\d:\d\d$/.test(log.created_at) ? log.created_at : `${log.created_at}Z`).toLocaleString()}
            </td>
            <td style={cell}>{log.user_email || "Unknown"}</td>
            <td style={{ ...cell, fontWeight: "600", color: /FAILED|BLOCKED/.test(log.action) ? "#b91c1c" : "#0f172a" }}>{log.action}</td>
            <td style={{ ...cell, color: "#475569" }}>{log.details}</td>
          </tr>
        ))}
      </Table>
      <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: "10px", marginTop: "12px", fontSize: "13px" }}>
        <button type="button" disabled={page <= 1} onClick={() => setPage(page - 1)} style={styles.secondary}>Previous</button>
        Page {page} of {pages}
        <button type="button" disabled={page >= pages} onClick={() => setPage(page + 1)} style={styles.secondary}>Next</button>
      </div>
    </div>
  );
}

// US-29: clinics, and who works where
export function ClinicsPanel({ styles }) {
  const [clinics, setClinics] = useState([]);
  const [users, setUsers] = useState([]);
  const [form, setForm] = useState({ name: "", city: "" });
  const [notice, setNotice] = useState("");

  const load = useCallback(
    () =>
      Promise.all([API.get("/admin/clinics"), API.get("/auth/admin/users")])
        .then(([clinicRes, userRes]) => {
          setClinics(clinicRes.data);
          setUsers(userRes.data.filter((u) => u.role !== "admin"));
        })
        .catch(() => setNotice("Could not load clinics.")),
    []
  );
  useEffect(() => {
    load();
  }, [load]);

  const run = async (request, success) => {
    try {
      await request();
      setNotice(success);
      await load();
      return true;
    } catch (err) {
      setNotice(errorText(err, "Could not save the change."));
      return false;
    }
  };

  const create = async (e) => {
    e.preventDefault();
    const saved = await run(
      () => API.post("/admin/clinics", { name: form.name, city: form.city || null }),
      `${form.name} created.`
    );
    if (saved) setForm({ name: "", city: "" });
  };

  const assign = (user, clinicId, supervisorId) =>
    run(
      () => API.patch(`/admin/users/${user.id}/assignment`, { clinic_id: clinicId || null, supervisor_id: supervisorId || null }),
      `${user.full_name} updated.`
    );

  return (
    <div style={styles.card}>
      <h3 style={title}>Clinics & Staff (US-29)</h3>
      <p style={hint}>Staff only see screenings that belong to their own clinic.</p>
      <form onSubmit={create} style={{ display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "end", marginBottom: "14px" }}>
        <label style={{ ...label, flex: "2 1 220px" }}>
          Clinic name
          <input required minLength={2} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} style={styles.input} />
        </label>
        <label style={{ ...label, flex: "1 1 140px" }}>
          City
          <input value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} style={styles.input} />
        </label>
        <button type="submit" style={styles.primary}>Add clinic</button>
      </form>
      <Notice text={notice} />
      <Table heads={["Clinic", "City", "Staff", "Status", "Action"]}>
        {clinics.length === 0 && (
          <tr><td colSpan="5" style={{ ...cell, textAlign: "center", color: "#64748b" }}>No clinics yet.</td></tr>
        )}
        {clinics.map((c) => (
          <tr key={c.id} style={row}>
            <td style={{ ...cell, fontWeight: "600" }}>{c.name}</td>
            <td style={cell}>{c.city || "—"}</td>
            <td style={cell}>{c.staff_count}</td>
            <td style={cell}>{c.is_active ? "Active" : "Inactive"}</td>
            <td style={cell}>
              <button
                type="button"
                style={styles.secondary}
                onClick={() => run(() => API.put(`/admin/clinics/${c.id}`, { name: c.name, city: c.city, is_active: !c.is_active }), `${c.name} updated.`)}
              >
                {c.is_active ? "Deactivate" : "Activate"}
              </button>
            </td>
          </tr>
        ))}
      </Table>

      <h4 style={{ margin: "24px 0 10px", fontSize: "15px" }}>Staff assignment</h4>
      <Table heads={["Name", "Role", "Clinic", "Supervisor"]}>
        {users.map((u) => {
          const supervisors = users.filter(
            (s) => s.role === "clinician" && s.clinic_id && s.clinic_id === u.clinic_id && s.verification_status?.toLowerCase() === "approved"
          );
          return (
            <tr key={u.id} style={row}>
              <td style={cell}>
                <strong>{u.full_name}</strong>
                <div style={{ fontSize: "12px", color: "#64748b" }}>{u.email}</div>
              </td>
              <td style={{ ...cell, textTransform: "capitalize" }}>{u.role}</td>
              <td style={cell}>
                <select aria-label={`Clinic for ${u.full_name}`} value={u.clinic_id || ""} onChange={(e) => assign(u, Number(e.target.value), null)} style={styles.input}>
                  <option value="">Not assigned</option>
                  {clinics.filter((c) => c.is_active || c.id === u.clinic_id).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </td>
              <td style={cell}>
                {u.role === "technician" ? (
                  <select aria-label={`Supervisor for ${u.full_name}`} disabled={!u.clinic_id} value={u.supervisor_id || ""} onChange={(e) => assign(u, u.clinic_id, Number(e.target.value))} style={styles.input}>
                    <option value="">Not assigned</option>
                    {supervisors.map((s) => <option key={s.id} value={s.id}>{s.full_name}</option>)}
                  </select>
                ) : "—"}
              </td>
            </tr>
          );
        })}
      </Table>
    </div>
  );
}

// US-30: disclaimer wording and AI release label
export function ReportTemplatesPanel({ styles }) {
  const [templates, setTemplates] = useState([]);
  const [form, setForm] = useState({ name: "", disclaimer: "", model_version: "" });
  const [checksum, setChecksum] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(
    () =>
      Promise.all([API.get("/admin/report-templates"), API.get("/report-settings/active")])
        .then(([list, active]) => {
          setTemplates(list.data);
          setChecksum(active.data.model_checksum);
          const current = list.data.find((t) => t.is_active);
          setForm({ name: current.name, disclaimer: current.disclaimer, model_version: current.model_version });
        })
        .catch(() => setNotice("Could not load templates.")),
    []
  );
  useEffect(() => {
    load();
  }, [load]);

  const run = async (request, success) => {
    try {
      await request();
      setNotice(success);
      await load();
    } catch (err) {
      setNotice(errorText(err, "Could not save the template."));
    }
  };
  const change = (name) => (e) => setForm({ ...form, [name]: e.target.value });

  return (
    <div style={styles.card}>
      <h3 style={title}>Disclaimer & AI Release (US-30)</h3>
      <p style={hint}>
        New screenings carry the active wording and label. Earlier results keep theirs. Current model file: <code>{checksum}</code>
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          run(() => API.post("/admin/report-templates", form), "Saved. This version is now active.");
        }}
        style={{ display: "grid", gap: "12px", marginBottom: "14px" }}
      >
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: "12px" }}>
          <label style={label}>
            Template name
            <input required minLength={2} maxLength={100} value={form.name} onChange={change("name")} style={styles.input} />
          </label>
          <label style={label}>
            AI release label
            <input required maxLength={60} value={form.model_version} onChange={change("model_version")} style={styles.input} />
          </label>
        </div>
        <label style={label}>
          Clinical disclaimer
          <textarea required minLength={20} maxLength={2000} rows={4} value={form.disclaimer} onChange={change("disclaimer")} style={{ ...styles.input, fontFamily: "inherit" }} />
        </label>
        <div><button type="submit" style={styles.primary}>Save as new version</button></div>
      </form>
      <Notice text={notice} />
      <Table heads={["Template", "AI release", "Disclaimer", "Status"]}>
        {templates.map((t) => (
          <tr key={t.id} style={row}>
            <td style={{ ...cell, fontWeight: "600" }}>{t.name}</td>
            <td style={{ ...cell, whiteSpace: "nowrap" }}>{t.model_version}</td>
            <td style={{ ...cell, color: "#475569" }}>{t.disclaimer}</td>
            <td style={cell}>
              {t.is_active ? <strong style={{ color: "#15803d" }}>Active</strong> : (
                <button type="button" style={styles.secondary} onClick={() => run(() => API.post(`/admin/report-templates/${t.id}/activate`), `${t.name} is now active.`)}>
                  Activate
                </button>
              )}
            </td>
          </tr>
        ))}
      </Table>
    </div>
  );
}
