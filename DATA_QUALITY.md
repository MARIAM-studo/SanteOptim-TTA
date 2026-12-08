# Qualité des données — SantéOptim-TTA V2

Contrôles exécutés avec `scripts/audit_data.py` et le validateur de `backend/services/data_loader.py`.

Validation croisée des tables traitées : **OK**. Les totaux de population provinciaux correspondent aux références de l’audit. Aucun doublon de clé ou de ligne complète n’a été détecté dans les neuf tables auditée.

| Table | Lignes | Colonnes | Cellules manquantes | Doublons de lignes | Statut des données |
|---|---:|---:|---:|---:|---|
| `data/external/chefchaouen_communes_rgph2024.csv` | 28 | 3 | 0 | 0 | source secondaire observée |
| `data/external/ouezzane_communes_rgph2024.csv` | 17 | 4 | 0 | 0 | source secondaire observée |
| `data/external/communes_coordonnees_wikidata.csv` | 45 | 6 | 42 | 0 | source Wikidata observée |
| `data/external/hcp_pauvrete_multidim_2024_communes.csv` | 47 | 18 | 0 | 0 | source officielle HCP |
| `data/external/etablissements_sante_essp2025_hopitaux2024.csv` | 97 | 5 | 0 | 0 | source MSPS |
| `data/processed/zones.csv` | 45 | 20 | 0 | 0 | données réelles, calculées et hypothèses |
| `data/processed/sites.csv` | 45 | 13 | 0 | 0 | structures et améliorations hypothétiques |
| `data/processed/distances.csv` | 2 025 | 5 | 0 | 0 | distances/temps estimés |
| `data/processed/scenarios.csv` | 3 | 7 | 0 | 0 | scénarios hypothétiques |

Les 42 absences concernent la colonne descriptive `remarque` de la table de coordonnées; les coordonnées sont renseignées. Les longitudes négatives sont géographiquement valides dans la région. Une absence n’est jamais remplacée automatiquement par zéro.

Résultats détaillés : `results/data_audit_report.json` et `results/data_audit_report.txt`.

## Contrôles V3 géospatiaux (2026-12-08)

- 1 301 identifiants douar uniques; population 2024 présente pour les 1 301, somme source **547 483**.
- Les populations douar ne sont pas recalibrées. La référence du périmètre projet (687 290) diffère de 139 807 habitants; plusieurs agrégats de la couche communale V2 sont également différents. Les bases/versions doivent être réconciliées avec le HCP avant agrégation ou interprétation.
- Coordonnées : 404 candidates OSM non vérifiées + 12 candidates GeoNames + 885 positions synthétiques. Génération reproductible (`seed=2026`) dans les limites des polygones disponibles.
- Réseau source : 11 877 entités; 712 classes piétonnes exclues du graphe motorisé. Graphe compact : 19 478 nœuds et 38 741 arcs après 8 336 paires de ponts synthétiques; un composant faible après raccordement.
- Matrice : 58 545 couples site-douar; 55 771 trajets aller orientés calculables (95,3 %). Les autres restent manquants; aucune valeur manquante n’est remplacée par zéro.
- Les sommets routiers sont les extrémités des segments OSM; les croisements internes aux polylignes ne sont pas tous représentés. Ponts, connecteurs, vitesses et relief sont synthétiques. Les durées ne sont pas observées.

### Précision V3 sur les résidus de population

La table source conserve 1 301 populations douar totalisant 547 483 sur 43 codes communaux. La couche communale du projet totalise 687 290 sur 45 codes. Le dérivé V3 ajoute 14 points proxies, un par commune avec résidu arithmétique supérieur à 1 habitant; population proxy = total communal moins somme douar source. Le total résultant (687 290) est une réconciliation arithmétique, pas une validation : le résidu peut refléter des périodes, périmètres ou bases différentes. Ces proxies ne sont pas des douars et sont exclus des prélèvements et arrêts mobiles ÉCLAIREUR.

### Contrôle du dérivé V3

Le fichier dérivé contient 1 315 points : 1 301 douars source (population cumulée 547 483) et 14 proxies communaux synthétiques portant un résidu agrégé de 139 807 personnes. Le total arithmétique est 687 290; les proxies ne sont pas des observations ni des douars connus. La matrice compte 59 175 couples et 56 373 temps aller calculables (95,3 %).


## Actualisation RGPH officiel et statistiques spatiales (2026-12-08)

- Classeur HCP officiel conservé dans `data/external/hcp_rgph2024_tta_communes.xlsx`; SHA-256 `51e2c80e0fa7b1a3d498a0cc699b560a8cff4f90a61c10415762b7fc9990969c`.
- `scripts/import_hcp_rgph2024.py` apparie par code les 45 communes et produit `data/processed/rgph2024_commune_demographics.csv` (45 lignes, 27 colonnes, codes uniques). Sommes : population légale 687 290, municipale 684 090, urbaine publiée 137 158 et rurale publiée 550 132. Les 37 cellules de résidence masquées restent nulles. Aucune absence n'est remplacée par zéro.
- `scripts/audit_data.py` contr?le maintenant dix tables et confirme les codes HCP uniques, les totaux l?gal/urbain/rural et la r?conciliation par commune; validation crois?e globale: OK.
- Moran Queen, 999 permutations, seed 2026 : ICV proxy I=-0,1001, p=0,396; temps estimé I=-0,0378, p=0,924. Aucun cluster LISA ne reste significatif aprés correction Benjamini-Hochberg. Avec n=45 et des variables proxy/estimées, ce résultat exploratoire ne prouve pas l'absence de structure spatiale.

## Réconciliation douars et population communale

Le classeur `data/v3_sources/HCP_RGPH_2024_douars_TTA.xlsx` est la base régionale HCP RGPH 2024 par douar. Il comprend 792 lignes Chefchaouen et 509 Ouezzane, soit 1 301 douars et 547 483 habitants publiés. Les agrégats communaux publiés ventilent 550 132 personnes en milieu rural et 137 158 en milieu urbain, total 687 290. L'écart de 2 649 entre le détail des douars et l'agrégat rural s'ajoute aux 137 158 personnes urbaines. Il explique arithmétiquement le résidu de 139 807 distribué dans 14 proxies de simulation, sans localiser ces habitants. Le HCP précise que certaines données par douar sont supprimées pour protéger les ménages (notamment moins de 30 ménages) ou quand la déclaration est faible. Les proxies ne sont pas des douars observés.
