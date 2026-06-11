"""Backend tests for Project Vault API."""
import os
import time
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://boa-tarde-42.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"

USERNAME = "donas"
PASSWORD = "Seinao10@@"


@pytest.fixture(scope="session")
def token():
    r = requests.post(f"{API}/auth/login", json={"username": USERNAME, "password": PASSWORD}, timeout=15)
    assert r.status_code == 200, f"login failed: {r.status_code} {r.text}"
    data = r.json()
    assert "token" in data and data["username"] == USERNAME
    return data["token"]


@pytest.fixture(scope="session")
def auth_headers(token):
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


# ---------- Auth ----------
class TestAuth:
    def test_login_invalid(self):
        r = requests.post(f"{API}/auth/login", json={"username": "donas", "password": "wrong"}, timeout=15)
        assert r.status_code == 401

    def test_me_requires_token(self):
        r = requests.get(f"{API}/auth/me", timeout=15)
        assert r.status_code in (401, 403)

    def test_me_with_token(self, auth_headers):
        r = requests.get(f"{API}/auth/me", headers=auth_headers, timeout=15)
        assert r.status_code == 200
        assert r.json()["username"] == USERNAME

    def test_me_with_invalid_token(self):
        r = requests.get(f"{API}/auth/me", headers={"Authorization": "Bearer not-a-token"}, timeout=15)
        assert r.status_code == 401


# ---------- Projects CRUD ----------
class TestProjects:
    created_ids = []

    def test_create_project_online(self, auth_headers):
        payload = {
            "name": "TEST_Example_Online",
            "site_url": "https://example.com",
            "admin_url": "https://example.com/admin",
            "username": "user_test",
            "password": "secret_test",
            "category": "test",
            "color": "#10B981",
            "notes": "n/a",
        }
        r = requests.post(f"{API}/projects", headers=auth_headers, json=payload, timeout=15)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["name"] == payload["name"]
        assert data["site_url"] == payload["site_url"]
        # Decrypted plaintext returned to client
        assert data["username"] == "user_test"
        assert data["password"] == "secret_test"
        assert data["status"] in ("unknown", "online", "offline")
        TestProjects.created_ids.append(data["id"])

    def test_create_project_offline(self, auth_headers):
        payload = {
            "name": "TEST_Unreachable",
            "site_url": "https://thisdomaindoesnotexist-zzz123.test",
            "admin_url": "https://thisdomaindoesnotexist-zzz123.test/admin",
            "username": "u",
            "password": "p",
            "category": "test",
        }
        r = requests.post(f"{API}/projects", headers=auth_headers, json=payload, timeout=15)
        assert r.status_code == 200
        TestProjects.created_ids.append(r.json()["id"])

    def test_list_projects(self, auth_headers):
        r = requests.get(f"{API}/projects", headers=auth_headers, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert isinstance(data, list)
        ids = [d["id"] for d in data]
        for cid in TestProjects.created_ids:
            assert cid in ids

    def test_health_check_propagates(self, auth_headers):
        # Wait for background health check
        pid = TestProjects.created_ids[0]
        online_seen = False
        for _ in range(15):
            r = requests.get(f"{API}/projects", headers=auth_headers, timeout=15)
            assert r.status_code == 200
            match = next((p for p in r.json() if p["id"] == pid), None)
            if match and match["status"] == "online":
                online_seen = True
                break
            time.sleep(1)
        assert online_seen, "example.com project should become online"

    def test_manual_check(self, auth_headers):
        pid = TestProjects.created_ids[0]
        r = requests.post(f"{API}/projects/{pid}/check", headers=auth_headers, timeout=20)
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "online"
        assert data["last_checked"] is not None

    def test_check_all(self, auth_headers):
        r = requests.post(f"{API}/projects/check-all", headers=auth_headers, timeout=30)
        assert r.status_code == 200
        assert r.json().get("ok") is True

    def test_offline_status(self, auth_headers):
        pid = TestProjects.created_ids[1]
        r = requests.post(f"{API}/projects/{pid}/check", headers=auth_headers, timeout=20)
        assert r.status_code == 200
        assert r.json()["status"] == "offline"

    def test_update_project(self, auth_headers):
        pid = TestProjects.created_ids[0]
        r = requests.put(f"{API}/projects/{pid}", headers=auth_headers,
                         json={"name": "TEST_Example_Updated", "password": "new_secret"}, timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert data["name"] == "TEST_Example_Updated"
        assert data["password"] == "new_secret"
        # GET to confirm persistence
        r2 = requests.get(f"{API}/projects", headers=auth_headers, timeout=15)
        match = next(p for p in r2.json() if p["id"] == pid)
        assert match["name"] == "TEST_Example_Updated"
        assert match["password"] == "new_secret"

    def test_encryption_at_rest(self, auth_headers):
        """Ensure plaintext password is NOT stored in mongo (best-effort via direct mongo)."""
        try:
            from pymongo import MongoClient
        except ImportError:
            pytest.skip("pymongo not available")
        mongo_url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
        db_name = os.environ.get("DB_NAME", "test_database")
        c = MongoClient(mongo_url)
        doc = c[db_name].projects.find_one({"id": TestProjects.created_ids[0]})
        assert doc is not None
        assert "password_enc" in doc
        assert "password" not in doc  # plaintext field shouldn't exist
        # encrypted should not equal plaintext
        assert doc["password_enc"] != "new_secret"
        assert doc.get("username_enc") and doc["username_enc"] != "user_test"

    def test_delete_project(self, auth_headers):
        for pid in TestProjects.created_ids:
            r = requests.delete(f"{API}/projects/{pid}", headers=auth_headers, timeout=15)
            assert r.status_code == 200
        # confirm removal
        r2 = requests.get(f"{API}/projects", headers=auth_headers, timeout=15)
        ids = [p["id"] for p in r2.json()]
        for pid in TestProjects.created_ids:
            assert pid not in ids
        TestProjects.created_ids.clear()

    def test_delete_nonexistent(self, auth_headers):
        r = requests.delete(f"{API}/projects/does-not-exist", headers=auth_headers, timeout=15)
        assert r.status_code == 404


# ---------- Auth Protection ----------
class TestAuthProtection:
    def test_projects_requires_auth(self):
        r = requests.get(f"{API}/projects", timeout=15)
        assert r.status_code in (401, 403)

    def test_create_requires_auth(self):
        r = requests.post(f"{API}/projects", json={"name": "x", "site_url": "https://x.com"}, timeout=15)
        assert r.status_code in (401, 403)
