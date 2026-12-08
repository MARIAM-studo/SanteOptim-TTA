# Données manquantes (catégorie C) — à collecter avant tout usage opérationnel

| Donnée | Pourquoi elle est indispensable | Organisme / source probable |
|---|---|---|
| Formule officielle **IVS-TTA** (variables, normalisation, poids) | Remplacer l'indice provisoire `ivs_demo` | Documents de l'équipe / auteurs de l'IVS-TTA |
| Population par **commune et douar** d'Ouezzane (RGPH 2024) | Demande réelle | HCP (notes provinciales RGPH 2024) |
| Population par **douar** de Chefchaouen | Granularité fine | HCP |
| Liste géolocalisée des **ESSP** (centres de santé, dispensaires, hôpitaux) | Structures existantes | Ministère de la Santé et de la Protection Sociale, délégations provinciales |
| **Sites candidats** réels (terrains disponibles, faisabilité) | Ensemble J du MCLP | Communes, provinces, délégations santé |
| **Coûts** d'installation et de fonctionnement | Contrainte budgétaire | Ministère de la Santé, études de coûts |
| **Capacités** (consultations/an, personnel) | Extension capacitaire | Délégations santé |
| **Temps de trajet réels** (réseau routier, pistes, saisonnalité) | Matrice a_ij | Équipement / OpenStreetMap + enquêtes terrain |
| Taux de recours aux soins | Conversion population → demande | Enquêtes nationales santé |
| Limites administratives (géométries) | Carte réelle | Sources cartographiques officielles |


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.

### État après la recherche du 07/12/2026
- Trouvé : population d'Ouezzane, coordonnées des communes, pauvreté HCP par commune, liste des établissements.
- Toujours manquant : GPS des établissements, temps de trajet routiers, capacités, coûts, taux de recours, formule IVS-TTA, données au niveau des douars.
