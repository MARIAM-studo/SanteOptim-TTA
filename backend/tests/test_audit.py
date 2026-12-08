"""Tests ajoutés lors de l'audit scientifique (07/12/2026) : données, indice, temps, contraintes MCLP,
données manquantes, cohérence des scénarios, contrat frontend <-> backend."""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from main import app
from services.data_loader import DataValidationError, load_all, validate
from services.indicators import coverage_matrix
from services.optimizer import solve_capacitated_mclp, solve_mclp
from services.scenarios import compare_scenarios
from services.statistics import (IVS_INDICATORS, cronbach_alpha, gini, lorenz_curve, mann_whitney, spearman,
                                 vulnerability_index)

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "data" / "external"
client = TestClient(app)


@pytest.fixture(scope="module")
def data():
    return load_all()


# ------------------------------------------------------------------ données réelles
def test_45_real_communes_are_the_spatial_units(data):
    z, *_ = data
    assert len(z) == 45 and z.zone_id.is_unique
    assert (z.province == "Chefchaouen").sum() == 28 and (z.province == "Ouezzane").sum() == 17
    assert not z.zone_name.str.contains("démo|fictive", case=False).any()


def test_population_matches_official_totals(data):
    z, *_ = data
    assert z.loc[z.province == "Chefchaouen", "population"].sum() == 412713
    assert z.loc[z.province == "Ouezzane", "population"].sum() == 274577


def test_population_matches_wikidata_crosscheck(data):
    z, *_ = data
    wd = pd.read_csv(EXT / "verification" / "wikidata_verification_communes.csv")
    m = z.merge(wd, on="wikidata_id", how="left")
    assert (m.population == m.population_P1082_derniere).all()


def test_hcp_internal_consistency_mpi_equals_h_times_a():
    h = pd.read_csv(EXT / "hcp_pauvrete_multidim_2024_communes.csv", sep=";")
    assert ((h.taux_pauvrete_pct * h.intensite_pct / 1e4 - h.ipm).abs() < 1e-3).all()
    assert h.filter(like="priv_").stack().between(0, 100).all()


def test_facility_counts():
    f = pd.read_csv(EXT / "etablissements_sante_essp2025_hopitaux2024.csv")
    assert (f.source == "ESSP 2025").sum() == 95 and (f.categorie == "HP").sum() == 2


def test_coordinates_in_study_area_and_mansoura_corrected(data):
    z, *_ = data
    assert z.lon.between(-5.8, -4.4).all() and z.lat.between(34.5, 35.5).all()
    m = z[z.zone_name == "Mansoura"].iloc[0]
    assert m.wikidata_id == "Q6751865" and abs(m.lat - 34.836) < 0.01
    # le fichier collecté n'est pas modifié : l'ancienne valeur y figure toujours
    raw = pd.read_csv(EXT / "communes_coordonnees_wikidata.csv")
    assert raw.loc[raw.commune == "Mansoura", "wikidata_id"].iloc[0] == "Q28884284"


# ------------------------------------------------------------------ indice composite
def test_index_formula_reproduces_file(data):
    z, *_ = data
    assert np.allclose(vulnerability_index(z).round(3), z.ivs_demo, atol=1e-3)
    assert z.ivs_demo.between(0, 1).all()


@pytest.mark.parametrize("col", list(IVS_INDICATORS))
def test_index_increases_with_each_indicator(data, col):
    z, *_ = data
    i = z[col].idxmin()
    z2 = z.copy()
    z2.loc[i, col] = z[col].max()
    assert vulnerability_index(z2).loc[i] > vulnerability_index(z).loc[i]


def test_statistics_helpers():
    r, p = spearman([1, 2, 3, 4, 5, 6], [2, 4, 6, 8, 10, 12])
    assert r == pytest.approx(1.0)
    r, p = spearman(list(range(30)), list(range(30))[::-1])
    assert r == pytest.approx(-1.0)
    assert gini([5, 5, 5, 5]) == pytest.approx(0, abs=1e-9)
    curve = lorenz_curve([0, 10], [1, 3])
    assert curve["population_share"] == pytest.approx([0, .25, 1])
    assert curve["value_share"] == pytest.approx([0, 0, 1])
    assert curve["gini"] == pytest.approx(.25)
    assert mann_whitney([1, 2, 3], [10, 11, 12])["p_value"] < 0.1
    X = pd.DataFrame({"a": [1, 2, 3, 4], "b": [1, 2, 3, 4]})
    assert cronbach_alpha(X) == pytest.approx(1.0)


# ------------------------------------------------------------------ temps de trajet
def test_travel_time_formula_and_units(data):
    z, s, d, _ = data
    zi, si = z.set_index("zone_id"), s.set_index("site_id")
    for _, r in d.sample(60, random_state=1).iterrows():
        a, b = zi.loc[r.zone_id], si.loc[r.site_id]
        p1, p2 = math.radians(a.lat), math.radians(b.lat)
        h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b.lon - a.lon) / 2) ** 2
        km = max(2 * 6371 * math.asin(math.sqrt(h)) * a.facteur_detour, 1.0)
        assert r.distance_km == pytest.approx(km, abs=0.06)
        assert r.temps_min == pytest.approx(km / a.vitesse_moy_kmh * 60 + 5, abs=0.06)


def test_threshold_is_inclusive():
    d = pd.DataFrame({"zone_id": ["A", "A"], "site_id": ["S", "T"], "temps_min": [20.0, 20.1], "distance_km": [1, 1]})
    a = coverage_matrix(d, 20)
    assert a.loc["A", "S"] == 1 and a.loc["A", "T"] == 0


# ------------------------------------------------------------------ MCLP sur une instance construite à la main
def _toy():
    zones = pd.DataFrame({"zone_id": ["Z1", "Z2", "Z3"], "zone_name": ["a", "b", "c"], "zone_type": ["rural"] * 3,
                          "population": [100, 200, 300], "ivs_demo": [0.2, 0.5, 0.9], "demande_simulee": [100, 200, 300],
                          "x_km": [0, 0, 0], "y_km": [0, 0, 0]})
    sites = pd.DataFrame({"site_id": ["E1", "C1", "C2", "C3"], "site_name": list("wxyz"),
                          "statut": ["existant", "candidat", "candidat", "candidat"], "type_site": ["t"] * 4,
                          "capacite_annuelle": [1000, 150, 1000, 1000], "cout_installation_mmad": [0, 5, 10, 4],
                          "x_km": [0] * 4, "y_km": [0] * 4})
    t = {("Z1", "E1"): 10, ("Z2", "C1"): 10, ("Z3", "C2"): 10, ("Z2", "C3"): 15, ("Z3", "C3"): 25}
    d = pd.DataFrame([{"zone_id": i, "site_id": j, "distance_km": 1.0, "temps_min": float(t.get((i, j), 99))}
                      for i in zones.zone_id for j in sites.site_id])
    validate(zones, sites, d)
    return zones, sites, d


def test_toy_budget_constraint_binds():
    z, s, d = _toy()
    assert [x["site_id"] for x in solve_mclp(z, s, d, 9, 3, 20)["sites_selectionnes"]] == ["C3"]   # C2 trop cher
    r = solve_mclp(z, s, d, 10, 3, 20)
    assert [x["site_id"] for x in r["sites_selectionnes"]] == ["C2"] and r["indicateurs"]["demande_couverte"] == 400


def test_toy_max_sites_and_threshold():
    z, s, d = _toy()
    assert solve_mclp(z, s, d, 100, 2, 20)["indicateurs"]["demande_couverte"] == 600   # C2 + (C1 ou C3)
    assert solve_mclp(z, s, d, 100, 1, 30)["indicateurs"]["demande_couverte"] == 600   # C3 couvre Z2 et Z3 à 30 min
    assert solve_mclp(z, s, d, 100, 0, 20)["indicateurs"]["demande_couverte"] == 100   # existant seul


def test_toy_tie_break_prefers_cheaper_site():
    z, s, d = _toy()
    r = solve_mclp(z, s, d, 100, 2, 20)
    assert r["cout_total_mmad"] == 14  # C2 + C3 (4) plutôt que C2 + C1 (5)


def test_toy_capacity_limits_served_demand():
    z, s, d = _toy()
    s2 = s.copy()
    s2.loc[s2.site_id == "C3", "cout_installation_mmad"] = 50
    r = solve_capacitated_mclp(z, s2, d, 5, 1, 20)   # seul C1 (capacité 150) pour Z2 (200)
    assert r["indicateurs"]["demande_servie_capacitaire"] == pytest.approx(250)
    assert not any(c["surcharge"] for c in r["controle_capacites"])


# ------------------------------------------------------------------ données manquantes / invalides
@pytest.mark.parametrize("mutation", ["drop_col", "nan", "dup", "matrix", "statut", "ivs"])
def test_invalid_data_is_rejected(mutation):
    z, s, d = _toy()
    if mutation == "drop_col":
        z = z.drop(columns="population")
    elif mutation == "nan":
        z.loc[0, "demande_simulee"] = np.nan
    elif mutation == "dup":
        s.loc[1, "site_id"] = "E1"
    elif mutation == "matrix":
        d = d.iloc[1:]
    elif mutation == "statut":
        s.loc[0, "statut"] = "ferme"
    elif mutation == "ivs":
        z.loc[0, "ivs_demo"] = 1.5
    with pytest.raises(DataValidationError):
        validate(z, s, d)


# ------------------------------------------------------------------ couverture et scénarios
def test_coverage_recomputed_independently(data):
    z, s, d, sc = data
    T = d.pivot(index="zone_id", columns="site_id", values="temps_min").reindex(z.zone_id)
    dem = z.set_index("zone_id").demande_simulee.reindex(T.index)
    ex = s.loc[s.statut == "existant", "site_id"].tolist()
    cmp = compare_scenarios(z, s, d, sc)
    for r in cmp["comparaison"]:
        cov = (T[ex + r["sites_selectionnes"]] <= r["seuil_minutes"]).any(axis=1)
        assert r["taux_couverture_demande"] == pytest.approx(dem[cov].sum() / dem.sum(), abs=1e-4)
    base = (T[ex] <= 20).any(axis=1)
    assert cmp["details"][0]["situation_sans_nouveaux_sites"]["taux_couverture_demande"] == pytest.approx(dem[base].sum() / dem.sum(), abs=1e-4)


def test_scenarios_comparable_and_nested(data):
    z, s, d, sc = data
    assert sc.seuil_minutes.nunique() == 1 and sc.inclure_existants.all()
    assert sc.budget_mmad.is_monotonic_increasing and sc.max_sites.is_monotonic_increasing
    rows = compare_scenarios(z, s, d, sc)["comparaison"]
    for a, b in zip(rows, rows[1:]):
        assert set(a["sites_selectionnes"]) <= set(b["sites_selectionnes"])
        assert a["population_couverte"] <= b["population_couverte"]
    for r in rows:
        assert r["population_couverte"] + r["population_non_couverte"] == z.population.sum()


def test_results_files_are_engine_outputs_not_hardcoded(data):
    z, s, d, sc = data
    saved = json.load(open(ROOT / "results" / "scenarios_base.json", encoding="utf-8"))
    fresh = compare_scenarios(z, s, d, sc)
    assert [r["taux_couverture_demande"] for r in saved["comparaison"]] == [r["taux_couverture_demande"] for r in fresh["comparaison"]]


# ------------------------------------------------------------------ contrat frontend <-> backend
def test_statistics_endpoint():
    r = client.get("/api/statistics?tirages=100")
    assert r.status_code == 200
    js = r.json()
    for k in ("descriptives", "correlations", "indice", "incertitude_temps", "inegalites_acces"):
        assert k in js
    u = js["incertitude_temps"]["resultats"]
    for v in u.values():
        assert v["ic95_bas"] <= v["valeur_reference"] + 0.02 and v["ic95_bas"] <= v["ic95_haut"]
    assert client.get("/api/statistics?tirages=10").status_code == 422


def test_cors_allows_vite_frontend():
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") in ("http://localhost:5173", "*")


def test_frontend_uses_only_fields_returned_by_api():
    """Chaque champ lu par l'interface (data.xxx, ind.xxx, r.xxx…) existe dans la réponse de l'API correspondante."""
    src = ROOT / "frontend" / "src"
    dash = client.get("/api/dashboard").json()
    opt = client.post("/api/optimize", json={"scenario_id": "S2"}).json()
    opt_cap = client.post("/api/optimize", json={"scenario_id": "S2", "capacitaire": True}).json()
    opt["indicateurs"] = opt["indicateurs"] | opt_cap["indicateurs"]
    cmpr = client.post("/api/compare-scenarios", json={}).json()
    pairs = [("pages/Dashboard.jsx", r"data\.(\w+)", dash), ("pages/Dashboard.jsx", r"\bc\.(\w+)", dash["couverture_actuelle"]),
             ("pages/Simulation.jsx", r"result\.(\w+)", opt), ("pages/Simulation.jsx", r"\bind\.(\w+)", opt["indicateurs"]),
             ("pages/Comparison.jsx", r"cmp\.data\.(\w+)", cmpr), ("pages/Comparison.jsx", r"\br\.(\w+)", cmpr["comparaison"][0] | {"taux_demande_servie_capacitaire": None}),
             ("pages/Comparison.jsx", r"\bbase\.(\w+)", cmpr["details"][0]["situation_sans_nouveaux_sites"])]
    for f, pat, payload in pairs:
        used = set(re.findall(pat, (src / f).read_text(encoding="utf-8"))) - {"map", "length", "filter", "slice", "join", "includes", "sort", "reload", "data", "loading", "error", "gov"}
        missing = used - set(payload)
        assert not missing, f"{f} lit des champs absents de l'API : {missing}"
