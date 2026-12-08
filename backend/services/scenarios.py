"""Exécution et comparaison des scénarios (chaque scénario est RÉSOLU par le MCLP, rien n'est préenregistré)."""
import pandas as pd

from .optimizer import solve_capacitated_mclp, solve_mclp


def scenario_params(scenarios: pd.DataFrame, scenario_id: str) -> dict:
    row = scenarios[scenarios["scenario_id"] == scenario_id]
    if row.empty:
        raise KeyError(f"Scénario inconnu : {scenario_id}")
    r = row.iloc[0]
    return {"budget": float(r.budget_mmad), "max_sites": int(r.max_sites),
            "threshold": float(r.seuil_minutes), "include_existing": bool(r.inclure_existants)}


def compare_scenarios(zones, sites, distances, scenarios, scenario_ids=None,
                      ponderation="demande", capacitaire=False) -> dict:
    ids = scenario_ids or scenarios["scenario_id"].tolist()
    solver = solve_capacitated_mclp if capacitaire else solve_mclp
    rows, details = [], []
    for sid in ids:
        p = scenario_params(scenarios, sid)
        res = solver(zones, sites, distances, p["budget"], p["max_sites"], p["threshold"],
                     include_existing=p["include_existing"], ponderation=ponderation)
        meta = scenarios[scenarios["scenario_id"] == sid].iloc[0]
        ind = res["indicateurs"]
        rows.append({
            "scenario_id": sid, "nom": meta.nom,
            "budget_mmad": p["budget"], "max_sites": p["max_sites"], "seuil_minutes": p["threshold"],
            "sites_selectionnes": [s["site_id"] for s in res["sites_selectionnes"]],
            "cout_total_mmad": res["cout_total_mmad"],
            "demande_couverte": ind["demande_couverte"],
            "demande_non_couverte": ind["demande_non_couverte"],
            "taux_couverture_demande": ind["taux_couverture_demande"],
            "population_couverte": ind["population_couverte"],
            "population_non_couverte": ind["population_non_couverte"],
            "taux_couverture_population": ind["taux_couverture_population"],
            "taux_demande_servie_capacitaire": ind.get("taux_demande_servie_capacitaire"),
            "communes_tres_vulnerables_non_couvertes": [z["zone_id"] for z in res["zones"] if z["forte_vulnerabilite"] and not z["couverte"]],
            "zones_couvertes": ind["zones_couvertes"],
            "zones_forte_vulnerabilite_couvertes": ind["zones_forte_vulnerabilite_couvertes"],
            "zones_forte_vulnerabilite": ind["zones_forte_vulnerabilite"],
            "taux_couverture_forte_vulnerabilite": ind["taux_couverture_forte_vulnerabilite"],
            "gain_demande_couverte": res["gain_demande_couverte"],
            "zones_non_couvertes": [z["zone_id"] for z in res["zones"] if not z["couverte"]],
            "cout_par_1000_demandes_gagnees_mmad": round(res["cout_total_mmad"] / (res["gain_demande_couverte"] / 1000), 3)
            if res["gain_demande_couverte"] > 0 else None,
        })
        details.append(res)
    # zones non couvertes dans TOUS les scénarios -> à signaler aux décideurs
    never = set.intersection(*[set(r["zones_non_couvertes"]) for r in rows]) if rows else set()
    return {"comparaison": rows, "zones_jamais_couvertes": sorted(never), "details": details,
            "modele": details[0]["modele"] if details else None,
            "avertissement": "Comparaison SIMULÉE : communes, population, pauvreté et établissements réels ; temps de trajet, coûts, capacités et candidats = hypothèses."}


def sensitivity(zones, sites, distances, budget, max_sites, thresholds=(10, 15, 20, 30, 45), ks=(0, 1, 2, 3, 4, 5, 6, 7, 8)):
    """Analyses de sensibilité : couverture selon le seuil, puis selon K."""
    by_t = [{"seuil_minutes": t, "taux_couverture_demande":
             solve_mclp(zones, sites, distances, budget, max_sites, t)["indicateurs"]["taux_couverture_demande"]}
            for t in thresholds]
    by_k = [{"max_sites": k, "taux_couverture_demande":
             solve_mclp(zones, sites, distances, 1e6, k, 20)["indicateurs"]["taux_couverture_demande"]}
            for k in ks]
    return {"par_seuil": by_t, "par_nombre_sites": by_k}
