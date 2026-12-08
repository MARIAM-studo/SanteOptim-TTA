# Dictionnaire des données — SantéOptim-TTA V2

Schéma des fichiers CSV livrés avec cette version : colonnes, types observés, valeurs renseignées et valeurs manquantes. Les définitions et la provenance sont documentées dans `data/external/SOURCE.md` et `documentation/real_data_methodology.md`. Les champs dont le sens n’est pas établi restent à valider, sans interprétation inventée.

## `data/external/chefchaouen_communes_rgph2024.csv`

Rows: 28. Columns: 3.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `commune` | `str` | 28 | 0 |
| `type_commune` | `str` | 28 | 0 |
| `population_2024` | `int64` | 28 | 0 |

Candidate identifiers: none inferred by naming convention; confirm using source documentation.

## `data/external/communes_coordonnees_wikidata.csv`

Rows: 45. Columns: 6.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `commune` | `str` | 45 | 0 |
| `province` | `str` | 45 | 0 |
| `wikidata_id` | `str` | 45 | 0 |
| `lon` | `float64` | 45 | 0 |
| `lat` | `float64` | 45 | 0 |
| `remarque` | `str` | 3 | 42 |

Candidate identifiers: `wikidata_id`

## `data/external/corrections_coordonnees.csv`

Rows: 1. Columns: 9.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `commune` | `str` | 1 | 0 |
| `ancien_wikidata_id` | `str` | 1 | 0 |
| `ancien_lon` | `float64` | 1 | 0 |
| `ancien_lat` | `float64` | 1 | 0 |
| `nouveau_wikidata_id` | `str` | 1 | 0 |
| `nouveau_lon` | `float64` | 1 | 0 |
| `nouveau_lat` | `float64` | 1 | 0 |
| `motif` | `str` | 1 | 0 |
| `date` | `str` | 1 | 0 |

Candidate identifiers: `ancien_wikidata_id`, `nouveau_wikidata_id`

## `data/external/etablissements_sante_essp2025_hopitaux2024.csv`

Rows: 97. Columns: 5.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `province` | `str` | 97 | 0 |
| `commune` | `str` | 97 | 0 |
| `nom` | `str` | 97 | 0 |
| `categorie` | `str` | 97 | 0 |
| `source` | `str` | 97 | 0 |

Candidate identifiers: none inferred by naming convention; confirm using source documentation.

## `data/external/hcp_pauvrete_multidim_2024_communes.csv`

Rows: 47. Columns: 18.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `libelle` | `str` | 47 | 0 |
| `code` | `int64` | 47 | 0 |
| `niveau` | `str` | 47 | 0 |
| `annee` | `int64` | 47 | 0 |
| `ipm` | `float64` | 47 | 0 |
| `taux_pauvrete_pct` | `float64` | 47 | 0 |
| `intensite_pct` | `float64` | 47 | 0 |
| `taux_vulnerabilite_pct` | `float64` | 47 | 0 |
| `priv_mortalite_infantile` | `float64` | 47 | 0 |
| `priv_handicap` | `float64` | 47 | 0 |
| `priv_scolarisation_enfants` | `float64` | 47 | 0 |
| `priv_annees_scolarite` | `float64` | 47 | 0 |
| `priv_electricite` | `float64` | 47 | 0 |
| `priv_eau` | `float64` | 47 | 0 |
| `priv_assainissement` | `float64` | 47 | 0 |
| `priv_logement` | `float64` | 47 | 0 |
| `priv_mode_cuisson` | `float64` | 47 | 0 |
| `priv_actifs` | `float64` | 47 | 0 |

Candidate identifiers: none inferred by naming convention; confirm using source documentation.

## `data/external/ouezzane_communes_rgph2024.csv`

Rows: 17. Columns: 4.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `commune` | `str` | 17 | 0 |
| `type_commune` | `str` | 17 | 0 |
| `population_2014` | `int64` | 17 | 0 |
| `population_2024` | `int64` | 17 | 0 |

Candidate identifiers: none inferred by naming convention; confirm using source documentation.

## `data/external/verification/wikidata_verification_communes.csv`

Rows: 45. Columns: 6.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `wikidata_id` | `str` | 45 | 0 |
| `libelle_wikidata` | `str` | 45 | 0 |
| `description` | `str` | 45 | 0 |
| `P31_nature` | `str` | 45 | 0 |
| `P131_rattachement` | `str` | 45 | 0 |
| `population_P1082_derniere` | `int64` | 45 | 0 |

Candidate identifiers: `wikidata_id`

## `data/processed/distances.csv`

Rows: 2025. Columns: 5.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `zone_id` | `str` | 2025 | 0 |
| `site_id` | `str` | 2025 | 0 |
| `distance_km` | `float64` | 2025 | 0 |
| `temps_min` | `float64` | 2025 | 0 |
| `data_status` | `str` | 2025 | 0 |

Candidate identifiers: `zone_id`, `site_id`

## `data/processed/scenarios.csv`

Rows: 3. Columns: 7.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `scenario_id` | `str` | 3 | 0 |
| `nom` | `str` | 3 | 0 |
| `budget_mmad` | `int64` | 3 | 0 |
| `max_sites` | `int64` | 3 | 0 |
| `seuil_minutes` | `int64` | 3 | 0 |
| `inclure_existants` | `bool` | 3 | 0 |
| `description` | `str` | 3 | 0 |

Candidate identifiers: `scenario_id`

## `data/processed/sites.csv`

Rows: 45. Columns: 13.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `site_id` | `str` | 45 | 0 |
| `site_name` | `str` | 45 | 0 |
| `statut` | `str` | 45 | 0 |
| `type_site` | `str` | 45 | 0 |
| `capacite_annuelle` | `int64` | 45 | 0 |
| `cout_installation_mmad` | `float64` | 45 | 0 |
| `data_status` | `str` | 45 | 0 |
| `x_km` | `float64` | 45 | 0 |
| `y_km` | `float64` | 45 | 0 |
| `lon` | `float64` | 45 | 0 |
| `lat` | `float64` | 45 | 0 |
| `commune` | `str` | 45 | 0 |
| `province` | `str` | 45 | 0 |

Candidate identifiers: `site_id`

## `data/processed/zones.csv`

Rows: 45. Columns: 20.

| Field | Type | Non-missing | Missing |
|---|---|---:|---:|
| `zone_id` | `str` | 45 | 0 |
| `zone_name` | `str` | 45 | 0 |
| `province` | `str` | 45 | 0 |
| `zone_type` | `str` | 45 | 0 |
| `population` | `int64` | 45 | 0 |
| `lon` | `float64` | 45 | 0 |
| `lat` | `float64` | 45 | 0 |
| `x_km` | `float64` | 45 | 0 |
| `y_km` | `float64` | 45 | 0 |
| `wikidata_id` | `str` | 45 | 0 |
| `ipm` | `float64` | 45 | 0 |
| `taux_pauvrete_pct` | `float64` | 45 | 0 |
| `taux_vulnerabilite_pct` | `float64` | 45 | 0 |
| `priv_eau` | `float64` | 45 | 0 |
| `priv_annees_scolarite` | `float64` | 45 | 0 |
| `ivs_demo` | `float64` | 45 | 0 |
| `demande_simulee` | `int64` | 45 | 0 |
| `vitesse_moy_kmh` | `int64` | 45 | 0 |
| `facteur_detour` | `float64` | 45 | 0 |
| `data_status` | `str` | 45 | 0 |

Candidate identifiers: `zone_id`, `wikidata_id`

## Tables et artefacts V3

`data/processed/v3/douars_v3.csv` contient 1 315 points de demande : 1 301 douars HCP conservés et 14 proxies communaux synthétiques des écarts d agrégat. Ces 14 proxies ne sont pas des douars réels. `coordinate_status_v3` distingue 404 coordonnées OSM candidates non vérifiées, 12 points GeoNames candidats et 885 points synthétiques. `coordinate_method_v3` décrit la génération individuelle. `population_status=real_hcp_rgph_2024`; `demand_status` rappelle que la population est un proxy de demande et non une utilisation observée.

`data/processed/v3/accessibility_matrix_v3.csv.gz` a une ligne par couple `site_id × demand_id` (59 175 lignes). Clé primaire composée : (`site_id`, `douar_id`). Temps aller, retour et aller-retour sont des plus courts chemins orientés pondérés par `time_min`; les distances décrivent le chemin de temps minimal. `route_status` signale les couples sans chemin. Les connexions ponctuelles et profils de vitesse/relief synthétiques sont identifiables.

`data/processed/v3/road_graph_v3.graphml` est le MultiDiGraph NetworkX compact. Les sommets OSM correspondent aux extrémités des segments, pas à chaque sommet géométrique des polylignes. Les ponts synthétiques, accès point-route, vitesses et relief sont marqués.

`results/v3/eclaireur_4_strategies_per_seed.csv` contient les 400 lignes (100 graines × quatre stratégies) de l’exécution de référence. Issues, labels, utilités sanitaires, prélèvements et coûts mobiles sont simulés/hypothétiques. Le JSON compagnon donne méthodes, hypothèses et agrégats avec intervalles de confiance.


La table CSV dérivée a donc 1 315 points, avec les colonnes `demand_entity_type` et `population_input_source` pour différencier les 1 301 douars HCP des 14 proxies communaux. Le statut source des populations ne doit pas être copié vers les proxies.

La matrice V3 contient 59 175 couples site × point de demande, incluant les proxies communaux synthétiques. Le total population des douars sources reste 547 483; le total simulé avec les résidus communaux est 687 290.


## Table dérivée RGPH 2024

Fichier `data/processed/rgph2024_commune_demographics.csv`, 45 lignes et 27 colonnes. Clé : `code_hcp` (texte, unique). L'appariement utilise les codes géographiques normalisés, pas seulement les noms de communes.

| Champs | Type / unité | Définition |
|---|---|---|
| `commune`, `province` | texte | Libellés de la couche communale de référence. |
| `code_hcp` | texte | Identifiant géographique HCP; conserver comme texte. |
| `population_legale_2024`, `population_municipale_2024` | numérique, personnes | Totaux publiés dans la feuille `Population`. |
| `population_urbaine_legale_2024`, `population_rurale_legale_2024` | numérique ou null, personnes | Composantes selon milieu dans les feuilles HCP correspondantes; cellule censurée laissée nulle. |
| `hommes_pct`, `femmes_pct` | numérique, % | Parts par sexe publiées. |
| `age_*_pct` | numérique, % | Seize classes quinquennales de 0-4 ans à 75 ans ou plus. |
| `statut_donnees`, `source_feuille` | texte | Provenance HCP RGPH 2024 et feuille de la source. |

Reconstruction : `backend\.venv\Scripts\python.exe scripts\import_hcp_rgph2024.py`. Sommes : 687 290 légale, 684 090 municipale, 137 158 urbaine et 550 132 rurale. Les totaux urbain+rural concordent avec la population légale; 37 cellules de composante sont nulles car masquées dans la source.

## Provenance douars HCP

`data/v3_sources/HCP_RGPH_2024_douars_TTA.xlsx` est le classeur régional HCP RGPH 2024. Il comprend 792 douars de Chefchaouen et 509 d'Ouezzane. Leur population publiée totalise 547 483. Certaines lignes/valeurs sont supprimées par le HCP pour protection des ménages ou faible déclaration. L'agrégat rural communal est 550 132, soit un écart non localisé de 2 649. Les 14 entités proxy sont des résidus synthétiques et ne sont pas des douars observés.
