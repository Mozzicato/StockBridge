import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["OPENROUTER_API_KEY"] = ""  # tests never call the network
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture()
def client():
    from app.main import app
    from app.seed import seed
    seed()
    with TestClient(app) as c:
        yield c


def as_(role, facility=None, name="tester"):
    h = {"X-Role": role, "X-Actor": name}
    if facility:
        h["X-Facility"] = facility
    return h
