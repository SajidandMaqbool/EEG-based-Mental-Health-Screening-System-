"""S3 storage: encrypted copies, restore after the disk is lost, and real deletion."""
import io
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

from backend import storage
from tests.helpers import PDF, client, login, make_edf, register, upload, user_id


@pytest.fixture
def bucket(monkeypatch):
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(name, "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        s3 = boto3.client("s3")
        s3.create_bucket(Bucket="test-bucket")
        monkeypatch.setattr(storage, "S3_BUCKET", "test-bucket")
        storage._client.cache_clear()
        yield s3
    storage._client.cache_clear()


def keys(s3):
    return [o["Key"] for o in s3.list_objects_v2(Bucket="test-bucket").get("Contents", [])]


def test_eeg_files_are_encrypted_restored_and_deleted(bucket, admin, doctor):
    record = upload(doctor, make_edf()).json()
    stored = keys(bucket)
    assert len(stored) == 3  # Anonymised original, cleaned signal and STFT images
    for key in stored:
        head = bucket.head_object(Bucket="test-bucket", Key=key)
        assert head["ServerSideEncryption"] == "AES256"
        assert b"Ayesha" not in bucket.get_object(Bucket="test-bucket", Key=key)["Body"].read()
        Path(key).unlink()
    used = client.get("/admin/analytics", headers=admin).json()["storage_bytes"]
    assert used == sum(bucket.head_object(Bucket="test-bucket", Key=k)["ContentLength"] for k in stored)
    url = f"/preprocessing/records/{record['id']}/run-all"
    assert client.post(url, headers=doctor).status_code == 200
    assert any(Path(key).exists() for key in stored)
    res = client.delete(f"/eeg/subjects/{record['subject_id']}", headers=doctor, params={"confirm": True})
    assert res.status_code == 200 and keys(bucket) == []


def test_license_and_backup(bucket, admin):
    register("s3doc@example.com")
    headers = login("s3doc@example.com")
    client.post("/auth/upload-license", headers=headers, files={"file": PDF}, data={"pmdc_number": "55555-P"})
    (key,) = keys(bucket)
    Path(key).unlink()
    url = f"/auth/admin/users/{user_id('s3doc@example.com')}/license"
    assert client.get(url, headers=admin).content == PDF[1]
    assert storage.save_backup(io.BytesIO(b"dump")) in keys(bucket)
