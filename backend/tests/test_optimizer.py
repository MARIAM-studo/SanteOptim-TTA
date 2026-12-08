"""Tests du modèle MCLP (base + extension capacitaire)."""
import itertools

import pandas as pd
import pytest

from services.data_loader import DataValidationError, load_all, validate
from services.indicators import coverage_matrix
from services.optimizer import OptimizationError, solve_capacitated_mclp, solve_mclp


@pytest.fixture(scope="module")
def data():
    z, s, d, sc = load_all()
    return z, s, d


def brute_force_best(z, s, d, budget, k, threshold):
    """Énumération exhaustive des combinaisons de candidats (<= k) pour vérifier l'optimalité du solveur."""
    a = coverage_matrix(d, threshold)
    existing = s.loc[s.statut == "existant", "site_id"].tolist()
    cands = s.loc[s.statut == "candidat"].reset_index(drop=True)
    dem = z.set_index("zone_id")["demande_simulee"].reindex(a.index).to_numpy()
    base = a[existing].to_numpy().any(axis=1)
    cov = a[cands.site_id.tolist()].to_numpy().astype(bool)
    cost = cands.cout_installation_mmad.to_numpy()
    best = 0
    for r in range(0, k + 1):
        for combo in itertools.combinations(range(len(cands)), r):
            if cost[list(combo)].sum() > budget + 1e-9:
                continue
            covered = base | cov[:, list(combo)].any(axis=1) if combo else base
            best = max(best, dem[covered].sum())
    return best


@pytest.mark.parametrize("budget,k,threshold", [(20, 2, 20), (40, 4, 20), (70, 7, 20), (15, 3, 15), (100, 6, 30)])
def test_optimal_vs_brute_force(data, budget, k, threshold):
    z, s, d = data
    res = solve_mclp(z, s, d, budget, k, threshold)
    assert res["statut_solveur"] == "Optimal"
    assert res["indicateurs"]["demande_couverte"] == pytest.approx(brute_force_best(z, s, d, budget, k, threshold))


def test_constraints_respected(data):
    z, s, d = data
    for budget, k in [(10, 1), (25, 3), (40, 2), (70, 6)]:
        res = solve_mclp(z, s, d, budget, k, 20)
        assert res["nb_sites_selectionnes"] <= k
        assert res["cout_total_mmad"] <= budget + 1e-9


def test_covered_zones_are_really_within_threshold(data):
    z, s, d = data
    res = solve_mclp(z, s, d, 40, 4, 20)
    open_sites = res["sites_existants"] + [x["site_id"] for x in res["sites_selectionnes"]]
    t = d.set_index(["zone_id", "site_id"])["temps_min"]
    for zr in res["zones"]:
        within = any(t[(zr["zone_id"], j)] <= 20 for j in open_sites)
        assert zr["couverte"] == within


def test_no_selectable_site(data):
    z, s, d = data
    cands = s.loc[s.statut == "candidat", "site_id"].tolist()
    res = solve_mclp(z, s, d, 100, 5, 20, excluded_sites=cands)
    assert res["nb_sites_selectionnes"] == 0
    assert res["gain_demande_couverte"] == 0


def test_k_zero_equals_baseline(data):
    z, s, d = data
    res = solve_mclp(z, s, d, 100, 0, 20)
    assert res["indicateurs"]["demande_couverte"] == res["situation_sans_nouveaux_sites"]["demande_couverte"]


def test_insufficient_budget(data):
    z, s, d = data
    min_cost = s.loc[s.statut == "candidat", "cout_installation_mmad"].min()
    res = solve_mclp(z, s, d, min_cost - 0.1, 5, 20)
    assert res["nb_sites_selectionnes"] == 0
    assert res["cout_total_mmad"] == 0


def test_without_existing_and_without_sites_nothing_covered(data):
    z, s, d = data
    res = solve_mclp(z, s, d, 0, 0, 20, include_existing=False)
    assert res["indicateurs"]["demande_couverte"] == 0


def test_threshold_monotonicity(data):
    z, s, d = data
    vals = [solve_mclp(z, s, d, 40, 4, t)["indicateurs"]["demande_couverte"] for t in (10, 15, 20, 30, 60)]
    assert vals == sorted(vals)


def test_more_sites_never_worse(data):
    z, s, d = data
    vals = [solve_mclp(z, s, d, 1000, k, 20)["indicateurs"]["demande_couverte"] for k in range(0, 9)]
    assert vals == sorted(vals)


def test_huge_threshold_covers_everything(data):
    z, s, d = data
    res = solve_mclp(z, s, d, 0, 0, 10_000)
    assert res["indicateurs"]["taux_couverture_demande"] == 1.0


def test_vulnerability_weighting_runs(data):
    z, s, d = data
    res = solve_mclp(z, s, d, 40, 4, 20, ponderation="demande_x_vulnerabilite")
    assert res["statut_solveur"] == "Optimal"


@pytest.mark.parametrize("budget,k,t", [(-1, 2, 20), (10, -1, 20), (10, 2, 0), (10, 1.5, 20)])
def test_invalid_parameters(data, budget, k, t):
    z, s, d = data
    with pytest.raises(OptimizationError):
        solve_mclp(z, s, d, budget, k, t)


def test_invalid_weighting(data):
    z, s, d = data
    with pytest.raises(OptimizationError):
        solve_mclp(z, s, d, 10, 1, 20, ponderation="inconnue")


def test_capacitated_respects_capacities(data):
    z, s, d = data
    res = solve_capacitated_mclp(z, s, d, 70, 6, 20)
    assert res["statut_solveur"] == "Optimal"
    for c in res["controle_capacites"]:
        assert c["charge_affectee"] <= c["capacite_annuelle"] + 1
    # la demande servie avec capacités ne peut pas dépasser la demande couverte sans capacités
    base = solve_mclp(z, s, d, 70, 6, 20)
    assert res["indicateurs"]["demande_servie_capacitaire"] <= base["indicateurs"]["demande_couverte"] + 1


# ---------- données incohérentes ----------
def test_incoherent_negative_population(data):
    z, s, d = data
    z2 = z.copy(); z2.loc[0, "population"] = -5
    with pytest.raises(DataValidationError):
        validate(z2, s, d)


def test_incoherent_unknown_site_in_distances(data):
    z, s, d = data
    d2 = d.copy(); d2.loc[0, "site_id"] = "X99"
    with pytest.raises(DataValidationError):
        validate(z, s, d2)


def test_incoherent_duplicate_zone(data):
    z, s, d = data
    z2 = pd.concat([z, z.iloc[[0]]], ignore_index=True)
    with pytest.raises(DataValidationError):
        validate(z2, s, d)


def test_incoherent_missing_pairs(data):
    z, s, d = data
    with pytest.raises(DataValidationError):
        validate(z, s, d.iloc[:-1])
