"""Annual policy simulator for the SantéTwin planning prototype.

The simulator allocates one shared lifecycle budget to fixed upgrades and leased
mobile capacity. It is a transparent scenario model, not an official forecast.
All demand, travel, capacities, costs, shocks and policy effects are assumptions.
"""
from __future__ import annotations

from collections.abc import Mapping

import numpy as np
import pandas as pd


POLICY_NAMES = ("fixed_only", "mobile_only", "adaptive_mixed", "eclaireur_experimental")
SHOCKS = {
    "baseline": {"demand": 1.0, "travel": 1.0, "budget": 1.0},
    "health_shock_2028": {"demand": 1.20, "travel": 1.0, "budget": 1.0, "from_year": 2028},
    "access_disruption_2027": {"demand": 1.0, "travel": 1.25, "budget": 1.0, "from_year": 2027},
    "budget_cut_2028": {"demand": 1.0, "travel": 1.0, "budget": 0.70, "from_year": 2028},
    "compound_stress_2028": {"demand": 1.15, "travel": 1.20, "budget": 0.75, "from_year": 2028},
}


class TwinSimulationError(ValueError):
    pass


def _validate(zones: pd.DataFrame, sites: pd.DataFrame, distances: pd.DataFrame):
    zreq = {"zone_id", "zone_name", "province", "population", "demande_simulee", "ivs_demo"}
    sreq = {"site_id", "site_name", "statut", "capacite_annuelle", "cout_installation_mmad"}
    dreq = {"zone_id", "site_id", "temps_min"}
    if (zreq - set(zones)) or (sreq - set(sites)) or (dreq - set(distances)):
        raise TwinSimulationError("Colonnes nécessaires absentes des tables zones/sites/distances.")
    z, s, d = zones.copy(), sites.copy(), distances.copy()
    z["zone_id"] = z.zone_id.astype(str)
    s["site_id"] = s.site_id.astype(str)
    d["zone_id"] = d.zone_id.astype(str)
    d["site_id"] = d.site_id.astype(str)
    if z.zone_id.duplicated().any() or s.site_id.duplicated().any():
        raise TwinSimulationError("Les identifiants de zone et de site doivent être uniques.")
    for frame, cols, label in ((z, ["population", "demande_simulee", "ivs_demo"], "zones"),
                               (s, ["capacite_annuelle", "cout_installation_mmad"], "sites"),
                               (d, ["temps_min"], "distances")):
        for col in cols:
            frame[col] = pd.to_numeric(frame[col], errors="coerce")
            if frame[col].isna().any() or not np.isfinite(frame[col]).all() or (frame[col] < 0).any():
                raise TwinSimulationError(f"{label}.{col} doit être fini, connu et non négatif.")
    if "data_status" not in z or not z.data_status.astype(str).str.contains("hypoth|simul|synth", case=False, regex=True).any():
        raise TwinSimulationError("Le statut des demandes synthétiques doit rester explicite.")
    d = d[["zone_id", "site_id", "temps_min"]].drop_duplicates()
    matrix = d.pivot(index="zone_id", columns="site_id", values="temps_min")
    relevant = z.zone_id.tolist()
    if any(i not in matrix.index for i in relevant):
        raise TwinSimulationError("La matrice de temps ne couvre pas toutes les communes.")
    return z, s, matrix


def _fixed_service(z: pd.DataFrame, s: pd.DataFrame, matrix: pd.DataFrame,
                   demand: np.ndarray, opened: list[str], travel_factor: float,
                   access_threshold_min: float) -> tuple[np.ndarray, np.ndarray]:
    """Assign each zone to one nearest facility, then apportion its capacity once."""
    served = np.zeros(len(z), dtype=float)
    access = np.full(len(z), np.inf, dtype=float)
    if not opened:
        return served, access
    site_ids = [sid for sid in opened if sid in matrix.columns]
    if not site_ids:
        return served, access
    time_values = matrix.loc[z.zone_id.tolist(), site_ids].to_numpy(float) * travel_factor
    nearest_col = np.argmin(time_values, axis=1)
    access = time_values[np.arange(len(z)), nearest_col]
    # ``base_site`` is indexed by site_id for candidate lookups inside the
    # annual loop, while callers may also pass the raw table. Support both.
    site_by_id = s.set_index("site_id") if "site_id" in s.columns else s
    for j, sid in enumerate(site_ids):
        assigned = np.flatnonzero(nearest_col == j)
        if not len(assigned):
            continue
        reachable = assigned[access[assigned] <= access_threshold_min]
        if not len(reachable):
            continue
        cap = float(site_by_id.at[sid, "capacity_live"])
        weights = demand[reachable]
        if cap <= 0 or weights.sum() <= 0:
            continue
        served[reachable] += np.minimum(weights, cap * weights / weights.sum())
    return np.minimum(served, demand), access


def _marginal_site_value(z, s, matrix, demand, opened, candidate, travel_factor, threshold):
    baseline, _ = _fixed_service(z, s, matrix, demand, opened, travel_factor, threshold)
    with_candidate = _fixed_service(z, s, matrix, demand, opened + [candidate], travel_factor, threshold)[0]
    return float(np.maximum(0.0, with_candidate - baseline).sum())


def simulate_annual_policies(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    distances: pd.DataFrame,
    *,
    budget_lifecycle_mmad: float = 30.0,
    lifecycle_years: int = 7,
    population_growth_rate: float = 0.01,
    scenario: str = "baseline",
    annual_opex_rate_assumed: float = 0.08,
    mobile_unit_annual_cost_mmad_assumed: float = 0.65,
    mobile_consultations_per_day_assumed: int = 90,
    mobile_service_days_assumed: int = 180,
    max_mobile_units: int = 4,
    access_threshold_min: float = 45.0,
    observations: list[dict] | None = None,
) -> dict:
    """Compare fixed, mobile, mixed, and experimental observation-guided policies.

    No query can overwrite source inputs. Simulated field observations can only
    shift an explicitly labeled prioritization score; untyped evidence is refused.
    Fixed and mobile service volumes are allocated sequentially, so covered demand
    is capped at the zone's projected demand and cannot be double-counted.
    """
    z, s, matrix = _validate(zones, sites, distances)
    if scenario not in SHOCKS:
        raise TwinSimulationError(f"Scénario inconnu: {scenario}.")
    numeric = [budget_lifecycle_mmad, population_growth_rate, annual_opex_rate_assumed,
               mobile_unit_annual_cost_mmad_assumed, access_threshold_min]
    if any(not np.isfinite(v) for v in numeric) or budget_lifecycle_mmad < 0:
        raise TwinSimulationError("Paramètres numériques non finis ou budget négatif.")
    if not 1 <= lifecycle_years <= 15 or not -0.05 <= population_growth_rate <= 0.10:
        raise TwinSimulationError("Horizon ou croissance hors bornes documentées.")
    if annual_opex_rate_assumed < 0 or mobile_unit_annual_cost_mmad_assumed < 0:
        raise TwinSimulationError("Les coûts doivent être non négatifs.")
    if mobile_consultations_per_day_assumed < 0 or mobile_service_days_assumed < 0 or not 0 <= max_mobile_units <= 20:
        raise TwinSimulationError("Paramètres de flotte invalides.")

    obs = observations or []
    obs_adjustment: dict[str, float] = {}
    for item in obs:
        if item.get("source_status") != "simulated":
            raise TwinSimulationError("Les observations expérimentales doivent être explicitement marquées simulated.")
        zid = str(item.get("zone_id", ""))
        if zid not in set(z.zone_id):
            raise TwinSimulationError(f"Observation pour une commune inconnue: {zid}.")
        score = float(item.get("priority_adjustment", 0.0))
        if not np.isfinite(score) or not -1 <= score <= 1:
            raise TwinSimulationError("priority_adjustment doit être dans [-1,1].")
        obs_adjustment[zid] = score

    shock = SHOCKS[scenario]
    year_list = list(range(2024, 2024 + lifecycle_years))
    out = []
    base_site = s.set_index("site_id").copy()
    existing_ids = s.loc[s.statut.eq("existant"), "site_id"].tolist()
    candidates = s.loc[s.statut.eq("candidat"), "site_id"].tolist()
    growth = float(population_growth_rate)
    daily_cap = float(mobile_consultations_per_day_assumed * mobile_service_days_assumed)
    annual_budget_base = float(budget_lifecycle_mmad) / lifecycle_years

    for policy in POLICY_NAMES:
        opened = list(existing_ids)
        spend_total = 0.0
        capex_total = 0.0
        budget_carryover = 0.0
        for year in year_list:
            shock_active = year >= int(shock.get("from_year", 2024))
            d_factor = float(shock["demand"] if shock_active else 1.0)
            t_factor = float(shock["travel"] if shock_active else 1.0)
            b_factor = float(shock["budget"] if shock_active else 1.0)
            annual_budget = annual_budget_base * b_factor + budget_carryover
            fixed_opex_due = capex_total * annual_opex_rate_assumed
            remaining_lifecycle = max(0.0, float(budget_lifecycle_mmad) - spend_total)
            annual_budget = min(annual_budget, remaining_lifecycle)
            population_factor = (1 + growth) ** (year - 2024)
            demand = z.demande_simulee.to_numpy(float) * population_factor * d_factor
            projected_population = z.population.to_numpy(float) * population_factor

            newly_opened: list[str] = []
            units = 0
            annual_capex = 0.0
            annual_mobile_cost = 0.0
            if policy in {"fixed_only", "adaptive_mixed", "eclaireur_experimental"} and candidates and annual_budget > 0:
                live_site_table = base_site.copy()
                live_site_table["capacity_live"] = live_site_table.capacite_annuelle.astype(float)
                choices = []
                for sid in candidates:
                    if sid in opened:
                        continue
                    cost = float(live_site_table.at[sid, "cout_installation_mmad"])
                    first_year_cost = cost * (1 + annual_opex_rate_assumed)
                    lifecycle_commitment = cost * (1 + annual_opex_rate_assumed * (lifecycle_years - (year - 2024)))
                    if first_year_cost + fixed_opex_due > annual_budget or spend_total + lifecycle_commitment > budget_lifecycle_mmad:
                        continue
                    marginal = _marginal_site_value(z, live_site_table, matrix, demand, opened, sid, t_factor, access_threshold_min)
                    site_commune = str(live_site_table.at[sid, "commune"]) if "commune" in live_site_table else ""
                    urgency = float(z.loc[z.zone_name.astype(str).eq(site_commune), "ivs_demo"].max() or 0.0) if site_commune else 0.0
                    if policy == "eclaireur_experimental":
                        urgency *= (1 + max(0.0, obs_adjustment.get(str(z.loc[z.zone_name.astype(str).eq(site_commune), 'zone_id'].head(1).squeeze()), 0.0))) if site_commune else 1.0
                    value = marginal * (1 + 0.25 * urgency) / max(first_year_cost, 1e-6)
                    choices.append((value, marginal, sid, cost, first_year_cost))
                choices.sort(reverse=True)
                if choices and choices[0][1] > 0:
                    _, _, sid, cost, first_year_cost = choices[0]
                    opened.append(sid); newly_opened.append(sid); annual_capex += cost
                    capex_total += cost

            mobile_allowed = policy in {"mobile_only", "adaptive_mixed", "eclaireur_experimental"}
            if mobile_allowed and daily_cap > 0 and mobile_unit_annual_cost_mmad_assumed > 0:
                pre_service_table = base_site.copy()
                pre_service_table["capacity_live"] = pre_service_table.capacite_annuelle.astype(float)
                fixed_service, access = _fixed_service(z, pre_service_table, matrix, demand, opened, t_factor, access_threshold_min)
                remaining_demand = np.maximum(0.0, demand - fixed_service)
                post_investment_opex = (capex_total + annual_capex) * annual_opex_rate_assumed
                annual_available_for_mobile = max(0.0, annual_budget - annual_capex - post_investment_opex)
                affordable = min(max_mobile_units, int(annual_available_for_mobile // mobile_unit_annual_cost_mmad_assumed),
                                 int(remaining_lifecycle // mobile_unit_annual_cost_mmad_assumed))
                if policy == "adaptive_mixed" and candidates and choices:
                    mobile_service_efficiency = daily_cap / max(mobile_unit_annual_cost_mmad_assumed, 1e-9)
                    fixed_efficiency = choices[0][1] / max(choices[0][4], 1e-9)
                    if fixed_efficiency >= mobile_service_efficiency and affordable > 0:
                        affordable = 0
                units = max(0, affordable)
                mobile_priority = remaining_demand * (1 + 0.5 * z.ivs_demo.to_numpy(float))
                if policy == "eclaireur_experimental":
                    mobile_priority *= np.array([1 + max(0.0, obs_adjustment.get(str(zid), 0.0)) for zid in z.zone_id])
                order = np.argsort(-mobile_priority)
                mobile_service = np.zeros(len(z))
                available = units * daily_cap
                for idx in order:
                    allocation = min(float(remaining_demand[idx]), available)
                    if allocation <= 0:
                        continue
                    mobile_service[idx] = allocation
                    available -= allocation
                    if available <= 0:
                        break
                annual_mobile_cost = units * mobile_unit_annual_cost_mmad_assumed
            else:
                pre_service_table = base_site.copy()
                pre_service_table["capacity_live"] = pre_service_table.capacite_annuelle.astype(float)
                fixed_service, access = _fixed_service(z, pre_service_table, matrix, demand, opened, t_factor, access_threshold_min)
                mobile_service = np.zeros(len(z))

            annual_fixed_opex = capex_total * annual_opex_rate_assumed
            annual_total_cost = annual_capex + annual_fixed_opex + annual_mobile_cost
            if annual_total_cost > annual_budget + 1e-8:
                raise TwinSimulationError("La réoptimisation annuelle a dépassé son budget annuel.")
            spend_total += annual_total_cost
            budget_carryover = max(0.0, annual_budget - annual_total_cost)
            total_served = np.minimum(demand, fixed_service + mobile_service)
            unmet = np.maximum(0.0, demand - total_served)
            zres = z.copy()
            for i, row in enumerate(z.itertuples(index=False)):
                out.append({
                    "year": int(year), "policy": policy, "scenario": scenario,
                    "zone_id": str(row.zone_id), "commune": str(row.zone_name), "province": str(row.province),
                    "population_projected_scenario": float(projected_population[i]),
                    "demand_projected_scenario": float(demand[i]),
                    "fixed_service_volume_scenario": float(fixed_service[i]),
                    "mobile_service_volume_scenario": float(mobile_service[i]),
                    "total_service_volume_scenario": float(total_served[i]),
                    "unmet_demand_scenario": float(unmet[i]),
                    "coverage_rate_scenario": float(total_served[i] / demand[i]) if demand[i] else 1.0,
                    "nearest_fixed_access_minutes_estimated": float(access[i]) if np.isfinite(access[i]) else None,
                    "vulnerability_proxy": float(row.ivs_demo),
                    "fixed_sites_opened_this_year": newly_opened,
                    "fixed_sites_opened_cumulative": list(opened),
                    "mobile_units_this_year": int(units),
                    "annual_capex_mmad_assumed": float(annual_capex),
                    "annual_opex_mmad_assumed": float(annual_fixed_opex + annual_mobile_cost),
                    "annual_cost_mmad_assumed": float(annual_total_cost),
                    "cumulative_cost_mmad_assumed": float(spend_total),
                    "annual_budget_mmad_assumed": float(annual_budget),
                    "shock_demand_factor": d_factor, "shock_travel_factor": t_factor,
                    "shock_budget_factor": b_factor,
                    "data_status": "scenario_from_rgph_commune_population_and_simulated_demand_capacity_cost_travel",
                })
    commune = pd.DataFrame(out)
    province = commune.groupby(["year", "policy", "scenario", "province"], as_index=False).agg(
        population_projected_scenario=("population_projected_scenario", "sum"),
        demand_projected_scenario=("demand_projected_scenario", "sum"),
        fixed_service_volume_scenario=("fixed_service_volume_scenario", "sum"),
        mobile_service_volume_scenario=("mobile_service_volume_scenario", "sum"),
        total_service_volume_scenario=("total_service_volume_scenario", "sum"),
        unmet_demand_scenario=("unmet_demand_scenario", "sum"),
        annual_cost_mmad_assumed=("annual_cost_mmad_assumed", "first"),
        cumulative_cost_mmad_assumed=("cumulative_cost_mmad_assumed", "first"),
        mobile_units_this_year=("mobile_units_this_year", "first"),
    )
    province["coverage_rate_scenario"] = np.divide(
        province.total_service_volume_scenario, province.demand_projected_scenario,
        out=np.zeros(len(province)), where=province.demand_projected_scenario.to_numpy() > 0,
    )
    equity = province.pivot(index=["year", "policy", "scenario"], columns="province", values="coverage_rate_scenario")
    equity_gap = (equity.max(axis=1) - equity.min(axis=1)).rename("province_coverage_gap_scenario")
    province = province.merge(equity_gap.reset_index(), on=["year", "policy", "scenario"], how="left")
    annual = commune.groupby(["year", "policy", "scenario"], as_index=False).agg(
        population_projected_scenario=("population_projected_scenario", "sum"),
        demand_projected_scenario=("demand_projected_scenario", "sum"),
        fixed_service_volume_scenario=("fixed_service_volume_scenario", "sum"),
        mobile_service_volume_scenario=("mobile_service_volume_scenario", "sum"),
        total_service_volume_scenario=("total_service_volume_scenario", "sum"),
        unmet_demand_scenario=("unmet_demand_scenario", "sum"),
        annual_cost_mmad_assumed=("annual_cost_mmad_assumed", "first"),
        cumulative_cost_mmad_assumed=("cumulative_cost_mmad_assumed", "first"),
    )
    annual["coverage_rate_scenario"] = np.divide(annual.total_service_volume_scenario, annual.demand_projected_scenario,
        out=np.zeros(len(annual)), where=annual.demand_projected_scenario.to_numpy() > 0)
    annual = annual.merge(equity_gap.reset_index(), on=["year", "policy", "scenario"], how="left")
    return {
        "annual_scenarios": annual.to_dict(orient="records"),
        "commune_year_scenarios": commune.to_dict(orient="records"),
        "province_year_scenarios": province.to_dict(orient="records"),
        "parameters": {"base_year": 2024, "years": year_list, "policies": list(POLICY_NAMES),
            "budget_lifecycle_mmad_assumed": budget_lifecycle_mmad, "annual_budget_base_mmad_assumed": annual_budget_base,
            "population_growth_rate_assumed": population_growth_rate, "scenario": scenario,
            "annual_opex_rate_assumed": annual_opex_rate_assumed,
            "mobile_unit_annual_cost_mmad_assumed": mobile_unit_annual_cost_mmad_assumed,
            "mobile_consultations_per_day_assumed": mobile_consultations_per_day_assumed,
            "mobile_service_days_assumed": mobile_service_days_assumed, "access_threshold_min_assumed": access_threshold_min,
            "observations_status": "simulated_only_no_field_data_persisted"},
        "metadata": {"status": "illustrative_reoptimizing_scenario_not_official_forecast",
            "demand_source": "simulated commune demand scaled from RGPH 2024 population growth",
            "facility_capacity_source": "site table values; candidate capacities are planning assumptions; incumbent OPEX excluded",
            "travel_source": "estimated matrix multiplied by scenario shock; not observed road travel",
            "budget_rule": "same lifecycle budget ceiling and annual envelope for each policy; unused budget may remain",
            "capacity_allocation_rule": "each commune assigned to one nearest fixed site; mobile service fills residual demand only",
            "eclaireur_link": "optional simulated priority adjustments only; no real observations or persistence",
            "no_double_counting": True, "clinical_forecast": False},
    }
