"""
Audit scientifique et technique de SanteOptim-TTA (07/12/2026).

Recalcule INDÉPENDAMMENT (numpy, sans passer par le moteur PuLP) les grandeurs clés, puis les compare
aux résultats du moteur. Écrit tout dans results/audit/ :
  audit_donnees.json, audit_indice.json, stabilite_classement.csv, audit_temps.json,
  audit_mclp.json, comparaison_scenarios_detaillee.csv, robustesse_selection_sites.csv,
  statistiques.json, synthese_audit.md
Lancement : python scripts/audit_scientifique.py
"""
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
from build_real_dataset import PROFILE, ACCESS_MIN, haversine, key  # noqa: E402
from services.data_loader import load_all  # noqa: E402
from services.optimizer import solve_mclp  # noqa: E402
from services.scenarios import compare_scenarios  # noqa: E402
from services.statistics import (IVS_INDICATORS, access_inequality, correlation_block,  # noqa: E402
                                 descriptive_block, index_robustness, travel_time_uncertainty,
                                 vulnerability_index)

OUT = ROOT / "results" / "audit"
OUT.mkdir(parents=True, exist_ok=True)
EXT = ROOT / "data" / "external"
lines = []


def log(s=""):
    print(s)
    lines.append(str(s))


def dump(obj, name):
    json.dump(obj, open(OUT / name, "w", encoding="utf-8"), ensure_ascii=False, indent=2, default=float)


z, s, d, sc = load_all()
ok = lambda b: "OK" if b else "ÉCART"  # noqa: E731

# ------------------------------------------------------------------ 1. DONNÉES
log("# Synthèse chiffrée de l'audit (générée par scripts/audit_scientifique.py)\n")
log("## 1. Données")
ch = pd.read_csv(EXT / "chefchaouen_communes_rgph2024.csv")
oz = pd.read_csv(EXT / "ouezzane_communes_rgph2024.csv")
hcp = pd.read_csv(EXT / "hcp_pauvrete_multidim_2024_communes.csv", sep=";")
fac = pd.read_csv(EXT / "etablissements_sante_essp2025_hopitaux2024.csv")
wd = pd.read_csv(EXT / "verification" / "wikidata_verification_communes.csv")
hc = hcp[hcp.niveau == "commune"]
chk = {
    "communes_modele": int(len(z)),
    "communes_chefchaouen": int((z.province == "Chefchaouen").sum()),
    "communes_ouezzane": int((z.province == "Ouezzane").sum()),
    "population_modele": int(z.population.sum()),
    "population_chefchaouen_somme": int(ch.population_2024.sum()), "population_chefchaouen_publiee": 412713,
    "population_ouezzane_somme": int(oz.population_2024.sum()), "population_ouezzane_publiee": 274577,
    "communes_hcp_appariees": int(z.ipm.notna().sum()),
    "ipm_egal_H_x_A_ecart_max": round(float((hc.taux_pauvrete_pct * hc.intensite_pct / 1e4 - hc.ipm).abs().max()), 5),
    "indicateurs_pct_dans_0_100": bool(hc.filter(like="priv_").stack().between(0, 100).all()
                                       and hc.taux_pauvrete_pct.between(0, 100).all()),
    "etablissements_total": int(len(fac)), "essp_2025": int((fac.source == "ESSP 2025").sum()),
    "hopitaux_2024": int((fac.source != "ESSP 2025").sum()),
    "etablissements_par_categorie": fac.categorie.value_counts().to_dict(),
    "etablissements_par_province": fac.province.value_counts().to_dict(),
    "communes_avec_niveau2": int((s.statut == "existant").sum()),
    "communes_candidates_mise_a_niveau": int((s.statut == "candidat").sum()),
}
# population RGPH = population Wikidata (P1082), commune par commune
wd["k"] = wd.libelle_wikidata.map(key)
zz = z.assign(k=z.wikidata_id)
m = zz.merge(wd, left_on="wikidata_id", right_on="wikidata_id", how="left")
chk["population_identique_wikidata"] = int((m.population == m.population_P1082_derniere).sum())
chk["entites_wikidata_de_type_commune"] = int(wd.description.str.contains("commune|city", case=False).sum())
# cohérence géographique : distance au plus proche voisin du même cercle HCP
hc2 = hc.assign(k=hc.libelle.map(key))
zc = z.assign(k=z.zone_name.map(key)).merge(hc2[["k", "code"]], on="k")
zc["cercle"] = zc.code.astype(str).str[:6]
dmax = []
for c, g in zc.groupby("cercle"):
    for _, r in g.iterrows():
        o = g[g.zone_id != r.zone_id]
        if len(o):
            dmax.append((r.zone_name, round(min(haversine(r.lon, r.lat, a.lon, a.lat) for _, a in o.iterrows()), 1)))
chk["distance_max_au_voisin_du_meme_cercle_km"] = max(dmax, key=lambda x: x[1])
chk["coordonnees_dupliquees"] = int(z.duplicated(["lon", "lat"]).sum())
chk["corrections_appliquees"] = pd.read_csv(EXT / "corrections_coordonnees.csv")[["commune", "ancien_wikidata_id", "nouveau_wikidata_id"]].to_dict(orient="records")
dump(chk, "audit_donnees.json")
log(f"- 45 communes utilisées comme unités territoriales : {ok(chk['communes_modele'] == 45)} ({chk['communes_chefchaouen']} + {chk['communes_ouezzane']})")
log(f"- Population : {chk['population_modele']:,} ; sommes provinciales = totaux publiés : {ok(chk['population_chefchaouen_somme'] == 412713 and chk['population_ouezzane_somme'] == 274577)}".replace(",", " "))
log(f"- Population RGPH identique à Wikidata (P1082) : {chk['population_identique_wikidata']}/45")
log(f"- IPM = H x A (contrôle interne HCP) : écart max {chk['ipm_egal_H_x_A_ecart_max']} ({ok(chk['ipm_egal_H_x_A_ecart_max'] < 0.001)}, arrondis)")
log(f"- Établissements : {chk['etablissements_total']} = {chk['essp_2025']} ESSP + {chk['hopitaux_2024']} hôpitaux : {ok(chk['essp_2025'] == 95 and chk['hopitaux_2024'] == 2)}")
log(f"- Cohérence géographique (après correction de Mansoura) : distance max au voisin du même cercle = {chk['distance_max_au_voisin_du_meme_cercle_km']}")

# ------------------------------------------------------------------ 2. INDICE
log("\n## 2. Indice composite de vulnérabilité (ICV)")
icv = vulnerability_index(z).round(3)
diff = float((icv - z.ivs_demo).abs().max())
rob = index_robustness(z, n_draws=2000)
# sens : augmenter un indicateur ne peut que faire monter l'indice
mono = True
for c in IVS_INDICATORS:
    zz = z.copy()
    i = zz[c].idxmin()
    zz.loc[i, c] = zz[c].median()
    mono &= bool(vulnerability_index(zz).loc[i] >= vulnerability_index(z).loc[i] - 1e-12)
rob_out = {k: v for k, v in rob.items() if k != "stabilite_par_commune"}
rob_out.update({"ecart_max_indice_fichier_vs_formule": diff, "sens_monotone_croissant": mono,
                "seuil_forte_vulnerabilite": 0.6, "communes_au_dessus_du_seuil": int((z.ivs_demo >= 0.6).sum()),
                "communes_dans_le_tercile_superieur": int((z.ivs_demo >= z.ivs_demo.quantile(2 / 3)).sum())})
dump(rob_out, "audit_indice.json")
pd.DataFrame(rob["stabilite_par_commune"]).to_csv(OUT / "stabilite_classement.csv", index=False)
log(f"- Formule recalculée = valeurs du fichier : écart max {diff:.4f} ({ok(diff < 1e-3)}) ; sens croissant : {ok(mono)}")
log(f"- Alpha de Cronbach = {rob['cronbach_alpha']} ; axe 1 de l'ACP = {rob['acp_part_variance_axe1']*100:.1f} % de la variance")
log(f"- Poids aléatoires (Dirichlet, 2000 tirages) : Spearman médian {rob['monte_carlo_poids']['spearman_median']}, 5e centile {rob['monte_carlo_poids']['spearman_p05']}")
for k, v in rob["methodes_alternatives"].items():
    log(f"  - {k} : Spearman {v['spearman_vs_reference']}, {v['communes_communes_top10']}/10 communes en commun dans le top 10")

# ------------------------------------------------------------------ 3. TEMPS
log("\n## 3. Temps de déplacement")
zi, si = z.set_index("zone_id"), s.set_index("site_id")
err_d, err_t = 0.0, 0.0
for _, r in d.iterrows():
    a, b = zi.loc[r.zone_id], si.loc[r.site_id]
    speed, det = PROFILE[a.zone_type]
    dist = max(haversine(a.lon, a.lat, b.lon, b.lat) * det, 1.0)
    err_d = max(err_d, abs(dist - r.distance_km))
    err_t = max(err_t, abs(dist / speed * 60 + ACCESS_MIN - r.temps_min))
ex = s.loc[s.statut == "existant", "site_id"].tolist()
cmp = compare_scenarios(z, s, d, sc)
sets = {"Actuel": ex, **{r["scenario_id"]: ex + r["sites_selectionnes"] for r in cmp["comparaison"]}}
unc = travel_time_uncertainty(z, s, d, sets, 20, n_draws=2000)
by_t = {t: round(float(z.set_index("zone_id").demande_simulee[
    d[d.site_id.isin(ex)].groupby("zone_id").temps_min.min() <= t].sum() / z.demande_simulee.sum()), 4) for t in (10, 15, 20, 25, 30, 45)}
tm = {"formule": "temps_min = max(haversine_km x detour, 1) / vitesse_kmh x 60 + 5",
      "ecart_max_distance_km": round(err_d, 3), "ecart_max_temps_min": round(err_t, 3),
      "profils": {k: {"vitesse_kmh": v[0], "detour": v[1]} for k, v in PROFILE.items()},
      "couverture_actuelle_selon_seuil": by_t, "monte_carlo": unc}
dump(tm, "audit_temps.json")
log(f"- Recalcul de la matrice 45 x 45 : écart max {err_d:.3f} km et {err_t:.3f} min ({ok(err_d <= 0.051 and err_t <= 0.051)}, arrondi à 0,1)")
log(f"- Couverture actuelle selon le seuil : {by_t}")
for k, v in unc["resultats"].items():
    log(f"- {k} : {v['valeur_reference']*100:.1f} % (IC95 Monte Carlo {v['ic95_bas']*100:.1f} – {v['ic95_haut']*100:.1f} %)")

# ------------------------------------------------------------------ 4-6. MCLP et scénarios
log("\n## 4-6. MCLP : recalcul indépendant et optimalité")
T = d.pivot(index="zone_id", columns="site_id", values="temps_min").reindex(z.zone_id)
dem = z.set_index("zone_id").demande_simulee.reindex(T.index).to_numpy(float)
pop = z.set_index("zone_id").population.reindex(T.index).to_numpy(float)
cand = s[s.statut == "candidat"].reset_index(drop=True)
cost = cand.cout_installation_mmad.to_numpy()
A = (T <= 20).to_numpy()
col = {c: k for k, c in enumerate(T.columns)}
base_cov = A[:, [col[j] for j in ex]].any(axis=1)
cand_cov = A[:, [col[j] for j in cand.site_id]]


def brute(budget, K):
    best, arg = -1, ()
    for r in range(K + 1):
        for comb in itertools.combinations(range(len(cand)), r):
            if cost[list(comb)].sum() > budget + 1e-9:
                continue
            cv = base_cov | (cand_cov[:, list(comb)].any(axis=1) if comb else False)
            v = dem[cv].sum() - 1e-3 * cost[list(comb)].sum()
            if v > best + 1e-9:
                best, arg = v, comb
    return arg


rows = []
log(f"- Situation actuelle recalculée : {dem[base_cov].sum()/dem.sum()*100:.2f} % de la demande, {pop[base_cov].sum()/pop.sum()*100:.2f} % de la population")
prev = None
for r, det in zip(cmp["comparaison"], cmp["details"]):
    comb = brute(r["budget_mmad"], r["max_sites"])
    bf_sites = sorted(cand.site_id[list(comb)])
    cv = base_cov | cand_cov[:, list(comb)].any(axis=1)
    indep = dem[cv].sum() / dem.sum()
    hv = z.set_index("zone_id").ivs_demo.reindex(T.index).to_numpy() >= 0.6
    row = {"scenario": r["scenario_id"], "budget_mmad": r["budget_mmad"], "K": r["max_sites"],
           "sites_moteur": " ".join(r["sites_selectionnes"]), "sites_enumeration": " ".join(bf_sites),
           "communes_mises_a_niveau": ", ".join(s.set_index("site_id").loc[r["sites_selectionnes"], "commune"]),
           "cout_mmad": r["cout_total_mmad"], "budget_respecte": r["cout_total_mmad"] <= r["budget_mmad"],
           "K_respecte": len(r["sites_selectionnes"]) <= r["max_sites"],
           "couverture_demande_moteur": r["taux_couverture_demande"], "couverture_demande_independante": round(indep, 4),
           "couverture_population": round(pop[cv].sum() / pop.sum(), 4),
           "population_couverte": int(pop[cv].sum()), "population_non_couverte": int(pop[~cv].sum()),
           "communes_couvertes": int(cv.sum()), "tres_vulnerables_couvertes": f"{int((cv & hv).sum())}/{int(hv.sum())}",
           "gain_population_vs_actuel": int(pop[cv].sum() - pop[base_cov].sum()),
           "mmad_par_1000_hab_gagnes": round(r["cout_total_mmad"] / ((pop[cv].sum() - pop[base_cov].sum()) / 1000), 3),
           "imbrique_dans_scenario_suivant": None}
    if prev is not None:
        prev["imbrique_dans_scenario_suivant"] = set(prev["sites_moteur"].split()) <= set(row["sites_moteur"].split())
    rows.append(row)
    prev = row
    log(f"- {row['scenario']} : moteur {row['sites_moteur']} = énumération {row['sites_enumeration']} -> {ok(row['sites_moteur'] == row['sites_enumeration'])} ; "
        f"couverture {row['couverture_demande_moteur']*100:.2f} % (indépendant {indep*100:.2f} %) ; "
        f"population {row['couverture_population']*100:.2f} % ; coût {row['cout_mmad']} <= {row['budget_mmad']} ; {row['tres_vulnerables_couvertes']} très vulnérables")
pd.DataFrame(rows).to_csv(OUT / "comparaison_scenarios_detaillee.csv", index=False)

# Robustesse de la décision : ré-optimisation sous incertitude des temps (200 tirages)
rng = np.random.default_rng(7)
freq = {}
n = 200
for k in range(n):
    md, ms = rng.uniform(0.85, 1.15), rng.uniform(0.8, 1.2)
    d2 = d.assign(temps_min=(d.temps_min - ACCESS_MIN) * md / ms + ACCESS_MIN)
    res = solve_mclp(z, s, d2, 40, 4, 20)
    for x in res["sites_selectionnes"]:
        freq[x["site_id"]] = freq.get(x["site_id"], 0) + 1
rs = (pd.Series(freq, name="frequence_selection_S2").div(n).sort_values(ascending=False)
      .rename_axis("site_id").reset_index())
rs["commune"] = rs.site_id.map(s.set_index("site_id").commune)
rs.to_csv(OUT / "robustesse_selection_sites.csv", index=False)
log("- Robustesse de S2 (200 ré-optimisations, détour x U(0,85;1,15), vitesse x U(0,8;1,2)) : "
    + ", ".join(f"{r.commune} {r.frequence_selection_S2*100:.0f} %" for r in rs.head(6).itertuples()))
dump({"scenarios": rows, "robustesse_S2": rs.to_dict(orient="records")}, "audit_mclp.json")

# ------------------------------------------------------------------ statistiques
stats = {**descriptive_block(z, s, d), "correlations": correlation_block(z, s, d), "inegalites_acces": access_inequality(z, s, d)}
dump(stats, "statistiques.json")
log("\n## Statistiques")
for c, v in stats["comparaison_provinces"].items():
    log(f"- {c} : médiane Chefchaouen {v['mediane_chefchaouen']} vs Ouezzane {v['mediane_ouezzane']} ; Mann-Whitney p = {v['p_value']}")
ia = stats["inegalites_acces"]
log(f"- Gini des temps (pondéré par la population) = {ia['gini_temps_pondere_population']} ; Spearman vulnérabilité / temps = {ia['spearman_vulnerabilite_temps']['rho']} (p = {ia['spearman_vulnerabilite_temps']['p_value']})")
(OUT / "synthese_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"\nÉcrit dans {OUT}")
