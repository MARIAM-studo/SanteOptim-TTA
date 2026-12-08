# Indicateurs (Étape 3) — module `backend/services/indicators.py`

**Tous illustratifs** (calculés sur données synthétiques). Aucun indicateur réel n'a pu être calculé faute de données réelles par zone.

| Indicateur | Définition |
|---|---|
| Population totale | Σ population_i |
| Demande simulée totale | Σ demande_i |
| Indice de vulnérabilité | `ivs_demo` (voir synthetic_data_methodology.md) — provisoire, ≠ IVS-TTA |
| Zone fortement vulnérable | ivs_demo ≥ 0,6 (seuil d'hypothèse) |
| Accessibilité | temps (min) vers la structure ouverte la plus proche ; moyenne simple et pondérée par la population |
| Couverture | zone couverte si au moins une structure ouverte est à ≤ seuil minutes |
| Population / demande couverte, non couverte, taux | sommes sur zones couvertes / non couvertes |
| Couverture des zones fortement vulnérables | part de leur demande couverte |
| Score de priorité | 0,5 × ivs_demo + 0,5 × éloignement normalisé (temps vers structure existante) — hypothèse à valider |

## Résultats (situation actuelle simulée = 3 structures existantes, seuil 45 min)
- Demande couverte : 168 794 / 300 847 consultations (**56,1 %**)
- Zones couvertes : 8 / 20 ; zones fortement vulnérables couvertes : **3 / 11**
- Zones prioritaires (top 5) : Z06, Z16, Z17, Z11, Z12 — toutes rurales de montagne
- Détail : `results/dashboard_indicators.json`, `results/priority_ranking.csv`

Tests : `backend/tests/test_indicators.py` (totaux, bornes, classement, cohérence des scénarios).


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
