"""End-to-end, explicitly simulated value-of-information field experiment."""
from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from .eclaireur import MobileUnit, plan_mobile_fleet, rank_information_sites
from .multiobjective import solve_robust_multiobjective_mclp

FEATURES = ["population", "ivs_demo", "ipm", "taux_pauvrete_pct"]

def _beta_var(a, b):
    total = a + b
    return a * b / (total * total * (total + 1))

def _route(zones, ids, priority, depot, unit_count, daily_capacity, seed_tag):
    selected = zones[zones.zone_id.astype(str).isin(set(ids))].copy()
    if selected.empty:
        return {"routes": [], "unassigned_stop_ids": list(ids), "status": "no_stops_selected"}
    selected["stop_id"] = selected.zone_id.astype(str)
    selected["latitude"] = selected.lat.astype(float)
    selected["longitude"] = selected.lon.astype(float)
    selected["priority"] = selected.zone_id.map(priority).astype(float)
    selected["service_minutes"] = 15.0
    selected["demand_scenario"] = pd.to_numeric(selected.demande_simulee, errors="coerce") / 365.0
    depot_row = zones.loc[zones.zone_id.astype(str).eq(str(depot))].iloc[0]
    units = [MobileUnit(f"{seed_tag}-{i+1}", float(depot_row.lat), float(depot_row.lon),
                        daily_capacity=float(daily_capacity), speed_kmh=30.0, max_shift_minutes=480.0)
             for i in range(unit_count)]
    return plan_mobile_fleet(selected.rename(columns={"zone_id": "stop_id"}) if "stop_id" not in selected else selected, units)

def _covered_ids(zones, distances, open_sites, threshold):
    d = distances[distances.site_id.astype(str).isin(set(open_sites))]
    return set(d.loc[pd.to_numeric(d.temps_min, errors="coerce") <= threshold, "zone_id"].astype(str))

def _province_gap(zones, weights, covered):
    ratios=[]
    for _, group in zones.groupby("province", sort=True):
        ids=group.zone_id.astype(str)
        denominator=float(weights.loc[ids].sum())
        numerator=float(weights.loc[ids[ids.isin(covered)]].sum())
        ratios.append(numerator / denominator if denominator else 0.0)
    return max(ratios)-min(ratios) if ratios else 0.0

def run_eclaireur_experiment(
    zones: pd.DataFrame, sites: pd.DataFrame, distances: pd.DataFrame, *,
    survey_stops: int = 6, unit_count: int = 2, daily_capacity: float = 500.0,
    budget_lifecycle_mmad: float = 30.0, max_fixed_sites: int = 2,
    threshold_minutes: float = 20.0, annual_opex_rate_assumed: float = 0.08,
    lifecycle_years: int = 5, information_weight: float = 0.55,
    seed: int = 2026, mobile_operating_cost_per_unit_day_mmad_assumed: float = 0.005,
) -> dict:
    """Compare a no-ECLAIREUR fixed plan with an information+care mobile strategy.

    All survey outcomes are generated in memory from a disclosed vulnerability model.
    They are NOT passed into the observed-data updater and are never persisted.
    The classifier is retrained on that simulated survey sample. Investments are
    re-optimized with those predictions, followed by a complementary mobile route.
    This is an algorithmic prototype, not a clinical or field-impact evaluation.
    """
    if not 1 <= survey_stops <= min(20, len(zones)) or not 1 <= unit_count <= 10:
        raise ValueError("survey_stops or unit_count outside supported range")
    if not 0 <= information_weight <= 1:
        raise ValueError("information_weight must be in [0,1]")
    if not np.isfinite(mobile_operating_cost_per_unit_day_mmad_assumed) or mobile_operating_cost_per_unit_day_mmad_assumed < 0:
        raise ValueError("mobile operating cost must be finite and non-negative")
    if any(c not in zones for c in ["zone_id", "province", "population", "demande_simulee", "ivs_demo", "lat", "lon", "ipm", "taux_pauvrete_pct"]):
        raise ValueError("Required commune features are missing")
    z=zones.copy().reset_index(drop=True); z["zone_id"]=z.zone_id.astype(str)
    if not z.data_status.astype(str).str.contains("hypothese|simul|synthet", case=False, regex=True).all():
        raise ValueError("The demand used by this experiment must remain explicitly simulated")
    if not np.isfinite(z[FEATURES + ["demande_simulee", "ivs_demo", "lat", "lon"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)).all():
        raise ValueError("Model/route values contain missing or non-finite data")
    rng=np.random.default_rng(seed)
    vulnerability=np.clip(pd.to_numeric(z.ivs_demo).to_numpy(float),0,1)
    latent_probability=np.clip(0.08 + 0.84*vulnerability,0.05,0.95)
    outcomes=rng.binomial(1,latent_probability).astype(int)
    # Scenario-only latent truth; never written to source tables or returned per zone.
    truth=pd.Series(latent_probability,index=z.zone_id)
    event=pd.Series(outcomes,index=z.zone_id)
    nearest=distances[distances.site_id.isin(sites.loc[sites.statut.eq("existant"),"site_id"])].groupby("zone_id").temps_min.min()
    survey=z[["zone_id","zone_name","province","lat","lon","ivs_demo","population","demande_simulee","ipm","taux_pauvrete_pct"]].copy()
    survey["prior_alpha"]=1.0; survey["prior_beta"]=1.0
    survey["travel_time_min"]=survey.zone_id.map(nearest).fillna(float(threshold_minutes)*3)
    survey["vulnerability"]=vulnerability
    ranked=rank_information_sites(survey.rename(columns={"zone_id":"site_id"}))
    info=ranked.set_index("site_id").expected_variance_reduction
    immediate=(pd.to_numeric(z.set_index("zone_id").demande_simulee, errors="coerce") * truth *
               (1 + pd.Series(survey.set_index("zone_id").travel_time_min).clip(upper=threshold_minutes*2)/threshold_minutes))
    travel=pd.Series(survey.set_index("zone_id").travel_time_min)
    voi=info*(1+pd.Series(vulnerability,index=z.zone_id))/(1+0.02*travel)
    health_eff=immediate/(1+travel/threshold_minutes)
    norm=lambda s: s/(float(s.max()) if float(s.max())>0 else 1.0)
    active_score=information_weight*norm(voi)+ (1-information_weight)*norm(health_eff)
    care_score=norm(health_eff)
    active_top=active_score.sort_values(ascending=False,kind="stable").head(survey_stops).index.tolist()
    care_top=care_score.sort_values(ascending=False,kind="stable").head(survey_stops).index.tolist()
    depot=sites.loc[sites.statut.eq("existant"),"commune"].iloc[0]
    depot_id=z.loc[z.zone_name.eq(depot),"zone_id"].iloc[0]
    active_initial=_route(z,active_top,active_score,depot_id,unit_count,daily_capacity,"ACTIVE")
    care_initial=_route(z,care_top,care_score,depot_id,unit_count,daily_capacity,"CARE")
    active_visited=set(s for r in active_initial.get("routes",[]) for s in r.get("ordered_stop_ids",[]))
    care_visited=set(s for r in care_initial.get("routes",[]) for s in r.get("ordered_stop_ids",[]))
    if not active_visited:
        raise ValueError("The assumed fleet could not reach any survey stop")
    # Independent Beta posterior for the synthetic experiment only.
    prior_var=float(_beta_var(1.0,1.0))
    alpha=pd.Series(1.0,index=z.zone_id); beta=pd.Series(1.0,index=z.zone_id)
    for zone_id in active_visited:
        if event[zone_id] == 1: alpha[zone_id]+=1
        else: beta[zone_id]+=1
    posterior_var=pd.Series(_beta_var(alpha.to_numpy(),beta.to_numpy()),index=z.zone_id)
    posterior_mean=alpha/(alpha+beta)
    # Actual classifier retraining from the simulated collected labels.
    x=z.set_index("zone_id").loc[sorted(active_visited),FEATURES].apply(pd.to_numeric,errors="coerce")
    y=event.loc[sorted(active_visited)].to_numpy()
    if len(np.unique(y)) >= 2:
        learner=make_pipeline(StandardScaler(),LogisticRegression(C=1.0,random_state=seed,max_iter=1000))
        learner.fit(x,y); learner_name="StandardScaler+LogisticRegression"
    else:
        learner=make_pipeline(StandardScaler(),DummyClassifier(strategy="constant",constant=int(y[0])))
        learner.fit(x,y); learner_name="constant_classifier_one_class_sample"
    x_all=z.set_index("zone_id").loc[:,FEATURES].apply(pd.to_numeric,errors="coerce")
    risk_pred=pd.Series(learner.predict_proba(x_all)[:,list(learner.classes_).index(1)] if 1 in learner.classes_ else np.zeros(len(z)),index=z.zone_id)
    risk_pred=risk_pred.clip(0.01,0.99)
    brier_prior=float(np.mean((0.5-truth.to_numpy())**2))
    brier_retrained=float(np.mean((risk_pred.to_numpy()-truth.to_numpy())**2))

    # Fixed infrastructure baseline with actual scenario demand weights.
    adverse=distances.copy(); adverse["temps_min"]=pd.to_numeric(adverse.temps_min)*1.2
    scenarios={"reference_estimated":distances,"adverse_20pct_assumed":adverse}
    portfolio_args=dict(budget_lifecycle_mmad=budget_lifecycle_mmad,max_sites=max_fixed_sites,
        threshold_minutes=threshold_minutes,annual_opex_rate_assumed=annual_opex_rate_assumed,
        horizon_years=lifecycle_years,robust_criterion="worst_case",cost_weight=0.05,equity_weight=0.10)
    baseline_fixed=solve_robust_multiobjective_mclp(z,sites,scenarios,**portfolio_args)
    # Alternating joint heuristic: provisional mobile stops reduce duplicate fixed demand;
    # posterior-trained need weights then drive exact robust fixed-site re-optimization.
    active_z=z.copy()
    scale=(0.5+risk_pred.reindex(active_z.zone_id).to_numpy(float))
    active_z["demande_simulee"]=pd.to_numeric(active_z.demande_simulee).to_numpy(float)*scale
    provisional_mobile=active_visited
    active_z.loc[active_z.zone_id.isin(provisional_mobile),"demande_simulee"] *= 0.35
    active_fixed=solve_robust_multiobjective_mclp(active_z,sites,scenarios,**portfolio_args)

    existing=sites.loc[sites.statut.eq("existant"),"site_id"].tolist()
    baseline_open=existing+baseline_fixed["selected_candidates"]
    active_open=existing+active_fixed["selected_candidates"]
    baseline_covered=_covered_ids(z,distances,baseline_open,threshold_minutes)
    active_fixed_covered=_covered_ids(z,distances,active_open,threshold_minutes)
    # Re-plan care after investments, using risk plus remaining information uncertainty.
    final_priority=(pd.Series(0.65,index=z.zone_id)*risk_pred +
                    0.35*posterior_var/max(float(posterior_var.max()),1e-12))
    residual_ids=[i for i in z.zone_id if i not in active_fixed_covered]
    final_mobile=_route(z,residual_ids,final_priority,depot_id,unit_count,daily_capacity,"REPLAN")
    mobile_visited=set(s for r in final_mobile.get("routes",[]) for s in r.get("ordered_stop_ids",[]))
    daily_demand=pd.Series(pd.to_numeric(z.set_index("zone_id").demande_simulee,errors="coerce")/365.0)
    annual_mobile_days=220
    total_base=float(pd.to_numeric(z.demande_simulee).sum())
    base_demand=pd.Series(pd.to_numeric(z.set_index("zone_id").demande_simulee),dtype=float)
    def score_strategy(fixed, fixed_covered, mobile_stops, fleet_units=0):
        mobile_increment={i:min(float(base_demand[i]),float(daily_demand[i])*annual_mobile_days)
                          for i in mobile_stops if i not in fixed_covered}
        served=sum(float(base_demand[i]) for i in fixed_covered)+sum(mobile_increment.values())
        expected_benefit=sum(float(base_demand[i])*float(truth[i]) for i in fixed_covered)+sum(float(mobile_increment[i])*float(truth[i]) for i in mobile_increment)
        province_rates={}
        for prov,g in z.groupby("province",sort=True):
            ids=g.zone_id.astype(str).tolist(); denom=sum(float(base_demand[i]) for i in ids)
            numerator=sum(float(base_demand[i]) for i in ids if i in fixed_covered)+sum(float(mobile_increment.get(i,0)) for i in ids)
            province_rates[prov]=numerator/denom if denom else 0.0
        mobile_annual_opex = float(fleet_units * annual_mobile_days * mobile_operating_cost_per_unit_day_mmad_assumed)
        mobile_lifecycle_opex = mobile_annual_opex * lifecycle_years
        return {"combined_access_rate_scenario":served/total_base,
                "simulated_expected_health_service_benefit_weight":expected_benefit,
                "province_service_coverage_scenario":province_rates,
                "province_equity_gap_scenario":max(province_rates.values())-min(province_rates.values()),
                "fixed_covered_commune_count":len(fixed_covered),"mobile_stop_count":len(mobile_increment),
                "mobile_stop_ids":sorted(mobile_increment),
                "mobile_annual_service_by_zone":{i:float(v) for i,v in mobile_increment.items()},
                "investment_site_ids":fixed["selected_candidates"],
                "installation_cost_mmad_scenario":fixed["installation_cost_mmad_scenario"],
                "annual_operating_cost_mmad_scenario":fixed["annual_operating_cost_mmad_scenario"],
                "fixed_lifecycle_cost_mmad_scenario":fixed["lifecycle_cost_mmad_scenario"],
                "mobile_annual_operating_cost_mmad_scenario":mobile_annual_opex,
                "mobile_lifecycle_operating_cost_mmad_scenario":mobile_lifecycle_opex,
                "lifecycle_cost_mmad_scenario":fixed["lifecycle_cost_mmad_scenario"] + mobile_lifecycle_opex,
                "mobile_operating_cost_per_unit_day_mmad_assumed":mobile_operating_cost_per_unit_day_mmad_assumed,
                "mobile_units_costed":fleet_units} 
    baseline=score_strategy(baseline_fixed,baseline_covered,set())
    active=score_strategy(active_fixed,active_fixed_covered,mobile_visited,unit_count)
    active["mobile_routes"]=final_mobile.get("routes",[])
    active["unassigned_mobile_stops"]=final_mobile.get("unassigned_stop_ids",[])
    care_immediate=sum(float(base_demand[i])*float(truth[i]) for i in care_visited)
    active_immediate=sum(float(base_demand[i])*float(truth[i]) for i in active_visited)
    voi_by_zone=ranked[["site_id","prior_variance","expected_variance_reduction","voi_score"]].copy()
    voi_by_zone=voi_by_zone.rename(columns={"site_id":"zone_id"})
    return {"status":"simulated_eclaireur_experiment_not_field_evidence",
        "method":"information_plus_immediate_benefit_route_then_simulated_retraining_robust_fixed_reoptimization_and_mobile_replanning",
        "assumptions":{"latent_event_probability":"clip(0.08 + 0.84*ivs_demo, 0.05, 0.95)",
            "survey_prior":"independent Beta(1,1) per commune", "outcomes":"seeded Bernoulli draws generated in memory; never stored as observed",
            "mobile_service_days_per_year_assumed":annual_mobile_days,
            "mobile_operating_cost_per_unit_day_mmad_assumed":mobile_operating_cost_per_unit_day_mmad_assumed,
            "mobile_operating_cost_source":"explicit prototype assumption, not observed budget quote",
            "annual_opex_rate_assumed":annual_opex_rate_assumed,
            "lifecycle_years":lifecycle_years,"existing_site_operating_cost":"unknown and excluded",
            "joint_method":"alternating heuristic: provisional mobile sample reduces duplicate fixed-site weights; exact MILP selects fixed sites; mobile fleet replans on residual coverage"},
        "selection":{"information_weight":information_weight,"survey_stops_requested":survey_stops,
            "active_learning_selected":active_top,"active_learning_visited":sorted(active_visited),
            "care_only_selected":care_top,"care_only_visited":sorted(care_visited),
            "initial_active_routes":active_initial.get("routes",[]),"initial_care_routes":care_initial.get("routes",[]),
            "information_gain_expected_variance_reduction_sum":float(prior_var*len(active_visited)-posterior_var.loc[list(active_visited)].sum()),
            "mean_posterior_variance_all_communes":float(posterior_var.mean()),
            "mean_prior_variance_all_communes":prior_var,
            "initial_active_immediate_benefit_scenario":active_immediate,
            "initial_care_only_immediate_benefit_scenario":care_immediate,
            "per_zone_voi":voi_by_zone.sort_values("voi_score",ascending=False).to_dict(orient="records")},
        "model_update":{"retrained":True,"model":learner_name,"n_simulated_labels":int(len(y)),
            "before_brier_proxy_vs_hidden_scenario_probability":brier_prior,
            "after_brier_proxy_vs_hidden_scenario_probability":brier_retrained,
            "predictive_uncertainty":"not calibrated; Beta posterior variance is reported separately",
            "predictions":pd.DataFrame({"zone_id":z.zone_id,"predicted_scenario_risk":risk_pred.reindex(z.zone_id).to_numpy(),
                "posterior_mean":posterior_mean.reindex(z.zone_id).to_numpy(),
                "posterior_variance":posterior_var.reindex(z.zone_id).to_numpy(),"data_status":"simulated_experiment_only"}).to_dict(orient="records")},
        "investment_reoptimization":{"baseline":baseline_fixed,"after_eclaireur":active_fixed,
            "investment_sites_changed":baseline_fixed["selected_candidates"]!=active_fixed["selected_candidates"]},
        "comparison":{"no_eclaireur_fixed_only":baseline,"eclaireur_mobile_plus_reoptimized_fixed":active,
            "delta_combined_access_rate":active["combined_access_rate_scenario"]-baseline["combined_access_rate_scenario"],
            "delta_simulated_expected_benefit":active["simulated_expected_health_service_benefit_weight"]-baseline["simulated_expected_health_service_benefit_weight"],
            "delta_lifecycle_cost_mmad":active["lifecycle_cost_mmad_scenario"]-baseline["lifecycle_cost_mmad_scenario"],
            "delta_province_equity_gap":active["province_equity_gap_scenario"]-baseline["province_equity_gap_scenario"]},
        "warning":"Every outcome, health benefit and investment objective in this experiment is a simulation based on a disclosed proxy. It does not estimate causal impact or real patient benefit."}

