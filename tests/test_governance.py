"""Acceptance tests for US-26 to US-30."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from backend.database import engine
from tests.conftest import approved
from tests.helpers import PASSWORD, client, make_edf, register, set_status, upload, user_id


def clinic(admin, name):
    res = client.post("/admin/clinics", headers=admin, json={"name": name, "city": "Lahore"})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def assign(admin, email, clinic_id, supervisor=None):
    return client.patch(
        f"/admin/users/{user_id(email)}/assignment", headers=admin,
        json={"clinic_id": clinic_id, "supervisor_id": user_id(supervisor) if supervisor else None},
    )


@pytest.fixture(scope="module")
def site(admin):
    """Two clinics; clinic A has a doctor, technician and researcher, clinic B a doctor."""
    people = {
        "a": approved(admin, "a@clinic.com"),
        "b": approved(admin, "b@clinic.com"),
        "tech": approved(admin, "tech@clinic.com", "technician"),
        "res": approved(admin, "res@clinic.com", "researcher"),
    }
    assert upload(people["tech"], make_edf()).status_code == 403  # Not assigned yet
    a, b = clinic(admin, "Clinic A"), clinic(admin, "Clinic B")
    assert assign(admin, "a@clinic.com", a).status_code == 200
    assert assign(admin, "b@clinic.com", b).status_code == 200
    assert assign(admin, "res@clinic.com", a).status_code == 200
    assert assign(admin, "tech@clinic.com", a, "b@clinic.com").status_code == 400
    assert assign(admin, "tech@clinic.com", a, "a@clinic.com").status_code == 200
    people["clinic_a"] = a
    return people


def test_governance_is_admin_only(doctor):
    for url in ("analytics", "audit-logs", "audit-logs/export", "clinics", "report-templates", "failed-logins"):
        assert client.get(f"/admin/{url}", headers=doctor).status_code == 403, url
    assert client.post("/admin/clinics", headers=doctor, json={"name": "X1"}).status_code == 403


def test_us26_failed_logins_and_suspension(admin):
    headers = approved(admin, "hacked@example.com")
    for _ in range(3):
        client.post("/auth/login", data={"username": "hacked@example.com", "password": "wrong"})
    assert client.get("/admin/failed-logins", headers=admin).json()["hacked@example.com"] == 3
    set_status(admin, "hacked@example.com", "Suspended", "Compromised")
    assert client.get("/eeg/records", headers=headers).status_code == 403
    client.post("/auth/login", data={"username": "hacked@example.com", "password": PASSWORD})
    logs = client.get("/admin/audit-logs", headers=admin, params={"failed_only": True}).json()["logs"]
    assert logs[0]["action"] == "LOGIN_BLOCKED"


def test_us27_counters_update(admin, doctor):
    get = lambda: client.get("/admin/analytics", headers=admin).json()
    before = get()
    upload(doctor, make_edf())
    register("fresh@example.com")
    after = get()
    assert after["screenings_processed"] == before["screenings_processed"] + 1
    assert after["clinicians_registered"] == before["clinicians_registered"] + 1
    assert after["storage_bytes"] > before["storage_bytes"]


@pytest.mark.parametrize("sql", ["UPDATE audit_logs SET action = 'X'", "DELETE FROM audit_logs"])
def test_us28_logs_cannot_be_changed(admin, sql):
    with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
        conn.execute(text(sql))


def test_us28_export_is_logged_and_safe(admin):
    client.post("/auth/login", data={"username": "=cmd()", "password": "x"})
    body = client.get("/admin/audit-logs/export", headers=admin).text
    assert "'=cmd()" in body and ",=cmd()" not in body
    latest = client.get("/admin/audit-logs", headers=admin).json()["logs"][0]
    assert latest["action"] == "AUDIT_LOG_EXPORTED"


def test_us29_access_is_scoped_to_clinic(admin, site):
    record = upload(site["tech"], make_edf(), risk_level="High").json()
    rid, code = record["id"], record["subject_id"]
    ids = lambda who: [r["id"] for r in client.get("/eeg/records", headers=site[who]).json()]
    assert all(rid in ids(who) for who in ("a", "tech", "res"))
    assert rid not in ids("b")
    predict = f"/ml/records/{rid}/predict"
    assert client.post(predict, headers=site["a"]).status_code == 200
    assert client.post(predict, headers=site["res"]).status_code == 200
    assert client.post(predict, headers=site["b"]).status_code == 404
    assert client.post(predict, headers=site["tech"]).status_code == 403
    url = f"/eeg/subjects/{code}"
    for who, expected in (("b", 404), ("tech", 403), ("res", 403), ("a", 200)):
        assert client.delete(url, headers=site[who], params={"confirm": True}).status_code == expected, who


def test_us29_inactive_clinic_and_moving_staff(admin, site):
    cid = site["clinic_a"]
    assert client.post("/admin/clinics", headers=admin, json={"name": "clinic a"}).status_code == 400
    client.put(f"/admin/clinics/{cid}", headers=admin, json={"name": "Clinic A", "is_active": False})
    assert upload(site["a"], make_edf()).status_code == 403
    client.put(f"/admin/clinics/{cid}", headers=admin, json={"name": "Clinic A", "is_active": True})
    kept = upload(site["a"], make_edf()).json()["id"]
    assign(admin, "a@clinic.com", None)
    assert kept not in [r["id"] for r in client.get("/eeg/records", headers=site["a"]).json()]
    assert client.get("/auth/me", headers=site["tech"]).json()["supervisor_id"] is None


def test_us30_result_carries_active_release(admin, doctor):
    first = upload(doctor, make_edf()).json()["id"]
    new = {"name": "V2", "disclaimer": "Updated disclaimer wording for clinical use.", "model_version": "XGB v2"}
    assert client.post("/admin/report-templates", headers=admin, json=new).status_code == 201
    assert client.get("/report-settings/active", headers=doctor).json()["model_version"] == "XGB v2"
    second = upload(doctor, make_edf()).json()["id"]
    result = lambda rid: client.post(f"/ml/records/{rid}/predict", headers=doctor).json()["screening_result"]
    assert result(second)["disclaimer"] == new["disclaimer"]
    assert result(first)["model_version"] == "XGBoost + SVM v2.0"  # Old results keep their own release
    templates = client.get("/admin/report-templates", headers=admin).json()
    old = next(t for t in templates if t["model_version"] == "XGBoost + SVM v2.0")
    client.post(f"/admin/report-templates/{old['id']}/activate", headers=admin)
    assert client.get("/report-settings/active", headers=doctor).json()["model_version"] == "XGBoost + SVM v2.0"
