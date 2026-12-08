import pandas as pd
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.joint_allocation import compare_joint_strategies, solve_joint_allocation
from main import app
from fastapi.testclient import TestClient


def _fixture():
    zones = pd.DataFrame([
        {"zone_id": "A1", "province": "A", "demande_simulee": 3, "ivs_demo": 0.1},
        {"zone_id": "A2", "province": "A", "demande_simulee": 3, "ivs_demo": 0.4},
        {"zone_id": "B1", "province": "B", "demande_simulee": 3, "ivs_demo": 0.8},
    ])
    sites = pd.DataFrame([
        {"site_id": "E", "statut": "existant", "capacite_annuelle": 2, "cout_installation_mmad": 0},
        {"site_id": "F", "statut": "candidat", "capacite_annuelle": 2, "cout_installation_mmad": 2},
    ])
    distances = pd.DataFrame([
        {"zone_id": zone, "site_id": site, "temps_min": tm}
        for zone, vals in {"A1": (5, 50), "A2": (50, 5), "B1": (50, 5)}.items()
        for site, tm in zip(("E", "F"), vals)
    ])
    vehicles = pd.DataFrame([{"vehicle_id": "U1", "capex_mmad": 0.5, "annual_opex_mmad": 0.1}])
    routes = pd.DataFrame([{"route_id": "R1", "vehicle_id": "U1", "zone_ids": ["B1"],
                            "annual_route_cost_mmad": 0.1, "annual_consultation_capacity": 1,
                            "duration_minutes": 120}])
    return zones, sites, distances, vehicles, routes


def test_joint_allocation_uses_common_budget_and_does_not_double_count():
    zones, sites, distances, vehicles, routes = _fixture()
    result = solve_joint_allocation(zones, sites, distances, vehicles, routes, 10,
                                    horizon_years=5, max_facilities=1, threshold_minutes=20)
    assert result["solver_status"] == "Optimal"
    assert result["cost_lifecycle_mmad"]["total"] <= 10 + 1e-8
    assert result["double_count_prevented"] is True
    assert all(not row["double_counted"] for row in result["zones"])
    assert all(row["total_service_annual"] <= row["demand_annual_simulated"] + 1e-7
               for row in result["zones"])
    assert result["annual_metrics"]["mobile_consultations_annual_simulated"] <= 1 + 1e-7
    assert result["cost_lifecycle_mmad"]["incumbent_opex_included"] is False


def test_fixed_mobile_mixed_scenarios_share_lifecycle_budget():
    zones, sites, distances, vehicles, routes = _fixture()
    result = compare_joint_strategies(zones, sites, distances, vehicles, routes, 10,
                                      horizon_years=5, max_facilities=1, threshold_minutes=20)
    plans = result["strategies"]
    assert [plan["strategy"] for plan in plans] == ["fixed_only", "mobile_only", "mixed"]
    assert {plan["budget_lifecycle_mmad"] for plan in plans} == {10}
    assert all(plan["cost_lifecycle_mmad"]["total"] <= 10 + 1e-8 for plan in plans)
    assert plans[2]["annual_metrics"]["consultations_served_annual_simulated"] >= max(
        plans[0]["annual_metrics"]["consultations_served_annual_simulated"],
        plans[1]["annual_metrics"]["consultations_served_annual_simulated"])


def test_invalid_mobile_route_stop_is_rejected():
    zones, sites, distances, vehicles, routes = _fixture()
    routes.at[0, "zone_ids"] = ["UNKNOWN"]
    try:
        solve_joint_allocation(zones, sites, distances, vehicles, routes, 10)
    except ValueError as exc:
        assert "Arrêts invalides" in str(exc)
    else:
        raise AssertionError("Unknown route stop should be rejected")


def test_route_over_daily_shift_is_rejected():
    zones, sites, distances, vehicles, routes = _fixture()
    routes.at[0, "duration_minutes"] = 481
    try:
        solve_joint_allocation(zones, sites, distances, vehicles, routes, 10,
                               max_shift_minutes=480)
    except ValueError as exc:
        assert "max_shift_minutes" in str(exc)
    else:
        raise AssertionError("Overlong route should be rejected")


def test_joint_allocation_api_compares_shared_budget_strategies(monkeypatch):
    import routes.joint as joint
    zones, sites, distances, vehicles, routes = _fixture()
    monkeypatch.setattr(joint, "load_all", lambda: (zones, sites, distances, None))
    client = TestClient(app)
    response = client.post("/api/joint/allocation", json={
        "budget_lifecycle_mmad": 10, "horizon_years": 5, "threshold_minutes": 20,
        "max_facilities": 1, "compare": True,
        "vehicles": vehicles.to_dict(orient="records"),
        "routes": routes.to_dict(orient="records"),
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["comparison"] == "fixed_mobile_mixed_equal_lifecycle_budget"
    assert {x["strategy"] for x in body["strategies"]} == {"fixed_only", "mobile_only", "mixed"}
    assert all(x["budget_lifecycle_mmad"] == 10 for x in body["strategies"])
