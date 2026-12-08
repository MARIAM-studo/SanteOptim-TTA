"""Tests des indicateurs et des scénarios."""
import pytest

from services.data_loader import load_all
from services.indicators import coverage_stats, dashboard_summary, priority_ranking
from services.scenarios import compare_scenarios


@pytest.fixture(scope="module")
def data():
    return load_all()


def test_data_shape(data):
    z, s, d, sc = data
    assert len(z) == 45
    assert (s.statut == "candidat").sum() == 17
    assert len(d) == len(z) * len(s)
    assert len(sc) == 3


def test_totals(data):
    z, s, d, sc = data
    dash = dashboard_summary(z, s, d)
    assert dash["population_totale"] == z.population.sum()
    assert dash["demande_totale"] == z.demande_simulee.sum()
    c = dash["couverture_actuelle"]
    assert c["demande_couverte"] + c["demande_non_couverte"] == pytest.approx(c["demande_totale"])
    assert 0 <= c["taux_couverture_demande"] <= 1


def test_coverage_stats_extremes(data):
    z, *_ = data
    assert coverage_stats(z, [])["taux_couverture_demande"] == 0
    assert coverage_stats(z, z.zone_id)["taux_couverture_demande"] == 1


def test_priority_ranking(data):
    z, s, d, sc = data
    r = priority_ranking(z, d, s)
    assert list(r.rang_priorite) == list(range(1, 46))
    assert r.score_priorite.is_monotonic_decreasing
    assert r.score_priorite.between(0, 1).all()


def test_scenarios_are_coherent(data):
    z, s, d, sc = data
    res = compare_scenarios(z, s, d, sc)
    rows = res["comparaison"]
    taux = [r["taux_couverture_demande"] for r in rows]
    assert taux == sorted(taux), "S1 <= S2 <= S3 attendu (budgets et K croissants, même seuil)"
    for r, (_, p) in zip(rows, sc.iterrows()):
        assert r["cout_total_mmad"] <= p.budget_mmad
        assert len(r["sites_selectionnes"]) <= p.max_sites
