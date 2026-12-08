# Sources des données

| # | Donnée | Organisme producteur | Année | URL / référence | Consultée le | Limites |
|---|---|---|---|---|---|---|
| 1 | Population des communes de la province de Chefchaouen | HCP — RGPH | 2024 (aussi 2004, 2014) | https://citypopulation.de/en/morocco/tangertetouanalhoceima/admin/151__chefchaouen (source secondaire citant le HCP) | 07/12/2026 | Secondaire, à confirmer sur hcp.ma |
| 2 | Page des notes provinciales RGPH 2024 (Chefchaouen, Ouezzane) | HCP, Direction régionale TTA | 2024 | https://www.hcp.ma/region-tanger/Les-Caracteristiques-Demographiques-et-Socioeconomiques-de-la-Population-provinciale-de-la-RTTA-1-2_a727.amp.html | 07/12/2026 | Les PDF n'ont pas pu être lus dans le temps imparti → chiffres non extraits |

Toutes les autres données du prototype sont **synthétiques** et générées par `scripts/generate_synthetic_data.py` (aucune source externe).

Références méthodologiques (connues, générales) : Church R. & ReVelle C. (1974), « The maximal covering location problem », *Papers of the Regional Science Association*, 32, 101–118.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
