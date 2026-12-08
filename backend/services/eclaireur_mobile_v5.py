"""Longitudinal mobile-care simulation with shared latent demand scenarios.

All arrivals are synthetic. Stops use real HCP douars where available and flagged
synthetic residual proxies otherwise, with commune population weights rescaled. Road travel is the
V3 NetworkX shortest-time path; service/fleet/cost parameters are scenario assumptions.
"""
from __future__ import annotations
import json
from pathlib import Path
import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import t
from services.geospatial_v3 import load_v3_artifacts
from services.data_loader import load_all
from services.eclaireur_v3 import _name_key, _sigmoid

ROOT=Path(__file__).resolve().parents[2]
SPLITS={"development":(41000,100),"validation":(51000,100),"test":(61000,100)}
METHODS=("fixed_nonadaptive","optimized_no_learning","adaptive_random","thompson_sampling","ucb","eclaireur_benefit_equity")
PERIODS=8
UNITS=2
OPERATING_DAYS_PER_PERIOD=20
MAX_DAILY_ROUTE_MIN=480.0
STOP_DURATION_MIN=60.0
CONSULTATION_MIN=20.0
DAILY_MOBILE_COST_MMAD=0.005
UNIT_CAPEX_MMAD=0.8
VISIT_SAMPLES_PER_COMMUNE=3
BASE_PERIOD_NEED_RATE=0.001

def _load_mobile_points():
    graph,douars,matrix,_=load_v3_artifacts(); zones,sites,_,_=load_all()
    d=douars[(douars.demand_entity_type=="source_douar")].copy(); d["_key"]=d.commune.map(_name_key)
    # Up to three source settlements per commune at population quantiles.
    chosen=[]
    for commune,g in d.groupby("commune",sort=True):
        g=g.sort_values(["population_2024","douar_id"]).reset_index(drop=True)
        if len(g)<=VISIT_SAMPLES_PER_COMMUNE: ix=np.arange(len(g))
        else: ix=np.unique(np.rint(np.linspace(0,len(g)-1,VISIT_SAMPLES_PER_COMMUNE)).astype(int))
        chosen.extend(g.iloc[ix].to_dict("records"))
    zones=zones.copy(); zones["_key"]=zones.zone_name.map(_name_key)
    # Two communes have no source settlement row; preserve their coverage via the explicitly flagged synthetic residual proxy.
    proxies=douars[douars.demand_entity_type.eq("synthetic_commune_residual_proxy")].copy(); proxies["_key"]=proxies.commune.map(_name_key)
    for key in set(zones._key)-set(d._key):
        proxy=proxies[proxies._key.eq(key)]
        if not proxy.empty: chosen.append(proxy.iloc[0].to_dict())
    pts=pd.DataFrame(chosen).drop_duplicates("douar_id").reset_index(drop=True)
    pts["_key"]=pts.commune.map(_name_key)
    pts=pts.merge(zones[["zone_name","population","ivs_demo","taux_pauvrete_pct","_key"]],on="_key",how="left",validate="many_to_one")
    if pts.zone_name.isna().any(): raise ValueError("Could not map source douars to commune risk/population")
    # Preserve commune population totals while using real settlements as candidate stops.
    real=pts.population_2024.astype(float); denom=real.groupby(pts.commune).transform("sum").replace(0,np.nan)
    pts["population_weight"]=pts.population.astype(float)*real/denom
    pts["population_weight"]=pts.population_weight.fillna(0)
    iv=pts.ivs_demo.to_numpy(float); iv=(iv-np.nanmean(iv))/(np.nanstd(iv)+1e-9)
    pov=pts.taux_pauvrete_pct.to_numpy(float); pov=(pov-np.nanmean(pov))/(np.nanstd(pov)+1e-9)
    pts["vulnerability"]=_sigmoid(.65*iv+.35*pov)
    # Assign one existing-facility depot to each province, closest to its weighted population centre.
    existing=sites[sites.statut.astype(str).str.casefold().eq("existant")]
    provinces=sorted(pts.province.dropna().astype(str).unique())
    if len(provinces)<UNITS: raise ValueError("Each mobile unit needs a province depot")
    depots=[]
    for province in provinces[:UNITS]:
        prov_pts=pts[pts.province.astype(str).eq(province)]
        choices=existing[existing.province.astype(str).eq(province)].copy()
        if choices.empty: choices=existing.copy()
        od=matrix[matrix.site_id.astype(str).isin(choices.site_id.astype(str)) & matrix.douar_id.astype(str).isin(prov_pts.douar_id.astype(str))]
        reach=od.groupby("site_id").roundtrip_time_min_network.agg(reachable=lambda x:float(np.isfinite(x).mean()),median=lambda x:float(x.dropna().median()) if x.notna().any() else np.inf)
        choices=choices.merge(reach,left_on=choices.site_id.astype(str),right_index=True,how="left")
        choices["reachable"]=choices.reachable.fillna(0); choices["median"]=choices["median"].fillna(np.inf)
        depots.append(f"site:{choices.sort_values(['reachable','median'],ascending=[False,True]).iloc[0].site_id}")
    nodes=[f"douar:{x}" for x in pts.douar_id.astype(str)]
    if any(depot not in graph for depot in depots): raise ValueError("V3 graph lacks a selected existing-facility depot node")
    # One all-pairs directed shortest-path pass per source; paths are over the real/synthetic-flagged V3 road graph.
    time=np.full((len(nodes)+len(depots),len(nodes)+len(depots)),np.inf); dist=np.full_like(time,np.inf)
    all_nodes=depots+nodes
    for i,src in enumerate(all_nodes):
        lens,paths=nx.single_source_dijkstra(graph,src,weight="time_min")
        for j,dst in enumerate(all_nodes):
            if dst not in lens: continue
            time[i,j]=float(lens[dst]); path=paths[dst]; length=0.0
            for u,v in zip(path[:-1],path[1:]):
                attrs=min((graph.get_edge_data(u,v) or {}).values(),key=lambda a:float(a.get("time_min",np.inf)))
                length+=float(attrs.get("length_km",0.0))
            dist[i,j]=length
    # Exclude points not reachable from and back to depot. All communes retained if any selected point is routable.
    reach=np.zeros(len(nodes),dtype=bool)
    for di in range(len(depots)):
        reach |= np.isfinite(time[di,len(depots):]) & np.isfinite(time[len(depots):,di])
    pts=pts.loc[reach].reset_index(drop=True)
    indices=np.r_[np.arange(len(depots)),np.flatnonzero(reach)+len(depots)]
    time=time[np.ix_(indices,indices)]; dist=dist[np.ix_(indices,indices)]
    return pts,time,dist

def _scenario(seed,pts):
    rng=np.random.default_rng(seed); n=len(pts); pop=pts.population_weight.to_numpy(float); vuln=pts.vulnerability.to_numpy(float)
    base=np.maximum(0,pop*BASE_PERIOD_NEED_RATE*(.75+.5*vuln))
    latent=np.zeros((PERIODS,n)); demand=np.zeros((PERIODS,n),dtype=int); state=np.zeros(n)
    season=.10*np.sin(2*np.pi*np.arange(PERIODS)/4.0)
    for period in range(PERIODS):
        state=.65*state+rng.normal(0,.35,n)
        log_multiplier=np.clip(state+season[period],-1.2,1.2)
        latent[period]=base*np.exp(log_multiplier)
        demand[period]=rng.poisson(latent[period])
    return base,latent,demand,rng

def _route(scores,time,dist,period,unavailable=None):
    """Greedy multi-stop tour; objective score/time, hard 8h daily route limit."""
    n_depots=UNITS; n=len(scores); used=np.zeros(n,bool) if unavailable is None else unavailable.copy(); tours=[]; total_km=0.; total_min=0.
    for unit in range(UNITS):
        current=unit; elapsed=0.; route=[]; route_km=0.
        while True:
            options=[]
            for j in range(n_depots,n_depots+n):
                if used[j-n_depots]: continue
                go=time[current,j]; back=time[j,unit]
                proposed=elapsed+go+STOP_DURATION_MIN+back
                if not np.isfinite(proposed) or proposed>MAX_DAILY_ROUTE_MIN: continue
                # Score density favors productive stops while preserving return feasibility.
                marginal=float(scores[j-n_depots])/max(float(go)+STOP_DURATION_MIN,1.)
                options.append((marginal,j,float(go),float(back),float(dist[current,j]),float(dist[j,0])))
            if not options: break
            _,j,go,back,km,_=max(options,key=lambda x:(x[0],-x[1]))
            used[j-n_depots]=True; route.append(j-n_depots); elapsed+=go+STOP_DURATION_MIN; route_km+=km; current=j
        if route:
            elapsed+=float(time[current,unit]); route_km+=float(dist[current,unit])
        tours.append({"unit":unit+1,"indices":route,"daily_time_min":elapsed,"daily_distance_km":route_km})
        total_min+=elapsed*OPERATING_DAYS_PER_PERIOD; total_km+=route_km*OPERATING_DAYS_PER_PERIOD
    return tours,total_km,total_min

def _run_arm(name,seed,pts,time,dist,scenario):
    base,latent,demand,_=scenario; n=len(base); vuln=pts.vulnerability.to_numpy(float); comm=pts.commune.astype(str).to_numpy(); pop=pts.population_weight.to_numpy(float)
    rng=np.random.default_rng(seed+{"fixed_nonadaptive":1,"optimized_no_learning":2,"adaptive_random":3,"thompson_sampling":4,"ucb":5,"eclaireur_benefit_equity":6}[name])
    alpha=np.full(n,2.0); beta=np.full(n,2.0); seen=np.zeros(n,int); served_all=np.zeros(n); demand_all=float(demand.sum()); vulnerable_demand=0.; vulnerable_served=0.; km_all=0.; minutes_all=0.; consults=0; regret=0.; posterior_var_before=float(np.mean(alpha/(beta**2)))
    vulnerable=vuln>=np.quantile(vuln,.75)
    fixed_tours=None; all_observations=[]; daily_base=base.copy()
    # Fixed tour is built once from the prior ranking, then repeated in every wave.
    if name=="fixed_nonadaptive": fixed_tours=_route(daily_base*(.7+vuln),time,dist,0)[0]
    for period in range(PERIODS):
        expected=base*np.exp(.10*np.sin(2*np.pi*period/4.0))
        if name=="fixed_nonadaptive": tours=fixed_tours
        elif name=="optimized_no_learning": tours=_route(expected*(.7+vuln),time,dist,period)[0]
        elif name=="adaptive_random": tours=_route(rng.uniform(.2,1.,n),time,dist,period)[0]
        elif name=="thompson_sampling":
            theta=rng.gamma(shape=alpha,scale=1/np.maximum(beta,1e-6)); tours=_route(expected*theta*(.7+vuln),time,dist,period)[0]
        elif name=="ucb":
            mean=alpha/np.maximum(beta,1e-6); bonus=np.sqrt(2*np.log(period+2)/np.maximum(beta,1e-6)); tours=_route(expected*(mean+bonus)*(.7+vuln),time,dist,period)[0]
        else:
            mean=alpha/np.maximum(beta,1e-6); sd=np.sqrt(alpha/np.maximum(beta,1e-6)**2)
            commune_service={c:served_all[comm==c].sum()/max(pop[comm==c].sum(),1.) for c in np.unique(comm)}
            gap=np.array([max(commune_service.values(),default=0)-commune_service.get(c,0) for c in comm])
            score=expected*mean*(1+.8*vuln+1.5*gap)+.35*expected*sd
            tours=_route(score,time,dist,period)[0]
        served_p=np.zeros(n); visited=[]
        for tour in tours:
            for idx in tour["indices"]:
                visited.append(idx); capacity_per_period=int(np.floor((STOP_DURATION_MIN/CONSULTATION_MIN)*OPERATING_DAYS_PER_PERIOD))
                served_p[idx]=min(float(demand[period,idx]),capacity_per_period)
        # Record arrivals from visited service sites (including those waiting/unserved), explicitly simulated.
        for idx in sorted(set(visited)):
            observed=float(demand[period,idx]); exposure=float(expected[idx])
            # Discount older evidence to track temporal nonstationarity; rho is aligned with the assumed AR(1) field.
            alpha[idx]=2+.65*(alpha[idx]-2)+observed; beta[idx]=2+.65*(beta[idx]-2)+exposure; seen[idx]+=1
            all_observations.append({"commune":str(comm[idx]),"douar_id":str(pts.iloc[idx].douar_id),"presentations_simulated":int(observed),"served_consultations_simulated":int(served_p[idx]),"period":period+1,"exposure_expected_simulated":float(exposure)})
        consults+=int(served_p.sum()); served_all+=served_p; km_all+=sum(t["daily_distance_km"] for t in tours)*OPERATING_DAYS_PER_PERIOD; minutes_all+=sum(t["daily_time_min"] for t in tours)*OPERATING_DAYS_PER_PERIOD
        vulnerable_demand+=float(demand[period,vulnerable].sum()); vulnerable_served+=float(served_p[vulnerable].sum())
        # Optimistic zero-travel capacity bound (at most 8 intervention stops/unit/day).
        # It is an upper-bound gap, not an exact oracle regret; only used as a nonnegative diagnostic.
        stop_cap=(STOP_DURATION_MIN/CONSULTATION_MIN)*OPERATING_DAYS_PER_PERIOD
        max_stops=UNITS*int(MAX_DAILY_ROUTE_MIN//STOP_DURATION_MIN)
        upper=float(np.sort(np.minimum(demand[period],stop_cap))[-max_stops:].sum())
        regret+=max(0.0,upper-float(served_p.sum()))
    post_var=float(np.mean(alpha/(beta**2))); commune_rates=[]
    for c in np.unique(comm):
        ix=comm==c; commune_rates.append(float(served_all[ix].sum()/max(demand[:,ix].sum(),1)))
    exposure_cost=UNITS*UNIT_CAPEX_MMAD+UNITS*DAILY_MOBILE_COST_MMAD*OPERATING_DAYS_PER_PERIOD*PERIODS
    return {"seed":int(seed),"strategy":name,"consultations_cumulative":int(consults),"latent_demand_cumulative_simulated":int(demand_all),"unmet_demand_cumulative_simulated":int(demand_all-consults),"vulnerable_consultations":int(vulnerable_served),"vulnerable_demand_simulated":int(vulnerable_demand),"vulnerable_coverage_rate":float(vulnerable_served/max(vulnerable_demand,1)),"equity_q10_commune_need_coverage":float(np.quantile(commune_rates,.1)),"equity_gap_commune_need_coverage":float(max(commune_rates)-min(commune_rates)),"cost_mmad_assumed":float(exposure_cost),"cost_per_consultation_mmad":float(exposure_cost/max(consults,1)),"distance_km_network_estimated":float(km_all),"travel_time_hours_network_estimated":float(minutes_all/60),"cumulative_regret_vs_zero_travel_capacity_upper_bound":float(regret),"uncertainty_variance_reduction_gamma_proxy":float(posterior_var_before-post_var),"observed_locations":int(len(set(o['douar_id'] for o in all_observations))),"periods":PERIODS,"budget_cap_mmad":float(exposure_cost),"simulated_observations":all_observations}

def _ci(v):
    a=np.asarray(v,float); n=len(a); mean=float(a.mean()); h=float(t.ppf(.975,n-1)*a.std(ddof=1)/np.sqrt(n)) if n>1 else 0.
    return {"mean":mean,"ci95_low":mean-h,"ci95_high":mean+h,"n":n}

def run_mobile_adaptive_benchmark(replicates=100):
    if not 100<=replicates<=500: raise ValueError("replicates must be between 100 and 500")
    pts,time,dist=_load_mobile_points(); rows=[]
    for split,(first,count) in SPLITS.items():
        for seed in range(first,first+replicates):
            scenario=_scenario(seed,pts)
            for name in METHODS: rows.append({"split":split,**_run_arm(name,seed,pts,time,dist,scenario)})
    raw=pd.DataFrame(rows); val=raw[raw.split.eq("validation")]; primary=val.groupby("strategy").consultations_cumulative.mean()
    adaptive=["adaptive_random","thompson_sampling","ucb","eclaireur_benefit_equity"]
    chosen=max(adaptive,key=lambda s:float(primary[s]))
    test=raw[raw.split.eq("test")].pivot(index="seed",columns="strategy",values="consultations_cumulative")
    comparisons={f"{chosen}_vs_{baseline}":_ci((test[chosen]-test[baseline]).to_numpy()) for baseline in METHODS if baseline!=chosen}
    tm=raw[(raw.split=="test")&raw.strategy.isin(["fixed_nonadaptive","optimized_no_learning","adaptive_random","thompson_sampling","ucb","eclaireur_benefit_equity"])]
    metrics=["consultations_cumulative","unmet_demand_cumulative_simulated","vulnerable_coverage_rate","cost_per_consultation_mmad","distance_km_network_estimated","travel_time_hours_network_estimated","cumulative_regret_vs_zero_travel_capacity_upper_bound","equity_q10_commune_need_coverage","equity_gap_commune_need_coverage","uncertainty_variance_reduction_gamma_proxy"]
    by_seed=raw[raw.split.eq("test")].pivot(index="seed",columns="strategy")
    paired_metrics={}
    for metric in metrics:
        paired_metrics[metric]={f"{strategy}_vs_optimized_no_learning":_ci((by_seed[metric][strategy]-by_seed[metric]["optimized_no_learning"]).to_numpy()) for strategy in METHODS if strategy!="optimized_no_learning"}
    summary={"method":"paired longitudinal simulation; common latent demand trajectory per seed; route service and observations only at visited settlements (source douars or explicitly synthetic residual proxies)","selected_adaptive_on_validation":chosen,"primary_selection_metric":"mean cumulative consultations, adaptive policies only; all secondary equity and regret measures reported","replicates_per_split":replicates,"split_seed_ranges":{k:[v[0],v[0]+replicates-1] for k,v in SPLITS.items()},"strategy_names":list(METHODS),"validation_mean_consultations":{str(k):float(v) for k,v in primary.items()},"test_mean_metrics":tm.groupby("strategy")[metrics].mean().reset_index().to_dict("records"),"test_paired_consultation_differences":comparisons,"test_paired_metric_differences_vs_optimized_no_learning":paired_metrics,"fleet_units":UNITS,"periods":PERIODS,"operating_days_per_period":OPERATING_DAYS_PER_PERIOD,"daily_route_limit_min":MAX_DAILY_ROUTE_MIN,"stop_intervention_minutes":STOP_DURATION_MIN,"consultation_duration_minutes":CONSULTATION_MIN,"budget_global_mmad_assumed":float(UNITS*UNIT_CAPEX_MMAD+UNITS*DAILY_MOBILE_COST_MMAD*OPERATING_DAYS_PER_PERIOD*PERIODS),"demand_data_status":"observed HCP douar geometry/population inputs sampled at up to three source settlements per commune, with flagged synthetic residual proxy where source douars are unavailable; need arrivals, temporal variation, served and unmet counts are synthetic","travel_data_status":"V3 shortest time path; OSM road geometry with estimated speeds/relief and synthetic connectors; distance/time estimated","scenario_assumptions":{"baseline_period_need_rate_per_population":BASE_PERIOD_NEED_RATE,"seasonal_log_amplitude":.10,"local_log_rate_ar1":.65,"local_log_innovation_sd":.35,"rate_multiplier_clipped_log_range":[-1.2,1.2],"gamma_prior_shape_rate":[2,2],"gamma_forgetting_factor":.65,"route_stop_intervention_min":STOP_DURATION_MIN,"consultation_min":CONSULTATION_MIN,"daily_route_limit_min":MAX_DAILY_ROUTE_MIN,"why_temporal_model":"A bounded log-rate AR(1) process creates persistent but changing local arrivals so observations may inform the next wave; it is a disclosed stress-test assumption, not fitted Moroccan surveillance data."},"limitations":["Sampling three real source douars per commune and rescaling weights preserves commune totals but simplifies within-commune geography; two residual proxies remain synthetic and flagged.","Synthetic Poisson arrivals and temporal rates are not measured disease incidence or observed mobile-clinic demand.","Gamma posterior uses a discounted Poisson-rate approximation; serial dynamics are not fully modeled by the posterior.","Greedy routing is heuristic, not an exact multi-vehicle VRP; regret is measured against an optimistic zero-travel capacity upper bound, not the exact VRP optimum.","Flat mobile OPEX from V3 omits fuel/maintenance variation; distance is reported separately.","Budget and fleet are identical across all strategies; the cost assumptions are not validated procurement quotes."]}
    out=ROOT/"results"/"v5"; out.mkdir(parents=True,exist_ok=True)
    raw.to_csv(out/"mobile_adaptive_per_seed.csv",index=False)
    raw[raw.split.eq("validation")].groupby("strategy")[metrics].mean().to_csv(out/"mobile_adaptive_validation.csv")
    (out/"ECLAIREUR_MOBILE_V5_BENCHMARK.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    return summary
