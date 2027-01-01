"""
US-06: removes personal data from EDF/BDF headers, in place.

Clears the patient field (name, ID, sex, birth date), the recording field
(hospital code, technician, equipment) and the recording date and time.
Signal data is not touched.

Clean files uploaded before this existed with:
    python -m backend.preprocessing.anonymizer
"""
from pathlib import Path

PATIENT = (8, 80)
RECORDING = (88, 80)
START_DATE = (168, 8)
START_TIME = (176, 8)


def anonymize_eeg_header(file_path: str | Path) -> bool:
    """Returns True when a binary EEG header was cleaned."""
    path = Path(file_path)
    if path.suffix.lower() not in {".edf", ".bdf"} or path.stat().st_size < 256:
        return False
    replacements = [
        (PATIENT, b"X X X X"),
        (RECORDING, b"Startdate X X X X"),
        (START_DATE, b"01.01.85"),
        (START_TIME, b"00.00.00"),
    ]
    with open(path, "r+b") as f:
        for (offset, width), value in replacements:
            f.seek(offset)
            f.write(value.ljust(width, b" "))
    return True


if __name__ == "__main__":
    from backend.database import SessionLocal
    from backend.models import EEGRecord

    folder = Path("uploads/eeg_anonymized")
    cleaned = sum(anonymize_eeg_header(p) for p in folder.glob("*")) if folder.exists() else 0
    with SessionLocal() as db:
        for record in db.query(EEGRecord).all():
            record.original_filename = record.sanitized_filename
        db.commit()
    print(f"Cleaned {cleaned} EEG header(s) and removed stored original filenames.")
