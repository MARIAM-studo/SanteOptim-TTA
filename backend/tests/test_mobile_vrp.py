import numpy as np
import networkx as nx
import pandas as pd
import pytest
from fastapi.testclient import TestClient
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.mobile_vrp import VRPInputError, solve_mobile_vrp
from main import app


def test_vrp_assigns_priority_stop_and_obeys_vehicle_capacity_and_shift():
    # D->A is shorter, while B has greater vulnerability/access priority.
    time = np.array([
        [0, 2, 4],
        [2, 0, 2],
        [4, 2, 0],
    ], dtype=float)
    distance = time / 4.0
    result = solve_mobile_vrp(
        node_ids=["D", "A", "B"],
        stop_ids=["A", "B"],
        travel_time_min=time,
        distance_km=distance,
        estimated_consultations=[1, 1],
        vulnerability=[0.0, 1.0],
        access_time_min=[5.0, 20.0],
        service_min_per_consultation=[5.0, 5.0],
        vehicles=[{"vehicle_id": "M1", "depot_id": "D", "capacity_consultations": 1, "max_route_minutes": 20}],
    )

    assert result["status"] == "feasible"
    assert result["visited_stop_ids"] == ["B"]
    assert result["unserved_stop_ids"] == ["A"]
    route = result["routes"][0]
    assert route["vehicle_id"] == "M1"
    assert route["route_node_ids"] == ["D", "B", "D"]
    assert route["consultations_assigned"] == 1
    assert route["consultations_assigned"] <= route["consultations_capacity"]
    assert route["estimated_route_minutes"] <= route["daily_time_limit_min"]
    assert result["summary"]["all_routes_feasible"] is True


def test_vrp_splits_stops_across_multiple_vehicles_and_skips_infeasible_stop():
    time = np.array([
        [0, 100, 3, 20],
        [100, 0, 20, 3],
        [3, 20, 0, 10],
        [20, 3, 10, 0],
    ], dtype=float)
    distance = time / 3.0
    result = solve_mobile_vrp(
        node_ids=["D1", "D2", "A", "B"],
        stop_ids=["A", "B"],
        travel_time_min=time,
        distance_km=distance,
        estimated_consultations=[2, 2],
        vulnerability=[0.5, 0.5],
        access_time_min=[12.0, 10.0],
        service_min_per_consultation=[10.0, 10.0],
        vehicles=[
            {"vehicle_id": "M1", "depot_id": "D1", "capacity_consultations": 2, "max_route_minutes": 30},
            {"vehicle_id": "M2", "depot_id": "D2", "capacity_consultations": 2, "max_route_minutes": 30},
        ],
    )

    assert set(result["visited_stop_ids"]) == {"A", "B"}
    assert result["unserved_stop_ids"] == []
    assert all(r["feasible"] for r in result["routes"])
    assert all(r["consultations_assigned"] <= r["consultations_capacity"] for r in result["routes"])


@pytest.mark.parametrize(
    "overrides",
    [
        {"vulnerability": []},
        {"vulnerability": [1.2]},
        {"estimated_consultations": [0]},
        {"distance_km": [[0.0, -1.0], [1.0, 0.0]]},
    ],
)
def test_vrp_rejects_invalid_inputs(overrides):
    params = dict(
        node_ids=["D", "A"],
        stop_ids=["A"],
        travel_time_min=[[0.0, 1.0], [1.0, 0.0]],
        distance_km=[[0.0, 1.0], [1.0, 0.0]],
        estimated_consultations=[1],
        vulnerability=[0.5],
        access_time_min=[10.0],
        service_min_per_consultation=[10.0],
        vehicles=[{"vehicle_id": "M1", "depot_id": "D", "capacity_consultations": 2, "max_route_minutes": 60}],
    )
    params.update(overrides)
    with pytest.raises(VRPInputError):
        solve_mobile_vrp(**params)


def test_mobile_vrp_api_returns_a_feasible_network_route(monkeypatch):
    import routes.v3 as v3

    graph = nx.MultiDiGraph()
    graph.add_node("site:E1", node_kind="site_commune_centre_proxy", site_id="E1", lon=-5.0, lat=35.0)
    graph.add_node("douar:1", node_kind="source_douar", lon=-4.99, lat=35.01)
    for start, end in (("site:E1", "douar:1"), ("douar:1", "site:E1")):
        graph.add_edge(start, end, key="road", time_min=5.0, length_km=2.0, edge_kind="osm_road")
    douars = pd.DataFrame([{"douar_id": "1", "commune": "Commune A", "demand_entity_type": "source_douar"}])
    monkeypatch.setattr(v3, "load_v3_artifacts", lambda: (graph, douars, pd.DataFrame(), {}))
    monkeypatch.setattr(v3, "load_all", lambda: (pd.DataFrame([{"zone_name": "Commune A", "ivs_demo": 0.6}]), None, None, None))

    client = TestClient(app)
    response = client.post("/api/v3/mobile-vrp", json={
        "douar_ids": ["1"],
        "estimated_consultations": [2],
        "units": 1,
        "depot_site_ids": ["E1"],
        "capacity_consultations": [4],
        "max_route_time_min": 60,
        "service_min_per_consultation": 10,
    })

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["solver"] == "OR-Tools RoutingModel prize-collecting CVRP"
    assert result["visited_stop_ids"] == ["douar:1"]
    assert result["summary"]["all_routes_feasible"] is True
    route = result["routes"][0]
    assert route["consultations_assigned"] == 2
    assert route["route_geojson"]["geometry"]["type"] == "LineString"

    infeasible_visit = client.post("/api/v3/mobile-vrp", json={
        "douar_ids": ["1"],
        "estimated_consultations": [2],
        "units": 1,
        "depot_site_ids": ["E1"],
        "capacity_consultations": [4],
        "max_route_time_min": 20,
        "service_min_per_consultation": 10,
    })
    assert infeasible_visit.status_code == 200
    dropped = infeasible_visit.json()
    assert dropped["unserved_stop_ids"] == ["douar:1"]
    assert dropped["routes"][0]["feasible"] is True
    assert len(dropped["routes"][0]["route_geojson"]["geometry"]["coordinates"]) == 2
