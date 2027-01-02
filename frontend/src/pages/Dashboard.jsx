import { useEffect, useState, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  LayoutDashboard,
  UploadCloud,
  Database,
  Activity,
  ShieldCheck,
  LogOut,
  FileText,
  UserPlus,
  Search,
  RotateCcw,
  Trash2,
  Archive,
  Clock,
  CheckCircle2,
  AlertCircle,
  ExternalLink,
  Eye,
  Ban,
  Lock,
  Info,
  Bell,
  ArrowRight,
} from "lucide-react";
import SignalPreprocessingPanel from "../components/SignalPreprocessingPanel";
import MLPredictionPanel from "../components/MLPredictionPanel";
import EEGImagesPanel from "../components/EEGImagesPanel";
import DataRetentionPanel from "../components/DataRetentionPanel";
import {
  AnalyticsPanel,
  AuditLogPanel,
  ClinicsPanel,
  ReportTemplatesPanel,
} from "../components/GovernancePanels";
import API from "../api";
import { checkEegHeader } from "../eegHeaderCheck";
import { useIdleLogout } from "../useIdleLogout";

// Automatic polling must not keep an idle session alive (US-05)
const BACKGROUND = { headers: { "X-Background": "1" } };

// Larger, Sharp Clinical Brand Logo
const MindPulseLogo = () => (
  <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
    <div
      style={{
        width: "46px",
        height: "46px",
        borderRadius: "12px",
        background: "#0f172a",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        boxShadow: "0 4px 12px rgba(15, 23, 42, 0.18)",
        border: "1px solid #1e293b",
      }}
    >
      <svg
        width="28"
        height="28"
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
          fontSize: "21px",
          fontWeight: "800",
          color: "#0f172a",
          letterSpacing: "-0.4px",
        }}
      >
        MindPulse
      </div>
      <div style={{ fontSize: "12px", color: "#475569", fontWeight: "500" }}>
        Clinical EEG Screening Portal
      </div>
    </div>
  </div>
);

function Dashboard() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");

  // Notifications & Live Toast State
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [toast, setToast] = useState(null);
  const prevUnreadRef = useRef(0);

  // US-02: License verification state (with PMDC & Expiry)
  const [licenseFile, setLicenseFile] = useState(null);
  const [degreeFile, setDegreeFile] = useState(null);
  const [pmdcNumber, setPmdcNumber] = useState("");
  const [licenseExpiryDate, setLicenseExpiryDate] = useState("");

  // US-07: Anonymous Patient Profile state
  const [ageGroup, setAgeGroup] = useState("18-25");
  const [biologicalSex, setBiologicalSex] = useState("Male");
  const [baselinePhq9, setBaselinePhq9] = useState("");
  const [subjectsList, setSubjectsList] = useState([]);
  const [selectedSubjectId, setSelectedSubjectId] = useState("");

  // US-06, US-09, US-11, US-14 & US-15: EEG Batch/Single Upload
  const [eegFiles, setEegFiles] = useState([]);
  const [batchSummary, setBatchSummary] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [riskLevel, setRiskLevel] = useState("Pending");
  const [eegNotes, setEegNotes] = useState("");
  const [eegRecords, setEegRecords] = useState([]);
  const [selectedRecordId, setSelectedRecordId] = useState(null);

  // US-08: Search & Filter state
  const [filterSubjectId, setFilterSubjectId] = useState("");
  const [filterRiskLevel, setFilterRiskLevel] = useState("");
  const [filterStartDate, setFilterStartDate] = useState("");
  const [filterEndDate, setFilterEndDate] = useState("");

  // US-09: Follow-up Timeline state
  const [activeTimeline, setActiveTimeline] = useState(null);
  const [timelineLoading, setTimelineLoading] = useState(false);

  // US-04: Admin users list
  const [usersList, setUsersList] = useState([]);
  const [failedLogins, setFailedLogins] = useState({});
  const [userSearch, setUserSearch] = useState("");
  const [userStatus, setUserStatus] = useState("");
  const [disclaimer, setDisclaimer] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const ALLOWED_EEG_EXTENSIONS = [".edf", ".bdf", ".csv", ".txt"];

  const showToast = (title, msg, type = "info") => {
    setToast({ title, message: msg, type });
    setTimeout(() => setToast(null), 4000);
  };

  const fetchNotifications = async (showNewToast = false) => {
    try {
      const res = await API.get("/auth/notifications", BACKGROUND);
      const list = Array.isArray(res.data?.notifications) ? res.data.notifications : [];
      const count = res.data?.unread_count || 0;

      if (showNewToast && count > prevUnreadRef.current && list.length > 0) {
        const newest = list.find((n) => !n.is_read) || list[0];
        showToast(newest.title, newest.message, newest.notif_type);
      }

      prevUnreadRef.current = count;
      setNotifications(list);
      setUnreadCount(count);
    } catch {
      // silent fail during background polling
    }
  };

  const handleMarkNotificationRead = async (id) => {
    try {
      await API.patch(`/auth/notifications/${id}/read`);
      fetchNotifications(false);
    } catch {
      showToast("Error", "Could not mark notification as read.", "error");
    }
  };

  const handleMarkAllNotificationsRead = async () => {
    try {
      await API.patch("/auth/notifications/read-all");
      fetchNotifications(false);
      showToast("Done", "All notifications marked as read.", "success");
    } catch {
      showToast("Error", "Could not update notifications.", "error");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("mindpulse_token");
    localStorage.removeItem("mindpulse_user");
    navigate("/login");
  };

  useIdleLogout(handleLogout, () => API.get("/auth/me").catch(() => {}));

  const formatError = (err, fallback) => {
    const detail = err?.response?.data?.detail;
    if (Array.isArray(detail)) return detail.map((d) => d.msg).join(", ");
    if (typeof detail === "object" && detail !== null) return JSON.stringify(detail);
    return detail || fallback;
  };

  const fetchFilteredRecords = async (overrides = {}, config = {}) => {
    const subId = overrides.subject_id !== undefined ? overrides.subject_id : filterSubjectId;
    const risk = overrides.risk_level !== undefined ? overrides.risk_level : filterRiskLevel;
    const start = overrides.start_date !== undefined ? overrides.start_date : filterStartDate;
    const end = overrides.end_date !== undefined ? overrides.end_date : filterEndDate;
    const params = {};
    if (subId.trim()) params.subject_id = subId.trim();
    if (risk.trim()) params.risk_level = risk.trim();
    if (start) params.start_date = `${start}T00:00:00`;
    if (end) params.end_date = `${end}T23:59:59`;
    const eegRes = await API.get("/eeg/records", { ...config, params });
    setEegRecords(Array.isArray(eegRes.data) ? eegRes.data : []);
  };

  const fetchSubjects = async () => {
    const subRes = await API.get("/eeg/subjects");
    setSubjectsList(Array.isArray(subRes.data) ? subRes.data : []);
  };

  const fetchData = async () => {
    try {
      setError("");
      const storedUser = localStorage.getItem("mindpulse_user");
      let currentUser = storedUser ? JSON.parse(storedUser) : null;
      try {
        const meRes = await API.get("/auth/me");
        if (meRes.data) {
          currentUser = meRes.data;
          localStorage.setItem("mindpulse_user", JSON.stringify(currentUser));
        }
      } catch {
        // Fallback to localStorage user if needed
      }
      if (!currentUser) {
        navigate("/login");
        return;
      }
      setUser(currentUser);
      const role = currentUser.role?.toLowerCase();

      // Separation of Duties: Only Clinician & Researcher fetch EEG clinical data
      if (role !== "admin") {
        API.get("/report-settings/active")
          .then((res) => setDisclaimer(res.data.disclaimer))
          .catch(() => {});
        try {
          await fetchFilteredRecords();
        } catch {
          setEegRecords([]);
        }
        try {
          await fetchSubjects();
        } catch {
          setSubjectsList([]);
        }
      }

      if (role === "admin") {
        setActiveTab((prev) => (prev === "overview" ? "admin" : prev));
        try {
          const usersRes = await API.get("/auth/admin/users");
          setUsersList(Array.isArray(usersRes.data) ? usersRes.data : []);
          const failedRes = await API.get("/admin/failed-logins");
          setFailedLogins(failedRes.data);
        } catch {
          setUsersList([]);
        }
      }

      await fetchNotifications(false);
    } catch {
      setError("Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    const notifInterval = setInterval(() => fetchNotifications(true), 15000);
    return () => clearInterval(notifInterval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!user || user.role?.toLowerCase() === "admin") return;
    const timer = setTimeout(() => {
      fetchFilteredRecords().catch(() => {});
    }, 250);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterSubjectId, filterRiskLevel, filterStartDate, filterEndDate]);

  useEffect(() => {
    if (!user || user.role?.toLowerCase() === "admin") return;
    const hasPendingJobs = eegRecords.some((rec) => {
      const status = (rec.processing_status || "").toLowerCase();
      return status === "queued" || status === "processing";
    });
    if (!hasPendingJobs) return;
    const interval = setInterval(() => {
      fetchFilteredRecords({}, BACKGROUND).catch(() => {});
    }, 3000);
    return () => clearInterval(interval);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [eegRecords, user]);

  const handleResetFilters = async () => {
    setFilterSubjectId("");
    setFilterRiskLevel("");
    setFilterStartDate("");
    setFilterEndDate("");
    try {
      await fetchFilteredRecords({
        subject_id: "",
        risk_level: "",
        start_date: "",
        end_date: "",
      });
    } catch {
      setError("Could not reset filters.");
    }
  };

  const handleCreateSubjectProfile = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");
    const payload = {
      age_group: ageGroup,
      biological_sex: biologicalSex,
      baseline_phq9: baselinePhq9 === "" ? null : Number(baselinePhq9),
    };
    try {
      const res = await API.post("/eeg/subjects", payload);
      const createdCode = res.data?.subject_code || "";
      setMessage(`Anonymous profile ${createdCode} created successfully.`);
      showToast("Subject Created", `Profile ${createdCode} is ready for EEG upload.`, "success");
      setBaselinePhq9("");
      if (createdCode) {
        setSelectedSubjectId(createdCode);
      }
      await fetchSubjects();
    } catch (err) {
      setError(formatError(err, "Failed to create anonymous patient profile."));
    }
  };

  const handleLicenseUpload = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");
    if (!licenseFile) {
      setError("Please select a medical license file first.");
      return;
    }
    if (!pmdcNumber.trim() || pmdcNumber.trim().length < 4) {
      setError("Please enter a valid PMDC Registration Number (e.g., 12345-P).");
      return;
    }
    const formData = new FormData();
    formData.append("file", licenseFile);
    if (degreeFile) formData.append("degree", degreeFile);
    formData.append("pmdc_number", pmdcNumber.trim().toUpperCase());
    if (licenseExpiryDate) {
      formData.append("license_expiry_date", licenseExpiryDate);
    }
    try {
      await API.post("/auth/upload-license", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setMessage("Medical license uploaded with security watermark and sent for Admin verification.");
      showToast("License Submitted", "Admin has been notified to review your license.", "success");
      setLicenseFile(null);
      setDegreeFile(null);
      setPmdcNumber("");
      setLicenseExpiryDate("");
      e.target.reset();
      fetchData();
    } catch (err) {
      setError(formatError(err, "License upload failed. Please try again."));
    }
  };

  const addEegFiles = async (fileList) => {
    if (!fileList || fileList.length === 0) return;
    setError("");
    setMessage("");
    setBatchSummary(null);
    const incoming = Array.from(fileList);
    const valid = [];
    const rejectedNames = [];
    for (const file of incoming) {
      const lowerName = file.name.toLowerCase();
      const isValidExt = ALLOWED_EEG_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
      if (!isValidExt) {
        rejectedNames.push(`${file.name} (invalid format)`);
      } else if (file.size > 50 * 1024 * 1024) {
        rejectedNames.push(`${file.name} (exceeds 50 MB)`);
      } else {
        const headerError = await checkEegHeader(file);
        if (headerError) rejectedNames.push(`${file.name} (${headerError})`);
        else valid.push(file);
      }
    }
    if (rejectedNames.length > 0) {
      setError(`Skipped file(s): ${rejectedNames.join(", ")}`);
    }
    if (valid.length > 0) {
      setEegFiles((prev) => {
        const existingKeys = new Set(prev.map((f) => `${f.name}-${f.size}`));
        const deduped = valid.filter((f) => !existingKeys.has(`${f.name}-${f.size}`));
        return [...prev, ...deduped];
      });
      setUploadProgress(0);
    }
  };

  const removeEegFile = (indexToRemove) => {
    setEegFiles((prev) => prev.filter((_, idx) => idx !== indexToRemove));
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    addEegFiles(e.dataTransfer?.files);
  };

  const handleEegUpload = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");
    setBatchSummary(null);
    if (eegFiles.length === 0) {
      setError("Please drag & drop or select at least one EEG file first.");
      return;
    }
    const formData = new FormData();
    eegFiles.forEach((f) => formData.append("files", f));
    if (selectedSubjectId.trim()) {
      formData.append("subject_id", selectedSubjectId.trim().toUpperCase());
    }
    if (riskLevel) {
      formData.append("risk_level", riskLevel);
    }
    if (eegNotes.trim()) {
      formData.append("notes", eegNotes.trim());
    }
    setIsUploading(true);
    setUploadProgress(0);
    try {
      const res = await API.post("/eeg/upload-batch", formData, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const percentCompleted = Math.round(
              (progressEvent.loaded * 100) / progressEvent.total
            );
            setUploadProgress(percentCompleted);
          }
        },
      });
      setUploadProgress(100);
      setBatchSummary(res.data);
      const { succeeded_count = 0, failed_count = 0, total_files = 0 } = res.data || {};
      if (succeeded_count > 0 && failed_count === 0) {
        setMessage(`Upload complete: ${succeeded_count}/${total_files} EEG file(s) queued. Redirecting to Screenings...`);
        showToast("Upload Complete", "Auto-shifting to Screenings pipeline...", "success");
      } else if (succeeded_count > 0 && failed_count > 0) {
        setMessage(`Partial queue: ${succeeded_count} queued, ${failed_count} failed. See summary below.`);
      } else {
        setError(`Batch upload failed: ${failed_count}/${total_files} file(s) rejected. See summary below.`);
      }
      setEegFiles([]);
      setEegNotes("");
      e.target.reset();
      await Promise.all([fetchFilteredRecords(), fetchSubjects()]);

      // Auto-select latest uploaded record & AUTO-SHIFT to Screenings tab
      if (succeeded_count > 0) {
        const firstUploaded = res.data?.uploaded_records?.[0];
        if (firstUploaded?.id) {
          setSelectedRecordId(firstUploaded.id);
        }
        setTimeout(() => {
          setActiveTab("screenings");
        }, 1200);
      }

      const activeCode = activeTimeline?.subject?.subject_code;
      if (activeCode && res.data?.uploaded_records?.some((r) => r.subject_id === activeCode)) {
        await handleViewTimeline(activeCode);
      }
    } catch (err) {
      setUploadProgress(0);
      setError(formatError(err, "Batch EEG upload failed. Please try again."));
    } finally {
      setIsUploading(false);
    }
  };

  const handleAnalyzeRecord = (recordId) => {
    setSelectedRecordId(recordId);
    setActiveTab("preprocessing");
    showToast("Record Selected", `Auto-shifted to Preprocessing & ML for Record #${recordId}.`, "info");
  };

  const handleViewTimeline = async (subjectCode) => {
    if (!subjectCode) return;
    setError("");
    setTimelineLoading(true);
    try {
      const res = await API.get(`/eeg/subjects/${encodeURIComponent(subjectCode)}/timeline`);
      setActiveTimeline(res.data);
    } catch (err) {
      setError(formatError(err, `Could not load timeline for ${subjectCode}.`));
    } finally {
      setTimelineLoading(false);
    }
  };

  const handleArchiveSubject = async (subjectCode) => {
    setMessage("");
    setError("");
    const confirmed = window.confirm(
      `Are you sure you want to ARCHIVE ${subjectCode} and its linked EEG records?`
    );
    if (!confirmed) return;
    try {
      const res = await API.patch(
        `/eeg/subjects/${encodeURIComponent(subjectCode)}/archive`,
        null,
        { params: { confirm: true } }
      );
      setMessage(res.data?.message || `${subjectCode} archived.`);
      if (activeTimeline?.subject?.subject_code === subjectCode) setActiveTimeline(null);
      if (selectedSubjectId === subjectCode) setSelectedSubjectId("");
      await Promise.all([fetchFilteredRecords(), fetchSubjects()]);
    } catch (err) {
      setError(formatError(err, `Failed to archive ${subjectCode}.`));
    }
  };

  const handlePermanentDeleteSubject = async (subjectCode) => {
    setMessage("");
    setError("");
    const confirmed = window.confirm(
      `WARNING: Permanently delete ${subjectCode}, all EEG sessions, and stored files? This action cannot be undone.`
    );
    if (!confirmed) return;
    try {
      const res = await API.delete(`/eeg/subjects/${encodeURIComponent(subjectCode)}`, {
        params: { confirm: true },
      });
      setMessage(res.data?.message || `${subjectCode} permanently deleted.`);
      if (activeTimeline?.subject?.subject_code === subjectCode) setActiveTimeline(null);
      if (selectedSubjectId === subjectCode) setSelectedSubjectId("");
      await Promise.all([fetchFilteredRecords(), fetchSubjects()]);
    } catch (err) {
      setError(formatError(err, `Failed to permanently delete ${subjectCode}.`));
    }
  };

  const handleViewLicense = async (targetUser, doc = "license") => {
    setError("");
    try {
      const res = await API.get(`/auth/admin/users/${targetUser.id}/license`, {
        params: { doc },
        responseType: "blob",
      });
      const blobUrl = URL.createObjectURL(res.data);
      window.open(blobUrl, "_blank", "noopener,noreferrer");
      setTimeout(() => URL.revokeObjectURL(blobUrl), 60000);
    } catch (err) {
      setError(formatError(err, "Could not load license document. It may not be uploaded yet."));
    }
  };

  const handleVerification = async (targetUser, status) => {
    setMessage("");
    setError("");
    let rejection_reason = null;
    if (status === "Rejected") {
      rejection_reason = window.prompt(
        `Enter rejection reason for ${targetUser.full_name || targetUser.email}:`,
        "License document is blurry or PMDC number does not match."
      );
      if (rejection_reason === null) return;
    } else if (status === "Suspended") {
      rejection_reason = window.prompt(
        `Enter suspension reason for ${targetUser.full_name || targetUser.email}:`,
        "Account temporarily suspended pending compliance review."
      );
      if (rejection_reason === null) return;
    }
    try {
      const res = await API.patch(`/auth/admin/users/${targetUser.id}/verify`, {
        status,
        rejection_reason,
      });
      setMessage(
        `${targetUser.full_name || targetUser.email} has been ${status.toLowerCase()}.`
      );
      showToast(
        "Status Updated",
        `${targetUser.full_name || targetUser.email} marked as ${status}. Notification sent.`,
        status === "Approved" ? "success" : "warning"
      );
      setUsersList((prev) =>
        prev.map((u) =>
          u.id === targetUser.id
            ? {
                ...u,
                verification_status: res.data?.verification_status || status,
                rejection_reason: res.data?.rejection_reason ?? rejection_reason,
                verified_by: res.data?.verified_by ?? user?.id,
                verified_at: res.data?.verified_at ?? new Date().toISOString(),
                is_suspended: res.data?.is_suspended ?? status === "Suspended",
              }
            : u
        )
      );
    } catch (err) {
      setError(formatError(err, `Could not update user status to ${status}.`));
    }
  };

  const getStatusBadgeStyle = (status) => {
    const normalized = (status || "Pending").toLowerCase();
    if (normalized === "approved" || normalized === "low" || normalized === "completed") {
      return { background: "#f0fdf4", color: "#15803d", border: "1px solid #bbf7d0" };
    }
    if (
      normalized === "rejected" ||
      normalized === "suspended" ||
      normalized === "high" ||
      normalized === "failed"
    ) {
      return { background: "#fef2f2", color: "#b91c1c", border: "1px solid #fecaca" };
    }
    if (normalized === "moderate" || normalized === "processing") {
      return { background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe" };
    }
    return { background: "#fffbeb", color: "#b45309", border: "1px solid #fde68a" };
  };

  if (loading) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "#f8fafc",
          color: "#334155",
          fontSize: "14px",
          fontWeight: "600",
        }}
      >
        Loading MindPulse Workspace...
      </div>
    );
  }

  const role = user?.role?.toLowerCase();
  const isAdmin = role === "admin";
  const doctorStatus = user?.verification_status || "Pending";
  const isDoctorVerified = doctorStatus.toLowerCase() === "approved" && !user?.is_suspended;
  const canManageRecords = role === "clinician";
  const canUpload = role === "clinician" || role === "technician";
  const visibleUsers = usersList.filter((u) => {
    const text = `${u.full_name} ${u.email} ${u.pmdc_number || ""}`.toLowerCase();
    const status = (u.verification_status || "pending").toLowerCase();
    return text.includes(userSearch.trim().toLowerCase()) && (!userStatus || status === userStatus);
  });
  const isPolling = eegRecords.some((rec) => {
    const status = (rec.processing_status || "").toLowerCase();
    return status === "queued" || status === "processing";
  });

  // Separation of Duties: Admin does NOT see Screenings or Preprocessing tabs
  const tabs = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    ...(canUpload
      ? [
          {
            id: "upload",
            label: "EEG Upload",
            icon: isDoctorVerified ? UploadCloud : Lock,
          },
        ]
      : []),
    ...(!isAdmin
      ? [{ id: "screenings", label: `Screenings (${eegRecords.length})`, icon: Database }]
      : []),
    ...(role === "clinician" || role === "researcher"
      ? [
          { id: "preprocessing", label: "Preprocessing & ML", icon: Activity },
        ]
      : []),
    ...(isAdmin
      ? [
          { id: "admin", label: "Admin Panel", icon: ShieldCheck },
          { id: "clinics", label: "Clinics & Staff", icon: UserPlus },
          { id: "audit", label: "Audit Logs", icon: FileText },
          { id: "release", label: "Disclaimer & AI Release", icon: Info },
        ]
      : []),
    { id: "notifications", label: "Notifications", icon: Bell, badge: unreadCount },
  ];

  // Clean Crisp Card on top of subtle Brain/Hospital Background
  const cardStyle = {
    background: "rgba(255, 255, 255, 0.94)",
    backdropFilter: "blur(8px)",
    borderRadius: "12px",
    padding: "24px",
    border: "1px solid rgba(226, 232, 240, 0.9)",
    boxShadow: "0 4px 16px rgba(15, 23, 42, 0.05)",
  };

  const primaryBtnStyle = {
    background: "#0f172a",
    color: "#ffffff",
    border: "1px solid #0f172a",
    padding: "10px 20px",
    borderRadius: "8px",
    fontSize: "13px",
    fontWeight: "600",
    cursor: "pointer",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "8px",
    transition: "all 0.15s ease",
  };

  const secondaryBtnStyle = {
    background: "#ffffff",
    color: "#334155",
    border: "1px solid #cbd5e1",
    padding: "8px 14px",
    borderRadius: "8px",
    fontSize: "13px",
    fontWeight: "500",
    cursor: "pointer",
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "6px",
  };

  const inputStyle = {
    width: "100%",
    padding: "10px 12px",
    borderRadius: "8px",
    border: "1px solid #cbd5e1",
    background: "#ffffff",
    fontSize: "13px",
    color: "#0f172a",
    boxSizing: "border-box",
    outline: "none",
  };

  const panelStyles = {
    card: cardStyle,
    input: inputStyle,
    primary: primaryBtnStyle,
    secondary: secondaryBtnStyle,
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        backgroundImage:
          "linear-gradient(rgba(241, 245, 249, 0.86), rgba(248, 250, 252, 0.92)), url('https://images.unsplash.com/photo-1559757175-5700dde675bc?auto=format&fit=crop&w=1920&q=80')",
        backgroundSize: "cover",
        backgroundPosition: "center",
        backgroundAttachment: "fixed",
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
        color: "#0f172a",
      }}
    >
      {/* Live Toast Popup */}
      {toast && (
        <div
          style={{
            position: "fixed",
            top: "20px",
            right: "20px",
            background: "#ffffff",
            padding: "12px 16px",
            borderRadius: "10px",
            boxShadow: "0 10px 25px rgba(15, 23, 42, 0.15)",
            border: "1px solid #e2e8f0",
            borderLeft: `5px solid ${
              toast.type === "success"
                ? "#16a34a"
                : toast.type === "error"
                ? "#dc2626"
                : toast.type === "warning"
                ? "#d97706"
                : "#0284c7"
            }`,
            zIndex: 9999,
            minWidth: "270px",
            maxWidth: "360px",
          }}
        >
          <div style={{ fontSize: "13px", fontWeight: "700", color: "#0f172a" }}>
            {toast.title}
          </div>
          <div style={{ fontSize: "12px", color: "#475569", marginTop: "3px" }}>
            {toast.message}
          </div>
        </div>
      )}

      {/* Full-Width Professional Topbar */}
      <header
        style={{
          background: "rgba(255, 255, 255, 0.95)",
          backdropFilter: "blur(10px)",
          borderBottom: "1px solid #e2e8f0",
          position: "sticky",
          top: 0,
          zIndex: 20,
          width: "100%",
        }}
      >
        {/* Top Row: Larger Logo + User Controls */}
        <div
          style={{
            height: "72px",
            padding: "0 28px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            gap: "12px",
          }}
        >
          <MindPulseLogo />
          <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
            <div style={{ textAlign: "right" }}>
              <div style={{ fontSize: "13px", fontWeight: "700", color: "#0f172a" }}>
                {user?.full_name || user?.email}
              </div>
              <div style={{ fontSize: "11px", color: "#64748b" }}>{user?.email}</div>
            </div>
            <span
              style={{
                background: "#f1f5f9",
                color: "#0f172a",
                border: "1px solid #cbd5e1",
                padding: "5px 10px",
                borderRadius: "6px",
                fontSize: "11px",
                fontWeight: "700",
                textTransform: "uppercase",
                letterSpacing: "0.4px",
              }}
            >
              {role}
            </span>
            <button
              onClick={handleLogout}
              style={{
                ...secondaryBtnStyle,
                padding: "7px 12px",
                fontSize: "12px",
                color: "#b91c1c",
                borderColor: "#fecaca",
                background: "#fef2f2",
              }}
            >
              <LogOut size={14} />
              Sign out
            </button>
          </div>
        </div>

        {/* Bottom Row: Top-Right Aligned Tabs with Icons */}
        <nav
          style={{
            display: "flex",
            justifyContent: "flex-end",
            gap: "24px",
            padding: "0 28px",
            borderTop: "1px solid #f1f5f9",
            overflowX: "auto",
          }}
        >
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setActiveTab(tab.id);
                  if (tab.id === "notifications") fetchNotifications(false);
                }}
                style={{
                  background: "transparent",
                  border: "none",
                  borderBottom: isActive ? "2.5px solid #0f172a" : "2.5px solid transparent",
                  padding: "11px 4px",
                  fontSize: "13px",
                  fontWeight: isActive ? "700" : "500",
                  color: isActive ? "#0f172a" : "#64748b",
                  cursor: "pointer",
                  whiteSpace: "nowrap",
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "7px",
                  transition: "color 0.15s ease",
                }}
              >
                <Icon size={15} />
                {tab.label}
                {tab.badge > 0 && (
                  <span
                    style={{
                      background: "#dc2626",
                      color: "#fff",
                      borderRadius: "999px",
                      padding: "1px 6px",
                      fontSize: "10px",
                      fontWeight: "700",
                    }}
                  >
                    {tab.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </header>

      {/* Main Content Area */}
      <main style={{ maxWidth: "1360px", margin: "0 auto", padding: "28px 24px 56px" }}>
        {/* CLINICIAN: License Verification Banner (with PMDC & Rejection Reason) */}
        {role === "clinician" && (
          <div
            style={{
              ...getStatusBadgeStyle(doctorStatus),
              padding: "12px 16px",
              borderRadius: "10px",
              marginBottom: "22px",
              fontWeight: "500",
              fontSize: "13px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
              gap: "8px",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center", gap: "8px" }}>
              {isDoctorVerified ? <CheckCircle2 size={16} /> : <AlertCircle size={16} />}
              <span>
                {isDoctorVerified &&
                  `Medical license verified${user?.pmdc_number ? ` (PMDC: ${user.pmdc_number})` : ""}. Your clinician account is active.`}
                {doctorStatus.toLowerCase() === "rejected" &&
                  `Medical license verification was rejected${user?.rejection_reason ? ` — Reason: ${user.rejection_reason}` : ""}. Please re-upload a valid document below.`}
                {(doctorStatus.toLowerCase() === "suspended" || user?.is_suspended) &&
                  `Your account has been suspended${user?.rejection_reason ? ` — Reason: ${user.rejection_reason}` : ""}. Contact Admin for support.`}
                {!["approved", "rejected", "suspended"].includes(doctorStatus.toLowerCase()) &&
                  !user?.is_suspended &&
                  "Medical license verification is Pending Admin approval. EEG Upload is locked until verified."}
              </span>
            </span>
            <span style={{ fontSize: "11px", fontWeight: "700", textTransform: "uppercase" }}>
              {user?.is_suspended ? "SUSPENDED" : doctorStatus}
            </span>
          </div>
        )}

        {role === "technician" && (!isDoctorVerified || !user?.supervisor_id) && (
          <div style={{ ...getStatusBadgeStyle("Pending"), padding: "12px 16px", borderRadius: "10px", marginBottom: "22px", fontSize: "13px" }}>
            An Admin must approve your account and assign you to a clinic and supervisor before you can upload EEG recordings.
          </div>
        )}
        {role === "researcher" && isDoctorVerified && !user?.clinic_id && (
          <div style={{ ...getStatusBadgeStyle("Pending"), padding: "12px 16px", borderRadius: "10px", marginBottom: "22px", fontSize: "13px" }}>
            You are approved, but not assigned to a clinic yet. Your clinic&apos;s anonymized EEG records appear here after an Admin assigns you.
          </div>
        )}
        {role === "researcher" && !isDoctorVerified && (
          <div style={{ ...getStatusBadgeStyle("Pending"), padding: "12px 16px", borderRadius: "10px", marginBottom: "22px", fontSize: "13px" }}>
            Your researcher account is waiting for Admin approval. Anonymized EEG records appear here once it is approved.
          </div>
        )}

        {/* Action Feedback Messages */}
        {message && (
          <div
            style={{
              background: "#f0fdf4",
              color: "#15803d",
              border: "1px solid #bbf7d0",
              padding: "12px 16px",
              borderRadius: "8px",
              marginBottom: "18px",
              fontSize: "13px",
              fontWeight: "500",
            }}
          >
            {message}
          </div>
        )}
        {error && (
          <div
            style={{
              background: "#fef2f2",
              color: "#b91c1c",
              border: "1px solid #fecaca",
              padding: "12px 16px",
              borderRadius: "8px",
              marginBottom: "18px",
              fontSize: "13px",
              fontWeight: "500",
            }}
          >
            {error}
          </div>
        )}

        {/* ==================== TAB 1: OVERVIEW ==================== */}
        {activeTab === "overview" && (
          <div>
            {/* Summary Stat Row */}
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
                gap: "16px",
                marginBottom: "22px",
              }}
            >
              {!isAdmin && (
                <>
                  <div style={cardStyle}>
                    <div style={{ fontSize: "12px", fontWeight: "600", color: "#64748b", display: "flex", alignItems: "center", gap: "6px" }}>
                      <Database size={14} /> Total EEG Records
                    </div>
                    <div style={{ fontSize: "28px", fontWeight: "800", color: "#0f172a", marginTop: "8px" }}>
                      {eegRecords.length}
                    </div>
                  </div>
                  <div style={cardStyle}>
                    <div style={{ fontSize: "12px", fontWeight: "600", color: "#64748b", display: "flex", alignItems: "center", gap: "6px" }}>
                      <UserPlus size={14} /> Anonymous Subjects
                    </div>
                    <div style={{ fontSize: "28px", fontWeight: "800", color: "#0f172a", marginTop: "8px" }}>
                      {subjectsList.length}
                    </div>
                  </div>
                </>
              )}
              {isAdmin && (
                <div style={cardStyle}>
                  <div style={{ fontSize: "12px", fontWeight: "600", color: "#64748b", display: "flex", alignItems: "center", gap: "6px" }}>
                    <ShieldCheck size={14} /> Registered Users
                  </div>
                  <div style={{ fontSize: "28px", fontWeight: "800", color: "#0f172a", marginTop: "8px" }}>
                    {usersList.length}
                  </div>
                </div>
              )}
              <div style={cardStyle}>
                <div style={{ fontSize: "12px", fontWeight: "600", color: "#64748b", display: "flex", alignItems: "center", gap: "6px" }}>
                  <Bell size={14} /> Unread Notifications
                </div>
                <div style={{ fontSize: "28px", fontWeight: "800", color: unreadCount > 0 ? "#dc2626" : "#0f172a", marginTop: "8px" }}>
                  {unreadCount}
                </div>
              </div>
              <div style={cardStyle}>
                <div style={{ fontSize: "12px", fontWeight: "600", color: "#64748b", display: "flex", alignItems: "center", gap: "6px" }}>
                  <ShieldCheck size={14} /> Workspace Role
                </div>
                <div
                  style={{
                    fontSize: "22px",
                    fontWeight: "800",
                    color: "#0f172a",
                    marginTop: "10px",
                    textTransform: "capitalize",
                  }}
                >
                  {role}
                </div>
              </div>
            </div>

            {role === "clinician" && (
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "repeat(auto-fit, minmax(360px, 1fr))",
                  gap: "20px",
                }}
              >
                {!isDoctorVerified && (
                  <form onSubmit={handleLicenseUpload} style={cardStyle}>
                    <h3 style={{ margin: "0 0 4px", fontSize: "16px", fontWeight: "700", display: "flex", alignItems: "center", gap: "8px" }}>
                      <FileText size={17} /> Medical License Verification (US-02)
                    </h3>
                    <p style={{ color: "#64748b", fontSize: "13px", margin: "0 0 16px" }}>
                      {doctorStatus.toLowerCase() === "rejected"
                        ? "Please fix the issue mentioned above and re-submit your license."
                        : "Enter your PMDC Registration Number and upload .pdf, .png, .jpg, or .jpeg (max 5 MB)."}
                    </p>
                    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px", marginBottom: "14px" }}>
                      <div>
                        <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                          PMDC Registration Number *
                        </label>
                        <input
                          type="text"
                          required
                          placeholder="e.g., 12345-P"
                          value={pmdcNumber}
                          onChange={(e) => setPmdcNumber(e.target.value)}
                          style={inputStyle}
                        />
                      </div>
                      <div>
                        <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                          License Expiry Date (Optional)
                        </label>
                        <input
                          type="date"
                          value={licenseExpiryDate}
                          onChange={(e) => setLicenseExpiryDate(e.target.value)}
                          style={inputStyle}
                        />
                      </div>
                    </div>
                    <label style={{ display: "block", fontSize: "12px", fontWeight: "600", color: "#334155", marginBottom: "12px" }}>
                      Medical License *
                      <input
                        type="file"
                        accept=".pdf,.png,.jpg,.jpeg"
                        onChange={(e) => setLicenseFile(e.target.files[0])}
                        style={{ width: "100%", marginTop: "5px", fontSize: "13px" }}
                      />
                    </label>
                    <label style={{ display: "block", fontSize: "12px", fontWeight: "600", color: "#334155", marginBottom: "18px" }}>
                      Degree (Optional)
                      <input
                        type="file"
                        accept=".pdf,.png,.jpg,.jpeg"
                        onChange={(e) => setDegreeFile(e.target.files[0])}
                        style={{ width: "100%", marginTop: "5px", fontSize: "13px" }}
                      />
                    </label>
                    <div style={{ display: "flex", justifyContent: "flex-end", paddingTop: "12px", borderTop: "1px solid #f1f5f9" }}>
                      <button type="submit" style={primaryBtnStyle}>
                        <UploadCloud size={15} />
                        {doctorStatus.toLowerCase() === "rejected" ? "Re-submit License" : "Upload License"}
                      </button>
                    </div>
                  </form>
                )}

                <form onSubmit={handleCreateSubjectProfile} style={cardStyle}>
                  <h3 style={{ margin: "0 0 4px", fontSize: "16px", fontWeight: "700", display: "flex", alignItems: "center", gap: "8px" }}>
                    <UserPlus size={17} /> Anonymous Patient Profile (US-07)
                  </h3>
                  <p style={{ color: "#64748b", fontSize: "13px", margin: "0 0 16px" }}>
                    Generate a de-identified SUBJ-ID record with no PII stored.
                  </p>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px", marginBottom: "12px" }}>
                    <div>
                      <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                        Age Group
                      </label>
                      <select value={ageGroup} onChange={(e) => setAgeGroup(e.target.value)} style={inputStyle}>
                        <option value="18-25">18-25</option>
                        <option value="26-35">26-35</option>
                        <option value="36-45">36-45</option>
                        <option value="46-60">46-60</option>
                        <option value="60+">60+</option>
                      </select>
                    </div>
                    <div>
                      <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                        Biological Sex
                      </label>
                      <select value={biologicalSex} onChange={(e) => setBiologicalSex(e.target.value)} style={inputStyle}>
                        <option value="Male">Male</option>
                        <option value="Female">Female</option>
                        <option value="Other">Other</option>
                      </select>
                    </div>
                  </div>
                  <div style={{ marginBottom: "18px" }}>
                    <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                      Baseline PHQ-9 Score (Optional, 0–27)
                    </label>
                    <input
                      type="number"
                      min="0"
                      max="27"
                      placeholder="e.g., 12"
                      value={baselinePhq9}
                      onChange={(e) => setBaselinePhq9(e.target.value)}
                      style={inputStyle}
                    />
                  </div>
                  <div style={{ display: "flex", justifyContent: "flex-end", paddingTop: "12px", borderTop: "1px solid #f1f5f9" }}>
                    <button type="submit" style={primaryBtnStyle}>
                      <UserPlus size={15} />
                      Generate SUBJ-ID
                    </button>
                  </div>
                </form>
              </div>
            )}

            {isAdmin && (
              <div style={cardStyle}>
                <h3 style={{ margin: "0 0 6px", fontSize: "16px", fontWeight: "700" }}>
                  Administrator Governance Workspace
                </h3>
                <p style={{ color: "#475569", fontSize: "13px", lineHeight: "1.6", margin: 0 }}>
                  For strict Separation of Duties and clinical compliance, Admin accounts manage PMDC license verification, user statuses, and system notifications only. Clinical EEG uploads and screenings are restricted to verified Clinicians and Researchers.
                </p>
              </div>
            )}
          </div>
        )}

        {/* ==================== TAB 2: EEG UPLOAD (CLINICIAN + RBAC LOCK) ==================== */}
        {activeTab === "upload" && canUpload && (
          !isDoctorVerified ? (
            <div style={{ ...cardStyle, maxWidth: "600px", margin: "40px auto", textAlign: "center", padding: "36px 28px" }}>
              <div
                style={{
                  width: "52px",
                  height: "52px",
                  borderRadius: "12px",
                  background: "#fef2f2",
                  border: "1px solid #fecaca",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  margin: "0 auto 16px",
                }}
              >
                <Lock size={24} color="#b91c1c" />
              </div>
              <h3 style={{ margin: "0 0 8px", fontSize: "17px", fontWeight: "700", color: "#0f172a" }}>
                EEG Upload Locked — Verification Required
              </h3>
              <p style={{ margin: "0 0 20px", fontSize: "13px", color: "#64748b", lineHeight: "1.6" }}>
                In compliance with PMDC & HIPAA clinical access controls, only verified clinicians can upload patient EEG recordings. Your current status is <strong>{user?.is_suspended ? "Suspended" : doctorStatus}</strong>.
              </p>
              <button type="button" onClick={() => setActiveTab("overview")} style={primaryBtnStyle}>
                Go to License Verification
              </button>
            </div>
          ) : (
            <form onSubmit={handleEegUpload} style={{ ...cardStyle, maxWidth: "700px", margin: "0 auto" }}>
              <h3 style={{ margin: "0 0 4px", fontSize: "17px", fontWeight: "700", display: "flex", alignItems: "center", gap: "8px" }}>
                <UploadCloud size={19} /> EEG Batch Upload (US-11, US-14, US-15)
              </h3>
              <p style={{ color: "#64748b", fontSize: "13px", margin: "0 0 20px" }}>
                Upload single or multiple .edf, .bdf, .csv, or .txt files. After upload, you will be auto-shifted to Screenings.
              </p>
              <div style={{ marginBottom: "14px" }}>
                <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                  Subject ID (Optional — leave blank for auto SUBJ-ID)
                </label>
                <input
                  type="text"
                  list="subject-code-options"
                  placeholder="e.g., SUBJ-1026"
                  value={selectedSubjectId}
                  onChange={(e) => setSelectedSubjectId(e.target.value)}
                  style={inputStyle}
                />
                <datalist id="subject-code-options">
                  {subjectsList.map((s) => (
                    <option key={s.id} value={s.subject_code}>
                      {`${s.subject_code} (${s.age_group}, ${s.biological_sex})`}
                    </option>
                  ))}
                </datalist>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "12px", marginBottom: "16px" }}>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                    Initial Screening Risk Tag
                  </label>
                  <select value={riskLevel} disabled={role === "technician"} onChange={(e) => setRiskLevel(e.target.value)} style={inputStyle}>
                    <option value="Pending">Pending</option>
                    <option value="Low">Low</option>
                    <option value="Moderate">Moderate</option>
                    <option value="High">High</option>
                  </select>
                </div>
                <div>
                  <label style={{ display: "block", fontSize: "12px", fontWeight: "600", marginBottom: "5px", color: "#334155" }}>
                    Session Notes (Optional)
                  </label>
                  <input
                    type="text"
                    placeholder="e.g., Baseline recording"
                    value={eegNotes}
                    onChange={(e) => setEegNotes(e.target.value)}
                    style={inputStyle}
                  />
                </div>
              </div>
              <label
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                style={{
                  display: "block",
                  border: isDragging ? "1.5px dashed #0f172a" : "1.5px dashed #cbd5e1",
                  background: isDragging ? "#f1f5f9" : "#f8fafc",
                  borderRadius: "10px",
                  padding: "32px 16px",
                  textAlign: "center",
                  cursor: "pointer",
                  marginBottom: "16px",
                  transition: "all 0.15s ease",
                }}
              >
                <input
                  type="file"
                  multiple
                  accept=".edf,.bdf,.csv,.txt"
                  onChange={(e) => addEegFiles(e.target.files)}
                  style={{ display: "none" }}
                />
                <UploadCloud size={26} color="#475569" style={{ marginBottom: "8px" }} />
                <div style={{ fontSize: "13px", fontWeight: "600", color: "#0f172a" }}>
                  Drop EEG file(s) here, or click to browse
                </div>
                <div style={{ marginTop: "4px", color: "#64748b", fontSize: "12px" }}>
                  Supported formats: .edf, .bdf, .csv, .txt (max 50 MB each)
                </div>
              </label>
              {eegFiles.length > 0 && (
                <div
                  style={{
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px",
                    padding: "10px 12px",
                    marginBottom: "16px",
                    maxHeight: "150px",
                    overflowY: "auto",
                  }}
                >
                  <div style={{ fontSize: "12px", fontWeight: "600", marginBottom: "6px", color: "#334155" }}>
                    {eegFiles.length} file(s) ready
                  </div>
                  {eegFiles.map((file, idx) => (
                    <div
                      key={`${file.name}-${idx}`}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        fontSize: "12px",
                        padding: "4px 0",
                        borderBottom: idx < eegFiles.length - 1 ? "1px solid #e2e8f0" : "none",
                      }}
                    >
                      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: "75%" }}>
                        {file.name} ({(file.size / (1024 * 1024)).toFixed(2)} MB)
                      </span>
                      <button
                        type="button"
                        onClick={() => removeEegFile(idx)}
                        style={{
                          background: "transparent",
                          border: "none",
                          color: "#b91c1c",
                          fontWeight: "600",
                          cursor: "pointer",
                          fontSize: "15px",
                        }}
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              )}
              {(isUploading || uploadProgress > 0) && (
                <div style={{ marginBottom: "16px" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: "12px", fontWeight: "500", marginBottom: "4px", color: "#334155" }}>
                    <span>{isUploading ? "Uploading batch..." : "Upload complete"}</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div style={{ width: "100%", height: "6px", background: "#e2e8f0", borderRadius: "999px", overflow: "hidden" }}>
                    <div
                      style={{
                        width: `${uploadProgress}%`,
                        height: "100%",
                        background: uploadProgress === 100 ? "#15803d" : "#0f172a",
                        transition: "width 0.2s ease",
                      }}
                    />
                  </div>
                </div>
              )}
              <div
                style={{
                  display: "flex",
                  justifyContent: "flex-end",
                  gap: "10px",
                  paddingTop: "14px",
                  borderTop: "1px solid #f1f5f9",
                }}
              >
                {eegFiles.length > 0 && (
                  <button type="button" onClick={() => setEegFiles([])} style={secondaryBtnStyle}>
                    Clear Files
                  </button>
                )}
                <button
                  type="submit"
                  disabled={isUploading}
                  style={{ ...primaryBtnStyle, opacity: isUploading ? 0.65 : 1 }}
                >
                  <UploadCloud size={15} />
                  {isUploading
                    ? `Uploading (${uploadProgress}%)...`
                    : `Upload & Continue →`}
                </button>
              </div>
              {batchSummary && (
                <div
                  style={{
                    marginTop: "16px",
                    padding: "12px",
                    borderRadius: "8px",
                    background: "#f8fafc",
                    border: "1px solid #e2e8f0",
                    fontSize: "12px",
                  }}
                >
                  <div style={{ fontWeight: "600", color: "#0f172a" }}>
                    Batch Summary: {batchSummary.succeeded_count} queued, {batchSummary.failed_count} failed
                  </div>
                  {batchSummary.failed_files?.length > 0 && (
                    <ul style={{ margin: "6px 0 0", paddingLeft: "16px", color: "#b91c1c" }}>
                      {batchSummary.failed_files.map((item, idx) => (
                        <li key={idx}>
                          <strong>{item.filename}:</strong> {item.error}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </form>
          )
        )}

        {/* ==================== TAB 3: SCREENINGS ==================== */}
        {activeTab === "screenings" && !isAdmin && (
          <div style={cardStyle}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px", marginBottom: "16px" }}>
              <div>
                <h3 style={{ margin: 0, fontSize: "17px", fontWeight: "700", display: "flex", alignItems: "center", gap: "8px" }}>
                  <Database size={18} /> Anonymized EEG Screenings (US-08, US-09, US-10, US-15)
                </h3>
                <p style={{ margin: "3px 0 0", fontSize: "12px", color: "#64748b" }}>
                  {eegRecords.length} record(s) found • Click <strong>Analyze →</strong> to auto-shift to Preprocessing & ML
                </p>
              </div>
              {isPolling && (
                <span style={{ fontSize: "12px", fontWeight: "600", color: "#1d4ed8" }}>
                  Syncing background jobs...
                </span>
              )}
            </div>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
                gap: "10px",
                marginBottom: "16px",
                alignItems: "end",
              }}
            >
              <div>
                <label style={{ display: "block", fontSize: "11px", fontWeight: "600", marginBottom: "4px", color: "#475569" }}>
                  Search Subject ID
                </label>
                <div style={{ position: "relative" }}>
                  <input
                    type="text"
                    placeholder="e.g., SUBJ-1026"
                    value={filterSubjectId}
                    onChange={(e) => setFilterSubjectId(e.target.value)}
                    style={{ ...inputStyle, paddingLeft: "32px" }}
                  />
                  <Search size={14} color="#64748b" style={{ position: "absolute", left: "10px", top: "12px" }} />
                </div>
              </div>
              <div>
                <label style={{ display: "block", fontSize: "11px", fontWeight: "600", marginBottom: "4px", color: "#475569" }}>
                  Risk Level
                </label>
                <select value={filterRiskLevel} onChange={(e) => setFilterRiskLevel(e.target.value)} style={inputStyle}>
                  <option value="">All Risk Levels</option>
                  <option value="Pending">Pending</option>
                  <option value="Low">Low</option>
                  <option value="Moderate">Moderate</option>
                  <option value="High">High</option>
                </select>
              </div>
              <div>
                <label style={{ display: "block", fontSize: "11px", fontWeight: "600", marginBottom: "4px", color: "#475569" }}>
                  From Date
                </label>
                <input type="date" value={filterStartDate} onChange={(e) => setFilterStartDate(e.target.value)} style={inputStyle} />
              </div>
              <div>
                <label style={{ display: "block", fontSize: "11px", fontWeight: "600", marginBottom: "4px", color: "#475569" }}>
                  To Date
                </label>
                <input type="date" value={filterEndDate} onChange={(e) => setFilterEndDate(e.target.value)} style={inputStyle} />
              </div>
              <div>
                <button type="button" onClick={handleResetFilters} style={{ ...secondaryBtnStyle, width: "100%" }}>
                  <RotateCcw size={14} />
                  Reset
                </button>
              </div>
            </div>
            <div style={{ overflowX: "auto", border: "1px solid #e2e8f0", borderRadius: "8px", background: "#fff" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
                <thead>
                  <tr style={{ background: "#f8fafc", borderBottom: "1px solid #e2e8f0", color: "#475569", fontSize: "12px", fontWeight: "600" }}>
                    <th style={{ padding: "10px 12px" }}>Subject ID</th>
                    <th style={{ padding: "10px 12px" }}>Session</th>
                    <th style={{ padding: "10px 12px" }}>Risk Level</th>
                    <th style={{ padding: "10px 12px" }}>Processing</th>
                    <th style={{ padding: "10px 12px" }}>Sanitized File</th>
                    <th style={{ padding: "10px 12px" }}>Status</th>
                    <th style={{ padding: "10px 12px" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {eegRecords.length === 0 ? (
                    <tr>
                      <td colSpan="7" style={{ padding: "26px", color: "#64748b", textAlign: "center", fontSize: "13px" }}>
                        No matching EEG records found.
                      </td>
                    </tr>
                  ) : (
                    eegRecords.map((rec, idx) => (
                      <tr key={rec.id || idx} style={{ borderBottom: "1px solid #f1f5f9", fontSize: "13px" }}>
                        <td style={{ padding: "10px 12px", fontWeight: "600" }}>{rec.subject_id}</td>
                        <td style={{ padding: "10px 12px" }}>#{rec.session_number || 1}</td>
                        <td style={{ padding: "10px 12px" }}>
                          <span
                            style={{
                              ...getStatusBadgeStyle(rec.risk_level),
                              padding: "3px 8px",
                              borderRadius: "6px",
                              fontSize: "11px",
                              fontWeight: "600",
                            }}
                          >
                            {rec.risk_level || "Pending"}
                          </span>
                        </td>
                        <td style={{ padding: "10px 12px" }}>
                          <span
                            title={rec.processing_error || ""}
                            style={{
                              ...getStatusBadgeStyle(rec.processing_status || "queued"),
                              padding: "3px 8px",
                              borderRadius: "6px",
                              fontSize: "11px",
                              fontWeight: "600",
                              textTransform: "capitalize",
                            }}
                          >
                            {rec.processing_status || "queued"}
                          </span>
                        </td>
                        <td style={{ padding: "10px 12px", color: "#475569" }}>
                          {rec.sanitized_filename || rec.filename || "N/A"}
                        </td>
                        <td style={{ padding: "10px 12px", color: "#475569" }}>
                          {rec.is_archived ? "Archived" : rec.anonymization_status || "Anonymized"}
                        </td>
                        <td style={{ padding: "10px 12px", display: "flex", gap: "6px" }}>
                          {role !== "technician" && <button
                            type="button"
                            onClick={() => handleAnalyzeRecord(rec.id)}
                            style={{
                              ...primaryBtnStyle,
                              padding: "5px 10px",
                              fontSize: "12px",
                            }}
                          >
                            Analyze <ArrowRight size={13} />
                          </button>}
                          <button
                            type="button"
                            onClick={() => handleViewTimeline(rec.subject_id)}
                            style={{ ...secondaryBtnStyle, padding: "5px 9px", fontSize: "12px" }}
                          >
                            <Clock size={13} />
                            Timeline
                          </button>
                          {canManageRecords && (
                            <>
                              <button
                                type="button"
                                disabled={Boolean(rec.is_archived)}
                                onClick={() => handleArchiveSubject(rec.subject_id)}
                                style={{
                                  ...secondaryBtnStyle,
                                  padding: "5px 9px",
                                  fontSize: "12px",
                                  color: rec.is_archived ? "#94a3b8" : "#b45309",
                                }}
                              >
                                <Archive size={13} />
                                {rec.is_archived ? "Archived" : "Archive"}
                              </button>
                              <button
                                type="button"
                                onClick={() => handlePermanentDeleteSubject(rec.subject_id)}
                                style={{
                                  ...secondaryBtnStyle,
                                  padding: "5px 9px",
                                  fontSize: "12px",
                                  color: "#b91c1c",
                                  borderColor: "#fecaca",
                                }}
                              >
                                <Trash2 size={13} />
                                Delete
                              </button>
                            </>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            {timelineLoading && <p style={{ marginTop: "14px", color: "#64748b", fontSize: "13px" }}>Loading timeline...</p>}
            {activeTimeline && !timelineLoading && (
              <div
                style={{
                  marginTop: "18px",
                  padding: "16px",
                  borderRadius: "8px",
                  background: "#f8fafc",
                  border: "1px solid #e2e8f0",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div>
                    <h4 style={{ margin: 0, fontSize: "14px" }}>
                      Follow-Up Timeline — {activeTimeline.subject?.subject_code} ({activeTimeline.total_sessions} session{activeTimeline.total_sessions !== 1 ? "s" : ""})
                    </h4>
                    <p style={{ margin: "3px 0 0", fontSize: "12px", color: "#64748b" }}>
                      Age Group: {activeTimeline.subject?.age_group} | Sex: {activeTimeline.subject?.biological_sex} | Baseline PHQ-9: {activeTimeline.subject?.baseline_phq9 ?? "N/A"}
                    </p>
                  </div>
                  <button type="button" onClick={() => setActiveTimeline(null)} style={{ ...secondaryBtnStyle, padding: "5px 10px", fontSize: "12px" }}>
                    Close
                  </button>
                </div>
                <div style={{ marginTop: "12px", display: "grid", gap: "8px" }}>
                  {(activeTimeline.timeline || []).map((item) => (
                    <div
                      key={item.id}
                      style={{
                        background: "#fff",
                        padding: "10px 14px",
                        borderRadius: "7px",
                        border: "1px solid #e2e8f0",
                        display: "flex",
                        justifyContent: "space-between",
                        fontSize: "12px",
                      }}
                    >
                      <div>
                        <strong>Session #{item.session_number}</strong> — {item.sanitized_filename}
                      </div>
                      <div style={{ color: "#64748b" }}>
                        Risk: <strong>{item.risk_level}</strong> | {new Date(item.created_at).toLocaleString()}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* ==================== TAB 4: PREPROCESSING & ML (WITH DISCLAIMER) ==================== */}
        {activeTab === "preprocessing" && (role === "clinician" || role === "researcher") && (
          <div style={cardStyle}>
            <div
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: "10px",
                background: "#eff6ff",
                border: "1px solid #bfdbfe",
                color: "#1e3a8a",
                padding: "11px 14px",
                borderRadius: "8px",
                marginBottom: "18px",
                fontSize: "12.5px",
                lineHeight: "1.5",
              }}
            >
              <Info size={16} style={{ flexShrink: 0, marginTop: "2px" }} />
              <span>
                <strong>Clinical Decision Support Disclaimer:</strong> {disclaimer || "AI screening aid only. Not a medical diagnosis. All outputs must be reviewed by a PMDC-registered clinician."}
              </span>
            </div>
            <div style={{ marginBottom: "18px", display: "flex", alignItems: "center", flexWrap: "wrap", gap: "12px" }}>
              <label style={{ fontSize: "13px", fontWeight: "600", color: "#334155" }}>
                Select EEG Record:
              </label>
              <select
                value={selectedRecordId || ""}
                onChange={(e) => setSelectedRecordId(e.target.value ? Number(e.target.value) : null)}
                style={{ ...inputStyle, width: "auto", minWidth: "300px" }}
              >
                <option value="">-- Select an uploaded EEG Record --</option>
                {eegRecords.map((rec) => (
                  <option key={rec.id} value={rec.id}>
                    ID #{rec.id} — {rec.subject_code || rec.subject_id} ({rec.original_filename || rec.sanitized_filename})
                  </option>
                ))}
              </select>
            </div>
            <SignalPreprocessingPanel
              key={selectedRecordId}
              recordId={selectedRecordId}
            />
            <div style={{ marginTop: "20px" }}>
              <MLPredictionPanel key={selectedRecordId} recordId={selectedRecordId} />
              <EEGImagesPanel key={`images-${selectedRecordId}`} recordId={selectedRecordId} />
            </div>
          </div>
        )}

        {/* ==================== TAB 5: ADMIN PANEL ==================== */}
        {activeTab === "clinics" && isAdmin && <ClinicsPanel styles={panelStyles} />}
        {activeTab === "audit" && isAdmin && <AuditLogPanel styles={panelStyles} />}
        {activeTab === "release" && isAdmin && <ReportTemplatesPanel styles={panelStyles} />}
        {activeTab === "admin" && isAdmin && <AnalyticsPanel styles={panelStyles} />}
        {activeTab === "admin" && isAdmin && (
          <div style={cardStyle}>
            <h3 style={{ margin: "0 0 4px", fontSize: "17px", fontWeight: "700", display: "flex", alignItems: "center", gap: "8px" }}>
              <ShieldCheck size={18} /> Admin Panel — Registered Users & PMDC Verification (US-04)
            </h3>
            <p style={{ color: "#64748b", fontSize: "13px", margin: "0 0 16px" }}>
              {usersList.length} user{usersList.length !== 1 ? "s" : ""} registered • All document views and status changes are logged for HIPAA/PMDC audit.
            </p>
            <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginBottom: "14px" }}>
              <input
                aria-label="Search users"
                placeholder="Search name, email or PMDC number"
                value={userSearch}
                onChange={(e) => setUserSearch(e.target.value)}
                style={{ ...inputStyle, flex: "1 1 260px", width: "auto" }}
              />
              <select
                aria-label="Filter by status"
                value={userStatus}
                onChange={(e) => setUserStatus(e.target.value)}
                style={{ ...inputStyle, width: "auto" }}
              >
                <option value="">All statuses</option>
                <option value="pending">Pending</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="suspended">Suspended</option>
              </select>
            </div>
            <div style={{ overflowX: "auto", border: "1px solid #e2e8f0", borderRadius: "8px", background: "#fff" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", textAlign: "left" }}>
                <thead>
                  <tr style={{ background: "#f8fafc", borderBottom: "1px solid #e2e8f0", fontSize: "12px", color: "#475569" }}>
                    <th style={{ padding: "10px 12px" }}>Name / Email</th>
                    <th style={{ padding: "10px 12px" }}>Role</th>
                    <th style={{ padding: "10px 12px" }}>PMDC & Expiry</th>
                    <th style={{ padding: "10px 12px" }}>Status & Audit</th>
                    <th style={{ padding: "10px 12px" }}>License Verification</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleUsers.length === 0 ? (
                    <tr>
                      <td colSpan="5" style={{ padding: "18px", color: "#64748b", textAlign: "center", fontSize: "13px" }}>
                        No registered users found.
                      </td>
                    </tr>
                  ) : (
                    visibleUsers.map((u) => {
                      const status = u.verification_status || "Pending";
                      const normalizedStatus = status.toLowerCase();
                      const isClinician = u.role?.toLowerCase() === "clinician";
                      const isApproved = normalizedStatus === "approved";
                      const isRejected = normalizedStatus === "rejected";
                      const isSuspended = normalizedStatus === "suspended";
                      return (
                        <tr key={u.id || u.email} style={{ borderBottom: "1px solid #f1f5f9", fontSize: "13px", verticalAlign: "top" }}>
                          <td style={{ padding: "10px 12px" }}>
                            <div style={{ fontWeight: "600", color: "#0f172a" }}>{u.full_name || "N/A"}</div>
                            <div style={{ fontSize: "12px", color: "#64748b" }}>{u.email}</div>
                            {failedLogins[u.email.toLowerCase()] >= 3 && (
                              <div style={{ fontSize: "11px", color: "#b91c1c", fontWeight: "600", marginTop: "3px" }}>
                                {failedLogins[u.email.toLowerCase()]} failed logins in 24 hours
                              </div>
                            )}
                          </td>
                          <td style={{ padding: "10px 12px", textTransform: "capitalize" }}>{u.role}</td>
                          <td style={{ padding: "10px 12px" }}>
                            {isClinician ? (
                              u.pmdc_number ? (
                                <div>
                                  <div style={{ fontWeight: "600", color: "#0f172a" }}>{u.pmdc_number}</div>
                                  {u.license_expiry_date && (
                                    <div style={{ fontSize: "11px", color: "#64748b" }}>
                                      Exp: {u.license_expiry_date}
                                    </div>
                                  )}
                                  <a
                                    href="https://pmdc.pk/"
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    style={{
                                      display: "inline-flex",
                                      alignItems: "center",
                                      gap: "4px",
                                      fontSize: "11px",
                                      color: "#0284c7",
                                      textDecoration: "none",
                                      marginTop: "3px",
                                      fontWeight: "500",
                                    }}
                                  >
                                    Verify on PMDC <ExternalLink size={11} />
                                  </a>
                                </div>
                              ) : (
                                <span style={{ color: "#94a3b8", fontSize: "12px" }}>Not provided</span>
                              )
                            ) : (
                              <span style={{ color: "#94a3b8", fontSize: "12px" }}>—</span>
                            )}
                          </td>
                          <td style={{ padding: "10px 12px" }}>
                            <span
                              style={{
                                ...getStatusBadgeStyle(status),
                                padding: "3px 8px",
                                borderRadius: "6px",
                                fontSize: "11px",
                                fontWeight: "600",
                                display: "inline-block",
                              }}
                            >
                              {status}
                            </span>
                            {u.verified_at && (
                              <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px" }}>
                                Audit: Admin #{u.verified_by || "?"} • {new Date(u.verified_at).toLocaleDateString()}
                              </div>
                            )}
                            {u.rejection_reason && (isRejected || isSuspended) && (
                              <div style={{ fontSize: "11px", color: "#b91c1c", marginTop: "3px", maxWidth: "220px" }}>
                                Reason: {u.rejection_reason}
                              </div>
                            )}
                          </td>
                          <td style={{ padding: "10px 12px" }}>
                            {u.role?.toLowerCase() !== "admin" ? (
                              <div style={{ display: "flex", flexWrap: "wrap", gap: "6px" }}>
                                {u.license_file_path && (
                                  <button
                                    type="button"
                                    onClick={() => handleViewLicense(u)}
                                    style={{
                                      ...secondaryBtnStyle,
                                      padding: "5px 9px",
                                      fontSize: "12px",
                                      color: "#0f172a",
                                    }}
                                  >
                                    <Eye size={13} />
                                    View License
                                  </button>
                                )}
                                {u.degree_file_path && (
                                  <button
                                    type="button"
                                    onClick={() => handleViewLicense(u, "degree")}
                                    style={{ ...secondaryBtnStyle, padding: "5px 9px", fontSize: "12px" }}
                                  >
                                    <Eye size={13} />
                                    View Degree
                                  </button>
                                )}
                                {!isApproved && (
                                  <button
                                    type="button"
                                    onClick={() => handleVerification(u, "Approved")}
                                    style={{
                                      ...secondaryBtnStyle,
                                      padding: "5px 9px",
                                      fontSize: "12px",
                                      color: "#15803d",
                                      borderColor: "#bbf7d0",
                                      background: "#f0fdf4",
                                    }}
                                  >
                                    {isSuspended ? "Reactivate" : "Approve"}
                                  </button>
                                )}
                                {!isRejected && !isApproved && !isSuspended && (
                                  <button
                                    type="button"
                                    onClick={() => handleVerification(u, "Rejected")}
                                    style={{
                                      ...secondaryBtnStyle,
                                      padding: "5px 9px",
                                      fontSize: "12px",
                                      color: "#b91c1c",
                                      borderColor: "#fecaca",
                                    }}
                                  >
                                    Reject
                                  </button>
                                )}
                                {isApproved && (
                                  <button
                                    type="button"
                                    onClick={() => handleVerification(u, "Suspended")}
                                    style={{
                                      ...secondaryBtnStyle,
                                      padding: "5px 9px",
                                      fontSize: "12px",
                                      color: "#b45309",
                                      borderColor: "#fde68a",
                                      background: "#fffbeb",
                                    }}
                                  >
                                    <Ban size={13} />
                                    Suspend
                                  </button>
                                )}
                              </div>
                            ) : (
                              <span style={{ color: "#94a3b8", fontSize: "12px" }}>—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
            <DataRetentionPanel
              buttonStyle={{ ...secondaryBtnStyle, padding: "5px 9px", fontSize: "12px" }}
            />
          </div>
        )}

        {/* ==================== TAB 6: NOTIFICATIONS ==================== */}
        {activeTab === "notifications" && (
          <div style={cardStyle}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
              <div>
                <h3 style={{ margin: 0, fontSize: "17px", fontWeight: "700", display: "flex", alignItems: "center", gap: "8px" }}>
                  <Bell size={18} /> Notifications History
                </h3>
                <p style={{ margin: "3px 0 0", fontSize: "12px", color: "#64748b" }}>
                  Last 20 system alerts and verification updates
                </p>
              </div>
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllNotificationsRead}
                  style={secondaryBtnStyle}
                >
                  Mark All Read
                </button>
              )}
            </div>

            {notifications.length === 0 ? (
              <div style={{ padding: "28px", textAlign: "center", color: "#64748b", fontSize: "13px", background: "#f8fafc", borderRadius: "8px", border: "1px solid #e2e8f0" }}>
                No notifications yet.
              </div>
            ) : (
              <div style={{ display: "grid", gap: "10px" }}>
                {notifications.map((n) => (
                  <div
                    key={n.id}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      gap: "12px",
                      padding: "14px 16px",
                      borderRadius: "8px",
                      background: n.is_read ? "#f8fafc" : "#eff6ff",
                      border: `1px solid ${n.is_read ? "#e2e8f0" : "#93c5fd"}`,
                    }}
                  >
                    <div>
                      <div style={{ fontSize: "13px", fontWeight: "700", color: "#0f172a" }}>
                        {n.title}
                      </div>
                      <div style={{ fontSize: "13px", color: "#334155", marginTop: "3px" }}>
                        {n.message}
                      </div>
                      <div style={{ fontSize: "11px", color: "#64748b", marginTop: "4px" }}>
                        {n.created_at ? new Date(n.created_at).toLocaleString() : ""}
                      </div>
                    </div>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => handleMarkNotificationRead(n.id)}
                        style={{ ...primaryBtnStyle, padding: "6px 12px", fontSize: "12px", whiteSpace: "nowrap" }}
                      >
                        Mark Read
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default Dashboard;
