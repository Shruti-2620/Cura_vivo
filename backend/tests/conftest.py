"""Tests run against a separate database, never the demo one."""
import os
import sys
from pathlib import Path

os.environ["MONGODB_DB"] = "cura_test"
os.environ["HF_TOKEN"] = ""
os.environ["HF_BASE_URL"] = "https://router.huggingface.co/v1"
os.environ["HF_MODEL"], os.environ["HF_FALLBACK_MODEL"] = "main-model", "backup-model"
os.environ["DEMO_MODE"] = "true"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

import seed
from app import config, security
from app.database import client as mongo
from main import app

assert config.MONGODB_DB == "cura_test"


@pytest.fixture(autouse=True)
def clean_limits():
    security._hits.clear()


@pytest.fixture(scope="session")
def api():
    sys.argv = ["seed.py", "--reset"]
    seed.run()
    with TestClient(app) as c:
        yield c
    mongo.drop_database("cura_test")


class As:
    def __init__(self, api, email):
        self.api = api
        self.h = {"Authorization": "Bearer " + api.post("/api/v1/auth/login", json={"email": email, "password": seed.PASSWORD}).json()["token"]}

    def __call__(self, method, path, body=None):
        return self.api.request(method, "/api/v1" + path, json=body, headers=self.h)


@pytest.fixture(scope="session")
def who(api):
    return {n: As(api, e + "@cura.demo") for n, e in dict(
        meera="meera", lakshmi="lakshmi", arjun="arjun", fatima="fatima", kavya="kavya", rohan="rohan", sana="sana", neil="neil", tara="tara", admin="admin").items()}


@pytest.fixture(scope="session")
def ids(who):
    return {n: who[n]("GET", "/auth/me").json()["patient_id"] for n in ("meera", "arjun", "fatima", "lakshmi")}
