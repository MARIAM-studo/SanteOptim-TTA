"""HealthTwin-TTA scenario projections; these are not official forecasts."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

DEFAULT_GROWTH_HYPOTHESES = {
    "low": 0.005,
    "central": 0.010,
    "high": 0.015,
}
DEFAULT_POLICIES = {
    "status_quo": {"demand_multiplier": 1.0, "capacity_addition_share": 0.0, "start_year": 2024},
    "demand_stress_plus_10pct": {"demand_multiplier": 1.10, "capacity_addition_share": 0.0, "start_year": 2026},
    "capacity_expansion_plus_20pct": {"demand_multiplier": 1.0, "capacity_addition_share": 0.20, "start_year": 2026},
    "eclaireur_mobile_redeployment": {"demand_multiplier": 1.0, "capacity_addition_share": 0.0,
        "start_year": 2026, "include_mobile_capacity": True},
}
REQUIRED_ZONES = ("zone_id", "zone_name", "province", "population", "demande_simulee")
REQUIRED_SITES = ("site_id", "province", "statut", "capacite_annuelle")


def _validate_inputs(zones: pd.DataFrame, sites: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing_zones = sorted(set(REQUIRED_ZONES) - set(zones.columns))
    missing_sites = sorted(set(REQUIRED_SITES) - set(sites.columns))
    if missing_zones or missing_sites:
        raise ValueError(f"Missing inputs: zones={missing_zones}, sites={missing_sites}")
    z, s = zones.copy(), sites.copy()
    if z.zone_id.duplicated().any():
        raise ValueError("zone_id must be unique")
    if s.site_id.duplicated().any():
        raise ValueError("site_id must be unique")
    for frame, columns, label in (
        (z, ("population", "demande_simulee"), "zones"),
        (s, ("capacite_annuelle",), "sites"),
    ):
        for column in columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
            if not np.isfinite(frame[column]).all() or frame[column].lt(0).any():
                raise ValueError(f"{label}.{column} must be finite, non-negative, and complete")
    if "data_status" not in z or not z.data_status.astype(str).str.contains(
        "hypothese|simul|synthet", case=False, regex=True
    ).all():
        raise ValueError("A data_status marking the demand as hypothetical/simulated is required")
    if not s.statut.astype(str).isin(["existant", "candidat"]).all():
        raise ValueError("sites.statut must be existing or candidate")
    return z, s


def project_health_twin(
    zones: pd.DataFrame,
    sites: pd.DataFrame,
    years: Sequence[int] = tuple(range(2024, 2031)),
    growth_hypotheses: Mapping[str, float] | None = None,
    policies: Mapping[str, Mapping[str, float | int]] | None = None,
    mobile_capacity_by_zone: Mapping[str, float] | None = None,
    mobile_start_year: int = 2026,
    saturation_threshold: float = 0.85,
) -> dict[str, Any]:
    """Build commune-level scenario projections and province/year aggregates.

    Population anchors are the 2024 commune values in the input; demand anchors
    are `demande_simulee` and therefore hypothetical. Existing capacity comes
    only from rows marked `existant`. A policy's expansion is allocated within
    each province proportional to base simulated demand, never as a siting result.
    """
    z, s = _validate_inputs(zones, sites)
    growth = dict(growth_hypotheses or DEFAULT_GROWTH_HYPOTHESES)
    policy_set = {name: dict(values) for name, values in (policies or DEFAULT_POLICIES).items()}
    year_list = list(years)
    if not year_list or any(not isinstance(y, (int, np.integer)) for y in year_list):
        raise ValueError("years must be a non-empty sequence of integer years")
    if min(year_list) < 2024 or max(year_list) > 2100 or len(set(year_list)) != len(year_list):
        raise ValueError("years must be unique and between 2024 and 2100")
    if not growth or any(not name or not np.isfinite(rate) or not -0.05 <= rate <= 0.10
                         for name, rate in growth.items()):
        raise ValueError("Growth rates must be finite annual proportions in [-0.05, 0.10]")
    if not policy_set:
        raise ValueError("At least one policy is required")
    if not isinstance(mobile_start_year, (int, np.integer)) or not 2024 <= mobile_start_year <= 2100:
        raise ValueError("mobile_start_year must be an integer between 2024 and 2100")
    if not np.isfinite(saturation_threshold) or not 0 < saturation_threshold <= 1:
        raise ValueError("saturation_threshold must be in (0,1]")
    mobile_capacity = {str(k): float(v) for k, v in (mobile_capacity_by_zone or {}).items()}
    if set(mobile_capacity) - set(z.zone_id.astype(str)):
        raise ValueError("Mobile capacity contains unknown zone IDs")
    if any(not np.isfinite(v) or v < 0 for v in mobile_capacity.values()):
        raise ValueError("Mobile capacity values must be finite and non-negative")
    for name, policy in policy_set.items():
        required = {"demand_multiplier", "capacity_addition_share", "start_year"}
        if not name or not required.issubset(policy):
            raise ValueError(f"Policy {name!r} must provide {sorted(required)}")
        if (not np.isfinite(policy["demand_multiplier"]) or policy["demand_multiplier"] < 0
                or not np.isfinite(policy["capacity_addition_share"])
                or policy["capacity_addition_share"] < 0
                or not isinstance(policy["start_year"], (int, np.integer))):
            raise ValueError(f"Invalid policy parameters for {name}")

    existing = s.loc[s.statut.eq("existant")].groupby("province").capacite_annuelle.sum()
    existing_commune = s.loc[s.statut.eq("existant")].groupby(["province", "commune"]).capacite_annuelle.sum()
    z["baseline_capacity_province"] = z.province.map(existing).fillna(0.0)
    z["baseline_capacity_commune"] = [float(existing_commune.get((province, commune), 0.0)) for province, commune in zip(z.province, z.zone_name)]
    base_demand = z.groupby("province").demande_simulee.transform("sum")
    z["demand_share_province"] = np.divide(
        z.demande_simulee.to_numpy(float), base_demand.to_numpy(float),
        out=np.zeros(len(z), dtype=float), where=base_demand.to_numpy(float) > 0,
    )
    records: list[dict[str, Any]] = []
    for hypothesis, rate in growth.items():
        for policy_name, policy in policy_set.items():
            for year in year_list:
                elapsed = year - 2024
                active = year >= int(policy["start_year"])
                pop_factor = (1 + float(rate)) ** elapsed
                demand_factor = pop_factor * (float(policy["demand_multiplier"]) if active else 1.0)
                expansion_share = float(policy["capacity_addition_share"]) if active else 0.0
                include_mobile = bool(policy.get("include_mobile_capacity", False)) and year >= mobile_start_year
                mobile_addition = np.array([mobile_capacity.get(str(zone_id), 0.0) for zone_id in z.zone_id], dtype=float) if include_mobile else np.zeros(len(z))
                pop = z.population.to_numpy(float) * pop_factor
                demand = z.demande_simulee.to_numpy(float) * demand_factor
                added_capacity_province = z.baseline_capacity_province.to_numpy(float) * expansion_share
                added_capacity = added_capacity_province * z.demand_share_province.to_numpy(float)
                capacity = z.baseline_capacity_commune.to_numpy(float) + added_capacity + mobile_addition
                adequacy = np.divide(demand, capacity, out=np.full(len(z), np.nan), where=capacity > 0)
                for i, zone in enumerate(z.itertuples(index=False)):
                    records.append({
                        "year": int(year), "province": zone.province, "zone_id": zone.zone_id,
                        "zone_name": zone.zone_name, "growth_hypothesis": hypothesis,
                        "annual_population_growth_rate_assumed": float(rate),
                        "policy": policy_name, "policy_active": bool(active),
                        "population_projected_scenario": float(pop[i]),
                        "demand_projected_scenario": float(demand[i]),
                        "demand_status": "hypothetical_projection_from_simulated_2024_demand_not_official_forecast",
                        "existing_capacity_annual_source": float(z.baseline_capacity_commune.iloc[i]),
                        "capacity_expansion_allocated_scenario": float(added_capacity[i]),
                        "mobile_capacity_annual_scenario": float(mobile_addition[i]),
                        "capacity_annual_projected_scenario": float(capacity[i]),
                        "capacity_demand_ratio_scenario": float(capacity[i] / demand[i]) if demand[i] > 0 else np.nan,
                        "demand_capacity_adequacy_demand_over_capacity": float(adequacy[i]),
                        "capacity_saturation_gap_scenario": float(max(0.0, demand[i] - capacity[i])),
                        "saturation_status_scenario": ("no_capacity_recorded" if capacity[i] <= 0 else
                            "scenario_demand_exceeds_capacity" if adequacy[i] > 1 else
                            "near_assumed_capacity" if adequacy[i] >= saturation_threshold else "within_assumed_capacity"),
                        "adequacy_interpretation": "capacity_ratio_scenario_not_geographic_access_or_service_quality",
                        "capacity_status": "existing_site_capacity_source_plus_hypothetical_proportional_expansion",
                    })
    commune = pd.DataFrame.from_records(records)
    province = commune.groupby(
        ["year", "province", "growth_hypothesis", "annual_population_growth_rate_assumed", "policy", "policy_active"],
        as_index=False,
    ).agg(
        population_projected_scenario=("population_projected_scenario", "sum"),
        demand_projected_scenario=("demand_projected_scenario", "sum"),
        capacity_expansion_allocated_scenario=("capacity_expansion_allocated_scenario", "sum"),
        mobile_capacity_annual_scenario=("mobile_capacity_annual_scenario", "sum"),
        capacity_saturation_gap_scenario=("capacity_saturation_gap_scenario", "sum"),
    )
    province["existing_capacity_annual_source"] = province.province.map(existing).fillna(0.0)
    province["capacity_annual_projected_scenario"] = (province.existing_capacity_annual_source +
        province.capacity_expansion_allocated_scenario + province.mobile_capacity_annual_scenario)
    province["saturation_status_scenario"] = np.where(
        province.capacity_annual_projected_scenario <= 0, "no_capacity_recorded",
        np.where(province.demand_projected_scenario > province.capacity_annual_projected_scenario,
                 "scenario_demand_exceeds_capacity",
                 np.where(province.demand_projected_scenario >= saturation_threshold * province.capacity_annual_projected_scenario,
                          "near_assumed_capacity", "within_assumed_capacity")))
    province["capacity_demand_ratio_scenario"] = np.divide(
        province.capacity_annual_projected_scenario, province.demand_projected_scenario,
        out=np.full(len(province), np.nan), where=province.demand_projected_scenario.to_numpy() > 0,
    )
    province["demand_status"] = "hypothetical_projection_from_simulated_2024_demand_not_official_forecast"
    province["policy_status"] = "illustrative_policy_scenario_not_evaluated_or_approved"
    return {
        "commune_year_scenarios": commune,
        "province_year_scenarios": province,
        "parameters": {"base_year": 2024, "years": year_list, "growth_hypotheses": growth,
                       "policies": policy_set, "mobile_start_year": mobile_start_year,
                       "saturation_threshold_assumed": saturation_threshold,
                       "mobile_capacity_by_zone_scenario": mobile_capacity},
        "metadata": {
            "status": "hypothetical_scenario_only_not_official_forecast",
            "base_population": "2024 values supplied in zones.csv",
            "base_demand": "demande_simulee input; itself a scenario assumption",
            "capacity_baseline": "capacite_annuelle for existing sites only; site counts and capacity assumptions may remain uncertain",
            "policy_evaluation": "Illustrative arithmetic scenarios only; no causal effect or approved policy is inferred.",
            "mobile_capacity_source": "optional ECLAIREUR experiment scenario output; assumed annual capacity, not utilization",
            "saturation_threshold_assumed": saturation_threshold,
            "clinical_or_official_forecast": False,
        },
    }