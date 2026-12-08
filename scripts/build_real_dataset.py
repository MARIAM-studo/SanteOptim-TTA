"""
Construction du jeu de données du modèle à partir de DONNÉES RÉELLES (data/external/),
en ne simulant que ce qui manque (paramètres étiquetés « hypothese »).

RÉEL (sources dans data/external/SOURCE.md) :
  - 45 communes des provinces de Chefchaouen (28) et d'Ouezzane (17), population RGPH 2024
  - coordonnées des chefs-lieux de commune (Wikidata, P625)
  - pauvreté multidimensionnelle HCP 2024 par commune (IPM, taux de pauvreté, vulnérabilité, privations)
  - établissements de santé : liste ESSP 2025 (MSPS) et hôpitaux 2024 (data.gov.ma)

HYPOTHÈSES / SIMULÉ (étiqueté) :
  - position des établissements = chef-lieu de leur commune (approximation : pas de GPS officiel)
  - distance routière = distance à vol d'oiseau (haversine) x facteur de détour
  - vitesse moyenne selon le type de commune ; + 5 min d'accès fixe
  - taux de recours (1,2 consultation/hab/an) et capacités annuelles
  - sites candidats = mise à niveau HYPOTHÉTIQUE des communes sans structure de niveau 2
    (CSR-1 -> CSR-2) ; coûts en MMAD FICTIFS
  - indice de vulnérabilité = proxy construit à partir des indicateurs HCP (pas l'IVS-TTA officiel)

Lancement : python scripts/build_real_dataset.py
"""
import math
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "data" / "external"
OUT = ROOT / "data" / "processed"

# --- Hypothèses (toutes documentées dans documentation/real_data_methodology.md) ---
BASE_RATE = 1.2                       # consultations / habitant / an
ACCESS_MIN = 5.0                      # minutes d'accès fixes
PROFILE = {                           # vitesse km/h, facteur de détour
    "urbain": (40, 1.4),
    "rural": (35, 1.5),               # communes rurales de la province d'Ouezzane (Prérif)
    "rural_montagne": (28, 1.7),      # communes rurales de la province de Chefchaouen (Rif)
}
CAP = {"HP": 80000, "CSU": 30000, "CSR-2": 35000}   # capacités annuelles FICTIVES
UPGRADE_COST = {"rural": 8.0, "rural_montagne": 10.0}  # MMAD FICTIFS (mise à niveau)
UPGRADE_CAP = 35000
LON0, LAT0 = -5.5, 34.5               # origine de la projection locale en km


def key(name: str) -> str:
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    for p in ("commune de ", "commune d'"):
        if s.startswith(p):
            s = s[len(p):]
    return "".join(ch for ch in s if ch.isalnum())


def haversine(lon1, lat1, lon2, lat2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def mm(s):
    return (s - s.min()) / (s.max() - s.min())


def build_zones() -> pd.DataFrame:
    ch = pd.read_csv(EXT / "chefchaouen_communes_rgph2024.csv").assign(province="Chefchaouen")
    ou = pd.read_csv(EXT / "ouezzane_communes_rgph2024.csv").assign(province="Ouezzane")
    pop = pd.concat([ch[["commune", "type_commune", "population_2024", "province"]],
                     ou[["commune", "type_commune", "population_2024", "province"]]], ignore_index=True)
    coo = pd.read_csv(EXT / "communes_coordonnees_wikidata.csv")
    # Corrections documentées (le fichier collecté n'est pas modifié) : voir corrections_coordonnees.csv
    corr = pd.read_csv(EXT / "corrections_coordonnees.csv")
    for _, c in corr.iterrows():
        m = coo.commune == c.commune
        coo.loc[m, ["wikidata_id", "lon", "lat"]] = [c.nouveau_wikidata_id, c.nouveau_lon, c.nouveau_lat]
        coo.loc[m, "remarque"] = f"coordonnées corrigées lors de l'audit ({c.ancien_wikidata_id} -> {c.nouveau_wikidata_id})"
    hcp = pd.read_csv(EXT / "hcp_pauvrete_multidim_2024_communes.csv", sep=";")
    hcp = hcp[hcp.niveau == "commune"].copy()
    for df, col in ((pop, "commune"), (coo, "commune"), (hcp, "libelle")):
        df["k"] = df[col].map(key)
    z = pop.merge(coo[["k", "wikidata_id", "lon", "lat", "remarque"]], on="k", how="left", validate="1:1")
    z = z.merge(hcp.drop(columns=["libelle", "niveau", "annee"]), on="k", how="left", validate="1:1")
    missing = z[z.lon.isna() | z.ipm.isna()]
    if len(missing):
        raise SystemExit(f"Communes non appariées : {missing.commune.tolist()}")

    z["zone_type"] = np.where(z.type_commune.str.contains("urbaine"), "urbain",
                              np.where(z.province == "Chefchaouen", "rural_montagne", "rural"))
    z = z.sort_values(["province", "commune"]).reset_index(drop=True)
    z["zone_id"] = [f"{'CH' if p == 'Chefchaouen' else 'OZ'}{i:02d}" for i, p in
                    zip(z.groupby("province").cumcount() + 1, z.province)]
    kx = 111.32 * math.cos(math.radians(LAT0))
    z["x_km"] = ((z.lon - LON0) * kx).round(1)
    z["y_km"] = ((z.lat - LAT0) * 110.57).round(1)

    # Proxy de vulnérabilité à partir des indicateurs officiels HCP 2024 (poids égaux, min-max)
    z["ivs_demo"] = ((mm(z.ipm) + mm(z.taux_vulnerabilite_pct) + mm(z.priv_eau)
                      + mm(z.priv_annees_scolarite)) / 4).round(3)
    z["demande_simulee"] = (z.population_2024 * BASE_RATE * (0.8 + 0.4 * z.ivs_demo)).round(0).astype(int)
    z["vitesse_moy_kmh"] = z.zone_type.map(lambda t: PROFILE[t][0])
    z["facteur_detour"] = z.zone_type.map(lambda t: PROFILE[t][1])
    z["data_status"] = "reel (pop, coord., HCP) + hypothese (demande, vitesse)"
    z = z.rename(columns={"commune": "zone_name", "population_2024": "population",
                          "taux_pauvrete_pct": "taux_pauvrete_pct"})
    cols = ["zone_id", "zone_name", "province", "zone_type", "population", "lon", "lat", "x_km", "y_km",
            "wikidata_id", "ipm", "taux_pauvrete_pct", "taux_vulnerabilite_pct", "priv_eau",
            "priv_annees_scolarite", "ivs_demo", "demande_simulee", "vitesse_moy_kmh", "facteur_detour",
            "data_status"]
    return z[cols]


def build_sites(zones: pd.DataFrame) -> pd.DataFrame:
    fac = pd.read_csv(EXT / "etablissements_sante_essp2025_hopitaux2024.csv")
    fac["k"] = fac.commune.map(key)
    zk = zones.assign(k=zones.zone_name.map(key)).set_index("k")
    rows, e, c = [], 0, 0
    for k, z in zk.iterrows():
        f = fac[fac.k == k]
        lvl2 = f[f.categorie.isin(["HP", "CSU-1", "CSU-2", "CSR-2"])]
        base = {"x_km": z.x_km, "y_km": z.y_km, "lon": z.lon, "lat": z.lat, "commune": z.zone_name,
                "province": z.province}
        if len(lvl2):
            e += 1
            cap = sum(CAP["HP"] if cat == "HP" else CAP["CSU"] if cat.startswith("CSU") else CAP["CSR-2"]
                      for cat in lvl2.categorie)
            rows.append({"site_id": f"E{e:02d}", "site_name": " + ".join(f"{n} ({cat})" for n, cat in
                                                                       zip(lvl2.nom, lvl2.categorie)),
                         "statut": "existant",
                         "type_site": "hopital_provincial" if (lvl2.categorie == "HP").any()
                         else "centre_urbain" if lvl2.categorie.str.startswith("CSU").any() else "csr2",
                         "capacite_annuelle": cap, "cout_installation_mmad": 0.0,
                         "data_status": "reel (etablissement ESSP/hopital) ; position et capacite = hypothese",
                         **base})
        else:
            csr1 = f[f.categorie == "CSR-1"]
            c += 1
            rows.append({"site_id": f"C{c:02d}",
                         "site_name": "Mise à niveau CSR-2 de " + " / ".join(csr1.nom) + " (hypothèse)",
                         "statut": "candidat", "type_site": "mise_a_niveau_csr2",
                         "capacite_annuelle": UPGRADE_CAP,
                         "cout_installation_mmad": UPGRADE_COST[z.zone_type],
                         "data_status": "etablissement CSR-1 reel ; mise a niveau, cout et capacite = hypothese",
                         **base})
    return pd.DataFrame(rows)


def build_distances(zones, sites):
    rows = []
    for _, z in zones.iterrows():
        for _, s in sites.iterrows():
            d = max(haversine(z.lon, z.lat, s.lon, s.lat) * z.facteur_detour, 1.0)
            rows.append({"zone_id": z.zone_id, "site_id": s.site_id, "distance_km": round(d, 1),
                         "temps_min": round(d / z.vitesse_moy_kmh * 60 + ACCESS_MIN, 1),
                         "data_status": "haversine reel x detour + vitesse = hypothese"})
    return pd.DataFrame(rows)


def build_scenarios(seuil):
    return pd.DataFrame([
        {"scenario_id": "S1", "nom": "Ressources limitées", "budget_mmad": 20, "max_sites": 2,
         "seuil_minutes": seuil, "inclure_existants": True, "description": "Budget serré : 2 mises à niveau maximum"},
        {"scenario_id": "S2", "nom": "Ressources intermédiaires", "budget_mmad": 40, "max_sites": 4,
         "seuil_minutes": seuil, "inclure_existants": True, "description": "Budget moyen : 4 mises à niveau maximum"},
        {"scenario_id": "S3", "nom": "Ressources renforcées", "budget_mmad": 70, "max_sites": 7,
         "seuil_minutes": seuil, "inclure_existants": True, "description": "Budget élevé : 7 mises à niveau maximum"},
    ])


def main(seuil=20):
    OUT.mkdir(parents=True, exist_ok=True)
    zones = build_zones()
    sites = build_sites(zones)
    dist = build_distances(zones, sites)
    zones.to_csv(OUT / "zones.csv", index=False)
    sites.to_csv(OUT / "sites.csv", index=False)
    dist.to_csv(OUT / "distances.csv", index=False)
    build_scenarios(seuil).to_csv(OUT / "scenarios.csv", index=False)
    print(f"zones={len(zones)} (pop {zones.population.sum()}) sites={len(sites)} "
          f"[existants={int((sites.statut == 'existant').sum())}, candidats={int((sites.statut == 'candidat').sum())}] "
          f"distances={len(dist)}")


if __name__ == "__main__":
    main()
