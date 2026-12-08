import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import app
from services.eclaireur_v3 import run_four_strategy_benchmark
from services.geospatial_v3 import load_v3_artifacts
from services.health_twin_v3 import project_health_twin

client=TestClient(app)


def test_v3_spatial_artifacts_preserve_source_status_and_connectivity():
    graph,douars,matrix,summary=load_v3_artifacts()
    assert len(douars)==1315 and douars.douar_id.is_unique
    assert graph.number_of_nodes()>20000 and nx_is_connected(graph)
    counts=douars.coordinate_status_v3.value_counts().to_dict()
    assert counts["osm_name_match_candidate_unverified_on_ground"]==404
    assert counts["geonames_candidate_unverified"]==12
    assert counts["simulated_near_osm_vertex_within_osm_commune_polygon"]==885
    assert counts["synthetic_commune_aggregate_proxy_point"]==14
    assert douars.demand_entity_type.eq("source_douar").sum()==1301
    assert douars.demand_entity_type.eq("synthetic_commune_residual_proxy").sum()==14
    assert len(matrix)==1315*45
    assert summary["road_features_source"]==11877
    assert summary["synthetic_component_bridge_pairs"]>0
    assert summary["routable_od_pairs"]<len(matrix)
    assert round(douars.loc[douars.demand_entity_type.eq("source_douar"),"population_2024"].sum())==547483
    assert round(douars.loc[douars.demand_entity_type.eq("synthetic_commune_residual_proxy"),"population_2024"].sum())==139807
    assert round(douars.population_2024.sum())==687290
    assert summary["population_comparison_to_commune_layer_differences"]


def nx_is_connected(graph):
    import networkx as nx
    return nx.is_weakly_connected(graph)


def test_v3_benchmark_is_paired_reproducible_and_within_common_budget():
    first=run_four_strategy_benchmark(2,8123,1)
    raw=pd.read_csv(Path("results/v3/eclaireur_4_strategies_per_seed.csv"))
    assert set(raw.strategy)==set("ABCD") and set(raw.seed)=={8123,8124}
    assert (raw.total_cost_mmad<=raw.budget_cap_mmad+1e-9).all()
    assert first["paired"] is True and first["budget_global_mmad"]==30
    assert first["eclaireur_observations_for_twin"]["rows"]
    assert len(first["area_uncertainty"]["D"]["after"])==45
    assert first["summary"]["D"]["uncertainty_after"]["mean"]<first["summary"]["D"]["uncertainty_before"]["mean"]
    assert "active_vs_no_learning" in first["decision_value_of_information"]
    second=run_four_strategy_benchmark(2,8123,1)
    raw2=pd.read_csv(Path("results/v3/eclaireur_4_strategies_per_seed.csv"))
    pd.testing.assert_frame_equal(raw,raw2)
    assert first["summary"]["D"]["brier"]["mean"]==second["summary"]["D"]["brier"]["mean"]


def test_v3_health_twin_requires_explicit_evidence_status_and_annual_outputs():
    with pytest.raises(ValueError,match="explicitly marked"):
        project_health_twin(observed_douars=[{"n":1,"positive":1}])
    result=project_health_twin("outbreak_2028",[{"douar_id":"x","commune":"Amtar","n":1,"positive":1,
        "source_status":"simulated","source":"seeded_ECLAIREUR_benchmark","scenario_seed":3}])
    assert [r["year"] for r in result["years"]]==list(range(2024,2031))
    assert result["observations_applied"]==1
    assert result["observation_source_status"]==["simulated"]
    assert result["years"][4]["health_shock_rate_assumed"]==.2
    assert any(r["reoptimized_sites_selected_this_year"] for r in result["years"])


def test_v3_api_serves_douars_isochrones_and_health_twin():
    assert client.get("/api/v3/health").status_code==200
    points=client.get("/api/v3/map/douars").json()
    assert len(points["features"])==1315
    site="E01"
    iso=client.get(f"/api/v3/isochrone/{site}?threshold_min=60").json()
    assert iso["type"]=="FeatureCollection" and "not a polygon" in iso["geometry"]
    roads=client.get("/api/v3/map/roads?limit=200").json()
    assert len(roads["features"])<=220 and any(f["properties"]["edge_kind"]=="osm_road" for f in roads["features"])
    matrix=pd.read_csv("data/processed/v3/accessibility_matrix_v3.csv.gz")
    ids=matrix[matrix.site_id.astype(str)==site].sort_values("roundtrip_time_min_network").head(2).douar_id.astype(str).tolist()
    route=client.post("/api/v3/mobile-route",json={"douar_ids":ids,"units":2,"depot_site_id":site})
    assert route.status_code==200 and len(route.json()["units"])==2
    assert all(unit["route_geojson"]["geometry"]["type"]=="LineString" for unit in route.json()["units"])
    assert all(unit["outbound_plus_return_time_min_estimated"]<=480 for unit in route.json()["units"])
    r=client.post("/api/v3/health-twin",json={"scenario":"combined_stress","annual_budget_mmad":4})
    assert r.status_code==200 and len(r.json()["years"])==7
