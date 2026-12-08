# Trois scénarios (Étape 5) — `backend/services/scenarios.py`

Chaque scénario est **résolu par le MCLP au moment de la demande** (script `scripts/run_scenarios.py` ou endpoint `/api/compare-scenarios`). Aucun résultat n'est préenregistré.

## Résultats MCLP de base (seuil 45 min, structures existantes incluses) — SIMULÉS
| | S1 limitées | S2 intermédiaires | S3 renforcées |
|---|---|---|---|
| Budget / K | 20 MMAD / 2 | 40 MMAD / 4 | 70 MMAD / 6 |
| Sites choisis | C03, C06 | C02, C03, C06, C07 | C01, C02, C03, C05, C06, C07 |
| Coût total | 11,4 | 32,6 | 55,2 |
| Couverture de la demande | 68,3 % | 78,9 % | 84,4 % |
| Zones couvertes | 12/20 | 15/20 | 17/20 |
| Zones très vulnérables couvertes | 6/11 | 8/11 | 9/11 |
Situation actuelle simulée (sans nouveau site) : 56,1 %, 8 zones, 3/11 très vulnérables.

Zones jamais couvertes, même en S3 : **Z01, Z13, Z19** → aucun site candidat à moins de 45 min : il faut **proposer d'autres sites candidats** (ou des unités mobiles), pas seulement plus de budget.

## Avec l'extension capacitaire
S1 67,2 % · S2 74,8 % · S3 78,1 % de demande effectivement servie : l'écart avec le modèle de base (jusqu'à 6 points) mesure la demande « à portée » mais au-delà des capacités.

## Sensibilité (S2 : budget 40, K = 4)
Seuil 30 min → 58,1 % · 45 → 78,9 % · 60 → 86,3 % · 90 → 89,6 %.
Rendements décroissants selon K (budget illimité, 45 min) : 56,1 → 64,3 → 71,8 → 75,9 → 79,2 → 82,2 → 84,4 %.

Fichiers : `results/scenarios_comparison_base.csv`, `results/scenarios_comparison_capacitaire.csv`, `results/sensitivity.json`.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
