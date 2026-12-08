"""
Analyses statistiques de SanteOptim-TTA (numpy / pandas uniquement, sans scipy, pour rester installable sous Windows).

Contenu :
  - statistiques descriptives (moyenne, écart-type, quartiles, coefficient de variation, asymétrie) ;
  - comparaison des deux provinces (test de Mann-Whitney, approximation normale) ;
  - corrélations de Spearman avec p-valeurs (approximation t de Student, puis normale) ;
  - cohérence interne de l'indice (alpha de Cronbach, ACP sur les indicateurs standardisés) ;
  - robustesse du classement aux poids (Monte Carlo, poids de Dirichlet) et à la méthode d'agrégation ;
  - incertitude des temps de trajet (Monte Carlo sur le détour et la vitesse) et effet sur la couverture ;
  - inégalités d'accès (indice de Gini des temps, pondéré par la population).
Tous les résultats décrivent des DONNÉES RÉELLES + HYPOTHÈSES : les intervalles reflètent l'incertitude des hypothèses, pas un échantillonnage.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

# Indicateurs HCP 2024 retenus pour l'indice composite (tous orientés : valeur haute = plus vulnérable)
IVS_INDICATORS = {
    "ipm": "Indice de pauvreté multidimensionnelle (IPM = H x A)",
    "taux_vulnerabilite_pct": "Taux de vulnérabilité à la pauvreté (% de la population)",
    "priv_eau": "Privation d'accès à l'eau potable (% de la population)",
    "priv_annees_scolarite": "Privation en années de scolarité (% de la population)",
}
ACCESS_MIN = 5.0


# ---------------------------------------------------------------- indice composite
def minmax(s: pd.Series) -> pd.Series:
    rng = s.max() - s.min()
    return (s - s.min()) / rng if rng > 0 else s * 0.0


def vulnerability_index(df: pd.DataFrame, weights=None, method: str = "minmax") -> pd.Series:
    """Indice composite SanteOptim (ICV). Méthode de référence : min-max puis moyenne pondérée (poids égaux)."""
    cols = list(IVS_INDICATORS)
    w = np.array(weights if weights is not None else [1.0] * len(cols), dtype=float)
    w = w / w.sum()
    X = df[cols].astype(float)
    if method == "minmax":
        N = X.apply(minmax)
    elif method == "zscore":
        N = (X - X.mean()) / X.std(ddof=1)
    elif method == "rang":
        N = X.rank(pct=True)
    elif method == "geometrique":   # moyenne géométrique (moins compensatoire), décalage pour éviter 0
        N = X.apply(minmax) + 0.01
        return pd.Series(np.exp((np.log(N) * w).sum(axis=1)), index=df.index)
    else:
        raise ValueError(method)
    return (N * w).sum(axis=1)


# ---------------------------------------------------------------- outils statistiques
def _rank(a):
    return pd.Series(a).rank().to_numpy()


def _norm_sf(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def _t_pvalue(r, n):
    """p-valeur bilatérale d'une corrélation (statistique t ; loi normale si n > 30, approximation de Student sinon)."""
    if n < 4 or abs(r) >= 1:
        return 0.0 if abs(r) >= 1 else 1.0
    t = r * math.sqrt((n - 2) / (1 - r * r))
    df = n - 2
    # approximation de la loi de Student par une normale corrigée (Abramowitz & Stegun 26.7.8)
    z = t * (1 - 1 / (4 * df)) / math.sqrt(1 + t * t / (2 * df))
    return 2 * _norm_sf(abs(z))


def spearman(x, y) -> tuple[float, float]:
    x, y = np.asarray(x, float), np.asarray(y, float)
    rx, ry = _rank(x), _rank(y)
    r = float(np.corrcoef(rx, ry)[0, 1])
    return r, _t_pvalue(r, len(x))


def mann_whitney(a, b) -> dict:
    a, b = np.asarray(a, float), np.asarray(b, float)
    n1, n2 = len(a), len(b)
    ranks = _rank(np.concatenate([a, b]))
    u1 = ranks[:n1].sum() - n1 * (n1 + 1) / 2
    mu, sigma = n1 * n2 / 2, math.sqrt(n1 * n2 * (n1 + n2 + 1) / 12)
    z = (u1 - mu) / sigma if sigma else 0.0
    return {"U": round(float(u1), 1), "z": round(z, 3), "p_value": round(2 * _norm_sf(abs(z)), 4),
            "effet_r": round(abs(z) / math.sqrt(n1 + n2), 3)}


def cronbach_alpha(X: pd.DataFrame) -> float:
    Z = (X - X.mean()) / X.std(ddof=1)
    k = Z.shape[1]
    return float(k / (k - 1) * (1 - Z.var(ddof=1).sum() / Z.sum(axis=1).var(ddof=1)))


def gini(values, weights=None) -> float:
    v = np.asarray(values, float)
    w = np.ones_like(v) if weights is None else np.asarray(weights, float)
    o = np.argsort(v)
    v, w = v[o], w[o]
    cw = np.cumsum(w) / w.sum()
    cv = np.cumsum(v * w) / (v * w).sum()
    cw0, cv0 = np.concatenate([[0], cw]), np.concatenate([[0], cv])
    return float(1 - np.sum((cw0[1:] - cw0[:-1]) * (cv0[1:] + cv0[:-1])))


def lorenz_curve(values, weights=None) -> dict:
    """Return weighted cumulative population/share points for a Lorenz curve."""
    v = np.asarray(values, dtype=float)
    w = np.ones_like(v) if weights is None else np.asarray(weights, dtype=float)
    if v.ndim != 1 or w.ndim != 1 or len(v) != len(w) or len(v) == 0:
        raise ValueError("values and weights must be non-empty one-dimensional arrays of equal length")
    if not np.isfinite(v).all() or not np.isfinite(w).all() or (v < 0).any() or (w < 0).any():
        raise ValueError("values and weights must be finite and non-negative")
    total = float(np.sum(v * w)); total_weight = float(np.sum(w))
    if total <= 0 or total_weight <= 0:
        raise ValueError("weighted total and total weight must be positive")
    order = np.argsort(v, kind="stable")
    cumulative_population = np.concatenate([[0.0], np.cumsum(w[order]) / total_weight])
    cumulative_value = np.concatenate([[0.0], np.cumsum((v * w)[order]) / total])
    return {"population_share": cumulative_population.tolist(), "value_share": cumulative_value.tolist(),
            "gini": gini(v, w), "n": int(len(v)), "weighting": "population_weighted" if weights is not None else "unweighted",
            "status": "distributional_description_not_causal_or_clinical"}


def describe(s: pd.Series) -> dict:
    s = s.astype(float)
    m, sd = s.mean(), s.std(ddof=1)
    skew = float(((s - m) ** 3).mean() / (s.std(ddof=0) ** 3)) if s.std(ddof=0) > 0 else 0.0
    return {"n": int(s.count()), "moyenne": round(m, 3), "ecart_type": round(sd, 3), "min": round(s.min(), 3),
            "q1": round(s.quantile(.25), 3), "mediane": round(s.median(), 3), "q3": round(s.quantile(.75), 3),
            "max": round(s.max(), 3), "cv": round(sd / m, 3) if m else None, "asymetrie": round(skew, 3)}


# ---------------------------------------------------------------- analyses
def nearest_existing_time(zones, sites, distances) -> pd.Series:
    ex = sites.loc[sites.statut == "existant", "site_id"]
    return distances[distances.site_id.isin(ex)].groupby("zone_id").temps_min.min().reindex(zones.zone_id)


def descriptive_block(zones, sites, distances) -> dict:
    z = zones.copy()
    z["temps_structure_niveau2_min"] = nearest_existing_time(zones, sites, distances).values
    cols = ["population", *IVS_INDICATORS, "taux_pauvrete_pct", "ivs_demo", "demande_simulee", "temps_structure_niveau2_min"]
    desc = {c: describe(z[c]) for c in cols}
    prov = {}
    for c in ["ivs_demo", "ipm", "taux_pauvrete_pct", "temps_structure_niveau2_min"]:
        a = z.loc[z.province == "Chefchaouen", c]
        b = z.loc[z.province == "Ouezzane", c]
        prov[c] = {"mediane_chefchaouen": round(a.median(), 3), "mediane_ouezzane": round(b.median(), 3),
                   **mann_whitney(a, b)}
    return {"descriptives": desc, "comparaison_provinces": prov}


def correlation_block(zones, sites, distances) -> dict:
    z = zones.copy()
    z["temps_structure_niveau2_min"] = nearest_existing_time(zones, sites, distances).values
    cols = [*IVS_INDICATORS, "ivs_demo", "temps_structure_niveau2_min", "population"]
    mat, pv = {}, {}
    for a in cols:
        mat[a], pv[a] = {}, {}
        for b in cols:
            r, p = spearman(z[a], z[b])
            mat[a][b], pv[a][b] = round(r, 3), round(p, 4)
    return {"methode": "Spearman (rangs), p-valeur bilatérale approchée", "n": len(z), "rho": mat, "p_value": pv}


def entropy_weights(df: pd.DataFrame) -> np.ndarray:
    """Objective dispersion weights over min-max standardized indicators; not policy preferences."""
    X = df[list(IVS_INDICATORS)].astype(float).apply(minmax).to_numpy()
    n, k = X.shape
    if n < 2:
        raise ValueError('At least two communes are required for entropy weights.')
    weights=[]
    for j in range(k):
        column=X[:,j]
        total=column.sum()
        if total <= 0:
            weights.append(0.0)
            continue
        p=column/total
        positive=p>0
        entropy=-float(np.sum(p[positive]*np.log(p[positive])))/math.log(n)
        weights.append(max(0.0,1.0-entropy))
    out=np.asarray(weights,float)
    return out/out.sum() if out.sum()>0 else np.full(k,1.0/k)

def index_robustness(zones, n_draws: int = 2000, seed: int = 2024, top_k: int = 10) -> dict:
    X = zones[list(IVS_INDICATORS)].astype(float)
    alpha = cronbach_alpha(X)
    Z = ((X - X.mean()) / X.std(ddof=1)).to_numpy()
    eigval, eigvec = np.linalg.eigh(np.corrcoef(Z, rowvar=False))
    o = np.argsort(eigval)[::-1]
    eigval, eigvec = eigval[o], eigvec[:, o]
    load = eigvec[:, 0] * np.sign(eigvec[:, 0].sum())
    pca_w = np.clip(load, 0, None) ** 2
    base = vulnerability_index(zones)
    base_rank = base.rank(ascending=False)
    e_w = entropy_weights(zones)
    alt = {}
    for name, s in {"zscore": vulnerability_index(zones, method="zscore"),
                    "rang": vulnerability_index(zones, method="rang"),
                    "geometrique": vulnerability_index(zones, method="geometrique"),
                    "poids_ACP": vulnerability_index(zones, weights=pca_w),
                    "poids_entropie": vulnerability_index(zones, weights=e_w),
                    "IPM_seul": zones["ipm"].astype(float)}.items():
        r, _ = spearman(base, s)
        top_overlap = len(set(base.nlargest(top_k).index) & set(s.nlargest(top_k).index))
        alt[name] = {"spearman_vs_reference": round(r, 3), f"communes_communes_top{top_k}": top_overlap}
    # Monte Carlo : poids tirés d'une loi de Dirichlet(1,1,1,1)
    rng = np.random.default_rng(seed)
    N = X.apply(minmax).to_numpy()
    W = rng.dirichlet(np.ones(N.shape[1]), size=n_draws)
    S = N @ W.T                                     # communes x tirages
    rhos = np.array([np.corrcoef(base_rank, pd.Series(S[:, k]).rank(ascending=False))[0, 1] for k in range(n_draws)])
    ranks = pd.DataFrame(S).rank(ascending=False).to_numpy()
    in_top = (ranks <= top_k).mean(axis=1)
    per = pd.DataFrame({"zone_id": zones.zone_id, "zone_name": zones.zone_name,
                        "rang_reference": base_rank.astype(int).values,
                        "rang_median_mc": np.median(ranks, axis=1),
                        "rang_p05": np.percentile(ranks, 5, axis=1), "rang_p95": np.percentile(ranks, 95, axis=1),
                        f"freq_top{top_k}": in_top.round(3)}).sort_values("rang_reference")
    return {
        "formule": "ICV_i = (1/4) * somme_k (x_ik - min_k) / (max_k - min_k), k = IPM, taux de vulnérabilité, privation eau, privation années de scolarité (HCP 2024)",
        "cronbach_alpha": round(alpha, 3),
        "acp_part_variance_axe1": round(float(eigval[0] / eigval.sum()), 3),
        "acp_charges_axe1": {k: round(float(v), 3) for k, v in zip(IVS_INDICATORS, load)},
        "poids_acp_normalises": {k: round(float(v), 3) for k, v in zip(IVS_INDICATORS, pca_w / pca_w.sum())},
        "poids_entropie_normalises": {k: round(float(v), 3) for k, v in zip(IVS_INDICATORS, e_w)},
        "methodes_alternatives": alt,
        "monte_carlo_poids": {"tirages": n_draws, "loi": "Dirichlet(1,1,1,1)",
                              "spearman_median": round(float(np.median(rhos)), 3),
                              "spearman_p05": round(float(np.percentile(rhos, 5)), 3),
                              "spearman_min": round(float(rhos.min()), 3)},
        "stabilite_par_commune": per.round(2).to_dict(orient="records"),
    }


def travel_time_uncertainty(zones, sites, distances, open_sets: dict, threshold: float,
                            n_draws: int = 1000, seed: int = 2024,
                            detour_range=(0.85, 1.15), speed_range=(0.8, 1.2)) -> dict:
    """Monte Carlo : t' = (t - 5) x m_detour / m_vitesse + 5. Les sites ouverts sont fixés (solutions des scénarios)."""
    rng = np.random.default_rng(seed)
    T = distances.pivot(index="zone_id", columns="site_id", values="temps_min").reindex(zones.zone_id)
    dem = zones.set_index("zone_id").demande_simulee.reindex(T.index).to_numpy(float)
    pop = zones.set_index("zone_id").population.reindex(T.index).to_numpy(float)
    md = rng.uniform(*detour_range, n_draws)
    ms = rng.uniform(*speed_range, n_draws)
    out = {}
    for name, sites_open in open_sets.items():
        tmin = T[list(sites_open)].min(axis=1).to_numpy() if sites_open else np.full(len(T), np.inf)
        cov_d, cov_p = [], []
        for a, b in zip(md, ms):
            c = ((tmin - ACCESS_MIN) * a / b + ACCESS_MIN) <= threshold
            cov_d.append(dem[c].sum() / dem.sum())
            cov_p.append(pop[c].sum() / pop.sum())
        cov_d, cov_p = np.array(cov_d), np.array(cov_p)
        point = float(dem[tmin <= threshold].sum() / dem.sum())
        out[name] = {"valeur_reference": round(point, 4),
                     "moyenne": round(float(cov_d.mean()), 4),
                     "ic95_bas": round(float(np.percentile(cov_d, 2.5)), 4),
                     "ic95_haut": round(float(np.percentile(cov_d, 97.5)), 4),
                     "population_ic95": [round(float(np.percentile(cov_p, 2.5)), 4), round(float(np.percentile(cov_p, 97.5)), 4)]}
    return {"tirages": n_draws, "multiplicateur_detour": list(detour_range), "multiplicateur_vitesse": list(speed_range),
            "seuil_minutes": threshold, "resultats": out,
            "lecture": "Intervalle à 95 % des couvertures obtenues quand le détour et la vitesse varient dans les plages indiquées (incertitude des hypothèses, pas un intervalle d'échantillonnage)."}


def access_inequality(zones, sites, distances) -> dict:
    t = nearest_existing_time(zones, sites, distances)
    pop = zones.set_index("zone_id").population.reindex(t.index)
    hv = zones.set_index("zone_id").ivs_demo.reindex(t.index) >= 0.6
    r, p = spearman(zones.ivs_demo, t.values)
    return {"gini_temps_pondere_population": round(gini(t.values, pop.values), 3),
            "temps_moyen_communes_tres_vulnerables": round(float(t[hv].mean()), 1),
            "temps_moyen_autres_communes": round(float(t[~hv].mean()), 1),
            "spearman_vulnerabilite_temps": {"rho": round(r, 3), "p_value": round(p, 4)}}


def statistics_summary(zones, sites, distances, open_sets: dict, threshold: float, n_draws: int = 500) -> dict:
    return {
        "data_status": "reel_et_hypotheses",
        **descriptive_block(zones, sites, distances),
        "correlations": correlation_block(zones, sites, distances),
        "indice": index_robustness(zones, n_draws=n_draws),
        "incertitude_temps": travel_time_uncertainty(zones, sites, distances, open_sets, threshold, n_draws=n_draws),
        "inegalites_acces": access_inequality(zones, sites, distances),
    }
