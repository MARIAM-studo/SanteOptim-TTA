from fastapi.testclient import TestClient
import pytest
from main import app

client=TestClient(app)

def test_map_and_eclaireur_candidates_keep_provenance():
    points=client.get('/api/map')
    assert points.status_code==200 and len(points.json()['zones'])==45
    candidates=client.get('/api/eclaireur/candidates?limit=5')
    assert candidates.status_code==200 and len(candidates.json()['candidates'])==5
    assert 'not_field_recommendation' in candidates.json()['status']

def test_simulated_eclaireur_observation_does_not_update_posterior():
    response=client.post('/api/eclaireur/active-learning',json={'observations':[{'site_id':'CH01','outcome':1,'data_status':'simulated'}],'next_sites':3})
    assert response.status_code==200
    data=response.json()
    assert data['synthetic_rows_ignored']==1
    row=next(x for x in data['posterior'] if x['site_id']=='CH01')
    assert row['posterior_alpha']==1 and row['posterior_beta']==1

def test_observed_eclaireur_rows_require_source_and_date():
    response=client.post('/api/eclaireur/active-learning',json={'observations':[{'site_id':'CH01','outcome':1,'data_status':'observed'}]})
    assert response.status_code==422
    valid=client.post('/api/eclaireur/active-learning',json={'observations':[{'site_id':'CH01','outcome':1,'data_status':'observed','source_note':'field form F-01, no personal data','observed_at':'2026-12-07'}]})
    assert valid.status_code==200
    row=next(x for x in valid.json()['posterior'] if x['site_id']=='CH01')
    assert row['posterior_alpha']==2 and row['posterior_beta']==1

def test_mobile_route_and_exploratory_analytics_endpoints():
    route=client.post('/api/eclaireur/mobile-route',json={'depot_zone_id':'CH01','zone_ids':['CH01','CH02'],'daily_capacity_assumed':500})
    assert route.status_code==200 and route.json()['status'].startswith('simulated_') and 'distance_km_geodesic' in route.json()
    assert route.json()['demand_status']=='scenario_demand_not_observed_patients'
    cluster=client.get('/api/ml/clusters?k=3')
    assert cluster.status_code==200 and len(cluster.json()['assignments'])==45
    forecast=client.get('/api/ml/surrogate')
    assert forecast.status_code==200 and forecast.json()['metrics']['n_zones']==45

def test_health_twin_and_advanced_optimisation_endpoints():
    twin=client.get('/api/health-twin')
    assert twin.status_code==200 and twin.json()['metadata']['clinical_or_official_forecast'] is False
    assert len(twin.json()['commune_year_scenarios'])==3780
    for model in ('p-median','p-center'):
        response=client.post(f'/api/optimization/{model}',json={'p':1,'robust_criterion':'worst_case'})
        assert response.status_code==200
        assert len(response.json()['selected_candidates'])==1
        assert response.json()['data_status'].startswith('simulated_')
    frontier=client.post('/api/optimization/frontier',json={'max_p':1})
    assert frontier.status_code==200
    assert len(frontier.json()['rows'])==2 and 'not a validated or exhaustive' in frontier.json()['warning']

def test_audit_ml_and_eclaireur_experiment_endpoints_are_backend_results():
    evaluation=client.get('/api/ml/evaluation')
    assert evaluation.status_code==200
    assert {row['model'] for row in evaluation.json()['models']}=={'mean_baseline','ridge','random_forest'}
    anomaly=client.get('/api/ml/anomalies')
    assert anomaly.status_code==200 and len(anomaly.json()['records'])==45
    cluster=client.get('/api/ml/validation-clusters?k=4')
    assert cluster.status_code==200 and cluster.json()['validation']['silhouette'] is not None
    experiment=client.post('/api/eclaireur/experiment',json={'survey_stops':4,'unit_count':2,'daily_capacity_assumed':500,'budget_lifecycle_mmad':30,'max_fixed_sites':2,'threshold_minutes':20,'seed':88})
    assert experiment.status_code==200, experiment.text
    payload=experiment.json()
    assert payload['model_update']['retrained'] is True
    assert payload['selection']['mean_posterior_variance_all_communes'] < payload['selection']['mean_prior_variance_all_communes']
    assert 'delta_combined_access_rate' in payload['comparison']
    active = payload['comparison']['eclaireur_mobile_plus_reoptimized_fixed']
    assert active['mobile_annual_operating_cost_mmad_scenario'] > 0
    assert active['lifecycle_cost_mmad_scenario'] > active['fixed_lifecycle_cost_mmad_scenario']
    assert 'mobile_annual_service_by_zone' in payload['comparison']['eclaireur_mobile_plus_reoptimized_fixed']


def test_health_twin_connects_eclaireur_and_explicit_saturation_fields():
    response=client.post('/api/health-twin/eclaireur',json={'survey_stops':3,'unit_count':1,'daily_capacity_assumed':500,'seed':27})
    assert response.status_code==200, response.text
    body=response.json()
    assert body['experiment']['status'].startswith('simulated_')
    mobile=[r for r in body['commune_year_scenarios'] if r['policy']=='eclaireur_mobile_redeployment']
    assert mobile and any(r['mobile_capacity_annual_scenario']>0 for r in mobile if r['year']>=2026)
    assert all('saturation_status_scenario' in r and 'capacity_saturation_gap_scenario' in r for r in mobile)


def test_shap_can_select_local_commune_and_reject_unknown_id():
    from services.data_loader import load_all
    zones, _, _, _ = load_all()
    zone_id = str(zones.iloc[-1].zone_id)
    selected = client.get(f'/api/ml/shap?zone_id={zone_id}')
    assert selected.status_code == 200 and selected.json()['local']['zone_id'] == zone_id
    unknown = client.get('/api/ml/shap?zone_id=UNKNOWN')
    assert unknown.status_code == 422


def test_robust_multiobjective_frontier_endpoint_returns_sampled_nondominated_points():
    response = client.post('/api/optimization/robust-frontier', json={
        'budget_lifecycle_mmad': 30, 'max_sites': 0, 'threshold_minutes': 20,
        'adverse_factor': 1.2})
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['method'] == 'exact_robust_MCLP_weighted_sum_sampled_tradeoff'
    assert len(result['rows']) == 20
    assert result['sampled_nondominated']
    assert 'finite weight grid can miss' in result['warning']


def test_mobile_benchmark_cached_results_are_exposed_with_negative_test_result():
    response = client.get('/api/eclaireur/mobile-benchmark')
    assert response.status_code == 200, response.text
    result = response.json()
    assert result['replicates_per_split'] == 100
    assert 'synthetic' in result['demand_data_status'].lower()
    delta = result['test_paired_consultation_differences']['eclaireur_benefit_equity_vs_optimized_no_learning']
    assert delta['mean'] < 0 and delta['ci95_high'] < 0


def test_weighted_index_endpoint_normalizes_weights_and_returns_rank_sensitivity():
    response = client.post('/api/indicators/weighted-index', json={'weights': {'ipm': 0.4, 'taux_vulnerabilite_pct': 0.3, 'priv_eau': 0.2, 'priv_annees_scolarite': 0.1}})
    assert response.status_code == 200, response.text
    result = response.json()
    assert abs(sum(result['weights'].values()) - 1) < 1e-9
    assert len(result['top10']) == 10 and result['n_communes'] == 45
    assert 'not the official HCP index' in result['reference_status']
    invalid = client.post('/api/indicators/weighted-index', json={'weights': {'ipm': -1}})
    assert invalid.status_code == 422


def test_population_weighted_lorenz_api_returns_cumulative_shares():
    response = client.get('/api/statistics/lorenz?metric=temps_acces_estime')
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['weighting'] == 'population_weighted'
    assert len(body['population_share']) == body['n'] + 1
    assert body['population_share'][0] == 0
    assert body['population_share'][-1] == pytest.approx(1)
    assert body['value_share'][-1] == pytest.approx(1)
    assert body['data_status'] == 'estimated_travel_time_population_weighted'
