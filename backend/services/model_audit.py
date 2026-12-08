"""Spatially grouped model comparison on an explicitly simulated target."""
from __future__ import annotations

from typing import Any
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import (mean_absolute_error, mean_squared_error, r2_score,
                             silhouette_score, davies_bouldin_score)
from sklearn.model_selection import GroupKFold, KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler, StandardScaler
from sklearn.dummy import DummyRegressor

FEATURES = ("population", "ivs_demo", "ipm", "taux_pauvrete_pct")
TARGET = "demande_simulee"


def _matrix(zones: pd.DataFrame, features=FEATURES):
    missing = set(features) - set(zones.columns)
    if missing:
        raise ValueError(f"Missing model features: {sorted(missing)}")
    x = zones.loc[:, features].apply(pd.to_numeric, errors="coerce")
    if x.isna().any().any() or not np.isfinite(x.to_numpy(float)).all():
        raise ValueError("Model features contain missing or non-finite values")
    return x


def spatial_groups(zones: pd.DataFrame, n_splits: int = 3, seed: int = 2026):
    if {"lat", "lon"}.issubset(zones.columns):
        coords = zones[["lat", "lon"]].apply(pd.to_numeric, errors="coerce").to_numpy(float)
        if not np.isfinite(coords).all():
            raise ValueError("Spatial coordinates are missing or invalid")
        k = min(n_splits, max(2, len(zones) // 8))
        groups = KMeans(n_clusters=k, n_init=20, random_state=seed).fit_predict(coords)
        method = "coordinate_kmeans_groups_then_groupkfold"
    elif "province" in zones.columns and zones.province.nunique() >= 2:
        groups = zones.province.astype(str).to_numpy()
        method = "province_groupkfold_only_two_or_more_groups"
    else:
        groups = np.arange(len(zones)) % n_splits
        method = "deterministic_row_folds_no_spatial_coordinates"
    if len(np.unique(groups)) < 2:
        raise ValueError("At least two spatial groups are required")
    return np.asarray(groups), method


def compare_models_spatial(zones: pd.DataFrame, seed: int = 2026) -> dict[str, Any]:
    if TARGET not in zones or "data_status" not in zones:
        raise ValueError("A target and data_status column are required")
    status = zones.data_status.astype(str).str.lower()
    if not status.str.contains("hypothese|synthet|simul", regex=True).all():
        raise ValueError("The exercise target is not marked synthetic/hypothetical in every row")
    x = _matrix(zones)
    y = pd.to_numeric(zones[TARGET], errors="coerce").to_numpy(float)
    if not np.isfinite(y).all() or len(y) < 12:
        raise ValueError("Target must be finite and at least 12 rows are required")
    groups, grouping_method = spatial_groups(zones, seed=seed)
    cv = GroupKFold(n_splits=len(np.unique(groups)))
    models = {
        "mean_baseline": make_pipeline(SimpleImputer(strategy="median"), DummyRegressor(strategy="mean")),
        "ridge": make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=1.0)),
        "random_forest": make_pipeline(SimpleImputer(strategy="median"), RandomForestRegressor(
            n_estimators=300, min_samples_leaf=2, max_features=1.0, random_state=seed, n_jobs=1)),
    }
    predictions, metrics = {}, []
    fold_membership = []
    for fold, (train_idx, test_idx) in enumerate(cv.split(x, y, groups), start=1):
        overlap = set(groups[train_idx]).intersection(groups[test_idx])
        if overlap:
            raise RuntimeError("Spatial leakage: a group appears in train and test")
        fold_membership.append({"fold": fold, "train_ids": zones.iloc[train_idx].zone_id.astype(str).tolist(),
                                "test_ids": zones.iloc[test_idx].zone_id.astype(str).tolist()})
    for name, estimator in models.items():
        pred = cross_val_predict(estimator, x, y, groups=groups, cv=cv, n_jobs=1)
        predictions[name] = pred
        metrics.append({"model": name, "mae": float(mean_absolute_error(y, pred)),
                        "rmse": float(np.sqrt(mean_squared_error(y, pred))),
                        "r2": float(r2_score(y, pred)), "evaluation": "out_of_fold_spatial_groups"})
    best = min((m for m in metrics if m["model"] != "mean_baseline"), key=lambda m: m["mae"])
    selected_name = best["model"]
    estimator = models[selected_name].fit(x, y)
    pred = np.maximum(0.0, estimator.predict(x))
    residuals = y - predictions[selected_name]
    q = float(np.quantile(np.abs(residuals), 0.90, method="higher"))
    interval = {"method": "90pct absolute spatial-CV residual band",
                "lower": np.maximum(0.0, pred - q), "upper": pred + q,
                "half_width": q, "interpretation": "diagnostic empirical range; not a calibrated clinical interval"}
    return {"models": metrics, "selected_model": selected_name, "model": estimator,
            "features": list(FEATURES), "target": TARGET,
            "validation": {"method": grouping_method, "n_groups": int(len(np.unique(groups))),
                           "n_splits": int(len(np.unique(groups))), "folds": fold_membership,
                           "preprocessing_fitted_inside_each_training_fold": True},
            "predictions": pd.DataFrame({"zone_id": zones.zone_id.astype(str),
                "target_simulated": y, "prediction_fitted_for_scenario": pred,
                "spatial_cv_prediction": predictions[selected_name],
                "sensitivity_lower": interval["lower"], "sensitivity_upper": interval["upper"],
                "absolute_spatial_cv_error": np.abs(residuals)}),
            "uncertainty": {k: v for k, v in interval.items() if k not in {"lower", "upper"}},
            "status": "synthetic_target_only_no_clinical_forecast"}


def explain_model_shap(result: dict[str, Any], zones: pd.DataFrame, zone_id: str | None = None) -> dict[str, Any]:
    import shap
    model = result["model"]
    x = _matrix(zones)
    name = result["selected_model"]
    if name == "ridge":
        scaler = model.named_steps["standardscaler"]
        ridge = model.named_steps["ridge"]
        transformed = scaler.transform(x)
        explainer = shap.LinearExplainer(ridge, transformed, feature_perturbation="interventional")
        values = np.asarray(explainer.shap_values(transformed))
        base = float(np.asarray(explainer.expected_value).reshape(-1)[0])
    elif name == "random_forest":
        forest = model.named_steps["randomforestregressor"]
        values = np.asarray(shap.TreeExplainer(forest)(x).values)
        base = float(np.asarray(shap.TreeExplainer(forest).expected_value).reshape(-1)[0])
    else:
        values = np.zeros((len(x), len(FEATURES)), dtype=float)
        base = float(model.predict(x.iloc[:1])[0])
    names = list(FEATURES)
    matches = np.flatnonzero(zones.zone_id.astype(str).to_numpy() == str(zone_id)) if zone_id is not None else np.array([0])
    if len(matches) == 0:
        raise ValueError(f"Unknown zone_id: {zone_id}")
    local_idx = int(matches[0])
    return {"available": True, "method": "SHAP", "model": name, "target_status": result["status"],
            "base_value": base,
            "global_importance": sorted([{"feature": feature, "mean_abs_shap": float(np.abs(values[:, i]).mean())}
                for i, feature in enumerate(names)], key=lambda r: r["mean_abs_shap"], reverse=True),
            "local": {"zone_id": str(zones.iloc[local_idx].zone_id), "prediction": float(model.predict(x.iloc[[local_idx]])[0]),
                      "features": [{"feature": feature, "value": float(x.iloc[local_idx, i]), "shap_value": float(values[local_idx, i])}
                                   for i, feature in enumerate(names)]},
            "warning": "Explanations refer only to the surrogate trained on generated demand."}


def cluster_validation(zones: pd.DataFrame, n_clusters: int = 4, seed: int = 2026) -> dict[str, Any]:
    x = _matrix(zones)
    xz = StandardScaler().fit_transform(x)
    labels = KMeans(n_clusters=n_clusters, n_init=20, random_state=seed).fit_predict(xz)
    unique = np.unique(labels)
    silhouette = float(silhouette_score(xz, labels)) if 1 < len(unique) < len(xz) else None
    db = float(davies_bouldin_score(xz, labels)) if 1 < len(unique) < len(xz) else None
    assignments = pd.DataFrame({"zone_id": zones.zone_id.astype(str), "cluster_id": labels + 1})
    profiles = assignments.join(zones[list(FEATURES)].reset_index(drop=True)).groupby("cluster_id").mean(numeric_only=True).reset_index()
    return {"assignments": assignments, "profiles": profiles,
            "validation": {"silhouette": silhouette, "davies_bouldin": db,
                           "n_clusters_realized": int(len(unique)), "interpretation": "descriptive mixed-indicator groups; not clinical classes"},
            "method": "KMeans_standardized_euclidean", "seed": seed}


def detect_anomalies(zones: pd.DataFrame, seed: int = 2026, contamination: float = 0.05) -> pd.DataFrame:
    x = _matrix(zones)
    if not 0 < contamination <= 0.25:
        raise ValueError("contamination must be in (0, 0.25]")
    pipeline = make_pipeline(RobustScaler(), IsolationForest(contamination=contamination, random_state=seed, n_estimators=300))
    labels = pipeline.fit_predict(x)
    score = pipeline.decision_function(x)
    return pd.DataFrame({"zone_id": zones.zone_id.astype(str), "anomaly_flag": labels < 0,
                         "anomaly_score": score, "status": "statistical_outlier_flag_not_data_error_or_health_diagnosis"})
