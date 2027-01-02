"""Runs preprocessing + AI screening for one record and saves the result on it."""
from datetime import datetime, timezone
from pathlib import Path

from backend import storage
from backend.ml.predictor import predict_eeg_file
from backend.models import EEGRecord
from backend.preprocessing.signal_pipeline import clean_file_path, preprocess_eeg_file

EEG_UPLOAD_DIR = Path("uploads/eeg_anonymized")

# Provisional cut-offs on the MDD probability (%). They are NOT clinically validated.
MODERATE_FROM = 40.0
HIGH_FROM = 70.0


def risk_level_for(mdd_percent: float) -> str:
    if mdd_percent >= HIGH_FROM:
        return "High"
    return "Moderate" if mdd_percent >= MODERATE_FROM else "Low"


def source_path(record: EEGRecord) -> Path:
    return EEG_UPLOAD_DIR / Path(record.sanitized_filename).name


def output_path(record: EEGRecord) -> Path:
    return clean_file_path(Path(record.sanitized_filename).stem)


def run_preprocessing(record: EEGRecord) -> dict:
    report = preprocess_eeg_file(str(source_path(record)), Path(record.sanitized_filename).stem)
    storage.save(output_path(record))
    return report


def run_screening(record: EEGRecord) -> dict:
    return predict_eeg_file(str(source_path(record)), str(output_path(record)))


def save_screening(record: EEGRecord, result: dict) -> None:
    """Stores the result. A risk tag set by the clinician is never overwritten."""
    mdd_percent = result["probabilities"]["mdd"]
    if record.risk_level == "Pending" or record.screened_at is not None:
        record.risk_level = risk_level_for(mdd_percent)
    record.risk_score = mdd_percent
    record.faa_index = result["frontal_alpha_asymmetry"]["mean_faa"]
    record.analysis_result = result
    record.screened_at = datetime.now(timezone.utc)
