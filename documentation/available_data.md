# Données disponibles

| Donnée | Catégorie | Fichier | Remarque |
|---|---|---|---|
| Population 2024 des 28 communes de Chefchaouen | **A. Réelle** (source secondaire) | `data/external/chefchaouen_communes_rgph2024.csv` | HCP RGPH 2024 via citypopulation.de ; total 412 713 vérifié |
| 20 zones de démonstration (population, sous-indicateurs, IVS-demo, demande) | **B. Synthétique** | `data/processed/zones.csv` | Graine 2024 |
| 3 structures existantes + 8 sites candidats (coût, capacité) | **B. Synthétique** | `data/processed/sites.csv` | Fictifs |
| Matrice 20 × 11 distances / temps | **B. Synthétique** | `data/processed/distances.csv` | Plan schématique, pas de GPS |
| 3 scénarios (budget, K, seuil) | **B. Hypothèses** | `data/processed/scenarios.csv` | Hypothèses de démonstration |


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
