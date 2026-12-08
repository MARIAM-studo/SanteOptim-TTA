"""Annual, scenario-based planning projections through 2030. All rates are assumptions."""
from __future__ import annotations
import numpy as np
import pandas as pd

SCENARIOS = {
    "reference": {"population_growth": .012, "demand_growth": .018, "capacity_growth": .006, "health_shock": {}},
    "outbreak_2028": {"population_growth": .012, "demand_growth": .018, "capacity_growth": .006, "health_shock": {2028: .20, 2029: .08}},
    "migration_2027": {"population_growth": .025, "demand_growth": .028, "capacity_growth": .006, "health_shock": {2027: .10}},
    "combined_stress": {"population_growth": .020, "demand_growth": .025, "capacity_growth": .003, "health_shock": {2028: .25, 2029: .10}},
}


def project_health_twin(scenario: str = "reference", observed_douars: list[dict] | None = None,
                        annual_budget_mmad: float = 4.0):
    from services.data_loader import load_all
    zones, sites, _, _ = load_all()
    if scenario not in SCENARIOS: raise ValueError(f"Unknown scenario: {scenario}")
    if annual_budget_mmad < 0: raise ValueError("annual budget cannot be negative")
    params=SCENARIOS[scenario]
    # Observations are accepted only as explicit aggregate binary counts. No generated outcomes are presented as real.
    obs_count=0; obs_success=0; observation_statuses=set(); commune_counts={}
    for item in observed_douars or []:
        status=item.get("source_status")
        if status not in {"observed","simulated"}: raise ValueError("Observation must be explicitly marked observed or simulated")
        if not item.get("source"): raise ValueError("Each observation needs a source")
        if status=="observed" and not item.get("observed_on"): raise ValueError("Real observations need observed_on")
        if status=="simulated" and not item.get("scenario_seed"): raise ValueError("Simulated ECLAIREUR rows need a scenario_seed")
        n=int(item.get("n",0)); successes=int(item.get("positive",0))
        if n<0 or successes<0 or successes>n: raise ValueError("Invalid observation counts")
        obs_count+=n; obs_success+=successes
        observation_statuses.add(status)
        if item.get("commune"):
            agg=commune_counts.setdefault(str(item["commune"]),[0,0]); agg[0]+=successes; agg[1]+=n
    base_population=float(zones.population.sum())
    base_capacity=float(sites.capacite_annuelle.sum())
    base_demand=float(zones.demande_simulee.sum())
    # A transparent conjugate prevalence update only if genuine, sourced observations are supplied.
    prevalence=(obs_success+1)/(obs_count+2) if obs_count else .5
    uncertainty=(1.0/(obs_count+2))**.5 if obs_count else .5
    rows=[]; pop=base_population; demand=base_demand; cap=base_capacity; invested=0.0; available_budget=0.0
    candidates=sites[sites.statut.astype(str).str.casefold()=="candidat"].copy()
    zones_by_name=zones.set_index("zone_name")
    candidates["priority_score"]=candidates.commune.map(zones_by_name.ivs_demo).fillna(0)
    # Sourced or synthetic ECLAIREUR samples update commune-level posterior risk;
    # simulated rows remain explicitly scenario-only.
    candidates["local_observed_posterior"]=candidates.commune.map({k:(v[0]+1)/(v[1]+2) for k,v in commune_counts.items()})
    candidates["priority_score"] *= candidates.local_observed_posterior.fillna(prevalence).clip(.05,.95)
    remaining_sites=candidates.sort_values(["priority_score","site_id"],ascending=[False,True]).copy()
    for year in range(2024,2031):
        shock=float(params["health_shock"].get(year,0))
        if year>2024:
            pop*=1+params["population_growth"]
            demand*=1+params["demand_growth"]+shock
            if obs_count: demand*=max(.5,min(1.5,prevalence/.5))
            cap*=1+params["capacity_growth"]
        # Annual greedy reoptimization over remaining candidate sites; lifecycle costs
        # include the explicitly assumed 5-year OPEX fraction.
        available_budget += annual_budget_mmad if year>=2026 else 0.0
        chosen=[]; year_cost=0.0
        while len(remaining_sites):
            candidate=remaining_sites.iloc[0]
            lifecycle=float(candidate.cout_installation_mmad)*(1+.08*5)
            if lifecycle>available_budget: break
            chosen.append(str(candidate.site_id)); year_cost+=lifecycle
            available_budget-=lifecycle; invested+=lifecycle
            cap+=float(candidate.capacite_annuelle)
            remaining_sites=remaining_sites.iloc[1:]
        saturation=demand/max(cap,1.0)
        rows.append({"year":year,"population_projected":pop,"demand_index_projected":demand,
            "capacity_projected":cap,"saturation_ratio":saturation,"investment_mmad_assumed":year_cost,
            "cumulative_investment_mmad_assumed":invested,"health_shock_rate_assumed":shock,
            "prevalence_posterior_mean":prevalence,"prevalence_uncertainty_proxy":uncertainty,
            "eclaireur_observed_count":obs_count,"observation_status":";".join(sorted(observation_statuses)) if observation_statuses else "no_observations_scenario_only",
            "reoptimized_sites_selected_this_year":chosen,"unspent_budget_carried_mmad":available_budget})
    return {"scenario":scenario,"scenario_parameters":params,"years":rows,
        "data_status":"baseline capacity and demand include V2 assumptions; growth, shocks, conversion of budget to capacity and future path are simulated assumptions",
        "observations_applied":obs_count,"observation_source_status":sorted(observation_statuses),
        "reoptimization":"annual deterministic greedy ranking by IVS and local posterior proxy under accumulated lifecycle-budget envelope"}
