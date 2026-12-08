"""Routes de démonstration ML/ÉCLAIREUR/carte. Tous les résultats de scénarios portent leur provenance."""
from __future__ import annotations
from typing import Literal
import numpy as np
import json
from pathlib import Path
import pandas as pd
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from services.data_loader import load_all
from services.eclaireur import (EclaireurInputError, MobileUnit, plan_mobile_fleet, plan_mobile_route,
    rank_information_sites, reoptimize_after_collection, update_beliefs)
from services.ml import (cluster_communes, fit_demand_surrogate, optional_shap_explanations)
from services.advanced_optimization import (AdvancedOptimizationError, solve_p_center, solve_p_median)
from services.health_twin import project_health_twin
from services.eclaireur_experiment import run_eclaireur_experiment
from services.eclaireur_mobile_v5 import run_mobile_adaptive_benchmark
from services.model_audit import (compare_models_spatial, explain_model_shap,
    cluster_validation, detect_anomalies)
from services.statistics import IVS_INDICATORS, vulnerability_index, entropy_weights, lorenz_curve
from services.spatial_statistics import spatial_association
from services.multiobjective import PortfolioOptimizationError, solve_robust_multiobjective_mclp

router=APIRouter(prefix='/api')

@router.get('/statistics/lorenz')
def api_lorenz(metric: Literal['temps_acces_estime', 'ivs_proxy'] = 'temps_acces_estime'):
    zones, sites, distances, _ = load_all()
    if metric == 'temps_acces_estime':
        existing = sites.loc[sites.statut.eq('existant'), 'site_id']
        value = distances.loc[distances.site_id.isin(existing)].groupby('zone_id').temps_min.min().reindex(zones.zone_id)
        values = pd.to_numeric(value, errors='coerce').rename('estimated_time')
        aligned = zones.set_index('zone_id').join(values).dropna(subset=['estimated_time'])
        result = lorenz_curve(aligned.estimated_time.to_numpy(), aligned.population.to_numpy())
        result.update({'metric': metric, 'data_status': 'estimated_travel_time_population_weighted',
                       'interpretation': 'Distribution de temps géographiques estimés; ne mesure pas l’accès effectif aux soins.'})
        return result
    result = lorenz_curve(zones.ivs_demo.to_numpy(), zones.population.to_numpy())
    result.update({'metric': metric, 'data_status': 'proxy_index_population_weighted',
                   'interpretation': 'Distribution d’un indice proxy composite; ce n’est pas une mesure de résultat sanitaire.'})
    return result

def _json_records(frame):
    """Serialize unknown numeric cells as JSON null, never as zero."""
    return frame.astype(object).where(pd.notna(frame),None).to_dict(orient='records')


def _survey_candidates():
    zones,sites,distances,_=load_all()
    existing=sites.loc[sites.statut.eq('existant'),'site_id']
    t=distances.loc[distances.site_id.isin(existing)].groupby('zone_id').temps_min.min()
    frame=zones[['zone_id','zone_name','province','lon','lat','ivs_demo','data_status']].copy()
    frame=frame.rename(columns={'zone_id':'site_id','lon':'longitude','lat':'latitude',
        'ivs_demo':'vulnerability','zone_name':'commune'})
    frame['prior_alpha']=1.;frame['prior_beta']=1.
    frame['travel_time_min']=frame.site_id.map(t).fillna(0.)
    frame['evidence_status']='scenario_location_prior_no_field_observation'
    return frame


@router.get('/map')
def map_points():
    zones,sites,_,_=load_all()
    return {'data_status':'real_centroid_coordinates_and_hypothetical_site_classification',
      'coordinate_note':'Wikidata commune headquarter coordinates; facility locations are approximated at commune centers.',
      'zones':zones.to_dict(orient='records'),'sites':sites.to_dict(orient='records')}


@router.get('/eclaireur/candidates')
def eclaireur_candidates(limit:int=20):
    if not 1<=limit<=45:raise HTTPException(422,'limit must be between 1 and 45')
    frame=rank_information_sites(_survey_candidates())
    return {'status':'scenario_information_priority_not_field_recommendation',
      'prior':'Beta(1,1), uninformative planning prior; no observed local health survey',
      'candidates':frame.head(limit).to_dict(orient='records')}


class FieldObservation(BaseModel):
    site_id:str
    outcome:int=Field(ge=0,le=1,description='User-defined binary research indicator; not a diagnosis')
    data_status:Literal['observed','simulated']
    evidence_weight:float|None=Field(None,ge=0)
    source_note:str|None=None
    observed_at:str|None=None

class CollectionRequest(BaseModel):
    observations:list[FieldObservation]=Field(min_length=1,max_length=1000)
    next_sites:int=Field(10,ge=0,le=45)

@router.post('/eclaireur/active-learning')
def eclaireur_update(req:CollectionRequest):
    all_candidates=_survey_candidates()
    priors=all_candidates[['site_id']].assign(alpha=1.,beta=1.)
    candidates=all_candidates.drop(columns=['prior_alpha','prior_beta'])
    for obs_row in req.observations:
        if obs_row.data_status == 'observed' and (not obs_row.source_note or not obs_row.source_note.strip() or not obs_row.observed_at):
            raise HTTPException(422,'Observed rows require source_note and observed_at')
    obs=pd.DataFrame([o.model_dump(exclude_none=True) for o in req.observations])
    try:
        result=reoptimize_after_collection(priors,obs,candidates,max_survey_stops=req.next_sites)
    except (EclaireurInputError,ValueError) as exc:
        raise HTTPException(422,str(exc)) from exc
    return {'status':result['status'],'synthetic_rows_ignored':int(result['posterior'].synthetic_rows_ignored.max()),
      'posterior':result['posterior'].to_dict(orient='records'),
      'next_survey_sites':result['next_survey_sites'].to_dict(orient='records'),
      'warning':'Stateless scenario update. Store source/date/consent and review the research indicator before treating field observations as evidence.'}

class MobileRouteRequest(BaseModel):
    depot_zone_id:str
    zone_ids:list[str]|None=None
    unit_id:str='MOBILE-01'
    daily_capacity_assumed:float=Field(15,ge=0,le=500)
    speed_kmh_assumed:float=Field(30,gt=0,le=120)
    max_shift_minutes_assumed:float=Field(480,gt=0,le=1440)
    service_minutes_assumed:float=Field(30,ge=0,le=720)
    unit_count:int=Field(1,ge=1,le=10)

@router.post('/eclaireur/mobile-route')
def eclaireur_mobile_route(req:MobileRouteRequest):
    zones,_,_,_=load_all()
    known=set(zones.zone_id.astype(str))
    requested=set(req.zone_ids or known)
    if req.depot_zone_id not in known or requested-known:
        raise HTTPException(422,'Unknown depot or commune ID')
    depot=zones.loc[zones.zone_id.eq(req.depot_zone_id)].iloc[0]
    stops=zones.loc[zones.zone_id.isin(requested),['zone_id','zone_name','lon','lat','ivs_demo','demande_simulee']].copy()
    stops=stops.rename(columns={'zone_id':'stop_id','lon':'longitude','lat':'latitude','ivs_demo':'priority'})
    stops['demand_scenario']=pd.to_numeric(stops.demande_simulee,errors='coerce')/365.
    stops['service_minutes']=req.service_minutes_assumed
    units=[MobileUnit(f'{req.unit_id}-{n+1}',float(depot.lat),float(depot.lon),req.daily_capacity_assumed,
        req.speed_kmh_assumed,req.max_shift_minutes_assumed) for n in range(req.unit_count)]
    try:
        result=plan_mobile_route(stops,units[0]) if req.unit_count==1 else plan_mobile_fleet(stops,units)
    except (EclaireurInputError,ValueError) as exc: raise HTTPException(422,str(exc)) from exc
    result['depot_zone_id']=req.depot_zone_id
    result['assumptions']={'capacity':'scenario daily visits, no observed fleet/staff roster',
      'demand':'annual synthetic commune demand divided uniformly by 365; not observed patients',
      'coordinates':'commune center proxy','routing':'geodesic distance times assumed detour; not a road route'}
    return result

class EclaireurExperimentRequest(BaseModel):
    survey_stops: int = Field(6, ge=1, le=20)
    unit_count: int = Field(2, ge=1, le=10)
    daily_capacity_assumed: float = Field(500, gt=0, le=5000)
    budget_lifecycle_mmad: float = Field(30, ge=0, le=5000)
    max_fixed_sites: int = Field(2, ge=0, le=17)
    threshold_minutes: float = Field(20, gt=0, le=300)
    annual_opex_rate_assumed: float = Field(0.08, ge=0, le=1)
    lifecycle_years: int = Field(5, ge=1, le=30)
    information_weight: float = Field(0.55, ge=0, le=1)
    seed: int = Field(2026, ge=0, le=2147483647)
    mobile_operating_cost_per_unit_day_mmad_assumed: float = Field(0.005, ge=0, le=10)

@router.post('/eclaireur/experiment')
def eclaireur_experiment(req: EclaireurExperimentRequest):
    zones, sites, distances, _ = load_all()
    try:
        return run_eclaireur_experiment(zones, sites, distances,
            survey_stops=req.survey_stops, unit_count=req.unit_count,
            daily_capacity=req.daily_capacity_assumed,
            budget_lifecycle_mmad=req.budget_lifecycle_mmad,
            max_fixed_sites=req.max_fixed_sites, threshold_minutes=req.threshold_minutes,
            annual_opex_rate_assumed=req.annual_opex_rate_assumed,
            lifecycle_years=req.lifecycle_years, information_weight=req.information_weight,
            seed=req.seed, mobile_operating_cost_per_unit_day_mmad_assumed=req.mobile_operating_cost_per_unit_day_mmad_assumed)
    except (ValueError, PortfolioOptimizationError) as exc:
        raise HTTPException(422, str(exc)) from exc

@router.get('/ml/surrogate')
def ml_surrogate():
    zones,_,_,_=load_all()
    result=fit_demand_surrogate(zones,bootstrap_draws=200)
    return {'metrics':result['metrics'],'uncertainty':result['uncertainty'],
      'explanation':result['explanation'],'status':result['status'],
      'predictions':result['predictions'].to_dict(orient='records'),
      'warning':'Target is the constructed demand scenario, not observed consultations; this is not an operational forecast.'}

@router.get('/ml/clusters')
def ml_clusters(k:int=4):
    if not 2<=k<=10:raise HTTPException(422,'k must be between 2 and 10')
    zones,_,_,_=load_all(); result=cluster_communes(zones,n_clusters=min(k,len(zones)-1))
    return {'method':result['method'],'seed':result['seed'],'status':result['status'],
      'assignments':result['assignments'].to_dict(orient='records'),
      'profiles':result['profiles'].to_dict(orient='records'),
      'warning':'Descriptive commune typology; clusters are not clinical classes.'}

@router.get('/ml/evaluation')
def ml_evaluation():
    zones, _, _, _ = load_all()
    try:
        result = compare_models_spatial(zones)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"models": result["models"], "selected_model": result["selected_model"],
        "validation": result["validation"], "uncertainty": result["uncertainty"],
        "predictions": result["predictions"].to_dict(orient="records"),
        "data_status": result["status"]}

@router.get('/ml/anomalies')
def ml_anomalies(contamination: float = 0.05):
    zones, _, _, _ = load_all()
    try:
        result = detect_anomalies(zones, contamination=contamination)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"method": "RobustScaler+IsolationForest", "contamination_assumed": contamination,
        "records": result.to_dict(orient="records"),
        "warning": "Statistical outlier flags are not data errors or health diagnoses."}

@router.get('/ml/validation-clusters')
def ml_validation_clusters(k: int = 4):
    zones, _, _, _ = load_all()
    if not 2 <= k <= 10:
        raise HTTPException(422, "k must be between 2 and 10")
    result = cluster_validation(zones, n_clusters=min(k, len(zones)-1))
    return {"method": result["method"], "seed": result["seed"],
        "assignments": result["assignments"].to_dict(orient="records"),
        "profiles": result["profiles"].to_dict(orient="records"),
        "validation": result["validation"]}

@router.get('/ml/shap')
def ml_shap(zone_id: str | None = None):
    zones, _, _, _ = load_all()
    try:
        result = compare_models_spatial(zones)
        explanation = explain_model_shap(result, zones, zone_id)
    except (ValueError, ImportError, IndexError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return explanation

class AdvancedOptimizationRequest(BaseModel):
    p:int=Field(4,ge=0,le=17,description='New candidate sites to select; existing sites stay open')
    robust_criterion:Literal['expected','worst_case']='worst_case'
    adverse_factor:float=Field(1.2,ge=1.0,le=3.0,description='Assumed stress multiplier for estimated travel time')
    equity_gap_max:float|None=Field(None,ge=0,le=600,description='Maximum province weighted-mean travel-time gap (minutes)')
    include_existing:bool=True


def _solve_advanced(req:AdvancedOptimizationRequest, model:str):
    zones,sites,distances,_=load_all()
    scenarios={'reference_estimated':distances.copy(),
      'adverse_assumed':distances.assign(temps_min=distances.temps_min*req.adverse_factor)}
    solver=solve_p_median if model=='p-median' else solve_p_center
    try:
        result=solver(zones,sites,scenarios,req.p,include_existing=req.include_existing,
          robust_criterion=req.robust_criterion,equity_gap_max=req.equity_gap_max)
    except AdvancedOptimizationError as exc: raise HTTPException(422,str(exc)) from exc
    result['scenario_note']='Reference times are estimated, not observed; adverse multiplier is a stress assumption.'
    result['data_status']='simulated_optimization_on_real_commune_inputs_and_assumed_times'
    return result

@router.post('/optimization/p-median')
def api_p_median(req:AdvancedOptimizationRequest):
    return _solve_advanced(req,'p-median')

@router.post('/optimization/p-center')
def api_p_center(req:AdvancedOptimizationRequest):
    return _solve_advanced(req,'p-center')

@router.post('/health-twin/eclaireur')
def api_health_twin_eclaireur(req: EclaireurExperimentRequest):
    zones, sites, distances, _ = load_all()
    try:
        experiment = run_eclaireur_experiment(zones, sites, distances,
            survey_stops=req.survey_stops, unit_count=req.unit_count,
            daily_capacity=req.daily_capacity_assumed,
            budget_lifecycle_mmad=req.budget_lifecycle_mmad,
            max_fixed_sites=req.max_fixed_sites, threshold_minutes=req.threshold_minutes,
            annual_opex_rate_assumed=req.annual_opex_rate_assumed,
            lifecycle_years=req.lifecycle_years, information_weight=req.information_weight,
            seed=req.seed, mobile_operating_cost_per_unit_day_mmad_assumed=req.mobile_operating_cost_per_unit_day_mmad_assumed)
        mobile = experiment["comparison"]["eclaireur_mobile_plus_reoptimized_fixed"]["mobile_annual_service_by_zone"]
        twin = project_health_twin(zones, sites, mobile_capacity_by_zone=mobile, mobile_start_year=2026)
    except (ValueError, PortfolioOptimizationError) as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"experiment": experiment, "metadata": twin["metadata"], "parameters": twin["parameters"],
        "commune_year_scenarios": _json_records(twin["commune_year_scenarios"]),
        "province_year_scenarios": _json_records(twin["province_year_scenarios"])}


@router.get('/health-twin')
def api_health_twin():
    zones,sites,_,_=load_all()
    result=project_health_twin(zones,sites)
    return {'metadata':result['metadata'],'parameters':result['parameters'],
      'commune_year_scenarios':_json_records(result['commune_year_scenarios']),
      'province_year_scenarios':_json_records(result['province_year_scenarios'])}
class PortfolioRequest(BaseModel):
    budget_lifecycle_mmad: float = Field(30, ge=0, le=5000)
    max_sites: int = Field(2, ge=0, le=17)
    threshold_minutes: float = Field(20, gt=0, le=300)
    cost_weight: float = Field(0.05, ge=0, le=10)
    equity_weight: float = Field(0.10, ge=0, le=10)
    annual_opex_rate_assumed: float = Field(0.08, ge=0, le=1)
    lifecycle_years: int = Field(5, ge=1, le=30)
    adverse_factor: float = Field(1.2, ge=1, le=3)

@router.post('/optimization/multiobjective')
def api_multiobjective(req: PortfolioRequest):
    zones, sites, distances, _ = load_all()
    adverse = distances.copy(); adverse["temps_min"] = adverse.temps_min * req.adverse_factor
    try:
        return solve_robust_multiobjective_mclp(zones, sites,
            {"reference_estimated": distances, "adverse_assumed": adverse},
            budget_lifecycle_mmad=req.budget_lifecycle_mmad, max_sites=req.max_sites,
            threshold_minutes=req.threshold_minutes, cost_weight=req.cost_weight,
            equity_weight=req.equity_weight, annual_opex_rate_assumed=req.annual_opex_rate_assumed,
            horizon_years=req.lifecycle_years, robust_criterion="worst_case")
    except PortfolioOptimizationError as exc:
        raise HTTPException(422, str(exc)) from exc

@router.post('/optimization/robust-frontier')
def api_robust_frontier(req: PortfolioRequest):
    zones, sites, distances, _ = load_all()
    adverse = distances.copy(); adverse["temps_min"] = adverse.temps_min * req.adverse_factor
    rows=[]
    for cost_weight in (0.0, 0.02, 0.05, 0.10, 0.20):
        for equity_weight in (0.0, 0.05, 0.15, 0.30):
            result=solve_robust_multiobjective_mclp(zones, sites,
                {"reference_estimated": distances, "adverse_assumed": adverse},
                budget_lifecycle_mmad=req.budget_lifecycle_mmad, max_sites=req.max_sites,
                threshold_minutes=req.threshold_minutes, cost_weight=cost_weight,
                equity_weight=equity_weight, annual_opex_rate_assumed=req.annual_opex_rate_assumed,
                horizon_years=req.lifecycle_years, robust_criterion="worst_case")
            rows.append({"cost_weight":cost_weight,"equity_weight":equity_weight,
                "coverage_rate_worst_case":result["worst_case_coverage_rate"],
                "lifecycle_cost_mmad_scenario":result["lifecycle_cost_mmad_scenario"],
                "province_coverage_gap_worst_scenario":result["worst_province_coverage_gap"],
                "selected_candidates":result["selected_candidates"],
                "solver_status":result["solver_status"]})
    def dominates(a,b):
        av=[-a["coverage_rate_worst_case"],a["lifecycle_cost_mmad_scenario"],a["province_coverage_gap_worst_scenario"]]
        bv=[-b["coverage_rate_worst_case"],b["lifecycle_cost_mmad_scenario"],b["province_coverage_gap_worst_scenario"]]
        return all(x<=y+1e-9 for x,y in zip(av,bv)) and any(x<y-1e-9 for x,y in zip(av,bv))
    frontier=[r for r in rows if not any(dominates(other,r) for other in rows if other is not r)]
    return {"method":"exact_robust_MCLP_weighted_sum_sampled_tradeoff",
        "objectives":["maximize worst-case demand coverage","minimize lifecycle cost","minimize inter-province coverage gap"],
        "rows":rows,"sampled_nondominated":frontier,
        "warning":"Each point is an exact MILP optimum for the supplied weighted objective and scenarios. The finite weight grid can miss unsupported Pareto-efficient portfolios; OPEX, demand and travel inputs remain assumptions."}

class FrontierRequest(BaseModel):
    max_p:int=Field(8,ge=0,le=17)
    robust_criterion:Literal['expected','worst_case']='worst_case'
    adverse_factor:float=Field(1.2,ge=1.,le=3.)

@router.post('/optimization/frontier')
def api_frontier(req:FrontierRequest):
    zones,sites,distances,_=load_all()
    costs=sites.set_index('site_id').cout_installation_mmad.to_dict()
    rows=[]
    for p_value in range(req.max_p+1):
        request=AdvancedOptimizationRequest(p=p_value,robust_criterion=req.robust_criterion,adverse_factor=req.adverse_factor)
        result=_solve_advanced(request,'p-median')
        selected=[x['site_id'] for x in result['selected_candidates']]
        gap=max(v['mean_travel_gap_minutes'] for v in result['province_equity_by_scenario'].values())
        rows.append({'p':p_value,'selected_site_ids':selected,'installation_cost_mmad_scenario':sum(float(costs[x] or 0) for x in selected),
          'robust_travel_objective':result['objective_value'],'worst_province_gap_minutes_scenario':gap,'status':'simulated_sampled_tradeoff_not_global_frontier'})
    def dominates(a,b):
        av=[a['installation_cost_mmad_scenario'],a['robust_travel_objective'],a['worst_province_gap_minutes_scenario']]
        bv=[b['installation_cost_mmad_scenario'],b['robust_travel_objective'],b['worst_province_gap_minutes_scenario']]
        return all(x<=y+1e-9 for x,y in zip(av,bv)) and any(x<y-1e-9 for x,y in zip(av,bv))
    frontier=[row for row in rows if not any(dominates(other,row) for other in rows if other is not row)]
    return {'method':'epsilon_sampling_by_candidate_count_with_nondominance_filter',
      'objectives':['hypothetical installation cost','robust demand-weighted travel','inter-province weighted mean travel gap'],
      'criterion':req.robust_criterion,'rows':rows,'sampled_nondominated':frontier,
      'warning':'Finite p-grid only; installation unit costs and travel times are scenario assumptions. This is not a validated or exhaustive decision frontier.'}

class MobileBenchmarkRequest(BaseModel):
    replicates: int = Field(default=100, ge=100, le=500)


@router.get('/eclaireur/mobile-benchmark')
def get_mobile_benchmark():
    """Return the saved independent longitudinal benchmark without recomputing it."""
    path = Path(__file__).resolve().parents[2] / 'results' / 'v5' / 'ECLAIREUR_MOBILE_V5_BENCHMARK.json'
    if not path.exists():
        raise HTTPException(status_code=404, detail='Aucun benchmark pré-calculé; utilisez POST pour le lancer.')
    return json.loads(path.read_text(encoding='utf-8'))


@router.post('/eclaireur/mobile-benchmark')
def run_mobile_benchmark(req: MobileBenchmarkRequest):
    """Recompute the reproducible simulation on disjoint development/validation/test seed blocks."""
    try:
        return run_mobile_adaptive_benchmark(req.replicates)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get('/statistics/spatial-association')
def api_spatial_association(permutations: int = Query(default=999, ge=99, le=9999), seed: int = 2026):
    """Exploratory Moran diagnostics using the project's documented commune boundaries."""
    zones, sites, distances, _ = load_all()
    try:
        return spatial_association(zones, sites, distances, permutations=permutations, seed=seed)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class WeightedIndexRequest(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)


@router.post('/indicators/weighted-index')
def api_weighted_index(req: WeightedIndexRequest):
    zones, _, _, _ = load_all()
    keys = list(IVS_INDICATORS)
    if set(req.weights) != set(keys):
        raise HTTPException(status_code=422, detail=f'Les poids doivent porter exactement sur : {keys}')
    raw = np.asarray([req.weights[k] for k in keys], dtype=float)
    if not np.isfinite(raw).all() or (raw < 0).any() or raw.sum() <= 0:
        raise HTTPException(status_code=422, detail='Les poids doivent être finis, non négatifs et de somme positive.')
    normalized = raw / raw.sum()
    scores = vulnerability_index(zones, normalized)
    baseline = vulnerability_index(zones)
    rows = pd.DataFrame({'zone_id':zones.zone_id.astype(str),'commune':zones.zone_name.astype(str),
        'score_proxy':scores.to_numpy(float),'rang_reference':baseline.rank(method='min',ascending=False).astype(int),
        'rang_pondere':scores.rank(method='min',ascending=False).astype(int)})
    rows['variation_rang'] = rows.rang_pondere - rows.rang_reference
    rows = rows.sort_values(['rang_pondere','zone_id'])
    return {'method':'min-max weighted arithmetic index','weights':{k:float(v) for k,v in zip(keys,normalized)},
        'reference_status':'ICV proxy; not the official HCP index','n_communes':len(rows),
        'spearman_vs_reference':float(rows.rang_reference.corr(rows.rang_pondere,method='spearman')),
        'top10':[{'zone_id':r.zone_id,'commune':r.commune,'score_proxy':float(r.score_proxy),
            'rang_reference':int(r.rang_reference),'rang_pondere':int(r.rang_pondere),'variation_rang':int(r.variation_rang)} for r in rows.head(10).itertuples()],
        'warning':'Interactive sensitivity only: the slider weights express analyst preference and do not validate a health outcome or make the index official.'}
