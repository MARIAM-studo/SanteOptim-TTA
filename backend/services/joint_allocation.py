"""Exact small-instance joint allocation of fixed sites and mobile route plans.

This model selects fixed candidate facilities and precomputed feasible mobile
route packages under one lifecycle budget. Route geometry/scheduling is the
responsibility of the routing service. Each selected route is already a
vehicle/day plan with an explicit stop set, travel+consultation duration and
annual consultation capacity. The MILP allocates demand once across all service
channels, so fixed and mobile service cannot double count the same demand.

The current project supplies scenario costs, demand and travel times. The result
is therefore a scenario comparison, not a forecast of observed consultations.
Incumbent operating costs are excluded because they are not available.
"""
from __future__ import annotations

import math
import time
from collections.abc import Iterable, Mapping

import pandas as pd
import pulp


class JointAllocationError(ValueError):
    """Invalid inputs or infeasible joint allocation model."""


STRATEGIES = {"fixed_only", "mobile_only", "mixed"}


def _solver(time_limit_seconds: float):
    if pulp.PULP_CBC_CMD().available():
        return pulp.PULP_CBC_CMD(msg=False, timeLimit=time_limit_seconds)
    if pulp.HiGHS().available():
        return pulp.HiGHS(msg=False, timeLimit=time_limit_seconds)
    raise JointAllocationError("Aucun solveur MILP disponible (CBC ou HiGHS).")


def _number(frame: pd.DataFrame, column: str, label: str, *, lower: float = 0.0) -> pd.Series:
    values = pd.to_numeric(frame[column], errors="coerce")
    if values.isna().any() or not values.map(math.isfinite).all() or (values < lower).any():
        raise JointAllocationError(f"{label} doit être connu, fini et >= {lower}.")
    return values.astype(float)


def _validate_inputs(zones, sites, distances, vehicles, mobile_routes, *, horizon_years,
                     budget_lifecycle_mmad, threshold_minutes, strategy, max_shift_minutes,
                     site_opex_rate_assumed, equity_gap_max, equity_weight,
                     vulnerability_weight, max_facilities, max_routes, time_limit_seconds):
    if strategy not in STRATEGIES:
        raise JointAllocationError(f"strategy doit être dans {sorted(STRATEGIES)}.")
    if int(horizon_years) != horizon_years or not 1 <= int(horizon_years) <= 30:
        raise JointAllocationError("horizon_years doit être un entier entre 1 et 30.")
    if not math.isfinite(float(budget_lifecycle_mmad)) or budget_lifecycle_mmad < 0:
        raise JointAllocationError("Le budget global doit être fini et positif ou nul.")
    if not math.isfinite(float(threshold_minutes)) or threshold_minutes <= 0:
        raise JointAllocationError("threshold_minutes doit être strictement positif.")
    if not math.isfinite(max_shift_minutes) or not 1 <= max_shift_minutes <= 1440:
        raise JointAllocationError("max_shift_minutes doit être dans [1,1440].")
    if not 0 <= site_opex_rate_assumed <= 1:
        raise JointAllocationError("site_opex_rate_assumed doit être compris entre 0 et 1.")
    if equity_gap_max is not None and (not math.isfinite(float(equity_gap_max)) or not 0 <= equity_gap_max <= 1):
        raise JointAllocationError("equity_gap_max doit être compris entre 0 et 1 ou null.")
    if not 0 <= equity_weight <= 1 or not 0 <= vulnerability_weight <= 2:
        raise JointAllocationError("equity_weight doit être dans [0,1], vulnerability_weight dans [0,2].")
    if int(max_facilities) != max_facilities or max_facilities < 0:
        raise JointAllocationError("max_facilities doit être un entier positif ou nul.")
    if max_routes is not None and (int(max_routes) != max_routes or max_routes < 0):
        raise JointAllocationError("max_routes doit être un entier positif ou nul ou null.")
    if not math.isfinite(time_limit_seconds) or time_limit_seconds <= 0:
        raise JointAllocationError("time_limit_seconds doit être strictement positif.")

    required_z = {"zone_id", "province", "demande_simulee"}
    required_s = {"site_id", "statut", "capacite_annuelle", "cout_installation_mmad"}
    required_d = {"zone_id", "site_id", "temps_min"}
    required_v = {"vehicle_id", "capex_mmad", "annual_opex_mmad"}
    required_r = {"route_id", "vehicle_id", "zone_ids", "annual_route_cost_mmad",
                  "annual_consultation_capacity", "duration_minutes"}
    for name, frame, required in (("zones", zones, required_z), ("sites", sites, required_s),
                                   ("distances", distances, required_d), ("vehicles", vehicles, required_v),
                                   ("mobile_routes", mobile_routes, required_r)):
        if not isinstance(frame, pd.DataFrame):
            raise JointAllocationError(f"{name} doit être un DataFrame pandas.")
        if missing := required - set(frame.columns):
            raise JointAllocationError(f"Colonnes {name} manquantes: {sorted(missing)}")
    if zones.empty or sites.empty or zones.zone_id.astype(str).duplicated().any() or sites.site_id.astype(str).duplicated().any():
        raise JointAllocationError("Les zones et sites doivent être non vides et avoir des identifiants uniques.")
    z = zones.copy().reset_index(drop=True)
    s = sites.copy().reset_index(drop=True)
    d = distances[["zone_id", "site_id", "temps_min"]].copy()
    v = vehicles.copy().reset_index(drop=True)
    routes = mobile_routes.copy().reset_index(drop=True)
    z["zone_id"] = z.zone_id.astype(str)
    z["province"] = z.province.fillna("non_renseignee").astype(str)
    s["site_id"] = s.site_id.astype(str)
    s["statut"] = s.statut.astype(str)
    v["vehicle_id"] = v.vehicle_id.astype(str)
    routes["route_id"] = routes.route_id.astype(str)
    routes["vehicle_id"] = routes.vehicle_id.astype(str)
    if v.vehicle_id.duplicated().any() or routes.route_id.duplicated().any():
        raise JointAllocationError("Identifiants véhicule et tournée doivent être uniques.")
    if not set(s.statut).issubset({"existant", "candidat"}):
        raise JointAllocationError("statut des sites doit être existant ou candidat.")
    z["demande_simulee"] = _number(z, "demande_simulee", "demande_simulee")
    if "ivs_demo" in z:
        z["ivs_demo"] = _number(z, "ivs_demo", "ivs_demo")
    else:
        z["ivs_demo"] = 0.0
    if (z.ivs_demo > 1).any():
        raise JointAllocationError("ivs_demo doit être une proportion comprise entre 0 et 1.")
    if z.demande_simulee.sum() <= 0:
        raise JointAllocationError("La demande totale doit être strictement positive.")
    for col, label in (("capacite_annuelle", "capacite_annuelle"),
                       ("cout_installation_mmad", "cout_installation_mmad")):
        s[col] = _number(s, col, label)
    if "annual_opex_mmad" in s:
        s["annual_opex_mmad"] = _number(s, "annual_opex_mmad", "annual_opex_mmad")
    else:
        s["annual_opex_mmad"] = s.cout_installation_mmad * float(site_opex_rate_assumed)
    for col in ("capex_mmad", "annual_opex_mmad"):
        v[col] = _number(v, col, col)
    for col in ("annual_route_cost_mmad", "annual_consultation_capacity", "duration_minutes"):
        routes[col] = _number(routes, col, col)
    if (routes.duration_minutes > max_shift_minutes + 1e-8).any():
        invalid = routes.loc[routes.duration_minutes > max_shift_minutes + 1e-8, "route_id"].tolist()
        raise JointAllocationError(f"Tournées dépassant max_shift_minutes={max_shift_minutes}: {invalid}")
    if set(routes.vehicle_id) - set(v.vehicle_id):
        raise JointAllocationError("Au moins une tournée référence un véhicule inconnu.")

    d["zone_id"] = d.zone_id.astype(str); d["site_id"] = d.site_id.astype(str)
    d["temps_min"] = _number(d, "temps_min", "temps_min")
    if d.duplicated(["zone_id", "site_id"]).any():
        raise JointAllocationError("Paires zone/site dupliquées dans distances.")
    zids, sids = set(z.zone_id), set(s.site_id)
    if set(d.zone_id) != zids or set(d.site_id) - sids:
        raise JointAllocationError("La matrice distances contient des zones/sites hors référentiel.")
    dmat = d.pivot(index="zone_id", columns="site_id", values="temps_min")
    if set(dmat.index) != zids or set(sids) - set(dmat.columns):
        raise JointAllocationError("Matrice distances incomplète pour les zones ou sites.")
    for row in routes.itertuples():
        if not isinstance(row.zone_ids, (list, tuple, set)):
            raise JointAllocationError(f"zone_ids doit être une liste de zone_id (route {row.route_id}).")
        ids = [str(i) for i in row.zone_ids]
        if not ids or len(ids) != len(set(ids)) or set(ids) - zids:
            raise JointAllocationError(f"Arrêts invalides ou dupliqués dans la route {row.route_id}.")
        routes.at[row.Index, "zone_ids"] = ids
    existing = s.loc[s.statut.eq("existant"), "site_id"].tolist()
    candidates = s.loc[s.statut.eq("candidat"), "site_id"].tolist()
    if max_facilities > len(candidates):
        max_facilities = len(candidates)
    return z, s, dmat, v, routes, existing, candidates, int(max_facilities)


def solve_joint_allocation(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    distances: pd.DataFrame,
    vehicles: pd.DataFrame,
    mobile_routes: pd.DataFrame,
    budget_lifecycle_mmad: float,
    *,
    strategy: str = "mixed",
    horizon_years: int = 5,
    threshold_minutes: float = 30.0,
    max_facilities: int = 10,
    max_routes: int | None = None,
    max_shift_minutes: float = 480.0,
    site_opex_rate_assumed: float = 0.08,
    equity_gap_max: float | None = None,
    equity_weight: float = 0.0,
    vulnerability_weight: float = 0.5,
    time_limit_seconds: float = 60.0,
) -> dict:
    """Optimize an annual service plan under one lifecycle budget.

    ``mobile_routes`` contains route packages generated and feasibility-checked
    by a VRP/scheduling component. The MILP picks at most one package per vehicle
    and allocates annual demand among facilities and routes without overlap.
    Candidate facility lifecycle cost = CAPEX + annual OPEX * horizon. Vehicle
    lifecycle cost = CAPEX once + annual OPEX * horizon + annual route OPEX *
    horizon. Existing facilities are mandatory, zero incremental cost because
    their operating costs are unknown. Fixed and mobile capacities are annual.
    """
    started = time.perf_counter()
    z, s, dmat, v, routes, existing, candidates, max_facilities = _validate_inputs(
        zones, sites, distances, vehicles, mobile_routes,
        horizon_years=horizon_years, budget_lifecycle_mmad=budget_lifecycle_mmad,
        threshold_minutes=threshold_minutes, strategy=strategy, max_shift_minutes=max_shift_minutes,
        site_opex_rate_assumed=site_opex_rate_assumed, equity_gap_max=equity_gap_max,
        equity_weight=equity_weight, vulnerability_weight=vulnerability_weight,
        max_facilities=max_facilities, max_routes=max_routes,
        time_limit_seconds=time_limit_seconds,
    )
    site_ids = s.site_id.tolist(); zone_ids = z.zone_id.tolist()
    fixed_allowed = strategy in {"fixed_only", "mixed"}
    mobile_allowed = strategy in {"mobile_only", "mixed"}
    if not mobile_allowed:
        routes = routes.iloc[0:0].copy()
    if not fixed_allowed:
        candidates = []
    if max_routes is not None and mobile_allowed:
        # Keep the model exact with an explicit route-count upper bound.
        max_routes = int(max_routes)
    elif mobile_allowed:
        max_routes = len(routes)

    route_ids = routes.route_id.tolist()
    vehicle_ids = v.vehicle_id.tolist()
    route_zones = {r.route_id: list(r.zone_ids) for r in routes.itertuples()}
    route_vehicle = routes.set_index("route_id").vehicle_id.to_dict() if route_ids else {}
    site_rows = s.set_index("site_id")
    vehicle_rows = v.set_index("vehicle_id")
    route_rows = routes.set_index("route_id") if route_ids else pd.DataFrame()
    demand = z.set_index("zone_id").demande_simulee.to_dict()
    ivs = z.set_index("zone_id").ivs_demo.to_dict()
    province = z.set_index("zone_id").province.to_dict()
    weighted_demand = {i: float(demand[i]) * (1 + float(vulnerability_weight) * float(ivs[i])) for i in zone_ids}
    total_weight = sum(weighted_demand.values())

    problem = pulp.LpProblem("Joint_Fixed_Mobile_Allocation", pulp.LpMaximize)
    x = {j: pulp.LpVariable(f"open_facility_{k}", cat="Binary") for k, j in enumerate(candidates)}
    active_vehicle = {u: pulp.LpVariable(f"active_vehicle_{k}", cat="Binary") for k, u in enumerate(vehicle_ids)}
    route_on = {r: pulp.LpVariable(f"select_route_{k}", cat="Binary") for k, r in enumerate(route_ids)}
    fixed_service = {(i, j): pulp.LpVariable(f"fixed_service_{ii}_{jj}", lowBound=0)
                     for ii, i in enumerate(zone_ids) for jj, j in enumerate(existing + candidates)
                     if float(dmat.at[i, j]) <= threshold_minutes}
    mobile_service = {(i, r): pulp.LpVariable(f"mobile_service_{ii}_{rr}", lowBound=0)
                      for rr, r in enumerate(route_ids) for ii, i in enumerate(route_zones[r])}

    # Annual OPEX is capitalized over the planning horizon. Incumbents are free
    # only in the incremental budget, and their capacity remains explicit.
    site_lifecycle = {j: float(site_rows.at[j, "cout_installation_mmad"])
                      + float(site_rows.at[j, "annual_opex_mmad"]) * int(horizon_years)
                      for j in candidates}
    vehicle_lifecycle = {u: float(vehicle_rows.at[u, "capex_mmad"])
                         + float(vehicle_rows.at[u, "annual_opex_mmad"]) * int(horizon_years)
                         for u in vehicle_ids}
    route_lifecycle = {r: float(route_rows.at[r, "annual_route_cost_mmad"]) * int(horizon_years)
                       for r in route_ids}
    total_cost = (pulp.lpSum(site_lifecycle[j] * x[j] for j in candidates)
                  + pulp.lpSum(vehicle_lifecycle[u] * active_vehicle[u] for u in vehicle_ids)
                  + pulp.lpSum(route_lifecycle[r] * route_on[r] for r in route_ids))
    problem += total_cost <= float(budget_lifecycle_mmad), "global_lifecycle_budget"
    problem += pulp.lpSum(x.values()) <= int(max_facilities), "facility_limit"
    if max_routes is not None:
        problem += pulp.lpSum(route_on.values()) <= int(max_routes), "route_limit"
    for u in vehicle_ids:
        choices = [r for r in route_ids if route_vehicle[r] == u]
        problem += pulp.lpSum(route_on[r] for r in choices) <= active_vehicle[u], f"one_route_per_vehicle_{vehicle_ids.index(u)}"
        if choices:
            problem += active_vehicle[u] <= pulp.lpSum(route_on[r] for r in choices), f"vehicle_used_only_if_route_{vehicle_ids.index(u)}"
        else:
            problem += active_vehicle[u] == 0, f"vehicle_without_route_{vehicle_ids.index(u)}"

    # A facility can serve a zone only if it is open (incumbents are mandatory).
    for (i, j), amount in fixed_service.items():
        if j in candidates:
            problem += amount <= float(demand[i]) * x[j], f"fixed_open_{zone_ids.index(i)}_{site_ids.index(j)}"
    # Route packages are pre-validated schedules. A selected route may serve only
    # its stops and its annual capacity includes its consultation durations.
    for (i, r), amount in mobile_service.items():
        problem += amount <= float(demand[i]) * route_on[r], f"mobile_route_stop_{zone_ids.index(i)}_{route_ids.index(r)}"
    for r in route_ids:
        problem += pulp.lpSum(mobile_service[i, r] for i in route_zones[r]) <= float(route_rows.at[r, "annual_consultation_capacity"]) * route_on[r], f"mobile_capacity_{route_ids.index(r)}"
    # Fixed-site capacity applies to annual allocations, including incumbents.
    for j in existing + candidates:
        use = [amount for (i, jj), amount in fixed_service.items() if jj == j]
        opened = 1 if j in existing else x[j]
        problem += pulp.lpSum(use) <= float(site_rows.at[j, "capacite_annuelle"]) * opened, f"facility_capacity_{site_ids.index(j)}"
    # No double counting: across all fixed sites and all mobile routes, a zone's
    # total annual served consultations cannot exceed its demand.
    for i in zone_ids:
        fixed = [amount for (ii, _), amount in fixed_service.items() if ii == i]
        mobile = [amount for (ii, _), amount in mobile_service.items() if ii == i]
        problem += pulp.lpSum(fixed + mobile) <= float(demand[i]), f"zone_demand_once_{zone_ids.index(i)}"

    served = {
        i: (pulp.lpSum(amount for (ii, _), amount in fixed_service.items() if ii == i)
            + pulp.lpSum(amount for (ii, _), amount in mobile_service.items() if ii == i))
        for i in zone_ids
    }
    weighted_served = pulp.lpSum(weighted_demand[i] * served[i] / max(float(demand[i]), 1e-12) for i in zone_ids)
    # Equalize province-level service rates. A weighted sum allows an explicit
    # trade-off; an optional hard upper bound can be used for strict equity.
    provinces = sorted(set(province.values()))
    if len(provinces) < 2 and (equity_gap_max is not None or equity_weight > 0):
        raise JointAllocationError("L'équité interprovinciale demande au moins deux provinces.")
    gaps = []
    for a in range(len(provinces)):
        for b in range(a + 1, len(provinces)):
            pa, pb = provinces[a], provinces[b]
            da = sum(float(demand[i]) for i in zone_ids if province[i] == pa)
            db = sum(float(demand[i]) for i in zone_ids if province[i] == pb)
            rate_a = pulp.lpSum(served[i] for i in zone_ids if province[i] == pa) / da
            rate_b = pulp.lpSum(served[i] for i in zone_ids if province[i] == pb) / db
            gap = pulp.LpVariable(f"equity_gap_{a}_{b}", lowBound=0, upBound=1)
            problem += gap >= rate_a - rate_b, f"equity_gap_positive_{a}_{b}"
            problem += gap >= rate_b - rate_a, f"equity_gap_negative_{a}_{b}"
            if equity_gap_max is not None:
                problem += gap <= float(equity_gap_max), f"equity_gap_limit_{a}_{b}"
            gaps.append(gap)
    cost_scale = max(float(budget_lifecycle_mmad), 1.0)
    equity_penalty = pulp.lpSum(gaps) / max(len(gaps), 1)
    problem += weighted_served / total_weight - float(equity_weight) * equity_penalty - 1e-7 * total_cost / cost_scale

    problem.solve(_solver(time_limit_seconds))
    status = pulp.LpStatus[problem.status]
    if status != "Optimal":
        raise JointAllocationError(f"Le solveur n'a pas prouvé l'optimalité (statut : {status}).")
    selected_sites = [j for j in candidates if (x[j].value() or 0) > 0.5]
    selected_routes = [r for r in route_ids if (route_on[r].value() or 0) > 0.5]
    active_vehicles = [u for u in vehicle_ids if (active_vehicle[u].value() or 0) > 0.5]
    zone_rows = []
    province_cov = {}
    total_served = 0.0
    total_mobile = 0.0
    total_fixed = 0.0
    for i in zone_ids:
        sf = sum(float(amount.value() or 0.0) for (ii, _), amount in fixed_service.items() if ii == i)
        sm = sum(float(amount.value() or 0.0) for (ii, _), amount in mobile_service.items() if ii == i)
        st = sf + sm
        total_fixed += sf; total_mobile += sm; total_served += st
        zone_rows.append({"zone_id": i, "province": province[i], "demand_annual_simulated": float(demand[i]),
                          "fixed_service_annual": round(sf, 3), "mobile_service_annual": round(sm, 3),
                          "total_service_annual": round(st, 3), "unmet_demand_annual": round(max(float(demand[i]) - st, 0.0), 3),
                          "double_counted": st > float(demand[i]) + 1e-6})
    for p in provinces:
        ids = [i for i in zone_ids if province[i] == p]
        den = sum(float(demand[i]) for i in ids)
        serv = sum(r["total_service_annual"] for r in zone_rows if r["province"] == p)
        province_cov[p] = {"demand_annual": den, "served_annual": round(serv, 3), "coverage_rate": serv / den if den else None}
    rates = [m["coverage_rate"] for m in province_cov.values() if m["coverage_rate"] is not None]
    equity_gap = max(rates) - min(rates) if len(rates) >= 2 else None
    cost_site = sum(site_lifecycle[j] for j in selected_sites)
    cost_vehicle = sum(vehicle_lifecycle[u] for u in active_vehicles)
    cost_route = sum(route_lifecycle[r] for r in selected_routes)
    total_lifecycle_cost = cost_site + cost_vehicle + cost_route
    result = {
        "solver_status": status,
        "model": "joint_fixed_mobile_allocation_milp_annual_service_with_lifecycle_budget",
        "strategy": strategy,
        "runtime_seconds": round(time.perf_counter() - started, 4),
        "horizon_years": int(horizon_years),
        "max_shift_minutes": float(max_shift_minutes),
        "budget_lifecycle_mmad": float(budget_lifecycle_mmad),
        "cost_lifecycle_mmad": {"fixed_candidates": round(cost_site, 4), "vehicles": round(cost_vehicle, 4),
                                "route_opex": round(cost_route, 4), "total": round(total_lifecycle_cost, 4),
                                "remaining": round(float(budget_lifecycle_mmad) - total_lifecycle_cost, 4),
                                "incumbent_opex_included": False,
                                "candidate_site_opex_rate_assumed": float(site_opex_rate_assumed)},
        "selected_candidate_sites": selected_sites,
        "selected_vehicle_ids": active_vehicles,
        "selected_mobile_route_ids": selected_routes,
        "annual_metrics": {"demand_annual_simulated": float(sum(demand.values())),
                           "consultations_served_annual_simulated": round(total_served, 3),
                           "fixed_consultations_annual_simulated": round(total_fixed, 3),
                           "mobile_consultations_annual_simulated": round(total_mobile, 3),
                           "unmet_demand_annual_simulated": round(sum(demand.values()) - total_served, 3),
                           "coverage_rate": total_served / sum(demand.values()),
                           "cost_per_consultation_over_horizon_mmad": (total_lifecycle_cost / (total_served * int(horizon_years))) if total_served else None,
                           "province_coverage": province_cov, "province_coverage_gap": equity_gap},
        "zones": zone_rows,
        "selected_routes": [{"route_id": r, "vehicle_id": route_vehicle[r], "zone_ids": route_zones[r],
                             "duration_minutes": float(route_rows.at[r, "duration_minutes"]),
                             "annual_capacity": float(route_rows.at[r, "annual_consultation_capacity"]),
                             "annual_cost_mmad": float(route_rows.at[r, "annual_route_cost_mmad"])} for r in selected_routes],
        "status_donnees": "demande_simulee_couts_hypotheses_temps_estimes_routes_prevalidees",
        "limitations": ["Routes mobiles doivent être pré-calculées et faisables par un solveur VRP.",
                        "Capacités, demande, coûts et temps sont des paramètres de scénario.",
                        "OPEX des sites existants exclu faute de données observées.",
                        "Le MILP est exact pour les options de sites/routes fournies et le modèle annuel.",
                        "Les infrastructures fixes n'ajoutent que de la capacité dans leur rayon de temps seuil."],
        "double_count_prevented": all(not r["double_counted"] for r in zone_rows),
    }
    if not result["double_count_prevented"] or total_lifecycle_cost > budget_lifecycle_mmad + 1e-6:
        raise JointAllocationError("Contrôle de post-solution: double comptage ou dépassement du budget.")
    return result


def compare_joint_strategies(zones, sites, distances, vehicles, mobile_routes,
                             budget_lifecycle_mmad: float, **kwargs) -> dict:
    """Compare fixed-only, mobile-only, and mixed plans under the same budget."""
    results = [solve_joint_allocation(zones, sites, distances, vehicles, mobile_routes,
                                      budget_lifecycle_mmad, strategy=strategy, **kwargs)
               for strategy in ("fixed_only", "mobile_only", "mixed")]
    return {"comparison": "fixed_mobile_mixed_equal_lifecycle_budget",
            "budget_lifecycle_mmad": float(budget_lifecycle_mmad),
            "strategies": results,
            "data_status": "scenario_only_not_observed_healthcare_utilization"}
