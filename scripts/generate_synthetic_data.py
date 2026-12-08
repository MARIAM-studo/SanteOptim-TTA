"""
Génération du jeu de données SYNTHÉTIQUE de démonstration de SanteOptim-TTA.

IMPORTANT : toutes les valeurs produites ici sont FICTIVES. Elles servent uniquement
à faire fonctionner et à démontrer le prototype. Elles ne décrivent pas la réalité
des provinces de Chefchaouen et d'Ouezzane.

- Graine aléatoire fixe (SEED = 2024) -> mêmes fichiers à chaque exécution.
- Les positions (x_km, y_km) sont des coordonnées dans un PLAN SCHÉMATIQUE abstrait
  de 100 km x 100 km. Ce ne sont PAS des coordonnées GPS.

Fichiers produits dans data/processed/ :
    zones.csv, sites.csv, distances.csv, scenarios.csv

Lancement : python scripts/generate_synthetic_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2024
N_ZONES = 20
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "archive" / "synthetique_v1"   # version 1 (20 zones fictives), conservée pour traçabilité

# Paramètres du profil de zone (tous fictifs, choisis pour être plausibles)
ZONE_TYPES = {
    #               part, pop min, pop max, vitesse km/h, facteur détour
    "urbain":        (0.10, 25000, 45000, 45, 1.25),
    "periurbain":    (0.20, 12000, 25000, 40, 1.35),
    "rural":         (0.40,  6000, 16000, 32, 1.50),
    "rural_montagne": (0.30, 3000, 10000, 24, 1.75),
}

# Taux de recours de base (consultations / habitant / an) -- hypothèse de démonstration
BASE_RATE = 1.2


def build_zones(rng: np.random.Generator) -> pd.DataFrame:
    types = (["urbain"] * 2 + ["periurbain"] * 4 + ["rural"] * 8 + ["rural_montagne"] * 6)
    rng.shuffle(types)
    rows = []
    for i, ztype in enumerate(types, start=1):
        _, pmin, pmax, speed, detour = ZONE_TYPES[ztype]
        pop = int(round(rng.uniform(pmin, pmax), -1))
        # Coordonnées schématiques : les zones de montagne plutôt en périphérie (nord/est)
        if ztype == "urbain":
            x, y = rng.uniform(40, 60), rng.uniform(40, 60)
        elif ztype == "periurbain":
            x, y = rng.uniform(25, 75), rng.uniform(25, 75)
        elif ztype == "rural":
            x, y = rng.uniform(5, 95), rng.uniform(5, 95)
        else:
            x, y = rng.uniform(55, 98), rng.uniform(55, 98)

        # Sous-indicateurs synthétiques (bornés, plausibles, plus défavorables en montagne)
        base = {"urbain": 0.15, "periurbain": 0.30, "rural": 0.50, "rural_montagne": 0.70}[ztype]
        pauvrete = float(np.clip(rng.normal(8 + 22 * base, 3), 2, 45))
        analphabetisme = float(np.clip(rng.normal(25 + 35 * base, 5), 8, 75))
        acces_eau = float(np.clip(rng.normal(95 - 45 * base, 6), 30, 100))
        part_65 = float(np.clip(rng.normal(7 + 5 * base, 1.2), 4, 16))
        rows.append({
            "zone_id": f"Z{i:02d}",
            "zone_name": f"Zone démo {i:02d}",
            "zone_type": ztype,
            "population": pop,
            "x_km": round(x, 1),
            "y_km": round(y, 1),
            "vitesse_moy_kmh": speed,
            "facteur_detour": detour,
            "taux_pauvrete_pct": round(pauvrete, 1),
            "taux_analphabetisme_pct": round(analphabetisme, 1),
            "acces_eau_potable_pct": round(acces_eau, 1),
            "part_65_plus_pct": round(part_65, 1),
            "data_status": "synthetique",
        })
    zones = pd.DataFrame(rows)

    # Indice de vulnérabilité ILLUSTRATIF (placeholder de l'IVS-TTA officiel) :
    # moyenne à poids égaux de sous-indicateurs normalisés min-max.
    def mm(s, inverse=False):
        n = (s - s.min()) / (s.max() - s.min())
        return 1 - n if inverse else n

    zones["ivs_demo"] = (
        mm(zones["taux_pauvrete_pct"]) + mm(zones["taux_analphabetisme_pct"])
        + mm(zones["acces_eau_potable_pct"], inverse=True) + mm(zones["part_65_plus_pct"])
    ) / 4
    zones["ivs_demo"] = zones["ivs_demo"].round(3)

    # Demande simulée : population x taux de base x modulation par la vulnérabilité
    zones["demande_simulee"] = (
        zones["population"] * BASE_RATE * (0.8 + 0.4 * zones["ivs_demo"])
    ).round(0).astype(int)
    return zones


def build_sites(rng: np.random.Generator, zones: pd.DataFrame) -> pd.DataFrame:
    rows = []
    # 3 structures EXISTANTES fictives (toujours ouvertes, coût 0) près des zones les plus peuplées
    big = zones.sort_values("population", ascending=False).head(3)
    for k, (_, z) in enumerate(big.iterrows(), start=1):
        rows.append({
            "site_id": f"E{k:02d}", "site_name": f"Structure existante fictive {k}",
            "statut": "existant", "type_site": "centre_sante",
            "x_km": round(z.x_km + rng.uniform(-3, 3), 1), "y_km": round(z.y_km + rng.uniform(-3, 3), 1),
            "capacite_annuelle": int(round(rng.uniform(45000, 60000), -3)),
            "cout_installation_mmad": 0.0, "data_status": "synthetique",
        })
    # 8 sites CANDIDATS fictifs, répartis sur le plan schématique
    types = ["centre_sante", "centre_sante", "dispensaire", "dispensaire", "dispensaire",
             "unite_mobile", "unite_mobile", "centre_sante"]
    cost_range = {"centre_sante": (14, 20), "dispensaire": (7, 11), "unite_mobile": (3, 5)}
    cap_range = {"centre_sante": (35000, 50000), "dispensaire": (18000, 28000), "unite_mobile": (8000, 14000)}
    anchors = zones[zones.zone_type.isin(["rural", "rural_montagne"])].sample(8, random_state=SEED)
    for k, ((_, z), t) in enumerate(zip(anchors.iterrows(), types), start=1):
        rows.append({
            "site_id": f"C{k:02d}", "site_name": f"Site candidat fictif {k}",
            "statut": "candidat", "type_site": t,
            "x_km": round(float(np.clip(z.x_km + rng.uniform(-6, 6), 0, 100)), 1),
            "y_km": round(float(np.clip(z.y_km + rng.uniform(-6, 6), 0, 100)), 1),
            "capacite_annuelle": int(round(rng.uniform(*cap_range[t]), -3)),
            "cout_installation_mmad": round(float(rng.uniform(*cost_range[t])), 1),
            "data_status": "synthetique",
        })
    return pd.DataFrame(rows)


def build_distances(zones: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, z in zones.iterrows():
        for _, s in sites.iterrows():
            eucl = float(np.hypot(z.x_km - s.x_km, z.y_km - s.y_km))
            road = max(eucl * z.facteur_detour, 1.0)        # distance "routière" synthétique
            minutes = road / z.vitesse_moy_kmh * 60 + 5       # + 5 min d'accès fixe
            rows.append({
                "zone_id": z.zone_id, "site_id": s.site_id,
                "distance_km": round(road, 1), "temps_min": round(minutes, 1),
                "data_status": "synthetique",
            })
    return pd.DataFrame(rows)


def build_scenarios() -> pd.DataFrame:
    return pd.DataFrame([
        {"scenario_id": "S1", "nom": "Ressources limitées", "budget_mmad": 20, "max_sites": 2,
         "seuil_minutes": 45, "inclure_existants": True,
         "description": "Budget serré : 2 sites maximum"},
        {"scenario_id": "S2", "nom": "Ressources intermédiaires", "budget_mmad": 40, "max_sites": 4,
         "seuil_minutes": 45, "inclure_existants": True,
         "description": "Budget moyen : 4 sites maximum"},
        {"scenario_id": "S3", "nom": "Ressources renforcées", "budget_mmad": 70, "max_sites": 6,
         "seuil_minutes": 45, "inclure_existants": True,
         "description": "Budget élevé : 6 sites maximum"},
    ])


def main():
    rng = np.random.default_rng(SEED)
    OUT.mkdir(parents=True, exist_ok=True)
    zones = build_zones(rng)
    sites = build_sites(rng, zones)
    dist = build_distances(zones, sites)
    scen = build_scenarios()
    zones.to_csv(OUT / "zones.csv", index=False)
    sites.to_csv(OUT / "sites.csv", index=False)
    dist.to_csv(OUT / "distances.csv", index=False)
    scen.to_csv(OUT / "scenarios.csv", index=False)
    print(f"zones={len(zones)} sites={len(sites)} distances={len(dist)} scenarios={len(scen)}")


if __name__ == "__main__":
    main()
