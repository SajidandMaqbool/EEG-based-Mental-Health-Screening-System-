"""
Encrypted AWS S3 copy of EEG files and licenses (NFR-51).

The server disk is a working copy; S3 holds the permanent one. Without S3_BUCKET
(local development) every function here simply uses the disk.
"""
import os
import sys
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

S3_BUCKET = os.getenv("S3_BUCKET", "").strip()
LOCAL_DIRS = [Path("uploads"), Path("private_licenses")]


@lru_cache
def _client():
    import boto3

    return boto3.client("s3")


def save(path: str | Path) -> None:
    """Copies a finished file to S3."""
    if S3_BUCKET:
        _client().upload_file(
            str(path), S3_BUCKET, Path(path).as_posix(), ExtraArgs={"ServerSideEncryption": "AES256"}
        )


def ensure_local(path: str | Path) -> bool:
    """True when the file is on disk, restoring it from S3 if needed."""
    path = Path(path)
    if path.exists():
        return True
    if not S3_BUCKET:
        return False
    from botocore.exceptions import ClientError

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _client().download_file(S3_BUCKET, path.as_posix(), str(path))
        return True
    except ClientError as exc:
        if exc.response["Error"]["Code"] in {"404", "NoSuchKey"}:
            return False
        raise


def delete(path: str | Path) -> None:
    """S3 first: if that fails, the caller's database change is not committed."""
    path = Path(path)
    if S3_BUCKET:
        _client().delete_object(Bucket=S3_BUCKET, Key=path.as_posix())
    path.unlink(missing_ok=True)


def total_bytes() -> int:
    """US-27: storage used, read from S3 when it is connected."""
    if S3_BUCKET:
        pages = _client().get_paginator("list_objects_v2")
        return sum(
            item["Size"]
            for folder in LOCAL_DIRS
            for page in pages.paginate(Bucket=S3_BUCKET, Prefix=f"{folder.as_posix()}/")
            for item in page.get("Contents", [])
        )
    return sum(
        p.stat().st_size for folder in LOCAL_DIRS if folder.exists()
        for p in folder.rglob("*") if p.is_file()
    )


def save_backup(stream) -> str:
    """Streams a database dump to S3: pg_dump ... | python -m backend.storage"""
    key = f"backups/mindpulse_{datetime.now(timezone.utc):%Y-%m-%d_%H%M%S}.dump"
    _client().upload_fileobj(
        stream, S3_BUCKET, key, ExtraArgs={"ServerSideEncryption": "AES256"}
    )
    return key


if __name__ == "__main__":
    if not S3_BUCKET:
        sys.exit("S3_BUCKET is not set.")
    print("Saved", save_backup(sys.stdin.buffer))
