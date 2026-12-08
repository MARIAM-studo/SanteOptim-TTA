"""Paired, seeded four-arm ECLAIREUR evaluation (synthetic latent outcomes only).

This is a transparent greedy prototype, not a clinical effectiveness study.
All cost figures are explicitly labelled planning assumptions.
"""
from __future__ import annotations
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import t
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "v3"
TOTAL_BUDGET_MMAD = 30.0
YEARS = 5
FIXED_CAPEX_MMAD = 10.0
FIXED_OPEX_RATE = 0.08
MOBILE_CAPEX_MMAD = 0.8
MOBILE_OPEX_PER_UNIT_DAY_MMAD = 0.005
MOBILE_DAYS_PER_YEAR = 220
MOBILE_LIFECYCLE_MMAD = MOBILE_CAPEX_MMAD + MOBILE_OPEX_PER_UNIT_DAY_MMAD * MOBILE_DAYS_PER_YEAR * YEARS


def _sigmoid(x): return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

def _name_key(value):
    value=unicodedata.normalize("NFKD",str(value or ""))
    return "".join(c for c in value if not unicodedata.combining(c)).casefold().replace("'","").replace("’","").replace("-"," ").strip()


def _fit_predict(x_train, y_train, x_test, prior):
    if len(y_train) < 2 or len(np.unique(y_train)) < 2:
        return np.full(len(x_test), float(np.mean(y_train)) if len(y_train) else prior)
    scaler = StandardScaler().fit(x_train)
    model = LogisticRegression(C=0.5, max_iter=300, random_state=0)
    model.fit(scaler.transform(x_train), y_train)
    return model.predict_proba(scaler.transform(x_test))[:, 1]


def _fixed_choice(candidates, demand_weights, risk, access, budget, baseline_coverage):
    """Greedy budgeted coverage approximation; objective is expected unmet need avoided."""
    remaining = candidates.copy()
    covered = baseline_coverage.copy()
    picked = []
    while remaining:
        best, best_gain = None, 0.0
        for row in remaining:
            capex = float(row.cout_installation_mmad)
            life = capex * (1 + FIXED_OPEX_RATE * YEARS)
            if life > budget + 1e-9: continue
            z = access.columns.get_loc(str(row.site_id))
            newly = access.iloc[:, z].to_numpy(dtype=bool) & ~covered
            gain = float(np.sum(demand_weights * risk * newly)) / life
            if gain > best_gain: best, best_gain = row, gain
        if best is None: break
        picked.append(str(best.site_id)); budget -= float(best.cout_installation_mmad) * (1 + FIXED_OPEX_RATE * YEARS)
        z = access.columns.get_loc(str(best.site_id)); covered |= access.iloc[:, z].to_numpy(dtype=bool)
        remaining = [r for r in remaining if r.site_id != best.site_id]
    return picked, budget, covered


def _run_seed(seed, demand, fixed_sites, access, baseline_coverage, mobile_eligible, features, n_units=1, sample_n=6):
    rng = np.random.default_rng(seed)
    # Shared latent field and outcomes for each seed across all four strategies.
    x = features
    spatial_noise = rng.normal(0, 0.45, len(demand))
    latent_p = _sigmoid(-1.15 + 1.6 * x[:, 0] + 0.6 * x[:, 1] + spatial_noise)
    outcomes = rng.binomial(1, latent_p)
    split_rng = np.random.default_rng(seed + 91_337)
    order = split_rng.permutation(len(demand)); n_test = max(1, int(round(.2*len(demand))))
    test_indices = order[:n_test]
    train_pool = order[n_test:]
    weights = demand.population_2024.to_numpy(dtype=float)
    weights = weights / max(weights.sum(), 1)
    prior = _sigmoid(-1.15 + 1.6 * x[:, 0] + 0.6 * x[:, 1])
    # Baseline model trained only on proxies and a common held-out outcome score.
    results=[]
    total_mobile = n_units * MOBILE_LIFECYCLE_MMAD
    for strategy in "ABCD":
        learning = strategy in "CD"
        mobile = strategy != "A"
        budget = TOTAL_BUDGET_MMAD - (total_mobile if mobile else 0.0)
        probabilities = prior.copy()
        beta_variance_after = np.full(len(demand),1.0/12.0,dtype=float)
        selected = np.array([], dtype=int)
        if learning:
            uncertainty = prior * (1-prior)
            # Explicit trade-off: epistemic sampling proxy × health-need proxy.
            leverage = 0.5*x[:,0] + 0.5*x[:,1]
            eligible_pool=train_pool[mobile_eligible[train_pool]]
            if not len(eligible_pool): eligible_pool=train_pool
            if strategy == "C":
                selected = rng.choice(eligible_pool, size=min(sample_n, len(eligible_pool)), replace=False)
            else:
                score = uncertainty * (1 + 2*leverage)
                selected = eligible_pool[np.argsort(score[eligible_pool])[-min(sample_n, len(eligible_pool)):]]
            train_y = outcomes[selected]
            aa=1+train_y; bb=1+(1-train_y)
            beta_variance_after[selected]=aa*bb/(((aa+bb)**2)*(aa+bb+1))
            probabilities = _fit_predict(x[selected], train_y, x, float(prior.mean()))
        candidates = [r for r in fixed_sites.itertuples() if str(r.site_id).startswith("C")]
        # Candidate coverage uses NetworkX-derived shortest-path travel times.
        weighted_risk = probabilities * (0.7 + x[:,0])
        picked, remaining, fixed_coverage = _fixed_choice(candidates, weights, weighted_risk, access, budget, baseline_coverage)
        served_mobile = np.zeros(len(demand), dtype=bool)
        if mobile:
            # Mobile service days target highest expected unmet need, respecting assumed per-unit capacity.
            if learning: served_mobile[selected] = True  # one stop can survey and provide immediate care
            available = mobile_eligible.copy()
            available[selected] = False
            score = weights * weighted_risk * (~fixed_coverage) * available
            if strategy == "B": score = weights * prior * (~fixed_coverage) * available
            remaining_stops=max(0,6*n_units-(len(selected) if learning else 0))
            stops = min(remaining_stops, int(available.sum()))
            picks = np.argsort(np.where(available, score, -1))[-stops:] if stops else np.array([], dtype=int)
            served_mobile[picks] = True
        coverage = float(weights[fixed_coverage | served_mobile].sum())
        benefits = float(np.sum(weights * latent_p * (fixed_coverage | served_mobile)))
        # Common unobserved test set excludes no data for A/B, but excludes identical sampled indices C/D pairwise only.
        # All arms share this held-out set; its labels never enter exploration/model fitting.
        brier = float(np.average((probabilities[test_indices]-outcomes[test_indices])**2,
            weights=weights[test_indices]))
        unc_before = float(1.0/12.0)
        unc_after = float(np.average(beta_variance_after, weights=weights))
        predictive_before=float(np.average(prior*(1-prior),weights=weights))
        predictive_after=float(np.average(probabilities*(1-probabilities),weights=weights))
        covered_flags=(fixed_coverage|served_mobile)
        commune_rates=[]
        for _,idx in demand.groupby("commune").groups.items():
            idx=np.asarray(list(idx),dtype=int); denom=float(weights[idx].sum())
            if denom>0: commune_rates.append(float(weights[idx][covered_flags[idx]].sum()/denom))
        equity = float(np.quantile(commune_rates,.1)) if commune_rates else 0.0
        equity_gap=float(max(commune_rates)-min(commune_rates)) if commune_rates else 0.0
        site_ids = sorted(picked)
        results.append({"seed":int(seed), "strategy":strategy, "fixed_sites":"|".join(site_ids),
            "mobile_units":int(n_units if mobile else 0), "budget_cap_mmad":TOTAL_BUDGET_MMAD,
            "fixed_lifecycle_cost_mmad":float(TOTAL_BUDGET_MMAD-total_mobile-remaining) if mobile else float(TOTAL_BUDGET_MMAD-remaining),
            "mobile_lifecycle_cost_mmad":float(total_mobile if mobile else 0),
            "total_cost_mmad":float((TOTAL_BUDGET_MMAD-total_mobile-remaining if mobile else TOTAL_BUDGET_MMAD-remaining)+(total_mobile if mobile else 0)),
            "unused_budget_mmad":float(remaining), "weighted_coverage":coverage,
            "expected_health_benefit_proxy":benefits, "equity_q10_commune_coverage":equity,"equity_gap_commune_coverage":equity_gap,
            "uncertainty_before":unc_before,"uncertainty_after":unc_after,
            "predictive_dispersion_before":predictive_before,"predictive_dispersion_after":predictive_after,
            "uncertainty_by_commune_before":{str(c):float(np.average(np.full(len(list(idx)),1.0/12.0),weights=weights[np.asarray(list(idx),dtype=int)])) for c,idx in demand.groupby("commune").groups.items()},
            "uncertainty_by_commune_after":{str(c):float(np.average(beta_variance_after[np.asarray(list(idx),dtype=int)],weights=weights[np.asarray(list(idx),dtype=int)])) for c,idx in demand.groupby("commune").groups.items()},
            "brier":brier,
            "sampled_douars":int(len(selected)),
            "eclaireur_observations":[{"douar_id":str(demand.iloc[i].douar_id),"commune":str(demand.iloc[i].commune),
                "n":1,"positive":int(outcomes[i]),"source_status":"simulated","source":"seeded_ECLAIREUR_benchmark",
                "scenario_seed":int(seed)} for i in selected] if strategy=="D" else [],
            "latent_expected_value":benefits})
    return results


def run_four_strategy_benchmark(seeds: int = 100, first_seed: int = 1000, mobile_units: int = 1):
    if not 1 <= seeds <= 500: raise ValueError("seeds must be between 1 and 500")
    if mobile_units not in (1,2): raise ValueError("mobile_units must be 1 or 2")
    from services.geospatial_v3 import DEMAND_FILE, MATRIX_FILE
    from services.data_loader import load_all
    zones, sites, _, _ = load_all()
    demand = pd.read_csv(DEMAND_FILE, encoding="utf-8-sig", dtype={"douar_id":str})
    matrix = pd.read_csv(MATRIX_FILE, encoding="utf-8-sig", dtype={"douar_id":str,"site_id":str})
    zones=zones.copy(); zones["_commune_key"]=zones.zone_name.map(_name_key)
    demand["_commune_key"]=demand.commune.map(_name_key)
    demand = demand.merge(zones[["zone_id","zone_name","population","ivs_demo","taux_pauvrete_pct","_commune_key"]], on="_commune_key", how="left")
    if demand.zone_id.isna().any(): raise ValueError("Douars commune labels failed to join to demand zones")
    candidates=sites[sites.statut.astype(str).str.casefold()=="candidat"].copy()
    candidates["zone_id"]=candidates.commune.map(_name_key).map(dict(zip(zones._commune_key.astype(str),zones.zone_id.astype(str))))
    candidates=candidates.dropna(subset=["zone_id"])
    candidate_ids=candidates.site_id.astype(str).tolist()
    access_long=matrix[matrix.site_id.astype(str).isin(candidate_ids)].pivot(index="douar_id",columns="site_id",values="roundtrip_time_min_network")
    access=access_long.reindex(demand.douar_id.astype(str)).reindex(columns=candidate_ids)
    access=access.fillna(np.inf).le(60.0)
    existing_ids=sites[sites.statut.astype(str).str.casefold()=="existant"].site_id.astype(str).tolist()
    existing_times=matrix[matrix.site_id.astype(str).isin(existing_ids)].pivot(index="douar_id",columns="site_id",values="roundtrip_time_min_network")
    baseline_coverage=existing_times.reindex(demand.douar_id.astype(str)).le(60.0).fillna(False).any(axis=1).to_numpy(dtype=bool)
    # A service stop is eligible only if an estimated out-and-back trip fits an eight-hour day.
    depot_id=existing_ids[0] if existing_ids else None
    depot_times=matrix[matrix.site_id.astype(str)==depot_id].set_index("douar_id").roundtrip_time_min_network if depot_id else pd.Series(dtype=float)
    mobile_eligible=depot_times.reindex(demand.douar_id.astype(str)).le(480).fillna(False).to_numpy(dtype=bool).copy()
    mobile_eligible &= demand.demand_entity_type.eq("source_douar").to_numpy(dtype=bool)
    # Inputs combine real HCP population and synthetic demand propensity proxies.
    ivs=demand.ivs_demo.to_numpy(float); ivs=(ivs-np.nanmean(ivs))/(np.nanstd(ivs)+1e-9)
    poverty=demand.taux_pauvrete_pct.to_numpy(float); poverty=(poverty-np.nanmean(poverty))/(np.nanstd(poverty)+1e-9)
    features=np.column_stack([_sigmoid(ivs),_sigmoid(poverty)])
    records=[]
    for seed in range(first_seed,first_seed+seeds): records.extend(_run_seed(seed,demand,candidates,access,baseline_coverage,mobile_eligible,features,mobile_units))
    raw=pd.DataFrame(records)
    # Decision value is assessed on latent expected health-benefit proxy, with regret vs the best observed arm per paired seed.
    oracle=raw.groupby("seed").latent_expected_value.max()
    raw["decision_regret"] = raw.apply(lambda r: float(oracle.loc[r.seed]-r.latent_expected_value),axis=1)
    pivot=raw.pivot(index="seed",columns="strategy",values="latent_expected_value")
    def paired_summary(values):
        vals=pd.Series(values,dtype=float); mean=float(vals.mean()); sd=float(vals.std(ddof=1)) if len(vals)>1 else 0.0
        half=float(t.ppf(.975,len(vals)-1)*sd/math.sqrt(len(vals))) if len(vals)>1 else 0.0
        return {"mean":mean,"std":sd,"ci95_low":mean-half,"ci95_high":mean+half}
    decision_values={"random_vs_no_learning":paired_summary(pivot.C-pivot.B),
        "active_vs_random":paired_summary(pivot.D-pivot.C),"active_vs_no_learning":paired_summary(pivot.D-pivot.B)}
    raw["decision_voi_vs_random"] = raw.apply(lambda r: float(pivot.loc[r.seed,"D"]-pivot.loc[r.seed,"C"]),axis=1)
    raw["decision_voi_vs_no_learning"] = raw.apply(lambda r: float(pivot.loc[r.seed,"D"]-pivot.loc[r.seed,"B"]),axis=1)
    selected_by_seed={}
    for seed,g in raw.groupby("seed"):
        chosen={r.strategy:set(filter(None,str(r.fixed_sites).split("|"))) for r in g.itertuples()}
        for arm in "ABCD": selected_by_seed[(seed,arm)]=len(chosen[arm]^chosen["B"])
    raw["fixed_site_changes_vs_reference_arm"]=[selected_by_seed[(int(r.seed),str(r.strategy))] for r in raw.itertuples()]
    OUT.mkdir(parents=True,exist_ok=True); raw.to_csv(OUT/"eclaireur_4_strategies_per_seed.csv",index=False)
    metrics=["weighted_coverage","total_cost_mmad","equity_q10_commune_coverage","equity_gap_commune_coverage","uncertainty_before","uncertainty_after","predictive_dispersion_before","predictive_dispersion_after","brier","decision_regret","decision_voi_vs_random","decision_voi_vs_no_learning","fixed_site_changes_vs_reference_arm"]
    area_uncertainty={}
    for arm,g in raw.groupby("strategy"):
        before={}; after={}
        for column,out in (("uncertainty_by_commune_before",before),("uncertainty_by_commune_after",after)):
            combined={}
            for item in g[column]:
                for commune,value in item.items(): combined.setdefault(commune,[]).append(float(value))
            out.update({commune:float(np.mean(vals)) for commune,vals in combined.items()})
        area_uncertainty[arm]={"before":before,"after":after}
    example_observations=raw[(raw.seed==first_seed+seeds-1)&(raw.strategy=="D")].iloc[0].eclaireur_observations
    summary={"method":"paired seeded comparison; identical simulated latent probabilities and Bernoulli outcomes per seed; greedy budgeted coverage heuristic",
        "data_status":"HCP populations real; covariates partly proxies; outcomes, latent risk, speeds, mobile costs and service are simulated/assumed",
        "budget_global_mmad":TOTAL_BUDGET_MMAD,"horizon_years":YEARS,"mobile_units":mobile_units,
        "fixed_capex_mmad_per_candidate":FIXED_CAPEX_MMAD,"fixed_opex_annual_rate_assumed":FIXED_OPEX_RATE,
        "mobile_lifecycle_cost_mmad_per_unit":MOBILE_LIFECYCLE_MMAD,"seeds":seeds,"paired":True,
        "arms":{"A":"fixed only","B":"fixed + mobile, no learning","C":"fixed + mobile, random information sampling and learning","D":"fixed + mobile, active learning"},
        "summary":{s:{m:{"mean":float(g[m].mean()),"std":float(g[m].std(ddof=1)) if len(g)>1 else 0.0,
            "ci95_low":float(g[m].mean()-t.ppf(.975,len(g)-1)*g[m].std(ddof=1)/math.sqrt(len(g))) if len(g)>1 else float(g[m].mean()),
            "ci95_high":float(g[m].mean()+t.ppf(.975,len(g)-1)*g[m].std(ddof=1)/math.sqrt(len(g))) if len(g)>1 else float(g[m].mean())} for m in metrics} for s,g in raw.groupby("strategy")},
        "area_uncertainty":area_uncertainty,
        "decision_value_of_information":decision_values,
        "eclaireur_observations_for_twin":{"status":"synthetic_only_example_seed_not_field_observation","seed":first_seed+seeds-1,"rows":example_observations},
        "per_seed_csv":"results/v3/eclaireur_4_strategies_per_seed.csv","limitations":["No clinical outcomes available: all latent outcomes are synthetic.","Coverage is an opportunity proxy; not observed service utilization.","Decision regret is relative to the best arm in this simulation, not an oracle with complete data.","The location model is logistic and trained only on a small simulated sample; Brier may worsen.","Greedy site selection and grouped mobile service are a simplified joint budget heuristic; fleet routes are optimized separately by a nearest-next heuristic."]}
    (OUT/"eclaireur_4_strategies_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    return summary
