from pathlib import Path
import sys

import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import app
from services.health_twin_dynamic import TwinSimulationError, simulate_annual_policies

client = TestClient(app)


def fixture_tables():
    zones = pd.DataFrame([
        {"zone_id": "A1", "zone_name": "A", "province": "P1", "population": 1000,
         "demande_simulee": 100, "ivs_demo": 0.8, "data_status": "RGPH plus demande_simulee"},
        {"zone_id": "A2", "zone_name": "B", "province": "P1", "population": 1000,
         "demande_simulee": 120, "ivs_demo": 0.2, "data_status": "RGPH plus demande_simulee"},
        {"zone_id": "B1", "zone_name": "C", "province": "P2", "population": 800,
         "demande_simulee": 100, "ivs_demo": 0.7, "data_status": "RGPH plus demande_simulee"},
    ])
    sites = pd.DataFrame([
        {"site_id": "E1", "site_name": "Existing", "statut": "existant", "capacite_annuelle": 80,
         "cout_installation_mmad": 0.0, "commune": "A", "province": "P1"},
        {"site_id": "C1", "site_name": "Candidate", "statut": "candidat", "capacite_annuelle": 80,
         "cout_installation_mmad": 1.0, "commune": "C", "province": "P2"},
    ])
    distances = pd.DataFrame([
        {"zone_id": z, "site_id": s, "temps_min": t}
        for z, values in {"A1": {"E1": 5, "C1": 50}, "A2": {"E1": 15, "C1": 60}, "B1": {"E1": 90, "C1": 5}}.items()
        for s, t in values.items()
    ])
    return zones, sites, distances


def test_dynamic_twin_compares_policies_and_obeys_shared_budget_without_double_counting():
    zones, sites, distances = fixture_tables()
    result = simulate_annual_policies(zones, sites, distances, budget_lifecycle_mmad=5,
                                      lifecycle_years=3, mobile_consultations_per_day_assumed=20,
                                      mobile_service_days_assumed=10, max_mobile_units=1)
    annual = pd.DataFrame(result["annual_scenarios"])
    commune = pd.DataFrame(result["commune_year_scenarios"])
    assert set(annual.policy) == {"fixed_only", "mobile_only", "adaptive_mixed", "eclaireur_experimental"}
    assert set(annual.year) == {2024, 2025, 2026}
    assert (commune.total_service_volume_scenario <= commune.demand_projected_scenario + 1e-9).all()
    assert (commune.total_service_volume_scenario <= commune.fixed_service_volume_scenario + commune.mobile_service_volume_scenario + 1e-9).all()
    assert (annual.cumulative_cost_mmad_assumed <= 5 + 1e-9).all()
    assert result["metadata"]["no_double_counting"] is True


def test_dynamic_twin_reoptimizes_under_shock_and_requires_observation_provenance():
    zones, sites, distances = fixture_tables()
    baseline = simulate_annual_policies(zones, sites, distances, budget_lifecycle_mmad=5,
                                        lifecycle_years=5, scenario="baseline")
    shock = simulate_annual_policies(zones, sites, distances, budget_lifecycle_mmad=5,
                                     lifecycle_years=5, scenario="health_shock_2028")
    b = pd.DataFrame(baseline["annual_scenarios"])
    h = pd.DataFrame(shock["annual_scenarios"])
    b28 = b[(b.policy == "fixed_only") & (b.year == 2028)].demand_projected_scenario.iloc[0]
    h28 = h[(h.policy == "fixed_only") & (h.year == 2028)].demand_projected_scenario.iloc[0]
    assert h28 == pytest.approx(b28 * 1.2)
    with pytest.raises(TwinSimulationError, match="simulated"):
        simulate_annual_policies(zones, sites, distances, observations=[{"zone_id": "A1", "source_status": "observed"}])


def test_dynamic_twin_api_runs_parameterized_scenario():
    response = client.post("/api/health-twin/annual-simulation", json={
        "budget_lifecycle_mmad": 10, "lifecycle_years": 3, "scenario": "budget_cut_2028",
        "population_growth_rate": 0.02,
    })
    assert response.status_code == 200
    body = response.json()
    assert len(body["annual_scenarios"]) == 12
    assert body["parameters"]["population_growth_rate_assumed"] == 0.02
    assert body["metadata"]["clinical_forecast"] is False
