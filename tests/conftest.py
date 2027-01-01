import pytest

from tests.helpers import client, login, register, set_status


@pytest.fixture(scope="session")
def admin():
    assert register("admin@example.com", "admin").status_code == 201
    return login("admin@example.com")


def approved(admin, email, role="clinician"):
    register(email, role)
    set_status(admin, email, "Approved")
    return login(email)


@pytest.fixture(scope="session")
def doctor(admin):
    return approved(admin, "doc@example.com")


@pytest.fixture(scope="session")
def other_doctor(admin):
    return approved(admin, "other@example.com")
