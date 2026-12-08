"""Robust multiobjective MCLP with fixed sites and explicit OPEX assumptions."""
from __future__ import annotations
import math
import time
from collections.abc import Mapping
import pandas as pd
import pulp

class PortfolioOptimizationError(ValueError):
    pass

def solve_robust_multiobjective_mclp(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    distances: pd.DataFrame | Mapping[str, pd.DataFrame],
    *,
    budget_lifecycle_mmad: float,
    max_sites: int,
    threshold_minutes: float,
    cost_weight: float = 0.25,
    equity_weight: float = 0.25,
    annual_opex_rate_assumed: float = 0.08,
    horizon_years: int = 5,
    probabilities: Mapping[str, float] | None = None,
    robust_criterion: str = "worst_case",
    include_existing: bool = True,
) -> dict:
    """Maximize coverage minus normalized lifecycle cost and province coverage gap.

    Facility decisions are common across scenarios. Coverage is exact OR coverage,
    not an optional allocation variable. Existing sites stay fixed. Operating costs
    for new candidates are modeled as installation cost * assumed annual rate * years;
    operating costs of incumbent sites are unknown and excluded explicitly.
    """
    required_z = {"zone_id", "province", "demande_simulee"}
    required_s = {"site_id", "statut", "cout_installation_mmad"}
    if missing := required_z - set(zones.columns):
        raise PortfolioOptimizationError(f"Missing zone columns: {sorted(missing)}")
    if missing := required_s - set(sites.columns):
        raise PortfolioOptimizationError(f"Missing site columns: {sorted(missing)}")
    if zones.empty or zones.zone_id.astype(str).duplicated().any() or sites.site_id.astype(str).duplicated().any():
        raise PortfolioOptimizationError("Zones/sites must be nonempty with unique IDs")
    if not math.isfinite(budget_lifecycle_mmad) or budget_lifecycle_mmad < 0:
        raise PortfolioOptimizationError("Lifecycle budget must be finite and non-negative")
    if int(max_sites) != max_sites or max_sites < 0:
        raise PortfolioOptimizationError("max_sites must be a non-negative integer")
    if not math.isfinite(threshold_minutes) or threshold_minutes <= 0:
        raise PortfolioOptimizationError("threshold_minutes must be positive and finite")
    if not 0 <= cost_weight <= 10 or not 0 <= equity_weight <= 10:
        raise PortfolioOptimizationError("Objective weights must be in [0,10]")
    if not 0 <= annual_opex_rate_assumed <= 1 or not 1 <= int(horizon_years) <= 30:
        raise PortfolioOptimizationError("OPEX rate/horizon are outside supported bounds")
    if robust_criterion not in {"worst_case", "expected"}:
        raise PortfolioOptimizationError("robust_criterion must be worst_case or expected")

    z = zones.copy().reset_index(drop=True)
    z["zone_id"] = z.zone_id.astype(str)
    z["demande_simulee"] = pd.to_numeric(z.demande_simulee, errors="coerce")
    if z.demande_simulee.isna().any() or (z.demande_simulee < 0).any():
        raise PortfolioOptimizationError("Demand weights must be known and non-negative")
    total_demand = float(z.demande_simulee.sum())
    if total_demand <= 0:
        raise PortfolioOptimizationError("Total demand weight must be positive")
    s = sites.copy().reset_index(drop=True)
    s["site_id"] = s.site_id.astype(str)
    s["cout_installation_mmad"] = pd.to_numeric(s.cout_installation_mmad, errors="coerce")
    if s.cout_installation_mmad.isna().any() or (s.cout_installation_mmad < 0).any():
        raise PortfolioOptimizationError("Candidate installation costs must be known and non-negative")
    existing = s.loc[s.statut.eq("existant"), "site_id"].tolist() if include_existing else []
    candidates = s.loc[s.statut.eq("candidat"), "site_id"].tolist()
    if max_sites > len(candidates):
        max_sites = len(candidates)
    cost_map = s.set_index("site_id").cout_installation_mmad.astype(float).to_dict()
    life_cost = {j: cost_map[j] * (1 + annual_opex_rate_assumed * horizon_years) for j in candidates}

    raw = dict(distances) if isinstance(distances, Mapping) else {"reference": distances}
    if not raw:
        raise PortfolioOptimizationError("At least one travel scenario is required")
    probs = dict(probabilities or {})
    if probs and set(probs) != set(raw):
        raise PortfolioOptimizationError("Probabilities must exactly match provided scenarios")
    if not probs:
        probs = {key: 1 / len(raw) for key in raw}
    if any(not math.isfinite(float(v)) or float(v) <= 0 for v in probs.values()):
        raise PortfolioOptimizationError("Scenario probabilities must be positive and finite")
    denom_prob = sum(probs.values())
    probs = {key: float(value) / denom_prob for key, value in probs.items()}

    zids = z.zone_id.tolist()
    opened = existing + candidates
    cover = {}
    for scenario, frame in raw.items():
        required_d = {"zone_id", "site_id", "temps_min"}
        if missing := required_d - set(frame.columns):
            raise PortfolioOptimizationError(f"{scenario}: missing travel columns {sorted(missing)}")
        d = frame[["zone_id", "site_id", "temps_min"]].copy()
        d["zone_id"] = d.zone_id.astype(str); d["site_id"] = d.site_id.astype(str)
        d["temps_min"] = pd.to_numeric(d.temps_min, errors="coerce")
        if d.duplicated(["zone_id", "site_id"]).any() or d.temps_min.isna().any() or (d.temps_min < 0).any():
            raise PortfolioOptimizationError(f"{scenario}: duplicate, missing, or negative travel values")
        mat = d.pivot(index="zone_id", columns="site_id", values="temps_min")
        if set(zids) - set(mat.index) or set(opened) - set(mat.columns):
            raise PortfolioOptimizationError(f"{scenario}: incomplete zone-site travel matrix")
        cover[scenario] = {i: [j for j in opened if float(mat.at[i, j]) <= threshold_minutes]
                           for i in zids}

    prob = pulp.LpProblem("Robust_Multiobjective_MCLP", pulp.LpMaximize)
    x = {j: pulp.LpVariable(f"open_{k}", cat="Binary") for k, j in enumerate(candidates)}
    y = {(sc, i): pulp.LpVariable(f"cover_{si}_{ii}", cat="Binary")
         for si, sc in enumerate(raw) for ii, i in enumerate(zids)}
    cost_expr = pulp.lpSum(life_cost[j] * x[j] for j in candidates)
    prob += cost_expr <= budget_lifecycle_mmad, "lifecycle_budget"
    prob += pulp.lpSum(x.values()) <= int(max_sites), "max_new_sites"
    provincial = {str(p): g.zone_id.astype(str).tolist() for p, g in z.groupby("province", sort=True)}
    if len(provincial) < 2:
        raise PortfolioOptimizationError("At least two provinces are required for equity analysis")
    province_weights = {str(r.zone_id): float(r.demande_simulee) for r in z.itertuples()}
    coverage_share, equity_gap = {}, pulp.LpVariable("worst_province_coverage_gap", lowBound=0, upBound=1)
    for si, scenario in enumerate(raw):
        for ii, i in enumerate(zids):
            fixed = any(j in existing for j in cover[scenario][i])
            if fixed:
                prob += y[scenario, i] == 1, f"fixed_coverage_{si}_{ii}"
            else:
                covering = [j for j in cover[scenario][i] if j in candidates]
                prob += y[scenario, i] <= pulp.lpSum(x[j] for j in covering), f"covered_only_if_open_{si}_{ii}"
                for j in covering:
                    prob += y[scenario, i] >= x[j], f"coverage_or_{si}_{ii}_{candidates.index(j)}"
        coverage_share[scenario] = pulp.lpSum(province_weights[i] * y[scenario, i] for i in zids) / total_demand
        ratios = {}
        for province, ids in provincial.items():
            denom = sum(province_weights[i] for i in ids)
            if denom <= 0:
                raise PortfolioOptimizationError(f"Province {province} has zero demand weight")
            ratios[province] = pulp.lpSum(province_weights[i] * y[scenario, i] for i in ids) / denom
        names = list(ratios)
        for a in range(len(names)):
            for b in range(a + 1, len(names)):
                prob += equity_gap >= ratios[names[a]] - ratios[names[b]], f"equity_gap_hi_{si}_{a}_{b}"
                prob += equity_gap >= ratios[names[b]] - ratios[names[a]], f"equity_gap_lo_{si}_{a}_{b}"
    if robust_criterion == "worst_case":
        robust_coverage = pulp.LpVariable("worst_case_coverage", lowBound=0, upBound=1)
        for si, scenario in enumerate(raw):
            prob += robust_coverage <= coverage_share[scenario], f"coverage_worst_{si}"
        coverage_obj = robust_coverage
    else:
        coverage_obj = pulp.lpSum(probs[sc] * coverage_share[sc] for sc in raw)
    cost_scale = max(float(budget_lifecycle_mmad), max(life_cost.values(), default=1.0), 1.0)
    prob += coverage_obj - cost_weight * cost_expr / cost_scale - equity_weight * equity_gap
    started = time.perf_counter(); prob.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=120)); elapsed = time.perf_counter() - started
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise PortfolioOptimizationError(f"Solver did not prove an optimum: {status}")
    selected = [j for j in candidates if (x[j].value() or 0) > 0.5]
    detail, gaps, province_detail = {}, {}, {}
    for scenario in raw:
        ids_covered = [i for i in zids if (y[scenario, i].value() or 0) > 0.5]
        detail[scenario] = ids_covered
        metrics = {}
        for province, ids in provincial.items():
            denom = sum(province_weights[i] for i in ids)
            covered = sum(province_weights[i] for i in ids if i in ids_covered)
            metrics[province] = {"demand_coverage_rate": covered / denom, "demand_weight": denom,
                                 "covered_demand_weight": covered}
        vals = [v["demand_coverage_rate"] for v in metrics.values()]
        gaps[scenario] = max(vals) - min(vals)
        province_detail[scenario] = metrics
    scenario_rates = {sc: sum(province_weights[i] for i in detail[sc]) / total_demand for sc in raw}
    expected_rate = sum(probs[sc] * scenario_rates[sc] for sc in raw)
    robust_rate = min(scenario_rates.values())
    capex = sum(cost_map[j] for j in selected)
    annual_opex = capex * annual_opex_rate_assumed
    lifecycle_cost = capex + annual_opex * horizon_years
    return {"solver_status": status, "runtime_seconds": round(elapsed, 4), "model": "robust_multiobjective_mclp_exact_binary_coverage",
        "robust_criterion": robust_criterion, "scenario_probabilities": probs, "scenario_coverage_rates": scenario_rates,
        "expected_coverage_rate": expected_rate, "worst_case_coverage_rate": robust_rate,
        "province_coverage": province_detail, "province_coverage_gap_by_scenario": gaps,
        "worst_province_coverage_gap": max(gaps.values()), "covered_zone_ids_by_scenario": detail,
        "selected_candidates": selected, "new_sites_p": len(selected), "installation_cost_mmad_scenario": capex,
        "annual_operating_cost_mmad_scenario": annual_opex, "opex_rate_assumed": annual_opex_rate_assumed,
        "lifecycle_cost_mmad_scenario": lifecycle_cost, "lifecycle_horizon_years": horizon_years,
        "existing_site_operating_cost_included": False, "budget_lifecycle_mmad": budget_lifecycle_mmad,
        "budget_remaining_mmad": budget_lifecycle_mmad - lifecycle_cost, "max_new_sites": max_sites,
        "threshold_minutes": threshold_minutes, "cost_weight": cost_weight, "equity_weight": equity_weight,
        "objective_value_normalized": float(pulp.value(prob.objective)),
        "data_status": "scenario_optimization_real_commune_inputs_simulated_demand_cost_and_travel",
        "cost_assumption": "candidate annual operating cost = assumed rate * installation cost; incumbent operating costs are missing and excluded",
        "limitations": "Exact for the supplied binary coverage model and scenarios; no road network, facility capacity, or mobile route constraint."}

