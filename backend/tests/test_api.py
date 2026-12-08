"""Tests des endpoints FastAPI (client de test, sans lancer de serveur)."""
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["zones"] == 45


def test_zones_and_sites():
    z = client.get("/api/zones").json()["zones"]
    assert len(z) == 45 and z[0]["rang_priorite"] == 1
    s = client.get("/api/sites").json()["sites"]
    assert len(s) == 45


def test_dashboard():
    r = client.get("/api/dashboard").json()
    assert r["nb_zones"] == 45 and 0 <= r["couverture_actuelle"]["taux_couverture_demande"] <= 1
    assert r["contexte_reel"]["population_totale"] == 687290
    assert client.get("/api/dashboard?seuil_minutes=0").status_code == 422


def test_scenarios_list():
    assert [s["scenario_id"] for s in client.get("/api/scenarios").json()["scenarios"]] == ["S1", "S2", "S3"]


def test_optimize_custom_params_change_results():
    a = client.post("/api/optimize", json={"budget_mmad": 20, "max_sites": 2, "seuil_minutes": 20}).json()
    b = client.post("/api/optimize", json={"budget_mmad": 70, "max_sites": 6, "seuil_minutes": 20}).json()
    assert b["indicateurs"]["demande_couverte"] > a["indicateurs"]["demande_couverte"]
    assert a["cout_total_mmad"] <= 20 and a["nb_sites_selectionnes"] <= 2


def test_optimize_from_scenario_with_override():
    r = client.post("/api/optimize", json={"scenario_id": "S2", "seuil_minutes": 60})
    assert r.status_code == 200 and r.json()["parametres"]["seuil_minutes"] == 60


def test_optimize_capacitaire():
    r = client.post("/api/optimize", json={"scenario_id": "S3", "capacitaire": True}).json()
    assert r["modele"].startswith("MCLP capacitaire")
    assert all(not c["surcharge"] for c in r["controle_capacites"])


def test_optimize_errors():
    assert client.post("/api/optimize", json={"budget_mmad": -5, "max_sites": 2, "seuil_minutes": 20}).status_code == 422
    assert client.post("/api/optimize", json={"budget_mmad": 5}).status_code == 422
    assert client.post("/api/optimize", json={"scenario_id": "S9"}).status_code == 404
    assert client.post("/api/optimize", json={"scenario_id": "S1", "sites_exclus": ["X1"]}).status_code == 422
    assert client.post("/api/optimize", json={"scenario_id": "S1", "ponderation": "autre"}).status_code == 422


def test_compare():
    r = client.post("/api/compare-scenarios", json={}).json()
    assert len(r["comparaison"]) == 3 and "sensibilite" in r
    assert client.post("/api/compare-scenarios", json={"scenario_ids": ["S7"]}).status_code == 404
