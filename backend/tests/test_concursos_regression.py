"""
Regression tests for Concursos module refactor:
- start_date -> vagas
- new fields: banca, prorrogado
- bulk-delete
- AI chat (Gemini via Emergent LLM Key)
- Multi-tenant isolation (concurso vs donas)
"""
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://boa-tarde-42.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

CONCURSO_USER = ("concurso", "Seinao10@@")
DONAS_USER = ("donas", "Seinao10@@")


def _login(username, password):
    r = requests.post(f"{API}/auth/login", json={"username": username, "password": password}, timeout=30)
    assert r.status_code == 200, f"login failed for {username}: {r.status_code} {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def concurso_headers():
    return {"Authorization": f"Bearer {_login(*CONCURSO_USER)}"}


@pytest.fixture(scope="module")
def donas_headers():
    return {"Authorization": f"Bearer {_login(*DONAS_USER)}"}


@pytest.fixture(scope="module")
def created_ids():
    ids = []
    yield ids
    # cleanup: bulk-delete all TEST_ created ids
    if ids:
        headers = {"Authorization": f"Bearer {_login(*CONCURSO_USER)}"}
        requests.post(f"{API}/concursos/bulk-delete", json={"ids": ids}, headers=headers, timeout=30)


# ---------- GET list ----------
def test_list_concursos_no_start_date_field(concurso_headers):
    r = requests.get(f"{API}/concursos", headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0, "expected seeded concursos"
    for c in data:
        assert "start_date" not in c, f"legacy start_date leaked in response: {c}"
        # new fields must always be present in serialized response
        assert "vagas" in c
        assert "banca" in c
        assert "prorrogado" in c
        assert "tela_feita" in c
        assert "days_remaining" in c
        assert "expired" in c


# ---------- POST full fields ----------
def test_create_concurso_all_fields(concurso_headers, created_ids):
    payload = {
        "name": "[TESTE] Full Fields",
        "uf": "SP",
        "deadline": "2026-12-31",
        "vagas": 1500,
        "banca": "FGV",
        "tela_feita": True,
        "prorrogado": True,
        "valor": 95.5,
    }
    r = requests.post(f"{API}/concursos", json=payload, headers=concurso_headers, timeout=30)
    assert r.status_code == 200, r.text
    c = r.json()
    created_ids.append(c["id"])
    assert c["name"] == payload["name"]
    assert c["uf"] == "SP"
    assert c["vagas"] == 1500
    assert c["banca"] == "FGV"
    assert c["tela_feita"] is True
    assert c["prorrogado"] is True
    assert c["valor"] == 95.5
    assert c["deadline"] == "2026-12-31"


def test_create_concurso_minimal(concurso_headers, created_ids):
    payload = {"name": "[TESTE] Minimal", "uf": "RJ", "deadline": "2026-11-30"}
    r = requests.post(f"{API}/concursos", json=payload, headers=concurso_headers, timeout=30)
    assert r.status_code == 200, r.text
    c = r.json()
    created_ids.append(c["id"])
    assert c["vagas"] is None
    assert c["banca"] is None
    assert c["prorrogado"] is False
    assert c["tela_feita"] is False
    assert c["valor"] is None


# ---------- PUT partial updates ----------
@pytest.fixture(scope="module")
def full_concurso(concurso_headers, created_ids):
    payload = {
        "name": "[TESTE] PartialUpdate",
        "uf": "MG",
        "deadline": "2026-10-15",
        "vagas": 500,
        "banca": "Cesgranrio",
        "tela_feita": True,
        "prorrogado": False,
        "valor": 120.0,
    }
    r = requests.post(f"{API}/concursos", json=payload, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    c = r.json()
    created_ids.append(c["id"])
    return c


def test_put_only_vagas_preserves_others(concurso_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.put(f"{API}/concursos/{cid}", json={"vagas": 2500}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200, r.text
    c = r.json()
    assert c["vagas"] == 2500
    assert c["banca"] == "Cesgranrio"
    assert c["tela_feita"] is True
    assert c["prorrogado"] is False
    assert c["valor"] == 120.0
    assert c["deadline"] == "2026-10-15"
    assert c["name"] == "[TESTE] PartialUpdate"
    assert c["uf"] == "MG"


def test_put_only_banca(concurso_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.put(f"{API}/concursos/{cid}", json={"banca": "Cebraspe"}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    c = r.json()
    assert c["banca"] == "Cebraspe"
    assert c["vagas"] == 2500  # from prior test
    assert c["tela_feita"] is True
    assert c["valor"] == 120.0


def test_put_only_prorrogado(concurso_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.put(f"{API}/concursos/{cid}", json={"prorrogado": True}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    c = r.json()
    assert c["prorrogado"] is True
    assert c["banca"] == "Cebraspe"
    assert c["vagas"] == 2500


def test_put_empty_body(concurso_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.put(f"{API}/concursos/{cid}", json={}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    c = r.json()
    assert c["banca"] == "Cebraspe"
    assert c["vagas"] == 2500
    assert c["prorrogado"] is True


def test_put_unknown_start_date_field_ignored(concurso_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.put(
        f"{API}/concursos/{cid}",
        json={"start_date": "2026-01-01"},
        headers=concurso_headers,
        timeout=30,
    )
    assert r.status_code == 200
    c = r.json()
    assert "start_date" not in c
    assert c["banca"] == "Cebraspe"
    assert c["vagas"] == 2500


def test_put_vagas_null_keeps_previous(concurso_headers, full_concurso):
    """Documented current behavior: null in body means 'not set' due to `if val is not None` filter."""
    cid = full_concurso["id"]
    r = requests.put(f"{API}/concursos/{cid}", json={"vagas": None}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    c = r.json()
    # Current impl skips null -> value preserved
    assert c["vagas"] == 2500


# ---------- Multi-tenant isolation ----------
def test_cross_user_put_returns_404(concurso_headers, donas_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.put(f"{API}/concursos/{cid}", json={"vagas": 9999}, headers=donas_headers, timeout=30)
    assert r.status_code == 404


def test_cross_user_delete_returns_404(donas_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.delete(f"{API}/concursos/{cid}", headers=donas_headers, timeout=30)
    assert r.status_code == 404


def test_donas_list_isolated_from_concurso(donas_headers, full_concurso):
    r = requests.get(f"{API}/concursos", headers=donas_headers, timeout=30)
    assert r.status_code == 200
    donas_ids = [c["id"] for c in r.json()]
    assert full_concurso["id"] not in donas_ids


# ---------- Bulk delete edge cases ----------
def test_bulk_delete_empty(concurso_headers):
    r = requests.post(f"{API}/concursos/bulk-delete", json={"ids": []}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    assert r.json()["deleted"] == 0


def test_bulk_delete_nonexistent(concurso_headers):
    r = requests.post(
        f"{API}/concursos/bulk-delete",
        json={"ids": [str(uuid.uuid4()), str(uuid.uuid4())]},
        headers=concurso_headers,
        timeout=30,
    )
    assert r.status_code == 200
    assert r.json()["deleted"] == 0


def test_bulk_delete_mixed(concurso_headers):
    # create 2 valid
    created = []
    for i in range(2):
        r = requests.post(
            f"{API}/concursos",
            json={"name": f"[TESTE] BulkMix{i}", "uf": "BA", "deadline": "2026-09-01"},
            headers=concurso_headers,
            timeout=30,
        )
        assert r.status_code == 200
        created.append(r.json()["id"])
    ids = created + [str(uuid.uuid4()) for _ in range(3)]
    r = requests.post(f"{API}/concursos/bulk-delete", json={"ids": ids}, headers=concurso_headers, timeout=30)
    assert r.status_code == 200
    assert r.json()["deleted"] == 2


def test_bulk_delete_cross_user_no_effect(concurso_headers, donas_headers, full_concurso):
    cid = full_concurso["id"]
    r = requests.post(
        f"{API}/concursos/bulk-delete",
        json={"ids": [cid]},
        headers=donas_headers,
        timeout=30,
    )
    assert r.status_code == 200
    assert r.json()["deleted"] == 0
    # verify still exists for original user
    r2 = requests.get(f"{API}/concursos", headers=concurso_headers, timeout=30)
    assert cid in [c["id"] for c in r2.json()]


# ---------- AI Chat ----------
def test_ai_chat_flow(concurso_headers):
    session_id = f"test-{uuid.uuid4()}"
    r = requests.post(
        f"{API}/ai/chat",
        json={"session_id": session_id, "message": "Quantos concursos eu tenho cadastrados?"},
        headers=concurso_headers,
        timeout=90,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "reply" in data
    assert isinstance(data["reply"], str) and len(data["reply"]) > 0
    assert data["session_id"] == session_id

    # history
    h = requests.get(f"{API}/ai/history", params={"session_id": session_id}, headers=concurso_headers, timeout=30)
    assert h.status_code == 200
    msgs = h.json()["messages"]
    assert len(msgs) >= 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"

    # isolation: donas should not see it
    donas_h = {"Authorization": f"Bearer {_login(*DONAS_USER)}"}
    h2 = requests.get(f"{API}/ai/history", params={"session_id": session_id}, headers=donas_h, timeout=30)
    assert h2.status_code == 200
    assert h2.json()["messages"] == []

    # clear
    d = requests.delete(f"{API}/ai/history", params={"session_id": session_id}, headers=concurso_headers, timeout=30)
    assert d.status_code == 200
    h3 = requests.get(f"{API}/ai/history", params={"session_id": session_id}, headers=concurso_headers, timeout=30)
    assert h3.json()["messages"] == []


def test_ai_chat_empty_message(concurso_headers):
    r = requests.post(
        f"{API}/ai/chat",
        json={"session_id": "x", "message": "   "},
        headers=concurso_headers,
        timeout=30,
    )
    assert r.status_code == 400
