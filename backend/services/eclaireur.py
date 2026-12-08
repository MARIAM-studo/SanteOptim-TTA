"""Prototype decision-support components for ÉCLAIREUR.

All generated rankings and routes are planning scenarios. Clinical eligibility and
observed health need are deliberately outside this module.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd


class EclaireurInputError(ValueError):
    """Invalid or inconsistent ÉCLAIREUR input."""


def rank_information_sites(
    candidates: pd.DataFrame,
    *,
    alpha_col: str = "prior_alpha",
    beta_col: str = "prior_beta",
    travel_col: str = "travel_time_min",
    vulnerability_col: str = "vulnerability",
    travel_penalty: float = 0.02,
) -> pd.DataFrame:
    """Rank candidate survey locations by expected Beta-Bernoulli variance reduction.

    The latent outcome is a user-defined binary research indicator, not a clinical
    diagnosis. For a Beta(alpha,beta) prior, score is the expected reduction in
    posterior variance after one unit-weight observation, adjusted by supplied
    vulnerability and travel cost.
    """
    required = {"site_id", alpha_col, beta_col, travel_col, vulnerability_col}
    missing = required - set(candidates.columns)
    if missing:
        raise EclaireurInputError(f"Colonnes manquantes: {sorted(missing)}")
    if candidates.site_id.duplicated().any():
        raise EclaireurInputError("site_id doit être unique")
    frame = candidates.copy()
    for column in (alpha_col, beta_col, travel_col, vulnerability_col):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    if frame[[alpha_col, beta_col, travel_col, vulnerability_col]].isna().any().any():
        raise EclaireurInputError("Paramètres numériques manquants ou non numériques")
    if (frame[[alpha_col, beta_col]] <= 0).any().any() or (frame[travel_col] < 0).any():
        raise EclaireurInputError("alpha/beta doivent être positifs et le temps non négatif")
    if not frame[vulnerability_col].between(0, 1).all() or travel_penalty < 0:
        raise EclaireurInputError("vulnerability doit être [0,1] et travel_penalty positif")

    a = frame[alpha_col].to_numpy(float)
    b = frame[beta_col].to_numpy(float)
    p = a / (a + b)
    prior_var = (a * b) / ((a + b) ** 2 * (a + b + 1))
    var_after_positive = ((a + 1) * b) / ((a + b + 1) ** 2 * (a + b + 2))
    var_after_negative = (a * (b + 1)) / ((a + b + 1) ** 2 * (a + b + 2))
    expected_posterior_var = p * var_after_positive + (1 - p) * var_after_negative
    information = np.maximum(0.0, prior_var - expected_posterior_var)
    frame["prior_probability"] = p
    frame["prior_variance"] = prior_var
    frame["expected_variance_reduction"] = information
    frame["voi_score"] = information * (1 + frame[vulnerability_col]) / (
        1 + travel_penalty * frame[travel_col]
    )
    frame["evidence_status"] = "scenario_priority_not_clinical_recommendation"
    return frame.sort_values(["voi_score", "site_id"], ascending=[False, True]).reset_index(drop=True)


def update_beliefs(
    priors: pd.DataFrame,
    observations: pd.DataFrame,
    *,
    entity_col: str = "site_id",
    outcome_col: str = "outcome",
    status_col: str = "data_status",
    weight_col: str = "evidence_weight",
) -> pd.DataFrame:
    """Update Beta priors after binary field data; keep observed/simulated provenance.

    `data_status` must be `observed` or `simulated`. Simulated rows receive zero
    evidence weight by default and never silently become empirical observations.
    """
    required_prior = {entity_col, "alpha", "beta"}
    required_obs = {entity_col, outcome_col, status_col}
    if required_prior - set(priors.columns) or required_obs - set(observations.columns):
        raise EclaireurInputError("Colonnes obligatoires absentes des priors ou observations")
    if priors[entity_col].duplicated().any() or priors[["alpha", "beta"]].isna().any().any():
        raise EclaireurInputError("Priors dupliqués ou manquants")
    prior_values = priors[["alpha", "beta"]].apply(pd.to_numeric, errors="coerce")
    if prior_values.isna().any().any() or (prior_values <= 0).any().any():
        raise EclaireurInputError("alpha/beta doivent être positifs et numériques")
    obs = observations.copy()
    if obs[status_col].isna().any() or not set(obs[status_col].dropna()).issubset({"observed", "simulated"}):
        raise EclaireurInputError("data_status doit valoir observed ou simulated")
    orphaned = set(obs[entity_col]) - set(priors[entity_col])
    if orphaned:
        raise EclaireurInputError(f"Observations sans prior: {sorted(orphaned)}")
    values = pd.to_numeric(obs[outcome_col], errors="coerce")
    if values.isna().any() or not values.isin([0, 1]).all():
        raise EclaireurInputError("outcome doit être binaire (0/1)")
    if weight_col not in obs:
        obs[weight_col] = np.where(obs[status_col].eq("observed"), 1.0, 0.0)
    obs[weight_col] = pd.to_numeric(obs[weight_col], errors="coerce")
    if obs[weight_col].isna().any() or (obs[weight_col] < 0).any():
        raise EclaireurInputError("evidence_weight invalide")
    simulated = obs[status_col].eq("simulated")
    if (obs.loc[simulated, weight_col] > 0).any():
        raise EclaireurInputError("Les données simulées ne peuvent pas actualiser les priors observés")

    obs["_positive"] = values * obs[weight_col]
    obs["_negative"] = (1 - values) * obs[weight_col]
    counts = obs.groupby(entity_col, as_index=False).agg(
        observed_positive=("_positive", "sum"), observed_negative=("_negative", "sum")
    )
    result = priors.merge(counts, on=entity_col, how="left", validate="one_to_one")
    result[["observed_positive", "observed_negative"]] = result[
        ["observed_positive", "observed_negative"]
    ].fillna(0)
    result["posterior_alpha"] = result.alpha + result.observed_positive
    result["posterior_beta"] = result.beta + result.observed_negative
    total = result.posterior_alpha + result.posterior_beta
    result["posterior_mean"] = result.posterior_alpha / total
    result["posterior_variance"] = (
        result.posterior_alpha * result.posterior_beta / (total**2 * (total + 1))
    )
    result["update_status"] = np.where(
        result.observed_positive + result.observed_negative > 0,
        "updated_from_observed_evidence",
        "prior_unchanged_no_observed_evidence",
    )
    result["synthetic_rows_ignored"] = int(simulated.sum())
    return result


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    p1, p2 = np.radians([lat1, lat2])
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    term = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return float(2 * radius * np.arcsin(np.sqrt(np.clip(term, 0, 1))))


def _two_opt(route: list[str], points: dict[str, tuple[float, float]], start: tuple[float, float]):
    """Improve the open route by deterministic 2-opt swaps."""
    def length(path):
        coords = [start, *(points[key] for key in path), start]
        return sum(_haversine_km(*x, *y) for x, y in zip(coords, coords[1:]))

    best = route[:]
    improved = True
    while improved:
        improved = False
        best_distance = length(best)
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                candidate = best[:i] + list(reversed(best[i : j + 1])) + best[j + 1 :]
                distance = length(candidate)
                if distance + 1e-9 < best_distance:
                    best, best_distance, improved = candidate, distance, True
                    break
            if improved:
                break
    return best, length(best)


@dataclass(frozen=True)
class MobileUnit:
    unit_id: str
    latitude: float
    longitude: float
    daily_capacity: float
    speed_kmh: float = 30.0
    max_shift_minutes: float = 480.0


def plan_mobile_route(
    stops: pd.DataFrame,
    unit: MobileUnit,
    *,
    service_minutes_col: str = "service_minutes",
    demand_col: str = "demand_scenario",
) -> dict:
    """Build a constrained greedy + 2-opt daily tour for one mobile unit.

    Distances use straight-line geometry with a 1.3 detour planning factor because
    the package's local prototype has no complete routable network. Reported route
    feasibility is therefore scenario-only and requires field/network validation.
    """
    required = {"stop_id", "latitude", "longitude", "priority", service_minutes_col, demand_col}
    if required - set(stops.columns):
        raise EclaireurInputError(f"Colonnes d'arrêt manquantes: {sorted(required - set(stops.columns))}")
    if unit.daily_capacity < 0 or unit.speed_kmh <= 0 or unit.max_shift_minutes <= 0:
        raise EclaireurInputError("Capacité, vitesse ou durée de service invalide")
    if stops.stop_id.duplicated().any():
        raise EclaireurInputError("stop_id doit être unique")
    frame = stops.copy()
    numeric = ["latitude", "longitude", "priority", service_minutes_col, demand_col]
    for col in numeric:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")
    if frame[numeric].isna().any().any() or (frame[service_minutes_col] < 0).any() or (frame[demand_col] < 0).any():
        raise EclaireurInputError("Coordonnées, priorités ou demandes manquantes/négatives")
    if frame["latitude"].abs().gt(90).any() or frame["longitude"].abs().gt(180).any():
        raise EclaireurInputError("Coordonnées hors plage WGS84")
    if abs(unit.latitude) > 90 or abs(unit.longitude) > 180:
        raise EclaireurInputError("Coordonnées du dépôt hors plage WGS84")
    origin = (unit.latitude, unit.longitude)
    points = {row.stop_id: (row.latitude, row.longitude) for row in frame.itertuples()}
    remaining = set(frame.stop_id)
    selected: list[str] = []
    load = 0.0
    route_distance = 0.0
    while remaining:
        current = origin if not selected else points[selected[-1]]
        ranked = sorted(
            remaining,
            key=lambda stop: (
                -float(frame.loc[frame.stop_id.eq(stop), "priority"].iloc[0]),
                _haversine_km(*current, *points[stop]),
                stop,
            ),
        )
        chosen = None
        for candidate in ranked:
            row = frame.loc[frame.stop_id.eq(candidate)].iloc[0]
            if load + row[demand_col] > unit.daily_capacity:
                continue
            proposed = selected + [candidate]
            proposed, dist = _two_opt(proposed, points, origin)
            service = float(frame.loc[frame.stop_id.isin(proposed), service_minutes_col].sum())
            minutes = dist * 1.3 / unit.speed_kmh * 60 + service
            if minutes <= unit.max_shift_minutes:
                chosen = candidate
                selected = proposed
                route_distance = dist
                load += float(row[demand_col])
                break
        if chosen is None:
            break
        remaining.remove(chosen)
    # Ensure all unserved stops, including ones skipped for capacity or shift, are explicit.
    unserved = sorted(set(frame.stop_id) - set(selected))
    travel_minutes = route_distance * 1.3 / unit.speed_kmh * 60
    service_minutes = float(frame.loc[frame.stop_id.isin(selected), service_minutes_col].sum())
    return {
        "unit_id": unit.unit_id,
        "ordered_stop_ids": selected,
        "unserved_stop_ids": unserved,
        "demand_load_scenario": load,
        "daily_capacity_assumed": unit.daily_capacity,
        "distance_km_geodesic": route_distance,
        "detour_factor_assumed": 1.3,
        "travel_minutes_scenario": travel_minutes,
        "service_minutes_scenario": service_minutes,
        "shift_minutes_scenario": travel_minutes + service_minutes,
        "feasible_within_assumed_limits": load <= unit.daily_capacity and travel_minutes + service_minutes <= unit.max_shift_minutes,
        "status": "simulated_route_requires_network_and_field_validation",
        "demand_status": "scenario_demand_not_observed_patients",
    }


def reoptimize_after_collection(
    priors: pd.DataFrame,
    observations: pd.DataFrame,
    candidates: pd.DataFrame,
    *,
    max_survey_stops: int = 5,
) -> dict:
    """Update beliefs with observed rows, then return a fresh information-gain ranking."""
    if max_survey_stops < 0:
        raise EclaireurInputError("max_survey_stops ne peut pas être négatif")
    posterior = update_beliefs(priors, observations)
    ranked = candidates.merge(
        posterior[["site_id", "posterior_alpha", "posterior_beta"]],
        on="site_id",
        how="left",
        validate="one_to_one",
    )
    if ranked[["posterior_alpha", "posterior_beta"]].isna().any().any():
        raise EclaireurInputError("Un site candidat n'a pas de prior correspondant")
    ranked = ranked.rename(columns={"posterior_alpha": "prior_alpha", "posterior_beta": "prior_beta"})
    next_sites = rank_information_sites(ranked).head(max_survey_stops)
    return {
        "posterior": posterior,
        "next_survey_sites": next_sites,
        "status": "updated_from_field_observations_only; next survey is a planning scenario",
    }

def plan_mobile_fleet(stops: pd.DataFrame, units: list[MobileUnit]) -> dict:
    """Plan units sequentially with the single-unit route heuristic.

    Every unit receives the remaining stops, and each selected stop is removed
    before planning the next unit. This is a deterministic VRP heuristic, not an
    exact optimum. Unassigned stops remain explicit for replanning.
    """
    if not units:
        raise EclaireurInputError("At least one mobile unit is required")
    if len({unit.unit_id for unit in units}) != len(units):
        raise EclaireurInputError("unit_id values must be unique")
    if "stop_id" not in stops or stops.stop_id.duplicated().any():
        raise EclaireurInputError("stop_id is missing or duplicated")

    remaining = set(stops.stop_id)
    routes = []
    for unit in units:
        available = stops.loc[stops.stop_id.isin(remaining)]
        route = plan_mobile_route(available, unit)
        selected = set(route["ordered_stop_ids"])
        remaining.difference_update(selected)
        route["optimization_method"] = "sequential_priority_greedy_plus_2opt"
        routes.append(route)
    return {
        "routes": routes,
        "unassigned_stop_ids": sorted(remaining),
        "status": "simulated_fleet_routes_require_network_and_field_validation",
    }
