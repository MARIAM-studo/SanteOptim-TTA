import pandas as pd
from services.data_loader import load_all
from services.multiobjective import solve_robust_multiobjective_mclp


def test_exact_robust_multiobjective_lifecycle_budget_and_equity():
    zones, sites, distances, _ = load_all()
    result = solve_robust_multiobjective_mclp(zones, sites,
       {"base": distances, "adverse": distances.assign(temps_min=distances.temps_min * 1.2)},
       budget_lifecycle_mmad=30, max_sites=2, threshold_minutes=20,
       cost_weight=.05, equity_weight=.1, annual_opex_rate_assumed=.08, horizon_years=5)
    assert result["solver_status"] == "Optimal"
    assert result["model"] == "robust_multiobjective_mclp_exact_binary_coverage"
    assert result["lifecycle_cost_mmad_scenario"] <= 30 + 1e-8
    assert abs(result["annual_operating_cost_mmad_scenario"] - .08 * result["installation_cost_mmad_scenario"]) < 1e-8
    assert abs(result["lifecycle_cost_mmad_scenario"] - (1 + .08 * 5) * result["installation_cost_mmad_scenario"]) < 1e-8
    assert set(result["scenario_coverage_rates"]) == {"base", "adverse"}
    assert 0 <= result["worst_province_coverage_gap"] <= 1
