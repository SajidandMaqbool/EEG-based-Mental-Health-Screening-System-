import { useEffect, useState } from "react";
import { Archive, Trash2 } from "lucide-react";
import API from "../api";

const cell = { padding: "10px 12px" };

// US-10: lets the admin archive or permanently delete subjects.
// Shows codes and dates only, so admins still do not see clinical data.
export default function DataRetentionPanel({ buttonStyle }) {
  const [subjects, setSubjects] = useState([]);
  const [notice, setNotice] = useState("");

  const load = () =>
    API.get("/eeg/subjects", { params: { include_archived: true } })
      .then((res) => setSubjects(res.data))
      .catch(() => setNotice("Could not load subjects."));

  useEffect(() => {
    load();
  }, []);

  const run = async (code, request, question) => {
    if (!window.confirm(question)) return;
    try {
      const res = await request();
      setNotice(res.data.message);
      await load();
    } catch (err) {
      setNotice(err.response?.data?.detail || `Could not update ${code}.`);
    }
  };

  return (
    <div style={{ marginTop: "28px" }}>
      <h3 style={{ margin: "0 0 4px", fontSize: "17px", fontWeight: "700" }}>Data Retention (US-10)</h3>
      <p style={{ color: "#64748b", fontSize: "13px", margin: "0 0 12px" }}>
        Archive or permanently delete anonymous subjects and their EEG files.
      </p>
      {notice && <p role="status" style={{ fontSize: "13px", color: "#334155" }}>{notice}</p>}
      <div style={{ overflowX: "auto", border: "1px solid #e2e8f0", borderRadius: "8px", background: "#fff" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left", fontSize: "13px" }}>
          <thead>
            <tr style={{ background: "#f8fafc", fontSize: "12px", color: "#475569" }}>
              <th style={cell}>Subject ID</th>
              <th style={cell}>Created</th>
              <th style={cell}>Status</th>
              <th style={cell}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {subjects.length === 0 && (
              <tr>
                <td colSpan="4" style={{ ...cell, color: "#64748b", textAlign: "center" }}>No subjects yet.</td>
              </tr>
            )}
            {subjects.map(({ id, subject_code: code, created_at, is_archived }) => {
              const url = `/eeg/subjects/${encodeURIComponent(code)}`;
              const params = { confirm: true };
              return (
                <tr key={id} style={{ borderTop: "1px solid #f1f5f9" }}>
                  <td style={{ ...cell, fontWeight: "600" }}>{code}</td>
                  <td style={cell}>{new Date(created_at).toLocaleDateString()}</td>
                  <td style={cell}>{is_archived ? "Archived" : "Active"}</td>
                  <td style={{ ...cell, display: "flex", gap: "6px" }}>
                    {!is_archived && (
                      <button
                        type="button"
                        style={buttonStyle}
                        onClick={() =>
                          run(code, () => API.patch(`${url}/archive`, null, { params }), `Archive ${code} and its EEG records?`)
                        }
                      >
                        <Archive size={13} /> Archive
                      </button>
                    )}
                    <button
                      type="button"
                      style={{ ...buttonStyle, color: "#b91c1c", borderColor: "#fecaca" }}
                      onClick={() =>
                        run(code, () => API.delete(url, { params }), `Permanently delete ${code} and all its EEG files? This cannot be undone.`)
                      }
                    >
                      <Trash2 size={13} /> Delete
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
