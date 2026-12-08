import numpy as np
import pandas as pd
import pytest

from services.health_twin import project_health_twin


@pytest.fixture
def inputs():
    zones = pd.DataFrame({
        "zone_id": ["A", "B", "C", "D"],
        "zone_name": ["A", "B", "C", "D"],
        "province": ["P1", "P1", "P2", "P2"],
        "population": [1000, 2000, 1500, 2500],
        "demande_simulee": [100, 300, 150, 350],
        "data_status": ["reel population + hypothese demande"] * 4,
    })
    sites = pd.DataFrame({
        "site_id": ["S1", "S2", "S3"],
        "province": ["P1", "P1", "P2"],
        "commune": ["A", "B", "C"],
        "statut": ["existant", "candidat", "existant"],
        "capacite_annuelle": [100, 999, 50],
    })
    return zones, sites


def test_projection_rows_parameters_and_non_official_status(inputs):
    zones, sites = inputs
    result = project_health_twin(zones, sites)
    commune = result["commune_year_scenarios"]
    province = result["province_year_scenarios"]
    assert len(commune) == 4 * 7 * 4 * 3
    assert set(commune.year) == set(range(2024, 2031))
    assert len(province) == 2 * 7 * 4 * 3
    assert result["metadata"]["clinical_or_official_forecast"] is False
    assert result["metadata"]["status"] == "hypothetical_scenario_only_not_official_forecast"
    assert commune.demand_status.str.contains("not_official_forecast").all()


def test_growth_and_capacity_policy_are_conservative(inputs):
    zones, sites = inputs
    result = project_health_twin(zones, sites)
    c = result["commune_year_scenarios"]
    p = result["province_year_scenarios"]
    key = c[(c.growth_hypothesis == "central") & (c.policy == "status_quo")]
    base = key[key.year == 2024].set_index("zone_id")
    assert base.loc["A", "population_projected_scenario"] == 1000
    assert base.loc["A", "demand_projected_scenario"] == 100
    assert base.loc["A", "existing_capacity_annual_source"] == 100
    assert base.loc["B", "existing_capacity_annual_source"] == 0
    p1base = p[(p.province == "P1") & (p.year == 2024) &
               (p.growth_hypothesis == "central") & (p.policy == "status_quo")].iloc[0]
    assert p1base.existing_capacity_annual_source == 100
    expansion = c[(c.province == "P1") & (c.year == 2026) &
                  (c.growth_hypothesis == "central") &
                  (c.policy == "capacity_expansion_plus_20pct")]
    assert np.isclose(expansion.capacity_expansion_allocated_scenario.sum(), 20)
    p1expanded = p[(p.province == "P1") & (p.year == 2026) &
                   (p.growth_hypothesis == "central") &
                   (p.policy == "capacity_expansion_plus_20pct")].iloc[0]
    assert np.isclose(p1expanded.capacity_annual_projected_scenario, 120)
    assert np.isclose(p1expanded.capacity_expansion_allocated_scenario, 20)


def test_parameters_are_customizable_and_invalid_values_rejected(inputs):
    zones, sites = inputs
    result = project_health_twin(
        zones, sites, years=[2024, 2025], growth_hypotheses={"flat": 0.0},
        policies={"pilot": {"demand_multiplier": 1.2, "capacity_addition_share": 0.1, "start_year": 2025}},
    )
    assert len(result["commune_year_scenarios"]) == 8
    assert result["parameters"]["growth_hypotheses"] == {"flat": 0.0}
    with pytest.raises(ValueError, match="hypothetical"):
        bad = zones.copy()
        bad["data_status"] = "real_observation_only"
        project_health_twin(bad, sites)
    with pytest.raises(ValueError, match="Growth rates"):
        project_health_twin(zones, sites, growth_hypotheses={"bad": 0.5})

def test_mobile_eclaireur_capacity_changes_twin_only_after_start(inputs):
    zones, sites = inputs
    out = project_health_twin(zones, sites, mobile_capacity_by_zone={"A": 25}, mobile_start_year=2026)
    rows = out["commune_year_scenarios"]
    policy = rows[(rows.policy == "eclaireur_mobile_redeployment") & (rows.growth_hypothesis == "central")].set_index(["year", "zone_id"])
    assert policy.loc[(2025, "A"), "mobile_capacity_annual_scenario"] == 0
    assert policy.loc[(2026, "A"), "mobile_capacity_annual_scenario"] == 25
    assert policy.loc[(2026, "A"), "capacity_annual_projected_scenario"] == 125
    assert policy.loc[(2026, "A"), "saturation_status_scenario"] in {"within_assumed_capacity", "near_assumed_capacity", "scenario_demand_exceeds_capacity"}
