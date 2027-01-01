# MindPulse Product Backlog

EEG-Based Mental Health Screening System. 90 items: 85 user stories and 5 non-functional requirements.


## User Authentication & Role-Based Access Control (RBAC)

This module manages secure user access and permissions across the MindPulse platform. It allows users to register and log in safely using encrypted passwords and token-based authentication. To maintain data security and clinical compliance, the system implements Role-Based Access Control (RBAC) for three distinct roles: Clinician, Admin, and Researcher. Each role is granted access only to its authorized features and dashboards—for example, Admins verify clinician medical licenses, Clinicians upload and manage anonymized EEG screenings, and Researchers analyze extracted biomarkers without administrative or editing privileges. Additionally, the module includes a 15-minute session inactivity timeout to automatically protect sensitive medical workspaces.

| PD-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-01 | As a psychiatrist or psychologist I am able to register and log in with my work email and password and can access the mental health screening portal in a safe and secure manner. | High | The Clinician can register and log-on with proper credentials.<br>• Invalid credentials display an error message. | 3 | Pending |
| US-02 | As a doctor, during registration, I can upload my medical license and degree, so that my credentials as a doctor are verified by the admin. | High | Doctor can upload License documents in pdf/Images format.<br>The files uploaded are stored for admin approval. | 3 | Pending |
| US-03 | As an admin, I can check submitted doctor credentials and approve or deny accounts to allow only verified clinicians to check patients. | High | Admin can see submitted credentials.<br>• Account status updates to approved or rejected. | 5 | Pending |
| US-04 | As a User, I want to get the relevant tools on my User Dashboard immediately after logging on. | Medium | User roles (Admin, Clinician, Researcher) are used to load the dashboard.<br>Summary counts are properly loaded from the database. | 2 | Pending |
| US-05 | As a clinician, I want my session automatically lock after 15 minutes of no activity, so that unattended computers don't share patient information. | High | After 15 minutes of inactivity, session is expired.<br>User is securely taken to the login screen. | 3 | Pending |

## Patient Privacy and Anonymization Management

This module protects patient confidentiality by ensuring that no personal identifying information (PII) is stored or exposed on the MindPulse platform. When a clinician uploads an EEG file (such as .edf, .bdf, .csv, or .txt), the system automatically strips sensitive details like names and personal records from the file header. Each patient is then assigned a unique anonymous subject code (e.g., SUBJ-XXXX) for tracking screenings and longitudinal timelines. This approach allows clinicians and researchers to safely analyze brainwave data and run machine learning predictions while maintaining full privacy compliance.

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-06 | As a privacy-compliant clinician, I want to system automatically strip patient names and personal IDs from uploaded EEG headers and assign an anonymous ID. | High | • Personal metadata is removed when uploaded to the file.<br>•An anonymous identifier (e.g., SUBJ-1026) is automatically generated. | 5 | Pending |
| US–07 | As a clinician, I would like to be able to develop an anonymous patient profile (age group, biological sex, optional baseline PHQ-9 score), to provide clinical context for the EEG findings. | High | • Age group,<br>Gender and PHQ-9 score are entered into the patient profile form.<br>• Record is securely linked to the anonymous ID. | 3 | Pending |
| US-08 | As a physician, I would like to be able to search and filter patient screenings by Subject ID, date or depression risk level to help me locate records quickly during consultations. | High | •Records are filtered in real time by Subject ID or by risk level in the search bar.<br>• Date range filter works correctly. | 3 | Pending |
| US-09 | As a psychiatrist, I want to be able to follow up EEG sessions with the same Subject ID to track patient progress over treatment weeks | High | •When using follow-up recordings, they are added to the existing Subject ID.<br>•Longitudinal timeline view shows previous sessions. | 5 | Pending |
| US-10 | As a clinic admin, I want to be able to archive or permanently delete old patient records and cloud EEG files when requested, to adhere to data retention policies. | High | •Admin has the ability to initiate record archiving or permanent deletion.<br>•Accidental data loss is prevented by confirmation prompt. | 3 | Pending |

## EEG File Ingestion and Formate Validation

Format checking, out-of-distribution rejection, and uploading raw brainwave files are all covered in this epic. Technicians can upload EDF/BDF files and identify faulty files early thanks to the user tales. Five user tales (US-11 to US-15) are included. Table 10 lists the user stories for this epic along with their status, story points, acceptance criteria, and priority.

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-11 | As a clinician, I can easily upload .edf and .bdf brainwave files using a drag-and-drop feature alongside a live progress bar, making the submission of recordings swift and simple. | High | • The drag-and-drop area accepts .edf and .bdf file formats.<br>•A real-time progress bar indicates the upload percentage. | 3 | Pending |
| US-12 | As a user, I expect the system to immediately check file extension, channel count, and header integrity during upload, allowing for early detection of broken files. | High | • Header validation occurs instantly once a file is selected. • An informative error message appears for invalid headers. | 3 | Pending |
| US-13 | As a clinician, I desire an automatic out-of-distribution detector that refuses flat-line or corrupted files, ensuring invalid entries do not generate inaccurate screening results. | High | • The system identifies corrupted files and flat-lining signals. • Processing is halted, and the user is alerted. | 5 | Pending |
| US-14 | As a clinic technician, I want to be able to select and upload several EEG recordings simultaneously so that multiple screenings can be queued without repeating manual procedures. | High | • The upload dialog allows for multi-file selection. • A batch queue processes the files one after another. | 5 | Pending |
| US-15 | As a user, I want tasks for heavy signal cleaning and AI inference to operate in the background asynchronously, ensuring the web dashboard remains responsive. | High | • A background worker manages processing duties.<br>• UI shows current task status without lagging. | 5 | Pending |

## Signal Preprocessing and Noise Filtering

This module automatically cleans and prepares raw EEG recordings before feature extraction and machine learning analysis. Using the MNE-Python library, it resamples every recording to a uniform 256 Hz sampling rate to ensure consistent model input. It then applies a 0.5–45 Hz bandpass filter to remove slow baseline drifts and high-frequency noise, along with a 50 Hz notch filter to eliminate local powerline electrical interference. To further improve signal quality, the pipeline uses Independent Component Analysis (ICA) to isolate and remove eye-blink and muscle artifacts, and automatically detects and interpolates noisy or faulty channels so the resulting brainwave data is accurate and reliable for clinical screening.

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-16 | As a signal processing pipeline, I want EEG recordings that are uploaded to be automatically resampled to a consistent frequency (256 Hz) to ensure all recordings align with model requirements. | High | • Resampling function ensures sampling rate uniformity at 256 Hz.• The integrity of output data is validated. | 3 | Pending |
| US-17 | As a researcher, I want the raw EEG signals filtered in the range of 0.5 Hz to 45 Hz using MNE-Python to eliminate slow baseline drift and high-frequency noise. | High | • Bandpass filter (0.5–45 Hz) is applied successfully.• The filtered waveform is saved for further analysis. | 3 | Pending |
| US-18 | As a clinician in Pakistan, I want an automatic application of a 50 Hz powerline notch filter to prevent local electrical hum from affecting brainwave recordings. | High | • The 50 Hz notch filter effectively removes powerline interference.• A clean frequency spectrum is maintained. | 2 | Pending |
| US-19 | As a clinician, I want Independent Component Analysis (ICA) to independently remove eye-blink and jaw-muscle artifacts, ensuring that only clean neural signals are retained. | High | • ICA effectively separates artifact components from neural signals.• Clean epochs are produced for modeling. | 8 | Pending |
| US-20 | As a technician, I want to identify and reconstruct noisy electrode channels using data from adjacent sensors, preventing a single loose wire from compromising the session. | Medium | • Bad channels are detected through statistical variance analysis.• Spherical spline interpolation reconstructs the data for those channels. | 5 | Pending |

## Biomarker Feature Extraction Engine

This module extracts meaningful mathematical and clinical features from cleaned EEG signals to support mental health screening and depression risk analysis. It calculates Differential Entropy (DE) across five key frequency bands (Delta, Theta, Alpha, Beta, and Gamma) to measure signal complexity, along with time-domain Hjorth Parameters (Activity, Mobility, and Complexity) to capture waveform dynamics for every channel. In addition, it computes Frontal Alpha Asymmetry (FAA) using the F3/F4 and F7/F8 electrode pairs as a primary biomarker for depression, and Inter-Hemispheric Spectral Coherence to evaluate functional connectivity between the left and right sides of the brain. All extracted metrics are structured and displayed in the role-based dashboard for clinicians and researchers to review alongside the machine learning prediction without altering the existing XGBoost model.

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-21 | As a researcher, I require both absolute and relative PSD computed for Delta, Theta, Alpha, Beta, and Gamma bands through Welch's method. | High | • Welch's approach calculates power spectral density for each band.<br>• Feature values are kept in a table format. | 5 | Pending |
| US-22 | As an ML engineer, I want Differential Entropy calculated over all frequency sub-bands to detect non-linear complexity changes linked to depression. | High | • The formula for differential entropy is utilized on sub-bands.<br>• Output characteristics match the input specifications of the classifier. | 5 | Pending |
| US-23 | As a researcher, I aim to extract time-domain Activity, Mobility, and Complexity parameters for each channel to measure waveform dynamics. | High | •Parameters are computed for every channel.<br>• The numerical feature array has been created successfully. | 3 | Pending |
| US-24 | As a psychiatrist, I aim for automatic calculation of left-vs-right frontal alpha power asymmetry (F3/F4, F7/F8) to serve as a main clinical biomarker for MDD. | High | • Asymmetry is assessed by comparing pairs of frontal electrodes.<br>• The asymmetry index score is recorded in the patient file. | 5 | Pending |
| US-25 | As a researcher, I aim to calculate spectral coherence between the left and right brain hemispheres to identify disruptions in functional connectivity. | Medium | • The inter-hemispheric coherence matrix is calculated.<br>• Model ingestion saves feature metrics. | 5 | Pending |

## System Governance

This module allows administrators to oversee the MindPulse platform, manage user accounts, and verify clinician medical licenses. It ensures safe and compliant operations by enforcing role permissions, tracking system activity logs, and maintaining secure record management across all dashboards.

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-26 | As a system admin, I want to suspend or deactivate compromised clinician accounts so that unauthorized users cannot access screening tools. This will help protect the system from misuse and ensure verified clinicians have access. I need a way to identify these accounts quickly and take action when needed. | High | I find that the Admin moderation panel supports account suspension and activation.<br>•Suspended accounts are immediately blocked from API access. | 3 | Pending |
| US-27 | As an admin, I need a system analytics overview that shows how many clinicians are registered, how many labs are active, how many EEG screenings have been processed and how much cloud storage is being used. | Medium | • I notice that the admin dashboard shows real‑time platform KPI counters.<br>• Metrics update dynamically from PostgreSQL and AWS S3. | 3 | Pending |
| US-28 | As an admin, I want to see security audit logs that cannot be changed and also failed login attempts. That way I can keep an eye on HIPAA access compliance across the platform. | Low | • I notice that the audit log table records user logins, file uploads and exports.<br>• I notice that failed authentication attempts trigger security log entries. | 2 | Pending |
| US-29 | As an admin I want to set up clinic profiles for each institution and assign lab technicians to supervising psychiatrists so that data access stays scoped to each clinc. | Low | • Admin can create clinic organizations and link staff accounts. I find this useful for setting up locations.<br>• Clinicians only view screenings belonging to their clinic. | 2 | Pending |
| US-30 | As an admin, I want to manage clinical disclaimer templates and model version tags so that every generated report shows the active AI release | Medium | • The admin panel lets you change the wording and the model label.. | 3 | Pending |

## Spectrogram Generation and Computer Vision Pipeline

This epic turns cleaned EEG recordings into standardized time-frequency images and classifies them with a convolutional neural network (CNN). It forms the computer vision half of the dual AI pipeline and contains five user stories (US-31 to US-35).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-31 | As an ML engineer, I want cleaned EEG segments converted into Short-Time Fourier Transform (STFT) spectrograms, so that the CNN can learn how brain rhythms change over time.<br>Depends on: US-16 to US-20, US-64 | High | • Every clean epoch produces one spectrogram per selected channel, covering 0.5–45 Hz.<br>• Window, overlap and normalization settings are fixed in configuration and saved with the output.<br>• The same input always produces an identical image. | 5 | Pending |
| US-32 | As a researcher, I want Continuous Wavelet Transform (CWT) scalograms generated alongside STFT images, so that I can compare which representation supports better classification.<br>Depends on: US-31 | Medium | • Scalograms use Morlet wavelets over the same channels and frequency range as STFT.<br>• STFT and CWT outputs are stored separately and linked to the same record.<br>• An ablation table compares both representations on the same test subjects. | 5 | Pending |
| US-33 | As an ML engineer, I want frontal and temporal channel spectrograms arranged in one image grid, so that the CNN can learn patterns across channels.<br>Depends on: US-31 | Medium | • Channel order in the grid is fixed and documented.<br>• The final image matches the ResNet18 input size of 224 × 224 × 3.<br>• A missing channel is reported and never silently replaced. | 3 | Pending |
| US-34 | As a psychiatrist, I want spectrogram images assessed by a trained ResNet18 model, so that visual EEG patterns contribute to the screening result.<br>Depends on: US-33, US-81 to US-83 | High | • The model returns a probability between 0 and 1 for each recording.<br>• Only a model version with a recorded evaluation (US-83) can be used for screening.<br>• If no approved model is available, the screen shows “Model not available” and no score. | 13 | Pending |
| US-35 | As a clinician, I want processed features and images saved after the first analysis, so that a case reopens without waiting.<br>Depends on: US-31 | Medium | • Reopening an analyzed case loads saved results in under 2 seconds.<br>• Saved results are recalculated when the recording, pipeline or model version changes.<br>• Deleting a subject also deletes all saved artifacts. | 3 | Pending |

## Dual AI Ensemble and Classification Engine

This epic combines the traditional machine learning models and the CNN into one calibrated screening score, and shows clinicians how certain that score is. It contains five user stories (US-36 to US-40).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-36 | As a psychiatrist, I want EEG biomarkers assessed by trained XGBoost and SVM classifiers, so that I receive a feature-based depression risk score.<br>Depends on: US-21 to US-25, US-81 to US-83 | High | • Both models use the same documented feature set and subject split.<br>• Each model returns its own probability, stored with the screening result.<br>• Evaluation results for both models are recorded before release. | 8 | Pending |
| US-37 | As a physician, I want the machine learning and CNN predictions merged into one calibrated score, so that I can interpret a single screening result.<br>Depends on: US-34, US-36, US-84 | High | • The fusion method and weights are selected on validation data only.<br>• The composite score is calibrated, and its calibration error is reported.<br>• If one model is unavailable, the result states which model was used. | 5 | Pending |
| US-38 | As a psychiatrist, I want to see each model’s score and whether the models agree, so that I can judge how far to rely on the result.<br>Depends on: US-37 | High | • XGBoost, SVM, CNN and composite scores appear side by side.<br>• An indicator shows “Agree” or “Disagree” using a documented rule.<br>• Cases where models disagree are marked “Needs clinical review”. | 3 | Pending |
| US-39 | As a clinician, I want an uncertainty range shown with every score, so that borderline cases receive further examination.<br>Depends on: US-37 | Medium | • A lower and upper bound is displayed with the composite score.<br>• Cases whose range crosses the decision threshold are flagged as borderline.<br>• The estimation method is described in the model card (US-85). | 5 | Pending |
| US-40 | As a clinician, I want AI inference to finish quickly, so that results are available during the consultation.<br>Depends on: US-34, US-36 | High | • Models run in an optimized format such as ONNX or TorchScript.<br>• Dual-pipeline inference completes in under 5 seconds for 95% of test recordings on the target server, excluding signal cleaning.<br>• Optimized and original model outputs differ by no more than 0.01. | 5 | Pending |

## Explainable AI and Visualization Dashboard

This epic lets clinicians inspect the EEG signal and understand why the AI produced a result. It covers interactive waveforms, Grad-CAM heatmaps, SHAP explanations and in-page help, and contains five user stories (US-41 to US-45).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-41 | As a physician, I want to zoom, pan and switch EEG channels on an interactive chart, so that I can examine the recording in detail.<br>Depends on: US-16 to US-20 | High | • All channels can be shown or hidden individually.<br>• Zoom, pan and reset work with mouse, touch and keyboard.<br>• A 10-minute, 19-channel recording opens in under 3 seconds. | 5 | Pending |
| US-42 | As a clinician, I want to switch between raw and cleaned signals with one click, so that I can confirm what the cleaning removed.<br>Depends on: US-41 | Medium | • The switch keeps the same time window and channels.<br>• The chart clearly labels which signal is displayed.<br>• Repaired channels and removed ICA components are listed. | 3 | Pending |
| US-43 | As a psychiatrist, I want a Grad-CAM heatmap over the spectrogram, so that I can see which time-frequency regions influenced the CNN.<br>Depends on: US-34 | High | • The heatmap is aligned with the spectrogram’s time and frequency axes.<br>• Overlay opacity can be adjusted or switched off.<br>• A note explains that the heatmap shows model attention, not a clinical finding. | 8 | Pending |
| US-44 | As a psychiatrist, I want a SHAP waterfall chart, so that I can see which biomarkers raised or lowered the score.<br>Depends on: US-36 | High | • The chart shows the ten most influential biomarkers and their direction.<br>• The base value and contributions add up to the model output.<br>• The explanation is stored with the result and model version. | 5 | Pending |
| US-45 | As a clinician, I want short explanations of technical terms, so that I can read the dashboard without a signal processing background.<br>Depends on: None | Medium | • Help is available for PSD, Differential Entropy, Hjorth, FAA, coherence, SHAP and Grad-CAM.<br>• Help opens by hover, tap and keyboard focus.<br>• Wording is reviewed by a mental health professional. | 2 | Pending |

## Clinical Reporting and PDF Export Module

This epic produces verifiable clinical reports and research exports from completed screenings. It contains five user stories (US-46 to US-50).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-46 | As a psychiatrist, I want to export a screening as a PDF report, so that I can add it to the patient’s clinical file.<br>Depends on: US-30, US-38, US-43, US-44, US-50 | High | • The report contains the SUBJ-ID, scores, uncertainty, explanations, clinical notes, model version and active disclaimer.<br>• No patient name or other personal identifier appears in the file.<br>• The report is generated in under 10 seconds and the export is written to the audit log. | 8 | Pending |
| US-47 | As a clinician, I want to choose the channels and charts in a report, so that it contains only what is relevant to the case.<br>Depends on: US-46 | Low | • Sections can be selected before export, with a preview.<br>• Unselected sections do not appear in the PDF.<br>• The disclaimer, model version and scores cannot be removed. | 3 | Pending |
| US-48 | As a clinic administrator, I want each report to carry a verification code, so that printed copies can be authenticated.<br>Depends on: US-46 | Low | • Each report has a unique SHA-256 hash and QR code.<br>• Scanning the code shows valid, altered or revoked status.<br>• The verification page shows no clinical data. | 5 | Pending |
| US-49 | As a researcher, I want to export anonymized features and scores, so that I can analyze them in statistical software.<br>Depends on: US-29, US-36 | Medium | • Exports are available as CSV and JSON with a data dictionary.<br>• Only records within the user’s clinic scope are included.<br>• Every export is written to the audit log. | 3 | Pending |
| US-50 | As a physician, I want to save confidential clinical notes with each recording, so that my assessment stays beside the AI result.<br>Depends on: US-29 | High | • Notes can be added and edited only by authorized clinicians.<br>• Each change records the author and time, and earlier versions are kept.<br>• Notes can be included in or left out of the PDF report. | 3 | Pending |

## Non-Functional Requirements, Security and DevOps

This epic defines the security, quality and deployment standards that every release must meet. It contains five non-functional requirements (NFR-51 to NFR-55).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| NFR-51 | As a security officer, I want EEG files and their metadata encrypted in storage and in transit, so that patient data stays protected.<br>Depends on: US-88 | High | • S3 objects and database storage use AES-256 encryption.<br>• Public endpoints accept TLS 1.3 connections only.<br>• The S3 bucket blocks all public access. | 5 | Pending |
| NFR-52 | As a system administrator, I want every API request checked for identity, role and clinic, so that users reach only the data they are authorized to see.<br>Depends on: US-04, US-29 | High | • Requests without a valid token receive HTTP 401.<br>• Requests outside the user’s role receive 403, and records of other clinics are not disclosed.<br>• Automated tests cover every endpoint for every role. | 5 | Pending |
| NFR-53 | As a clinician, I want the dashboard to work on common browsers and tablets, so that I can use it on clinic equipment.<br>Depends on: None | High | • Core workflows pass on current Chrome, Edge, Firefox and Safari.<br>• Layouts work from 768 px width without horizontal page scrolling.<br>• Core workflows can be completed by keyboard and meet WCAG 2.1 AA contrast. | 5 | Pending |
| NFR-54 | As a DevOps engineer, I want the complete system packaged with Docker Compose and backed up daily, so that it can be deployed and recovered reliably.<br>Depends on: None | High | • One documented command builds and starts all services.<br>• An encrypted database backup runs daily and is kept for 30 days.<br>• A restore test is completed before every major release. | 5 | Pending |
| NFR-55 | As a QA lead, I want automated tests to run on every pull request, so that defects are found before code is merged.<br>Depends on: None | High | • The CI pipeline runs backend tests, frontend build and lint checks.<br>• Core backend code has at least 90% test coverage.<br>• Pull requests with failing checks cannot be merged. | 5 | Pending |

## Mobile Onboarding & Dual-Role Portal Experience

This epic guides new users through setup and provides secure access for clinicians and patients on mobile devices. It contains five user stories (US-56 to US-60).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-56 | As a new user, I want a welcome screen after registration, so that I know my account status and what to do next.<br>Depends on: US-01 | Medium | • The screen shows the user’s name, role and verification status.<br>• The next required action is clearly stated.<br>• Links lead to the System Overview and Dashboard. | 2 | Pending |
| US-57 | As a first-time clinician, I want a four-step system overview, so that I understand the screening process before using it.<br>Depends on: US-56 | Medium | • The steps cover upload, signal cleaning, AI analysis and reporting.<br>• The overview can be skipped and reopened later.<br>• The clinical decision-support notice must be acknowledged once. | 3 | Pending |
| US-58 | As a user, I want separate clinician and patient sign-in options on one page, so that I reach the correct portal.<br>Depends on: US-60 | Medium | • The selected portal is clearly indicated.<br>• Clinician accounts cannot open the patient portal, and patient accounts cannot open the clinician portal.<br>• The page works on screens from 360 px wide. | 3 | Pending |
| US-59 | As a returning clinician, I want to sign in with Face ID, Touch ID or a passkey, so that I can access the portal quickly and securely.<br>Depends on: US-01 | Low | • Passkeys use the WebAuthn standard, and no biometric data reaches the server.<br>• Password and 2FA sign-in remain available as a fallback.<br>• Users can view and remove registered devices. | 8 | Pending |
| US-60 | As a patient, I want to sign in with my SUBJ-ID and a passcode, so that I can check my screening status without revealing my identity.<br>Depends on: US-07, US-77, US-87 | Medium | • The clinic issues a one-time passcode that the patient changes at first sign-in.<br>• The portal shows appointment and processing status only, never AI scores.<br>• Five failed attempts lock access for 15 minutes. | 8 | Pending |

## Multi-Channel Montage & Electrode Quality Assurance

This epic checks electrode placement and signal quality before analysis, so that poor recordings are corrected at the source. It contains five user stories (US-61 to US-65).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-61 | As a lab technician, I want uploaded channel names matched to the international 10–20 system, so that every electrode is analyzed in the correct position.<br>Depends on: US-12 | High | • Common naming formats such as “EEG Fp1-REF” are matched automatically.<br>• Unknown names can be assigned manually before processing.<br>• Two channels cannot be assigned to the same position. | 5 | Pending |
| US-62 | As a lab technician, I want a quality score for each electrode, so that I can repeat a poor recording while the patient is present.<br>Depends on: US-61 | High | • Each electrode is rated Green, Amber or Red using documented limits.<br>• An overall quality percentage is shown before AI analysis.<br>• Recordings below the minimum quality need clinician confirmation to continue. | 5 | Pending |
| US-63 | As a researcher, I want Common Average Referencing available in preprocessing, so that reference electrode bias is reduced.<br>Depends on: US-20 | Low | • Bad channels are excluded from the average.<br>• The reference method is recorded in the preprocessing report.<br>• The method matches the one used to train the active model. | 3 | Pending |
| US-64 | As an ML engineer, I want recordings divided into 4-second epochs, so that models are trained and tested on consistent segments.<br>Depends on: US-16 to US-20 | High | • Epochs are 4 seconds long and do not overlap.<br>• Epochs above the amplitude limit are rejected and counted.<br>• A recording with too few clean epochs is not screened, and the reason is shown. | 3 | Pending |
| US-65 | As a lab technician, I want to mark recordings as eyes-open or eyes-closed, so that alpha activity is interpreted correctly.<br>Depends on: US-11 | Medium | • The recording condition is required at upload.<br>• The condition appears beside alpha power and in the report.<br>• A warning appears if the condition differs from the model’s training data. | 2 | Pending |

## Topographic Brain Mapping & Cortical Region Analytics

This epic presents EEG biomarkers by scalp location and brain region to support clinical interpretation. It contains five user stories (US-66 to US-70).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-66 | As a psychiatrist, I want scalp maps of band power, so that I can see how activity is distributed across the head.<br>Depends on: US-21, US-61 | Medium | • Maps are available for Delta, Theta, Alpha, Beta and Gamma bands.<br>• Each map shows electrode positions and a color scale in µV².<br>• Repaired electrodes are marked on the map. | 5 | Pending |
| US-67 | As a psychiatrist, I want biomarkers grouped by brain region, so that I can review frontal activity quickly.<br>Depends on: US-61 | Medium | • Results are grouped into frontal, temporal, central, parietal and occipital regions.<br>• The electrodes in each region are listed.<br>• Left and right sides can be compared. | 3 | Pending |
| US-68 | As a clinician, I want biomarkers compared with an age-matched reference range, so that unusual values stand out.<br>Depends on: US-07, US-81 | Medium | • The reference dataset, its size and age groups are cited on screen.<br>• Values outside the reference range are highlighted without diagnostic wording.<br>• No comparison is shown when no suitable reference group exists. | 8 | Pending |
| US-69 | As a psychiatrist, I want Theta/Beta and Alpha/Theta ratios on the summary, so that I can include them in my assessment.<br>Depends on: US-21 | Medium | • Ratios are calculated from the stored PSD values.<br>• The formula and recording condition are shown with each ratio.<br>• Ratios appear in the PDF report. | 2 | Pending |
| US-70 | As a researcher, I want model importance shown by electrode on a scalp diagram, so that I can see which locations influenced the score.<br>Depends on: US-44, US-66 | Low | • The map uses a model trained on electrode-level features.<br>• Positive and negative contributions use different colors.<br>• The view states that importance does not prove a clinical cause. | 5 | Pending |

## Clinical Collaboration, Second Opinion & Case Review

This epic supports second opinions, follow-up of priority cases and structured feedback on AI results. It contains five user stories (US-71 to US-75).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-71 | As a clinician, I want to share an anonymized case with a senior psychiatrist, so that I can obtain a second opinion.<br>Depends on: US-29 | High | • Access is read-only, limited to one case, and expires on a set date.<br>• The sharing clinician can withdraw access at any time.<br>• Sharing and every view are written to the audit log. | 8 | Pending |
| US-72 | As a consulting psychiatrist, I want to add a structured review to a shared case, so that my opinion is recorded separately from the original notes.<br>Depends on: US-71 | Medium | • Reviews include findings, agreement and recommendation fields.<br>• Each review shows the author, credentials and time.<br>• The primary clinician’s notes cannot be changed by the reviewer. | 5 | Pending |
| US-73 | As a psychiatrist, I want to mark cases as “Priority Follow-Up”, so that urgent patients appear first in my worklist.<br>Depends on: US-08 | High | • Flagged cases appear at the top of the worklist.<br>• The flag records who set it, when and why.<br>• Only a clinician can set or remove the flag; AI can only suggest it. | 3 | Pending |
| US-74 | As a clinician, I want to record whether I agree with the AI result, so that real-world model performance can be audited.<br>Depends on: US-38 | Medium | • Options are Agree, Disagree and Unsure, with an optional reason.<br>• Feedback is stored with the model version.<br>• Administrators see agreement rates without patient identities. | 3 | Pending |
| US-75 | As a supervising clinician, I want a notification when a technician’s recording is ready, so that I can review it promptly.<br>Depends on: US-15, US-29 | Medium | • The assigned supervisor is notified when processing completes or fails.<br>• Selecting the notification opens the case.<br>• Notifications contain the SUBJ-ID only. | 2 | Pending |

## Clinical Auditability, Model Versioning & Disaster Recovery

This epic makes results reproducible and keeps the service secure and recoverable. It contains five user stories (US-76 to US-80).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-76 | As an ML engineer, I want the exact model versions stored with every result, so that any screening can be reproduced.<br>Depends on: US-30, US-37 | High | • Each result stores the version and checksum of every model used.<br>• The preprocessing version and settings are stored too.<br>• Re-running a stored case with the same versions gives the same score. | 3 | Pending |
| US-77 | As a system administrator, I want repeated sign-in attempts limited, so that accounts are protected from brute-force attacks.<br>Depends on: US-28 | High | • Five failed attempts within 15 minutes lock sign-in for 15 minutes.<br>• Limits apply per account and per IP address.<br>• Lockouts are written to the audit log. | 3 | Pending |
| US-78 | As a clinic administrator, I want backups and EEG archives checked automatically, so that data loss is found early.<br>Depends on: NFR-54 | High | • File checksums are verified daily.<br>• A failed or missing backup alerts the administrator.<br>• A monthly restore test confirms that the backup can be used. | 5 | Pending |
| US-79 | As a researcher, I want to export a de-identified cohort in BIDS format, so that it can be used in standard EEG research tools.<br>Depends on: US-49, US-87 | Medium | • The export contains EDF files with JSON and TSV sidecar files.<br>• The output passes the official BIDS validator.<br>• Only recordings with research consent are included. | 8 | Pending |
| US-80 | As a clinician, I want clear guidance and automatic retry when a service is unavailable, so that patient care continues.<br>Depends on: US-15 | High | • A plain message explains what is unavailable and that usual clinical assessment should continue.<br>• Interrupted uploads retry automatically without creating duplicates.<br>• No estimated or outdated score is shown as a new result. | 5 | Pending |

## Model Development, Validation & AI Governance

This epic covers the data and evidence required before any AI score is shown to clinicians. It must be completed before US-34, US-36 and US-37 can be accepted. It contains five user stories (US-81 to US-85).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-81 | As an ML engineer, I want a documented, labelled EEG dataset, so that models are trained on lawful and suitable data.<br>Depends on: None | High | • The source, license, consent basis, labels and number of subjects are recorded.<br>• Each file is linked to a depressed or healthy-control label at subject level.<br>• Raw data is kept out of the public repository. | 5 | Pending |
| US-82 | As an ML engineer, I want a repeatable training pipeline, so that any released model can be rebuilt.<br>Depends on: US-31, US-64, US-81 | High | • One command trains each model from a fixed configuration and random seed.<br>• Training uses the same preprocessing code as the live system.<br>• Code version, settings and metrics are saved for every run. | 8 | Pending |
| US-83 | As a psychiatrist, I want models tested on patients they have never seen, so that reported performance is trustworthy.<br>Depends on: US-82 | High | • No subject appears in both training and test data.<br>• Sensitivity, specificity, ROC-AUC and confusion matrix are reported with 95% confidence intervals.<br>• Results are compared with a simple baseline model. | 5 | Pending |
| US-84 | As a clinical supervisor, I want risk thresholds chosen from evidence, so that Low, Moderate and High have a clear meaning.<br>Depends on: US-83 | High | • Thresholds are selected on validation data and confirmed on test data.<br>• The expected missed-case and false-alarm rates are documented.<br>• A qualified mental health professional approves the thresholds. | 3 | Pending |
| US-85 | As a clinician, I want a model card for each AI release, so that I know its intended use and limits.<br>Depends on: US-83 | Medium | • The card states training data, performance, limitations and unsuitable uses.<br>• Performance is reported by age group and sex where data allows.<br>• The card opens from every screening result. | 3 | Pending |

## Release Readiness & Clinical Operations

This epic covers the remaining work needed to run MindPulse as a dependable service and hand it over to users. It contains five user stories (US-86 to US-90).

| PB-ID | User Story | Priority | Acceptance Criteria | Story Points | Status |
| --- | --- | --- | --- | --- | --- |
| US-86 | As a registered user, I want to reset a forgotten password, so that I can regain access without contacting the admin.<br>Depends on: US-01 | High | • A single-use reset link is emailed and expires after 15 minutes.<br>• The page gives the same response whether or not the email is registered.<br>• All active sessions end after a successful reset. | 3 | Pending |
| US-87 | As a clinician, I want to record patient consent, so that recordings are processed and shared lawfully.<br>Depends on: US-07 | High | • Consent for screening and for research is recorded separately, with date and form version.<br>• A recording cannot be uploaded without screening consent.<br>• Withdrawn consent stops further processing and research export. | 5 | Pending |
| US-88 | As a DevOps engineer, I want separate staging and production environments on AWS, so that releases are tested before clinicians use them.<br>Depends on: NFR-54, NFR-55 | High | • Staging uses synthetic or public data only.<br>• Production is released from a tagged version and can be rolled back in under 15 minutes.<br>• Secrets are not stored in the repository. | 8 | Pending |
| US-89 | As a system administrator, I want service monitoring and alerts, so that problems are fixed before they affect clinics.<br>Depends on: US-88 | Medium | • API availability, error rate, queue length and storage are monitored.<br>• An alert is sent within 5 minutes of a service outage.<br>• Logs contain no patient data, passwords or codes. | 5 | Pending |
| US-90 | As a project supervisor, I want user acceptance testing and a user guide, so that the system is ready for handover.<br>Depends on: All High-priority stories | High | • At least one tester per role completes the main workflows.<br>• No critical or high-severity defect remains open at sign-off.<br>• A user guide covers the clinician, technician, researcher and admin roles. | 5 | Pending |

## Release Plan and Definition of Done

Stories are delivered in five releases. Priority shows business value: High is required for the release, Medium adds significant value, and Low can be deferred. Story points for US-31 onwards use the Fibonacci scale (1, 2, 3, 5, 8, 13).

| Release | Scope | Story Points | Status |
| --- | --- | --- | --- |
| Release 1: Foundation | US-01 to US-30 | 113 | Implemented in code, awaiting team review |
| Release 2: Dual AI core | US-31 to US-40, US-64, US-76, US-81 to US-84, NFR-55 | 87 | Next. Needs the labelled dataset (US-81) |
| Release 3: Explainability and reports | US-41 to US-50, US-85 | 48 | Planned |
| Release 4: Pilot readiness | NFR-51 to NFR-54, US-61, US-62, US-77, US-78, US-80, US-86 to US-90 | 69 | Planned |
| Release 5: Enhancements | US-56 to US-60, US-63, US-65 to US-75, US-79 | 81 | Planned |

### Definition of Ready

- The story has a clear user, need and benefit.
- Acceptance criteria are testable and agreed by the team.
- Dependencies are complete or planned in the same sprint.
- The story is estimated and small enough for one sprint (13 points or fewer).

### Definition of Done

- All acceptance criteria are met and demonstrated.
- Code is reviewed by another team member and merged.
- Automated tests pass, and new behavior has tests.
- No patient-identifiable data appears in code, logs or test files.
- Documentation and the backlog status are updated.
