# Historical note

This file contains older V1 dictionary entries. The current V2 schema is in the root `DATA_DICTIONARY.md`, generated from delivered CSVs; consult source/methodology files for field meaning and provenance.

---

# Dictionnaire des données

## zones.csv (SYNTHÉTIQUE)
| Colonne | Type | Unité | Description |
|---|---|---|---|
| zone_id | texte | — | Identifiant Z01…Z20 |
| zone_name | texte | — | « Zone démo NN » (nom fictif volontairement neutre) |
| zone_type | texte | — | urbain / periurbain / rural / rural_montagne |
| population | entier | habitants | Population simulée |
| x_km, y_km | réel | km | Position dans un **plan schématique abstrait** 100×100 km — **pas des coordonnées GPS** |
| vitesse_moy_kmh | entier | km/h | Vitesse moyenne de déplacement supposée selon le type |
| facteur_detour | réel | — | Rapport distance routière / distance à vol d'oiseau supposé |
| taux_pauvrete_pct | réel | % | Sous-indicateur simulé |
| taux_analphabetisme_pct | réel | % | Sous-indicateur simulé |
| acces_eau_potable_pct | réel | % | Sous-indicateur simulé (plus haut = moins vulnérable) |
| part_65_plus_pct | réel | % | Sous-indicateur simulé |
| ivs_demo | réel | 0–1 | Indice de vulnérabilité **illustratif** (≠ IVS-TTA officiel) |
| demande_simulee | entier | consultations/an | Demande sanitaire simulée |
| data_status | texte | — | « synthetique » |

## sites.csv (SYNTHÉTIQUE)
| Colonne | Description |
|---|---|
| site_id | E01–E03 (existants), C01–C08 (candidats) |
| statut | existant (toujours ouvert, coût 0) / candidat (décision du MCLP) |
| type_site | centre_sante / dispensaire / unite_mobile |
| x_km, y_km | Position schématique (pas GPS) |
| capacite_annuelle | Consultations/an (fictif) |
| cout_installation_mmad | Millions de dirhams **fictifs** |

## distances.csv (SYNTHÉTIQUE)
zone_id, site_id, distance_km (= euclidienne × facteur_detour, min 1 km), temps_min (= distance / vitesse × 60 + 5 min).

## scenarios.csv (HYPOTHÈSES)
scenario_id, nom, budget_mmad, max_sites (K), seuil_minutes, inclure_existants, description.

## external/chefchaouen_communes_rgph2024.csv (RÉEL, source secondaire)
commune, type_commune, population_2024.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.

### zones.csv (version réelle)
zone_id (CHxx/OZxx), zone_name (commune), province, zone_type (urbain / rural / rural_montagne), population (RGPH 2024, réel), lon, lat (Wikidata, réel), x_km, y_km (projection locale), wikidata_id, ipm, taux_pauvrete_pct, taux_vulnerabilite_pct, priv_eau, priv_annees_scolarite (HCP 2024, réel), ivs_demo (proxy calculé), demande_simulee (hypothèse), vitesse_moy_kmh, facteur_detour (hypothèses), data_status.

### sites.csv (version réelle)
E01–E28 : communes dotées d'une structure de niveau 2 (noms réels des établissements ESSP/hôpital, catégorie entre parenthèses). C01–C17 : mise à niveau hypothétique du CSR-1 des communes sans structure de niveau 2. Colonnes ajoutées : commune, province, lon, lat. La capacité et le coût sont des hypothèses.
