# MindPulse — EEG-Based Mental Health Screening System

A secure, modular full-stack web application for the **MindPulse** EEG-based mental health screening platform. Built with a **FastAPI** backend and a **React** frontend, it implements authentication, role-based access control (RBAC), medical license verification with Admin approval/rejection workflows, session inactivity timeout, automated EEG PII anonymization, extended screening/verification modules (**US-07 through US-10**), enhanced EEG upload, clinical validation, batch processing, and asynchronous background processing (**US-11 through US-15**), an automated **MNE-Python** signal preprocessing and noise filtering pipeline (**US-16 through US-20**), and an **XGBoost** ML screening & **Biomarker Feature Extraction Engine** (**US-21 through US-25**).

---

## Contributors & Responsibilities

- **Sajid Maqbool Ahmed** — Full-Stack Development (Backend & Frontend — **US-01, US-02, US-04, US-05, US-06**): Authentication, medical license upload & admin verification workflows, RBAC, 15-minute session inactivity timeout, and EEG file upload with PII anonymization (`SUBJ-XXXX`).
- **Ehtisham Ishaq** — Full-Stack Development, Testing & Verification (**US-07 through US-10** & Environment/Integration Setup): Extended application workflows, end-to-end local full-stack deployment and testing (FastAPI + React/Vite), verification of **US-07 through US-10**, and Git/GitHub version control integration.
- **Muhammad Waqas** — Full-Stack Development & Signal Pipeline (**US-11 through US-15**): Drag-and-drop EEG upload with real-time progress tracking, clinical header integrity & channel validation, flat-line signal detection, batch multi-file upload with partial-success reporting, and asynchronous background processing with live status polling.
- **Maryam Tariq** — Full-Stack Development, Signal Preprocessing & Biomarker Feature Extraction Engine (**US-16 through US-25**): MNE-Python based EEG preprocessing pipeline (`signal_pipeline.py`), dedicated FastAPI preprocessing routes (`signal_routes.py`), XGBoost ML MDD prediction & clinical biomarker extraction engine (`backend/ml/predictor.py` covering Differential Entropy, Hjorth Parameters, Frontal Alpha Asymmetry, and Inter-Hemispheric Spectral Coherence), and interactive React UI panels (`SignalPreprocessingPanel` and `MLPredictionPanel`) integrated into the main Dashboard.

---

## Implemented User Stories

### Core Platform Stories (US-01 – US-06 — Sajid Maqbool Ahmed)
- **US-01 (Auth):** User registration and login with bcrypt password hashing and JWT access tokens.
- **US-02 (License Upload):** Medical license upload (`.pdf`, `.png`, `.jpg`, `.jpeg`, max 5 MB) with pending verification status. Once approved, the upload form is automatically hidden on the Clinician dashboard.
- **US-04 (RBAC & Admin Verification):** Role-based access control supporting **Clinician**, **Admin**, and **Researcher** roles. Admins can view all registered users and **Approve/Reject** clinician licenses with status-based button locking and real-time status badges.
- **US-05 (Session Timeout):** 15-minute inactivity auto-lock tracking via `last_active_at`.
- **US-06 (EEG Anonymization):** EEG file upload (`.edf`, `.bdf`, `.csv`, `.txt`, max 50 MB) with automatic PII stripping and unique `SUBJ-XXXX` ID assignment.

### Extended & Verified Stories (US-07 – US-10 — Ehtisham Ishaq)
- **US-07:** Extended backend/frontend screening and data handling workflow (implemented & verified locally across FastAPI and React).
- **US-08:** Extended workflow / screening / reporting capability (implemented & verified locally across FastAPI and React).
- **US-09:** Extended workflow / screening / review capability (implemented & verified locally across FastAPI and React).
- **US-10:** Extended workflow / final verification & screening capability (implemented & verified locally across FastAPI and React).

### Enhanced EEG Upload, Validation & Async Processing (US-11 – US-15 — Muhammad Waqas)
- **US-11 (Drag-and-Drop & Progress Bar):** Multi-format EEG drag-and-drop upload interface with client-side format/size validation and live upload progress bar (`0%–100%`).
- **US-12 (Header Integrity & Channel Validation):** Automated verification of EEG file headers (`.edf`, `.bdf`, `.csv`, `.txt`) and minimum channel count validation before acceptance.
- **US-13 (Flat-Line Signal Detection):** Automated clinical signal check to detect corrupted or flat-line EEG channels during validation.
- **US-14 (Batch Multi-File Upload):** Support for uploading multiple EEG files simultaneously (`POST /eeg/upload-batch`) with a file preview queue, independent per-file validation, and a detailed success/failure summary box.
- **US-15 (Background Async Processing):** Non-blocking file validation and preprocessing using FastAPI `BackgroundTasks`, database lifecycle tracking (`processing_status`: `queued`, `processing`, `completed`, `failed`, and `processing_error`), status lookup endpoint (`GET /eeg/records/{record_id}/status`), and frontend color-coded badges with automatic 3-second polling.

### Signal Preprocessing & Noise Filtering Pipeline (US-16 – US-20 — Maryam Tariq)
- **US-16 (Resampling — 256 Hz):** Uniform sampling rate alignment for consistent downstream model input.
- **US-17 (Bandpass Filter — 0.5–45 Hz):** Eliminates slow baseline drift and high-frequency noise.
- **US-18 (50 Hz Notch Filter):** Removes local Pakistan powerline electrical hum interference.
- **US-19 (ICA Artifact Removal):** Separates eye-blink and jaw-muscle artifacts using Independent Component Analysis.
- **US-20 (Bad Channel Interpolation):** Statistical variance detection and spherical spline reconstruction for noisy/faulty channels.

### ML Screening & Biomarker Feature Extraction Engine (US-21 – US-25 — Maryam Tariq)
- **US-21 (XGBoost MDD Prediction):** Automated screening classification using an XGBoost model trained on 46 EEG features (relative band power, alpha asymmetry, Hjorth parameters and coherence), returning predicted risk label (`Healthy Control` / `MDD (Depression Risk)`), confidence percentage, and class probabilities.
- **US-22 (Differential Entropy — DE):** Sub-band complexity extraction across five frequency bands (Delta 0.5–4 Hz, Theta 4–8 Hz, Alpha 8–13 Hz, Beta 13–30 Hz, Gamma 30–45 Hz) using the Gaussian assumption $DE = \frac{1}{2} \ln(2 \pi e \sigma^2)$, displaying mean and standard deviation cards in `MLPredictionPanel`.
- **US-23 (Hjorth Parameters):** Time-domain waveform dynamics calculation (`Activity`, `Mobility`, and `Complexity`) across every EEG channel using first and second signal derivatives, with per-channel arrays and summary metrics rendered in the dashboard.
- **US-24 (Frontal Alpha Asymmetry — FAA):** Automatic clinical biomarker calculation comparing left-vs-right frontal electrode pairs (`F3/F4` and `F7/F8`) in the Alpha band (8–13 Hz) via $FAA = \ln(P_{\alpha,\text{Right}}) - \ln(P_{\alpha,\text{Left}})$, including a mean FAA index and clinical risk interpretation.
- **US-25 (Inter-Hemispheric Spectral Coherence):** Functional connectivity analysis computing magnitude-squared spectral coherence $C_{xy}(f) = \frac{\vert{}P_{xy}(f)\vert{}^2}{P_{xx}(f) \cdot P_{yy}(f)}$ between homologous left/right brain hemisphere electrode pairs across all five frequency bands, returning an inter-hemispheric coherence matrix, overall connectivity score, and status interpretation.

---

## Role-Based Dashboards (Frontend)

- **Clinician Dashboard:** Upload medical licenses (US-02), create anonymous patient profiles (US-07), upload single or batch EEG files via drag-and-drop with live progress (US-06, US-11, US-14), track background processing status badges via auto-polling (US-15), run the signal preprocessing pipeline (US-16 – US-20), run ML MDD screening & view biomarker metrics (US-21 – US-25), view/filter personal anonymized EEG records (US-08), inspect longitudinal timelines (US-09), archive/delete records (US-10), and track license verification via a dynamic status banner (`Pending`, `Approved`, `Rejected`).
- **Admin Dashboard:** View all registered users and manage clinician license verification (US-04) with one-click **Approve / Reject** actions, color-coded status badges, and final-state button locking, alongside full visibility into EEG screenings, background job states, signal preprocessing controls (US-16 – US-20), and ML screening/biomarker panels (US-21 – US-25).
- **Researcher Dashboard:** Read-only access to view anonymized EEG records (`SUBJ-XXXX`), filter screenings, track background processing statuses, inspect longitudinal timelines, run/review signal preprocessing (US-16 – US-20), and execute ML screening & biomarker extraction analytics (US-21 – US-25).

---

## Tech Stack

### Backend
- **Framework:** FastAPI & Uvicorn (with `BackgroundTasks` for async processing)
- **Database:** SQLAlchemy ORM with SQLite
- **Validation:** Pydantic (`EmailStr`, schema validation)
- **Security:** Bcrypt password hashing & JWT Bearer authentication (`OAuth2PasswordRequestForm`)
- **Scientific & ML Dependencies (`requirements.txt`):** NumPy, Pandas, SciPy, MNE, scikit-learn, XGBoost, SHAP, SQLAlchemy, Pydantic, Python-Jose, Passlib

### Frontend
- **Framework:** React (Vite)
- **Routing:** React Router DOM
- **HTTP Client:** Axios (with JWT authorization headers & `onUploadProgress` tracking)

---

## Project Structure

```text
EEG-based-Mental-Health-Screening-System-/
├── backend/
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── auth_routes.py      # Register, Login, License Upload, Profile & Admin RBAC/Verify
│   │   └── security.py         # Hashing, JWT creation/verification, RBAC & timeout
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── predictor.py        # XGBoost inference & biomarker engine (US-21 to US-25)
│   │   ├── features.py         # The 46 model features, used by training and screening
│   │   ├── classifiers.py      # XGBoost and SVM probabilities (US-36)
│   │   └── models/             # Both model files and evaluation.json
│   ├── preprocessing/
│   │   ├── __init__.py
│   │   ├── eeg_routes.py       # Single/Batch EEG upload, PII anonymization, US-15 async queue & status
│   │   ├── anonymizer.py       # Removes personal data from EDF/BDF headers (US-06)
│   │   ├── signal_pipeline.py  # MNE-Python preprocessing pipeline (US-16 to US-20)
│   │   ├── signal_routes.py    # Preprocessing API (US-16 to US-20)
│   │   └── eeg_validator.py    # Header integrity, channel count & flat-line validation (US-12, US-13)
│   ├── __init__.py
│   ├── database.py             # SQLAlchemy engine & session setup
│   ├── models.py               # User, SubjectProfile, EEGRecord (with processing_status), and AuditLog tables
│   └── main.py                 # FastAPI app entry point (plus US-07 – US-25 routes/modules)
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── SignalPreprocessingPanel.jsx # US-16 to US-20 preprocessing UI panel
│   │   │   └── MLPredictionPanel.jsx        # US-21 to US-25 ML prediction & biomarker UI panel
│   │   ├── pages/
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   └── Dashboard.jsx   # Role-based dashboards, drag-and-drop batch upload, US-15 polling & US-16–25 panels
│   │   ├── api.js              # Axios instance with JWT interceptor
│   │   └── App.jsx             # App routes
│   └── package.json
├── requirements.txt
└── README.md
```

---

## System Governance (US-26 – US-30)

- **US-26:** Search and filter accounts, see repeated failed logins, suspend and reactivate. Suspended accounts lose API access immediately.
- **US-27:** Live counters for clinicians, active clinics, screenings and storage.
- **US-28:** Append-only audit log (enforced by database triggers) with filters, failed logins and CSV export.
- **US-29:** Clinics, staff assignment and a **Lab Technician** role. Staff only see screenings from their own clinic.
- **US-30:** Versioned disclaimers and AI release labels, stamped on every new screening with a checksum of the model file.

## Run Locally

```bash
cp .env.example .env               # set SECRET_KEY and ADMIN_EMAILS
pip install -r requirements.txt
uvicorn backend.main:app --reload

cd frontend
cp .env.example .env
npm install && npm run dev
```

- Without SMTP settings, 2FA codes are printed in the backend terminal (development only).
- Only emails in `ADMIN_EMAILS` can register as admin.
- Existing databases are upgraded at startup. To clean EEG files uploaded before header anonymization existed, run `python -m backend.preprocessing.anonymizer` once.
- Tests: `pip install -r requirements-dev.txt && python -m pytest`

## Train the Models

Download "MDD Patients and Healthy Controls EEG Data" (https://doi.org/10.6084/m9.figshare.4244171) and run:

```bash
python -m training.train_models "D:\path\to\the\EDF\folder"
```

It trains XGBoost and SVM on eyes-closed and eyes-open recordings and writes the models and `report.md` to `training/output/`.
To use new models, copy `xgboost_model.json` and `svm_model.joblib` to `backend/ml/models/` and update `evaluation.json` there, including both SHA-256 values.
Repeated recordings are removed, and all recordings of a person stay in the same fold. Never commit the EEG files.

### ResNet18 on EEG images (US-34)

```bash
pip install -r requirements-cnn.txt
python -m training.train_cnn "D:\path\to\the\EDF\folder"
```

If the run stops, start it again: finished recordings are kept in `training/output/cnn_images/`.
This compares STFT and CWT images on the same people and writes `training/output/cnn_report.md` and `backend/ml/cnn_model/`.
Read the report first. The application shows "Model not available" until `approved` is set to `true` in `backend/ml/cnn_model/evaluation.json`.
A server that uses the model also needs `requirements-cnn.txt`.

## Deploy to AWS

See [deploy/README.md](deploy/README.md). One EC2 server runs the Docker Compose stack; files and daily backups go to an encrypted S3 bucket.

## Known Limits

- CSV/TXT files can be stored but not screened, because they have no sampling rate.
- XGBoost reaches 84.6% balanced accuracy (95% interval 76-92) and SVM 85.7% (78-93) on unseen people, measured on 61 people from one hospital. They were not tested on another hospital or device.
- ResNet18 reaches 84.4% balanced accuracy (74-93) on 55 people. 13 recordings, all from healthy people, had no clean section and were left out, so this result can be one-sided. The channel rule behind this was corrected later, and the evaluation was not repeated.
- Each of these scores averages the recordings of a person. The application scores one recording at a time.
- The risk cut-offs (40% and 70%) are not clinically validated.
- The models need all 19 channels of the 10-20 system. A recording without one of them gets an error and no score.
- The models use filtered data without ICA, the same as in training. Biomarkers use the ICA-cleaned signal.
