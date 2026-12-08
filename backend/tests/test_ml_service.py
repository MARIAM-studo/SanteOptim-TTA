import numpy as np
import pandas as pd
import pytest

from services.ml import cluster_communes, fit_demand_surrogate


def _zones(n=30):
    rng = np.random.default_rng(12)
    population = rng.integers(1000, 30000, size=n)
    ivs = rng.uniform(.1, .9, size=n)
    return pd.DataFrame({
        "zone_id": [f"Z{i:02d}" for i in range(n)],
        "population": population,
        "ivs_demo": ivs,
        "ipm": rng.uniform(.01, .2, size=n),
        "taux_pauvrete_pct": rng.uniform(1, 25, size=n),
        "demande_simulee": population * (0.9 + 0.2 * ivs),
        "data_status": "reel(population,IVS)+hypothese(demande)",
    })


def test_demand_surrogate_labels_simulated_target_and_additive_explanation():
    zones = _zones()
    result = fit_demand_surrogate(zones, bootstrap_draws=80, seed=4)
    assert result["status"] == "scenario_surrogate_only_synthetic_target"
    assert result["metrics"]["validation_status"].startswith("diagnostic_only")
    assert result["uncertainty"]["interval"].endswith("not_confidence_interval")
    pred = result["predictions"]
    contrib = [c for c in pred.columns if c.startswith("contribution_")]
    approx = result["explanation"]["baseline"] + pred[contrib].sum(axis=1)
    assert np.allclose(approx, pred.prediction_scenario, atol=1e-7)


def test_surrogate_rejects_unlabeled_real_target_and_missing_values():
    zones = _zones()
    zones["data_status"] = "real_observation"
    with pytest.raises(ValueError, match="synthetic"):
        fit_demand_surrogate(zones, bootstrap_draws=50)
    zones = _zones()
    zones.loc[0, "ipm"] = np.nan
    with pytest.raises(ValueError, match="no automatic imputation"):
        fit_demand_surrogate(zones, bootstrap_draws=50)


def test_commune_clustering_is_reproducible_and_descriptive():
    zones = _zones()
    a = cluster_communes(zones, n_clusters=4, seed=9)
    b = cluster_communes(zones, n_clusters=4, seed=9)
    pd.testing.assert_frame_equal(a["assignments"], b["assignments"])
    assert len(a["assignments"]) == len(zones)
    assert a["status"] == "descriptive_unsupervised_typology_not_clinical_classification"