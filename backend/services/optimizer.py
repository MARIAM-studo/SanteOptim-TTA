"""
Modèle MCLP (Maximum Covering Location Problem) avec PuLP.

Formulation de base (voir documentation/mclp_methodology.md) :

    max   sum_i  w_i * y_i  -  eps * sum_j c_j * x_j
    s.c.  sum_j x_j                <= K          (nombre maximal de nouveaux sites)
          sum_j c_j * x_j          <= B          (budget)
          y_i <= E_i + sum_{j in N_i} x_j        (zone couverte seulement si un site accessible est ouvert)
          x_j, y_i binaires

    w_i : demande simulée de la zone i (option : demande x (1 + IVS))
    N_i : sites candidats j tels que temps_ij <= seuil  (a_ij = 1)
    E_i : 1 si une structure EXISTANTE couvre déjà la zone i (structures toujours ouvertes)
    eps : très petit coefficient de départage -> à couverture égale, la solution la moins chère

Extension CAPACITAIRE (fonction solve_capacitated_mclp) :
    variables z_ij in [0,1] = part de la demande de i servie par j
    sum_j z_ij <= 1 ;  z_ij <= a_ij * x_j ;  sum_i d_i z_ij <= cap_j * x_j
    max sum_i sum_j w_i z_ij
Le MCLP de base N'intègre PAS les capacités : il indique seulement si une zone est à
portée d'un site ouvert. Un contrôle a posteriori des charges est fourni à titre indicatif.
"""
from __future__ import annotations

import time

import pandas as pd
import pulp

from .indicators import HIGH_VULN_THRESHOLD, coverage_matrix, coverage_stats

EPS_COST = 1e-3   # départage par le coût (inférieur à 1 unité de demande)


class OptimizationError(ValueError):
    """Paramètres ou données incompatibles avec l'optimisation."""


def _solver():
    if pulp.PULP_CBC_CMD().available():
        return pulp.PULP_CBC_CMD(msg=False, timeLimit=60)
    if pulp.HiGHS().available():   # solution de repli
        return pulp.HiGHS(msg=False, timeLimit=60)
    raise OptimizationError("Aucun solveur MILP disponible (CBC ou HiGHS). Réinstallez pulp==2.9.0.")


def _check_params(budget, max_sites, threshold):
    if budget is None or budget < 0:
        raise OptimizationError("Le budget doit être positif ou nul.")
    if max_sites is None or max_sites < 0 or int(max_sites) != max_sites:
        raise OptimizationError("Le nombre maximal de sites doit être un entier positif ou nul.")
    if threshold is None or threshold <= 0:
        raise OptimizationError("Le seuil d'accessibilité doit être strictement positif (en minutes).")


def _weights(zones: pd.DataFrame, ponderation: str) -> pd.Series:
    w = zones.set_index("zone_id")["demande_simulee"].astype(float)
    if ponderation == "demande_x_vulnerabilite":
        w = w * (1 + zones.set_index("zone_id")["ivs_demo"])
    elif ponderation != "demande":
        raise OptimizationError("ponderation doit valoir 'demande' ou 'demande_x_vulnerabilite'.")
    return w


def _prepare(zones, sites, distances, threshold, include_existing, excluded_sites):
    excluded_sites = set(excluded_sites or [])
    a = coverage_matrix(distances, threshold).reindex(index=zones["zone_id"], columns=sites["site_id"]).fillna(0).astype(int)
    existing = sites.loc[sites["statut"] == "existant", "site_id"].tolist() if include_existing else []
    candidates = [s for s in sites.loc[sites["statut"] == "candidat", "site_id"] if s not in excluded_sites]
    return a, existing, candidates


def _capacity_check(zones, sites, distances, open_sites, covered_zone_ids):
    """Contrôle a posteriori (MCLP de base) : chaque zone couverte affectée au site ouvert le plus proche."""
    if not open_sites:
        return []
    d = distances[distances["site_id"].isin(open_sites) & distances["zone_id"].isin(covered_zone_ids)]
    nearest = d.loc[d.groupby("zone_id")["temps_min"].idxmin()]
    dem = zones.set_index("zone_id")["demande_simulee"]
    load = nearest.assign(dem=nearest["zone_id"].map(dem)).groupby("site_id")["dem"].sum()
    out = []
    for _, s in sites[sites["site_id"].isin(open_sites)].iterrows():
        charge = float(load.get(s.site_id, 0.0))
        out.append({
            "site_id": s.site_id, "capacite_annuelle": float(s.capacite_annuelle),
            "charge_affectee": charge,
            "taux_utilisation": round(charge / s.capacite_annuelle, 3) if s.capacite_annuelle else None,
            "surcharge": charge > s.capacite_annuelle,
        })
    return out


def solve_mclp(zones, sites, distances, budget, max_sites, threshold,
               include_existing=True, ponderation="demande", excluded_sites=None) -> dict:
    """Résout le MCLP de base. Retourne un dictionnaire JSON-sérialisable."""
    _check_params(budget, max_sites, threshold)
    t0 = time.perf_counter()
    a, existing, candidates = _prepare(zones, sites, distances, threshold, include_existing, excluded_sites)
    w = _weights(zones, ponderation)
    cost = sites.set_index("site_id")["cout_installation_mmad"].astype(float)
    Z = zones["zone_id"].tolist()

    prob = pulp.LpProblem("MCLP_SanteOptim", pulp.LpMaximize)
    x = {j: pulp.LpVariable(f"x_{j}", cat="Binary") for j in candidates}
    y = {i: pulp.LpVariable(f"y_{i}", cat="Binary") for i in Z}

    prob += (pulp.lpSum(w[i] * y[i] for i in Z) - EPS_COST * pulp.lpSum(cost[j] * x[j] for j in candidates))
    prob += pulp.lpSum(x.values()) <= int(max_sites), "nb_max_sites"
    prob += pulp.lpSum(cost[j] * x[j] for j in candidates) <= float(budget), "budget"
    for i in Z:
        e_i = 1 if any(a.at[i, j] for j in existing) else 0
        prob += y[i] <= e_i + pulp.lpSum(x[j] for j in candidates if a.at[i, j] == 1), f"couverture_{i}"

    prob.solve(_solver())
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise OptimizationError(f"Le solveur n'a pas trouvé de solution optimale (statut : {status}).")

    selected = [j for j in candidates if x[j].value() is not None and x[j].value() > 0.5]
    open_sites = existing + selected
    covered = [i for i in Z if y[i].value() is not None and y[i].value() > 0.5]
    return _build_result(zones, sites, distances, a, existing, selected, covered, threshold,
                         budget, max_sites, include_existing, ponderation, status,
                         time.perf_counter() - t0, model="MCLP de base (sans capacités)",
                         capacity=_capacity_check(zones, sites, distances, open_sites, covered))


def solve_capacitated_mclp(zones, sites, distances, budget, max_sites, threshold,
                           include_existing=True, ponderation="demande", excluded_sites=None) -> dict:
    """Extension capacitaire : la demande servie par un site ne peut pas dépasser sa capacité."""
    _check_params(budget, max_sites, threshold)
    t0 = time.perf_counter()
    a, existing, candidates = _prepare(zones, sites, distances, threshold, include_existing, excluded_sites)
    w = _weights(zones, ponderation)
    dem = zones.set_index("zone_id")["demande_simulee"].astype(float)
    cap = sites.set_index("site_id")["capacite_annuelle"].astype(float)
    cost = sites.set_index("site_id")["cout_installation_mmad"].astype(float)
    Z = zones["zone_id"].tolist()
    J = existing + candidates

    prob = pulp.LpProblem("MCLP_capacitaire", pulp.LpMaximize)
    x = {j: pulp.LpVariable(f"x_{j}", cat="Binary") for j in candidates}
    pairs = [(i, j) for i in Z for j in J if a.at[i, j] == 1]
    z = {(i, j): pulp.LpVariable(f"z_{i}_{j}", lowBound=0, upBound=1) for (i, j) in pairs}
    is_open = lambda j: 1 if j in existing else x[j]  # noqa: E731

    prob += (pulp.lpSum(w[i] * z[i, j] for (i, j) in pairs) - EPS_COST * pulp.lpSum(cost[j] * x[j] for j in candidates))
    prob += pulp.lpSum(x.values()) <= int(max_sites), "nb_max_sites"
    prob += pulp.lpSum(cost[j] * x[j] for j in candidates) <= float(budget), "budget"
    for i in Z:
        prob += pulp.lpSum(z[i, j] for j in J if (i, j) in z) <= 1, f"part_max_{i}"
    for (i, j) in pairs:
        if j in candidates:
            prob += z[i, j] <= x[j], f"ouvert_{i}_{j}"
    for j in J:
        prob += pulp.lpSum(dem[i] * z[i, jj] for (i, jj) in pairs if jj == j) <= cap[j] * is_open(j), f"capacite_{j}"

    prob.solve(_solver())
    status = pulp.LpStatus[prob.status]
    if status != "Optimal":
        raise OptimizationError(f"Le solveur n'a pas trouvé de solution optimale (statut : {status}).")

    selected = [j for j in candidates if x[j].value() > 0.5]
    served = {i: sum((z[i, j].value() or 0) for j in J if (i, j) in z) for i in Z}
    covered = [i for i in Z if served[i] >= 0.999]
    res = _build_result(zones, sites, distances, a, existing, selected, covered, threshold, budget,
                        max_sites, include_existing, ponderation, status, time.perf_counter() - t0,
                        model="MCLP capacitaire (extension)", capacity=[])
    dem_served = sum(dem[i] * served[i] for i in Z)
    res["indicateurs"]["demande_servie_capacitaire"] = round(float(dem_served), 0)
    res["indicateurs"]["taux_demande_servie_capacitaire"] = round(float(dem_served / dem.sum()), 4)
    for zr in res["zones"]:
        zr["part_demande_servie"] = round(float(served[zr["zone_id"]]), 3)
    load = {j: sum(dem[i] * (z[i, jj].value() or 0) for (i, jj) in pairs if jj == j) for j in existing + selected}
    res["controle_capacites"] = [{
        "site_id": j, "capacite_annuelle": float(cap[j]), "charge_affectee": round(float(load[j]), 0),
        "taux_utilisation": round(float(load[j] / cap[j]), 3) if cap[j] else None,
        "surcharge": bool(load[j] > cap[j] * (1 + 1e-6) + 1e-3)} for j in existing + selected]
    return res


def _build_result(zones, sites, distances, a, existing, selected, covered, threshold, budget,
                  max_sites, include_existing, ponderation, status, elapsed, model, capacity):
    open_sites = existing + selected
    s_idx = sites.set_index("site_id")
    tmat = distances.pivot(index="zone_id", columns="site_id", values="temps_min")
    zones_out = []
    for _, zr in zones.iterrows():
        i = zr.zone_id
        covering = [j for j in open_sites if a.at[i, j] == 1]
        t_near = float(tmat.loc[i, open_sites].min()) if open_sites else None
        zones_out.append({
            "zone_id": i, "zone_name": zr.zone_name, "zone_type": zr.zone_type,
            "population": int(zr.population), "demande_simulee": int(zr.demande_simulee),
            "ivs_demo": float(zr.ivs_demo), "forte_vulnerabilite": bool(zr.ivs_demo >= HIGH_VULN_THRESHOLD),
            "couverte": i in covered, "sites_couvrants": covering,
            "temps_site_ouvert_le_plus_proche_min": round(t_near, 1) if t_near is not None else None,
        })
    sel_out = []
    for j in selected:
        s = s_idx.loc[j]
        sel_out.append({
            "site_id": j, "site_name": s.site_name, "type_site": s.type_site,
            "cout_installation_mmad": float(s.cout_installation_mmad),
            "capacite_annuelle": int(s.capacite_annuelle),
            "zones_a_portee": [i for i in zones.zone_id if a.at[i, j] == 1],
        })
    base_cov = [i for i in zones.zone_id if any(a.at[i, j] for j in existing)]
    stats = coverage_stats(zones, covered)
    base_stats = coverage_stats(zones, base_cov)
    total_cost = round(sum(float(s_idx.loc[j, "cout_installation_mmad"]) for j in selected), 2)
    return {
        "modele": model,
        "statut_solveur": status,
        "temps_resolution_s": round(elapsed, 3),
        "parametres": {"budget_mmad": budget, "max_sites": int(max_sites), "seuil_minutes": threshold,
                       "inclure_existants": include_existing, "ponderation": ponderation},
        "sites_existants": existing,
        "sites_selectionnes": sel_out,
        "nb_sites_selectionnes": len(selected),
        "cout_total_mmad": total_cost,
        "budget_restant_mmad": round(budget - total_cost, 2),
        "indicateurs": stats,
        "situation_sans_nouveaux_sites": base_stats,
        "gain_demande_couverte": stats["demande_couverte"] - base_stats["demande_couverte"],
        "zones": zones_out,
        "controle_capacites": capacity,
        "avertissement": "Résultat SIMULÉ (données réelles + hypothèses sur temps, coûts et capacités). Ce n'est pas une observation de terrain.",
    }
