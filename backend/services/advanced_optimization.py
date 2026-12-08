"""Exact p-median and p-center MILPs with fixed incumbent sites and robust scenarios."""
from __future__ import annotations

import itertools
import math
import time
from collections.abc import Mapping
from typing import Literal

import pandas as pd
import pulp


class AdvancedOptimizationError(ValueError):
    """Invalid inputs or infeasible advanced location model."""


RobustCriterion = Literal["expected", "worst_case"]


def _solver():
    if pulp.PULP_CBC_CMD().available():
        return pulp.PULP_CBC_CMD(msg=False, timeLimit=120)
    if pulp.HiGHS().available():
        return pulp.HiGHS(msg=False, timeLimit=120)
    raise AdvancedOptimizationError("Aucun solveur MILP disponible (CBC/HiGHS).")


def _inputs(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    distances: pd.DataFrame | Mapping[str, pd.DataFrame],
    p: int,
    metric: str,
    include_existing: bool,
    scenario_probabilities: Mapping[str, float] | None,
):
    required_z = {"zone_id", "province", "demande_simulee"}
    required_s = {"site_id", "statut"}
    if missing := required_z - set(zones.columns):
        raise AdvancedOptimizationError(f"Colonnes zones manquantes: {sorted(missing)}")
    if missing := required_s - set(sites.columns):
        raise AdvancedOptimizationError(f"Colonnes sites manquantes: {sorted(missing)}")
    if zones.empty or zones.zone_id.astype(str).duplicated().any():
        raise AdvancedOptimizationError("Les zones doivent être non vides et leurs identifiants uniques.")
    if sites.empty or sites.site_id.astype(str).duplicated().any():
        raise AdvancedOptimizationError("Les sites doivent être non vides et leurs identifiants uniques.")
    try:
        p = int(p)
    except (TypeError, ValueError) as exc:
        raise AdvancedOptimizationError("p doit être un entier non négatif.") from exc
    if p < 0 or float(p) != p:
        raise AdvancedOptimizationError("p doit être un entier non négatif.")

    z = zones.copy()
    s = sites.copy()
    z["zone_id"] = z.zone_id.astype(str)
    z["province"] = z.province.fillna("non_renseignee").astype(str)
    z["demande_simulee"] = pd.to_numeric(z.demande_simulee, errors="coerce")
    if z.demande_simulee.isna().any() or (z.demande_simulee < 0).any():
        raise AdvancedOptimizationError("demande_simulee doit être connue et non négative.")
    s["site_id"] = s.site_id.astype(str)
    s["statut"] = s.statut.astype(str)
    existing = s.loc[s.statut.eq("existant"), "site_id"].tolist() if include_existing else []
    candidates = s.loc[s.statut.eq("candidat"), "site_id"].tolist()
    if p > len(candidates):
        raise AdvancedOptimizationError(f"p={p} dépasse les {len(candidates)} sites candidats.")
    if not existing and p == 0:
        raise AdvancedOptimizationError("Aucun site ouvert: inclure les sites existants ou choisir p > 0.")
    open_ids = existing + candidates

    if isinstance(distances, Mapping):
        raw = {str(key): value.copy() for key, value in distances.items()}
    else:
        raw = {"base": distances.copy()}
    if not raw:
        raise AdvancedOptimizationError("Au moins un scénario de distances est requis.")
    probability = dict(scenario_probabilities or {})
    if probability and set(probability) != set(raw):
        raise AdvancedOptimizationError("scenario_probabilities doit contenir exactement les scénarios fournis.")
    if not probability:
        probability = {key: 1 / len(raw) for key in raw}
    if any(not math.isfinite(float(v)) or float(v) <= 0 for v in probability.values()):
        raise AdvancedOptimizationError("Les probabilités de scénario doivent être positives et finies.")
    total = sum(float(v) for v in probability.values())
    probability = {key: float(value) / total for key, value in probability.items()}

    matrices: dict[str, pd.DataFrame] = {}
    zone_ids = z.zone_id.tolist()
    for scenario, frame in raw.items():
        need = {"zone_id", "site_id", metric}
        if missing := need - set(frame.columns):
            raise AdvancedOptimizationError(f"{scenario}: colonnes distance manquantes {sorted(missing)}")
        d = frame[["zone_id", "site_id", metric]].copy()
        d["zone_id"] = d.zone_id.astype(str)
        d["site_id"] = d.site_id.astype(str)
        if d.duplicated(["zone_id", "site_id"]).any():
            raise AdvancedOptimizationError(f"{scenario}: paires zone/site dupliquées.")
        d[metric] = pd.to_numeric(d[metric], errors="coerce")
        if d[metric].isna().any() or (d[metric] < 0).any():
            raise AdvancedOptimizationError(f"{scenario}: distances manquantes, non numériques ou négatives.")
        matrix = d.pivot(index="zone_id", columns="site_id", values=metric)
        missing_pairs = [(i, j) for i in zone_ids for j in open_ids if i not in matrix.index or j not in matrix.columns or pd.isna(matrix.at[i, j])]
        if missing_pairs:
            raise AdvancedOptimizationError(f"{scenario}: {len(missing_pairs)} distances manquent pour les sites considérés.")
        matrices[scenario] = matrix
    return z, s, existing, candidates, matrices, probability


def _weights(zones: pd.DataFrame, weighting: str) -> dict[str, float]:
    weights = zones.set_index("zone_id").demande_simulee.astype(float)
    if weighting == "demand_x_vulnerability":
        if "ivs_demo" not in zones:
            raise AdvancedOptimizationError("ivs_demo requis pour demand_x_vulnerability.")
        vulnerability = pd.to_numeric(zones.set_index("zone_id").ivs_demo, errors="coerce")
        if vulnerability.isna().any() or (vulnerability < 0).any():
            raise AdvancedOptimizationError("ivs_demo doit être connu et non négatif.")
        weights = weights * (1 + vulnerability)
    elif weighting != "demand":
        raise AdvancedOptimizationError("weighting doit être 'demand' ou 'demand_x_vulnerability'.")
    if weights.sum() <= 0:
        raise AdvancedOptimizationError("La somme des poids de demande doit être positive.")
    return weights.to_dict()


def solve_p_median(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    distances: pd.DataFrame | Mapping[str, pd.DataFrame],
    p: int,
    *,
    distance_metric: str = "temps_min",
    include_existing: bool = True,
    weighting: str = "demand",
    robust_criterion: RobustCriterion = "expected",
    scenario_probabilities: Mapping[str, float] | None = None,
    equity_gap_max: float | None = None,
    equity_threshold: float = 45,
) -> dict:
    """Minimize weighted assigned travel; robustness is expected-cost or worst-case scenario cost.

    Existing facilities are mandatory and zero-cost. Exactly ``p`` candidates are opened.
    Equity can constrain the difference between the max/min province weighted mean travel.
    All travel and demand values are labeled as a simulated decision-support result.
    """
    if robust_criterion not in {"expected", "worst_case"}:
        raise AdvancedOptimizationError("robust_criterion must be 'expected' or 'worst_case'.")
    if equity_gap_max is not None and (not math.isfinite(equity_gap_max) or equity_gap_max < 0):
        raise AdvancedOptimizationError("equity_gap_max must be non-negative or None.")
    if not math.isfinite(equity_threshold) or equity_threshold <= 0:
        raise AdvancedOptimizationError("equity_threshold must be positive and finite.")
    z, s, existing, candidates, matrices, probs = _inputs(
        zones, sites, distances, p, distance_metric, include_existing, scenario_probabilities
    )
    weights = _weights(z, weighting)
    zone_ids = z.zone_id.tolist()
    province_zones = {prov: g.zone_id.tolist() for prov, g in z.groupby("province", sort=True)}
    prob = pulp.LpProblem("P_Median_Robust", pulp.LpMinimize)
    x = {j: pulp.LpVariable(f"open_{k}", cat="Binary") for k, j in enumerate(candidates)}
    y = {
        (sc, i, j): pulp.LpVariable(f"assign_{si}_{ii}_{jj}", cat="Binary")
        for si, sc in enumerate(matrices)
        for ii, i in enumerate(zone_ids)
        for jj, j in enumerate(existing + candidates)
    }
    prob += pulp.lpSum(x.values()) == int(p), "exactly_p_new_sites"
    for si, scenario in enumerate(matrices):
        for ii, i in enumerate(zone_ids):
            prob += pulp.lpSum(y[scenario, i, j] for j in existing + candidates) == 1, f"assign_once_{si}_{ii}"
            for jj, j in enumerate(candidates):
                prob += y[scenario, i, j] <= x[j], f"only_if_open_{si}_{ii}_{jj}"

    scenario_cost = {
        sc: pulp.lpSum(weights[i] * float(matrices[sc].at[i, j]) * y[sc, i, j]
                       for i in zone_ids for j in existing + candidates)
        for sc in matrices
    }
    if robust_criterion == "expected":
        prob += pulp.lpSum(probs[sc] * scenario_cost[sc] for sc in matrices)
    else:
        worst = pulp.LpVariable("worst_case_weighted_travel", lowBound=0)
        for si, sc in enumerate(matrices):
            prob += worst >= scenario_cost[sc], f"worst_case_scenario_{si}"
        prob += worst

    equity_expr = {}
    if equity_gap_max is not None:
        for si, sc in enumerate(matrices):
            for pi, (province, ids) in enumerate(province_zones.items()):
                denom = sum(weights[i] for i in ids)
                if denom <= 0:
                    continue
                equity_expr[sc, province] = pulp.lpSum(
                    weights[i] * float(matrices[sc].at[i, j]) * y[sc, i, j]
                    for i in ids for j in existing + candidates
                ) / denom
            provinces = list(province_zones)
            for ai, pa in enumerate(provinces):
                for bi, pb in enumerate(provinces[ai + 1:], start=ai + 1):
                    prob += equity_expr[sc, pa] - equity_expr[sc, pb] <= equity_gap_max, f"equity_hi_{si}_{ai}_{bi}"
                    prob += equity_expr[sc, pb] - equity_expr[sc, pa] <= equity_gap_max, f"equity_lo_{si}_{ai}_{bi}"

    started = time.perf_counter()
    prob.solve(_solver())
    elapsed = time.perf_counter() - started
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise AdvancedOptimizationError(f"P-médiane non résolue à l'optimalité (statut: {status}).")
    selected = [j for j in candidates if (x[j].value() or 0) > 0.5]
    return _result(z, s, existing, selected, matrices, probs, y, weights, distance_metric,
                   "p-median", robust_criterion, float(pulp.value(prob.objective)), elapsed,
                   equity_threshold, equity_gap_max)


def solve_p_center(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    distances: pd.DataFrame | Mapping[str, pd.DataFrame],
    p: int,
    *,
    distance_metric: str = "temps_min",
    include_existing: bool = True,
    robust_criterion: RobustCriterion = "worst_case",
    scenario_probabilities: Mapping[str, float] | None = None,
    equity_gap_max: float | None = None,
    equity_threshold: float = 45,
) -> dict:
    """Minimize max nearest-facility distance; worst-case covers every origin/scenario by default."""
    if robust_criterion not in {"expected", "worst_case"}:
        raise AdvancedOptimizationError("robust_criterion must be 'expected' or 'worst_case'.")
    if equity_gap_max is not None and (not math.isfinite(equity_gap_max) or equity_gap_max < 0):
        raise AdvancedOptimizationError("equity_gap_max must be non-negative or None.")
    if not math.isfinite(equity_threshold) or equity_threshold <= 0:
        raise AdvancedOptimizationError("equity_threshold must be positive and finite.")
    z, s, existing, candidates, matrices, probs = _inputs(
        zones, sites, distances, p, distance_metric, include_existing, scenario_probabilities
    )
    weights = _weights(z, "demand")
    zone_ids = z.zone_id.tolist()
    provinces = {prov: g.zone_id.tolist() for prov, g in z.groupby("province", sort=True)}
    prob = pulp.LpProblem("P_Center_Robust", pulp.LpMinimize)
    x = {j: pulp.LpVariable(f"open_{k}", cat="Binary") for k, j in enumerate(candidates)}
    y = {
        (sc, i, j): pulp.LpVariable(f"assign_{si}_{ii}_{jj}", cat="Binary")
        for si, sc in enumerate(matrices)
        for ii, i in enumerate(zone_ids)
        for jj, j in enumerate(existing + candidates)
    }
    prob += pulp.lpSum(x.values()) == int(p), "exactly_p_new_sites"
    for si, scenario in enumerate(matrices):
        for ii, i in enumerate(zone_ids):
            prob += pulp.lpSum(y[scenario, i, j] for j in existing + candidates) == 1, f"assign_once_{si}_{ii}"
            for jj, j in enumerate(candidates):
                prob += y[scenario, i, j] <= x[j], f"only_if_open_{si}_{ii}_{jj}"

    radius = {sc: pulp.LpVariable(f"radius_{si}", lowBound=0) for si, sc in enumerate(matrices)}
    for si, sc in enumerate(matrices):
        for ii, i in enumerate(zone_ids):
            assigned_distance = pulp.lpSum(
                float(matrices[sc].at[i, j]) * y[sc, i, j] for j in existing + candidates
            )
            prob += radius[sc] >= assigned_distance, f"cover_radius_{si}_{ii}"
    if robust_criterion == "expected":
        prob += pulp.lpSum(probs[sc] * radius[sc] for sc in matrices)
    else:
        worst = pulp.LpVariable("worst_case_radius", lowBound=0)
        for si, sc in enumerate(matrices):
            prob += worst >= radius[sc], f"worst_case_scenario_{si}"
        prob += worst

    if equity_gap_max is not None:
        for si, sc in enumerate(matrices):
            expressions = {}
            for pi, (province, ids) in enumerate(provinces.items()):
                denom = sum(weights[i] for i in ids)
                expressions[province] = pulp.lpSum(
                    weights[i] * float(matrices[sc].at[i, j]) * y[sc, i, j]
                    for i in ids for j in existing + candidates
                ) / denom
            province_names = list(expressions)
            for ai, pa in enumerate(province_names):
                for bi, pb in enumerate(province_names[ai + 1:], start=ai + 1):
                    prob += expressions[pa] - expressions[pb] <= equity_gap_max, f"equity_hi_{si}_{ai}_{bi}"
                    prob += expressions[pb] - expressions[pa] <= equity_gap_max, f"equity_lo_{si}_{ai}_{bi}"

    started = time.perf_counter()
    prob.solve(_solver())
    elapsed = time.perf_counter() - started
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise AdvancedOptimizationError(f"P-centre non résolu à l'optimalité (statut: {status}).")
    selected = [j for j in candidates if (x[j].value() or 0) > 0.5]
    result = _result(z, s, existing, selected, matrices, probs, y, weights, distance_metric,
                     "p-center", robust_criterion, float(pulp.value(prob.objective)), elapsed,
                     equity_threshold, equity_gap_max)
    result["rayon_objectif"] = float(pulp.value(prob.objective))
    return result


def _result(zones, sites, existing, selected, matrices, probabilities, assignments, weights,
            metric, model, criterion, objective, elapsed, equity_threshold, equity_limit):
    opened = existing + selected
    province_by_zone = zones.set_index("zone_id").province.to_dict()
    details = {}
    province_metrics = {}
    scenario_objectives = {}
    for scenario, matrix in matrices.items():
        assigned = {}
        for i in zones.zone_id:
            chosen = max(opened, key=lambda j: (assignments[scenario, i, j].value() or 0))
            assigned[i] = {"site_id": chosen, "travel": float(matrix.at[i, chosen])}
        weighted = sum(weights[i] * assigned[i]["travel"] for i in zones.zone_id)
        scenario_objectives[scenario] = float(max(assigned[i]["travel"] for i in zones.zone_id) if model == "p-center" else weighted)
        per_province = {}
        for province, group in zones.groupby("province", sort=True):
            ids = group.zone_id.tolist()
            denom = sum(weights[i] for i in ids)
            mean = sum(weights[i] * assigned[i]["travel"] for i in ids) / denom if denom else None
            covered = sum(weights[i] for i in ids if assigned[i]["travel"] <= equity_threshold)
            per_province[province] = {
                "weighted_mean_travel": mean,
                "weighted_demand_within_threshold": covered,
                "demand_total": denom,
                "coverage_pct": covered / denom * 100 if denom else None,
                "status": "simulated_based_on_hypothetical_travel_and_demand",
            }
        means = [r["weighted_mean_travel"] for r in per_province.values() if r["weighted_mean_travel"] is not None]
        gap = max(means) - min(means) if means else None
        province_metrics[scenario] = {"provinces": per_province, "mean_travel_gap_minutes": gap,
                                      "equity_limit_minutes": equity_limit,
                                      "equity_constraint_enforced": equity_limit is not None}
        details[scenario] = [{"zone_id": i, "province": province_by_zone[i], "assigned_site": assigned[i]["site_id"],
                              "travel_value": assigned[i]["travel"], "within_equity_threshold": assigned[i]["travel"] <= equity_threshold}
                             for i in zones.zone_id]
    expected = sum(probabilities[sc] * scenario_objectives[sc] for sc in matrices)
    robust = max(scenario_objectives.values())
    site_names = sites.set_index("site_id").site_name.to_dict() if "site_name" in sites else {}
    return {
        "model": model,
        "solver_status": "Optimal",
        "robust_criterion": criterion,
        "objective_value": objective,
        "objective_unit": "weighted_demand_times_travel" if model == "p-median" else "travel_units",
        "distance_metric": metric,
        "runtime_seconds": round(elapsed, 4),
        "new_sites_p": len(selected),
        "existing_sites_fixed": existing,
        "selected_candidates": [{"site_id": j, "site_name": site_names.get(j, "")} for j in selected],
        "scenario_probabilities": dict(probabilities),
        "scenario_objectives": scenario_objectives,
        "expected_scenario_objective": expected,
        "worst_scenario_objective": robust,
        "assignments_by_scenario": details,
        "province_equity_by_scenario": province_metrics,
        "equity_definition": "max minus min province demand-weighted mean assigned travel; threshold coverage also reported per province",
        "provenance": "Résultat simulé à partir des poids de demande et des temps/distances fournis; les sites existants sont fixes, les candidats hypothétiques.",
    }