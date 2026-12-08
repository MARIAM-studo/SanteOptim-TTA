# Audit des données (Étape 1)

Script reproductible : `python scripts/audit_data.py` → rapport complet `results/data_audit_report.txt`.

## Résultats
| Fichier | Catégorie | Lignes | Manquants | Doublons | Négatifs | Verdict |
|---|---|---|---|---|---|---|
| external/chefchaouen_communes_rgph2024.csv | Réel (secondaire) | 28 | 0 | 0 | 0 | Somme = 412 713 = total provincial ✔ |
| processed/zones.csv | Synthétique | 20 | 0 | 0 | 0 | ✔ |
| processed/sites.csv | Synthétique | 11 | 0 | 0 | 0 | ✔ |
| processed/distances.csv | Synthétique | 220 | 0 | 0 | 0 | Matrice complète 20 × 11 ✔ |
| processed/scenarios.csv | Hypothèses | 3 | 0 | 0 | 0 | ✔ |

Validation croisée (`backend/services/data_loader.py::validate`) : identifiants uniques, tous les couples zone-site présents, aucune valeur hors bornes, `ivs_demo` ∈ [0, 1]. Cette validation est rejouée **à chaque démarrage du backend**.

## Tableau de synthèse : disponible / incomplet / absent
| Donnée nécessaire au MCLP | État |
|---|---|
| Demande par zone (P_i) | **Absente** en réel → simulée |
| Population communale Chefchaouen | **Disponible** (secondaire) |
| Population Ouezzane | **Absente** |
| Population par douar | **Absente** |
| Structures sanitaires existantes géolocalisées | **Absente** → fictives |
| Sites candidats | **Absents** → fictifs |
| Coûts, capacités | **Absents** → fictifs |
| Temps de trajet zone-site (a_ij) | **Absents** → synthétiques |
| Méthode IVS-TTA | **Absente** → indice provisoire |


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
