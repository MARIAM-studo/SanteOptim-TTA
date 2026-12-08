"""
Indicateurs du diagnostic territorial.

Les indicateurs combinent des données RÉELLES (population RGPH 2024, pauvreté HCP 2024,
établissements MSPS) et des HYPOTHÈSES (temps de trajet, demande). L'indice ivs_demo n'est PAS
l'IVS-TTA officiel (formule non fournie) : c'est un proxy à poids égaux construit sur 4 indicateurs
HCP 2024 (IPM, taux de vulnérabilité, privation d'eau, privation d'années de scolarité).
"""
import pandas as pd

HIGH_VULN_THRESHOLD = 0.6   # hypothèse : zone "fortement vulnérable" si ivs_demo >= 0.6


def coverage_matrix(distances: pd.DataFrame, threshold_min: float) -> pd.DataFrame:
    """a_ij = 1 si la zone i est à moins de `threshold_min` minutes du site j."""
    m = distances.pivot(index="zone_id", columns="site_id", values="temps_min")
    return (m <= threshold_min).astype(int)


def nearest_time(distances: pd.DataFrame, site_ids) -> pd.Series:
    """Temps (min) vers le site le plus proche parmi `site_ids`, pour chaque zone."""
    sub = distances[distances["site_id"].isin(list(site_ids))]
    if sub.empty:
        return pd.Series(dtype=float)
    return sub.groupby("zone_id")["temps_min"].min()


def priority_ranking(zones: pd.DataFrame, distances: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    """
    Classement des zones prioritaires.
    Score de priorité (illustratif) = 0.5 x ivs_demo + 0.5 x éloignement normalisé
    (temps vers la structure existante la plus proche).
    """
    existing = sites.loc[sites["statut"] == "existant", "site_id"]
    t = nearest_time(distances, existing).rename("temps_structure_existante_min")
    df = zones.merge(t, left_on="zone_id", right_index=True, how="left")
    tt = df["temps_structure_existante_min"].fillna(df["temps_structure_existante_min"].max())
    rng = tt.max() - tt.min()
    eloign = (tt - tt.min()) / rng if rng > 0 else tt * 0
    df["score_priorite"] = (0.5 * df["ivs_demo"] + 0.5 * eloign).round(3)
    df["forte_vulnerabilite"] = df["ivs_demo"] >= HIGH_VULN_THRESHOLD
    df = df.sort_values("score_priorite", ascending=False).reset_index(drop=True)
    df["rang_priorite"] = df.index + 1
    return df


def coverage_stats(zones: pd.DataFrame, covered_ids) -> dict:
    covered_ids = set(covered_ids)
    cov = zones["zone_id"].isin(covered_ids)
    hv = zones["ivs_demo"] >= HIGH_VULN_THRESHOLD
    dem_tot = float(zones["demande_simulee"].sum())
    pop_tot = float(zones["population"].sum())
    dem_cov = float(zones.loc[cov, "demande_simulee"].sum())
    pop_cov = float(zones.loc[cov, "population"].sum())
    hv_dem = float(zones.loc[hv, "demande_simulee"].sum())
    return {
        "demande_totale": dem_tot,
        "demande_couverte": dem_cov,
        "demande_non_couverte": dem_tot - dem_cov,
        "taux_couverture_demande": round(dem_cov / dem_tot, 4) if dem_tot else 0.0,
        "population_totale": pop_tot,
        "population_couverte": pop_cov,
        "population_non_couverte": pop_tot - pop_cov,
        "taux_couverture_population": round(pop_cov / pop_tot, 4) if pop_tot else 0.0,
        "zones_couvertes": int(cov.sum()),
        "zones_non_couvertes": int((~cov).sum()),
        "zones_forte_vulnerabilite": int(hv.sum()),
        "zones_forte_vulnerabilite_couvertes": int((cov & hv).sum()),
        "taux_couverture_forte_vulnerabilite": round(float(zones.loc[cov & hv, "demande_simulee"].sum()) / hv_dem, 4) if hv_dem else 0.0,
    }


def dashboard_summary(zones, sites, distances, threshold_min: float = 20) -> dict:
    """Synthèse pour la page Tableau de bord (situation actuelle = structures existantes seules)."""
    existing = sites.loc[sites["statut"] == "existant", "site_id"].tolist()
    a = coverage_matrix(distances, threshold_min)
    covered = a.index[a[existing].sum(axis=1) > 0].tolist() if existing else []
    stats = coverage_stats(zones, covered)
    t = nearest_time(distances, existing)
    by_type = (zones.groupby("zone_type")
               .agg(population=("population", "sum"), demande=("demande_simulee", "sum"),
                    ivs_moyen=("ivs_demo", "mean"), nb_zones=("zone_id", "count"))
               .reset_index())
    by_type["ivs_moyen"] = by_type["ivs_moyen"].round(3)
    return {
        "nb_zones": int(len(zones)),
        "nb_sites_existants": len(existing),
        "nb_sites_candidats": int((sites["statut"] == "candidat").sum()),
        "population_totale": int(zones["population"].sum()),
        "demande_totale": int(zones["demande_simulee"].sum()),
        "ivs_moyen": round(float(zones["ivs_demo"].mean()), 3),
        "seuil_minutes": threshold_min,
        "couverture_actuelle": stats,
        "temps_moyen_structure_existante_min": round(float(t.mean()), 1) if len(t) else None,
        "temps_moyen_pondere_population_min": round(float((t.reindex(zones.zone_id).values * zones.population.values).sum() / zones.population.sum()), 1) if len(t) else None,
        "par_type_zone": by_type.to_dict(orient="records"),
        "data_status": "reel_et_hypotheses",
    }
