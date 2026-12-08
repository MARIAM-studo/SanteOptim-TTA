"""Exploratory ML utilities; the available response variable is explicitly synthetic."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

FEATURES = ("population", "ivs_demo", "ipm", "taux_pauvrete_pct")
TARGET = "demande_simulee"


@dataclass(frozen=True)
class RidgeModel:
    feature_names: tuple[str, ...]
    mean: np.ndarray
    scale: np.ndarray
    coefficients: np.ndarray
    intercept: float
    status: str = "scenario_surrogate_only_synthetic_target"

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        x = _matrix(frame, self.feature_names)
        return self.intercept + ((x - self.mean) / self.scale) @ self.coefficients


def _matrix(frame: pd.DataFrame, features: tuple[str, ...]) -> np.ndarray:
    missing = sorted(set(features) - set(frame.columns))
    if missing:
        raise ValueError(f"Missing feature columns: {missing}")
    x = frame.loc[:, features].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    if not np.isfinite(x).all():
        raise ValueError("Features contain missing or non-finite values; no automatic imputation is applied")
    return x


def fit_demand_surrogate(
    zones: pd.DataFrame,
    features: tuple[str, ...] = FEATURES,
    alpha: float = 1.0,
    bootstrap_draws: int = 500,
    seed: int = 2026,
) -> dict[str, Any]:
    """Fit an auditable ridge surrogate and bootstrap sensitivity range.

    `demande_simulee` is generated from population and vulnerability assumptions; this
    function is for reproducing/sensitivity-testing that scenario only, not forecasting
    observed consultations or making clinical resource decisions.
    """
    if alpha < 0 or bootstrap_draws < 50:
        raise ValueError("alpha must be non-negative and bootstrap_draws must be at least 50")
    if TARGET not in zones:
        raise ValueError(f"Required target column absent: {TARGET}")
    if "data_status" not in zones:
        raise ValueError("data_status is required to preserve target provenance")
    statuses = zones.data_status.astype(str).str.lower()
    if not statuses.str.contains("hypothese|synthet|simul", regex=True).all():
        raise ValueError("Target provenance is not explicitly synthetic/hypothetical for every row")
    x = _matrix(zones, tuple(features))
    y = pd.to_numeric(zones[TARGET], errors="coerce").to_numpy(float)
    if not np.isfinite(y).all() or (y < 0).any():
        raise ValueError("Target must be finite and non-negative")
    if len(y) < len(features) + 3:
        raise ValueError("Too few zones for the requested exploratory model")
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1.0
    z = (x - mean) / scale

    def train(xt: np.ndarray, yt: np.ndarray) -> tuple[float, np.ndarray]:
        intercept = float(yt.mean())
        centered_y = yt - intercept
        gram = xt.T @ xt + alpha * np.eye(xt.shape[1])
        coef = np.linalg.solve(gram, xt.T @ centered_y)
        return intercept, coef

    intercept, coef = train(z, y)
    fitted = intercept + z @ coef
    residual = y - fitted
    rmse = float(np.sqrt(np.mean(residual**2)))
    mae = float(np.mean(np.abs(residual)))

    # Leave-one-out refits avoid reporting in-sample error as validation.
    loo = np.empty(len(y), dtype=float)
    for i in range(len(y)):
        keep = np.arange(len(y)) != i
        loo_intercept, loo_coef = train(z[keep], y[keep])
        loo[i] = loo_intercept + z[i] @ loo_coef
    loo_rmse = float(np.sqrt(np.mean((y - loo) ** 2)))

    model = RidgeModel(tuple(features), mean, scale, coef, intercept)
    rng = np.random.default_rng(seed)
    boot = np.empty((bootstrap_draws, len(y)), dtype=float)
    for draw in range(bootstrap_draws):
        synthetic_y = fitted + rng.choice(residual, size=len(residual), replace=True)
        b0, bcoef = train(z, synthetic_y)
        boot[draw] = b0 + z @ bcoef
    low, high = np.percentile(boot, [5, 95], axis=0)
    predictions = np.maximum(0.0, fitted)
    contributions = {
        feature: (z[:, i] * coef[i]).tolist() for i, feature in enumerate(features)
    }
    explanation = pd.DataFrame({
        "zone_id": zones["zone_id"].astype(str) if "zone_id" in zones else zones.index.astype(str),
        "target_simulated": y,
        "prediction_scenario": predictions,
        "sensitivity_p05": np.maximum(0, low),
        "sensitivity_p95": np.maximum(0, high),
        "model_status": "scenario_surrogate_only_synthetic_target",
    })
    for feature, values in contributions.items():
        explanation[f"contribution_{feature}"] = values
    return {
        "model": model,
        "metrics": {"n_zones": len(y), "features": list(features), "alpha": alpha,
                    "in_sample_rmse_scenario_only": rmse, "in_sample_mae_scenario_only": mae,
                    "leave_one_out_rmse_scenario_only": loo_rmse,
                    "validation_status": "diagnostic_only_target_is_generated_not_observed"},
        "predictions": explanation,
        "uncertainty": {"method": "residual_bootstrap_refit", "draws": bootstrap_draws,
                        "interval": "90_percent_sensitivity_range_not_confidence_interval",
                        "seed": seed},
        "explanation": {"method": "exact_additive_ridge_contributions_not_shap",
                        "baseline": intercept, "feature_contributions": contributions,
                        "warning": "These contributions explain the synthetic scenario surrogate only."},
        "status": model.status,
    }


def cluster_communes(
    zones: pd.DataFrame,
    features: tuple[str, ...] = ("ivs_demo", "ipm", "taux_pauvrete_pct", "population"),
    n_clusters: int = 4,
    seed: int = 2026,
    max_iter: int = 200,
) -> dict[str, Any]:
    """Deterministic standardized k-means for descriptive commune typologies."""
    x = _matrix(zones, tuple(features))
    n = len(x)
    if not 2 <= n_clusters < n:
        raise ValueError("n_clusters must be between 2 and number of communes - 1")
    mean, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1.0
    z = (x - mean) / scale
    rng = np.random.default_rng(seed)
    centers = z[rng.choice(n, size=n_clusters, replace=False)].copy()
    labels = np.zeros(n, dtype=int)
    for _ in range(max_iter):
        dist = ((z[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        updated_labels = dist.argmin(axis=1)
        updated_centers = centers.copy()
        for k in range(n_clusters):
            members = z[updated_labels == k]
            if len(members):
                updated_centers[k] = members.mean(axis=0)
            else:
                farthest = int(np.argmax(dist.min(axis=1)))
                updated_centers[k] = z[farthest]
        if np.array_equal(labels, updated_labels) and np.allclose(centers, updated_centers):
            labels, centers = updated_labels, updated_centers
            break
        labels, centers = updated_labels, updated_centers
    result = pd.DataFrame({
        "zone_id": zones["zone_id"].astype(str) if "zone_id" in zones else zones.index.astype(str),
        "cluster_id": labels + 1,
        "status": "descriptive_cluster_on_mixed_real_indicators_not_health_outcome",
    })
    profiles = result.merge(zones[list(features)].reset_index(drop=True), left_index=True, right_index=True)
    summary = profiles.groupby("cluster_id")[list(features)].mean().round(4).reset_index()
    return {"assignments": result, "profiles": summary,
            "method": "standardized_kmeans_euclidean", "seed": seed,
            "status": "descriptive_unsupervised_typology_not_clinical_classification"}


def optional_shap_explanations(
    model: RidgeModel, background: pd.DataFrame, samples: pd.DataFrame,
    max_background: int = 20,
) -> dict[str, Any]:
    """Use SHAP when installed; clearly report its absence rather than mislabel fallback."""
    try:
        import shap  # type: ignore[import-not-found]
    except ImportError:
        return {"available": False, "method": None,
                "reason": "Optional dependency shap is not installed; use the exact additive ridge contributions returned by fit_demand_surrogate.",
                "status": "not_computed"}
    bg = background.loc[:, model.feature_names].sample(
        n=min(max_background, len(background)), random_state=2026
    )
    xs = samples.loc[:, model.feature_names]
    explainer = shap.KernelExplainer(lambda arr: model.intercept +
        ((np.asarray(arr, float) - model.mean) / model.scale) @ model.coefficients,
        bg.to_numpy(float))
    values = explainer.shap_values(xs.to_numpy(float), nsamples="auto")
    vals = np.asarray(values)
    return {"available": True, "method": "shap.KernelExplainer", "values": vals.tolist(),
            "base_value": np.asarray(explainer.expected_value).tolist(),
            "status": "explanation_of_synthetic_target_surrogate_only"}