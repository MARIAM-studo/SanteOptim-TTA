from services.data_loader import load_all
from services.model_audit import compare_models_spatial, cluster_validation, detect_anomalies, explain_model_shap


def test_spatial_model_comparison_has_baseline_metrics_and_no_group_leakage():
    zones, _, _, _ = load_all()
    result = compare_models_spatial(zones)
    assert {m["model"] for m in result["models"]} == {"mean_baseline", "ridge", "random_forest"}
    assert all({"mae", "rmse", "r2"} <= set(m) for m in result["models"])
    assert result["validation"]["preprocessing_fitted_inside_each_training_fold"]
    for fold in result["validation"]["folds"]:
        assert not set(fold["train_ids"]) & set(fold["test_ids"])
    assert result["uncertainty"]["half_width"] >= 0


def test_cluster_validation_anomalies_and_shap_global_local():
    zones, _, _, _ = load_all()
    cluster = cluster_validation(zones, 4)
    assert cluster["validation"]["silhouette"] is not None
    assert cluster["validation"]["davies_bouldin"] >= 0
    anomaly = detect_anomalies(zones)
    assert len(anomaly) == len(zones) and anomaly.status.str.contains("not_data_error").all()
    model = compare_models_spatial(zones)
    shap = explain_model_shap(model, zones, str(zones.iloc[0].zone_id))
    assert shap["available"] and len(shap["global_importance"]) == 4
    assert shap["local"]["zone_id"] == str(zones.iloc[0].zone_id)
