# Méthodologie du jeu de données réel (version du 07/12/2026)

Le jeu de données du modèle est construit par `python scripts/build_real_dataset.py`.
Il remplace les 20 zones fictives de la première version (`scripts/generate_synthetic_data.py`, conservé pour la traçabilité).

## 1. Ce qui est RÉEL
| Élément | Valeur | Source (voir `data/external/SOURCE.md`) |
|---|---|---|
| Unités spatiales (zones) | 45 communes : 28 dans la province de Chefchaouen (CH01–CH28) et 17 dans celle d'Ouezzane (OZ01–OZ17) | HCP, RGPH 2024 |
| Population 2024 | 687 290 habitants (Chefchaouen 412 713 ; Ouezzane 274 577) | HCP, RGPH 2024, via citypopulation.de |
| Position des communes | Coordonnées du chef-lieu | Wikidata (P625) |
| Pauvreté | IPM, taux de pauvreté, taux de vulnérabilité, privations (2024) | HCP, cartographie de la pauvreté multidimensionnelle, mai 2025 |
| Établissements | 95 ESSP + 2 hôpitaux provinciaux, avec leur commune et leur catégorie | MSPS, ESSP 2025 et hôpitaux 2024 (data.gov.ma) |

## 2. Ce qui est CALCULÉ à partir du réel
- **Projection en km** : x = (lon + 5,5) × 111,32 × cos(34,5°), y = (lat − 34,5) × 110,57 (projection locale équirectangulaire, erreur < 1 % à cette échelle).
- **Distance à vol d'oiseau** : formule de haversine entre chefs-lieux (rayon terrestre 6 371 km).
- **Indice de vulnérabilité (`ivs_demo`)** : moyenne à poids égaux des valeurs normalisées min-max (sur les 45 communes) de 4 indicateurs HCP 2024 : IPM, taux de vulnérabilité, privation d'accès à l'eau, privation en années de scolarité. **Ce n'est pas l'IVS-TTA officiel**, dont la formule n'a pas été trouvée. C'est un proxy fondé sur des données officielles.

## 3. Ce qui est une HYPOTHÈSE (donnée introuvable, donc simulée et étiquetée)
| Paramètre | Valeur retenue | Justification |
|---|---|---|
| Facteur de détour route / vol d'oiseau | 1,4 (urbain), 1,5 (rural, Ouezzane), 1,7 (rural, Chefchaouen) | Relief du Rif plus marqué dans la province de Chefchaouen ; ordre de grandeur usuel 1,3 à 1,8 |
| Vitesse moyenne | 40 / 35 / 28 km/h | Routes provinciales et pistes de montagne |
| Temps d'accès fixe | + 5 min | Accès au véhicule et au centre |
| Taux de recours | 1,2 consultation par habitant et par an × (0,8 + 0,4 × vulnérabilité) | Ordre de grandeur ; à remplacer par les statistiques d'activité du Ministère |
| Position d'un établissement | Chef-lieu de sa commune | La source ne donne pas de GPS |
| Niveau de « couverture » | Être à 20 min ou moins d'une structure de niveau 2 (hôpital, CSU, CSR-2) | Les CSR-1 et les DR existent partout ; le choix porte donc sur le **niveau** de service |
| Sites candidats | 17 communes sans structure de niveau 2 : **mise à niveau hypothétique** de leur CSR-1 en CSR-2 | L'établissement CSR-1 est réel ; sa mise à niveau est un scénario |
| Coût d'une mise à niveau | 10 MMAD (Chefchaouen, montagne), 8 MMAD (Ouezzane) | **Fictif** |
| Capacités annuelles | HP 80 000 ; CSU 30 000 ; CSR-2 35 000 consultations | **Fictif** (utilisées seulement par l'extension capacitaire) |
| Seuil des scénarios | 20 min | Calculé entre chefs-lieux : ignore les douars éloignés, donc un seuil volontairement court |

## 4. Situation de départ obtenue (structures de niveau 2 existantes, seuil 20 min)
Avec les structures existantes, 78,0 % de la demande simulée est couverte (32 communes sur 45). 13 communes ne le sont pas, dont 6 très vulnérables.
Les communes les plus éloignées d'une structure de niveau 2 sont Amtar (≈ 50 min), Laghdir, Mansoura, Oued Malha et Bni Smih.

## 5. Limites
- Les temps sont calculés **entre chefs-lieux**, pas depuis chaque douar. La couverture réelle intra-communale est donc surestimée.
- Ce n'est pas un réseau routier réel. L'étape suivante serait un calcul d'itinéraires OSM (OSRM) entre chefs-lieux et douars.
- Les établissements sont placés au chef-lieu ; leur position réelle peut différer de plusieurs km.
- Les coûts et les capacités sont fictifs ; les résultats en MMAD ne sont pas des estimations budgétaires.
- Le proxy de vulnérabilité n'est pas l'IVS-TTA.

## 6. Mise à jour après l'audit (07/12/2026)
- **Nom de l'indice** : Indice Composite de Vulnérabilité (ICV) construit pour SanteOptim-TTA. La colonne technique `ivs_demo` est conservée pour la compatibilité. Formule exacte :
  `ICV_i = 1/4 × Σ_k (x_ik − min_k) / (max_k − min_k)`, avec k = IPM, taux de vulnérabilité, privation d'eau, privation d'années de scolarité (HCP 2024, en % de la population, sauf l'IPM qui est un indice de 0 à 1). Pour les 4 indicateurs, une valeur haute signifie plus de vulnérabilité. Le min et le max sont calculés sur les 45 communes, donc l'indice est **relatif** au territoire étudié.
- **Mansoura** : coordonnées corrigées (Q28884284, un douar de Derdara, remplacé par Q6751865, la commune). Voir `data/external/corrections_coordonnees.csv`.
- **Temps** : toujours qualifiés d'« estimés ». Leur incertitude est quantifiée par Monte Carlo (voir `statistical_analysis.md`).
- **Typologie des sites** : 28 structures existantes de niveau 2, toujours ouvertes ; 17 candidats, qui sont des **améliorations de structures existantes** (CSR-1 → CSR-2) ; **aucun nouveau site** (construction), car aucun emplacement réel n'est disponible.
- **Couverture** : une commune est couverte si le temps estimé jusqu'à une structure de niveau 2 ouverte est ≤ 20 min. Les taux sont calculés sur la demande simulée (taux principal) et sur la population RGPH 2024 (taux secondaire). Les deux sont affichés.
