# Rapport d'audit scientifique et technique — SanteOptim-TTA (07/12/2026)

**Périmètre.** L'audit couvre les données, l'indice de vulnérabilité, les temps de déplacement, le modèle MCLP, les taux de couverture, les trois scénarios, le backend et le frontend, et les tests.

**Méthode.** Chaque résultat a été recalculé **indépendamment** (numpy, sans le moteur PuLP) par `scripts/audit_scientifique.py`. Les sorties sont dans `results/audit/`. Toutes les valeurs ci-dessous proviennent de l'exécution de ce script et des tests.

**Statut des données.**
- *Réel* : population, pauvreté HCP, établissements, coordonnées.
- *Estimé* : temps de trajet.
- *Hypothèse* : demande, coûts, capacités, sites candidats.

Les résultats sont des **simulations**, pas des observations de terrain. Le système **n'est pas déployé**.

---

## 1. Éléments vérifiés et corrects

| Élément | Vérification | Résultat |
|---|---|---|
| Unités territoriales | Le modèle utilise-t-il les 45 communes ou les 20 zones fictives ? | **45 communes réelles** (28 + 17). Les 20 zones fictives ne sont plus utilisées par le modèle |
| Population RGPH 2024 | Sommes provinciales contre totaux publiés | Chefchaouen 412 713, Ouezzane 274 577 : **identiques** |
| Population (contre-vérification) | Comparaison commune par commune avec Wikidata (P1082) | **45/45 identiques** |
| Pauvreté HCP 2024 | Contrôle interne IPM = H × A ; bornes 0–100 % | Écart max 0,0005 (arrondis) ; bornes respectées |
| Établissements | Nombre et catégories | 97 = **95 ESSP 2025 + 2 hôpitaux provinciaux** (39 DR, 26 CSR-2, 18 CSR-1, 10 CSU, 1 CRSR, 1 CDTMR) |
| Nature des entités Wikidata | Chaque entité est-elle une commune ? | 45/45 après correction (voir §2) |
| Indice composite | Valeurs du fichier contre formule recalculée | Écart max 0,0000 ; **sens croissant vérifié** pour les 4 indicateurs |
| Matrice des temps (45 × 45) | Recalcul haversine × détour ÷ vitesse × 60 + 5 | Écart max 0,05 km et 0,05 min (arrondi à 0,1) |
| Seuil | Couverture si temps ≤ 20 min (inclusif) | Conforme ; testé à la limite (20,0 couvert, 20,1 non couvert) |
| MCLP | Objectif, variables binaires, contraintes K, budget, couverture, existants toujours ouverts | Conforme à la formulation (`documentation/mclp_methodology.md`) |
| Optimalité | Sites du moteur contre énumération exhaustive des combinaisons | **Identiques** pour S1, S2 et S3 |
| Taux annoncés | Recalcul indépendant | Actuel **78,03 %**, S1 **83,10 %**, S2 **87,25 %**, S3 **92,69 %** de la demande : **confirmés** (aucune valeur écrite en dur ; test automatique) |
| Contraintes | Budget et K | S1 : 20/20 MMAD, 2/2 ; S2 : 38/40, 4/4 ; S3 : 66/70, 7/7 |

## 2. Problèmes détectés

1. **Coordonnées de Mansoura erronées (donnée).**
   - L'entité Wikidata Q28884284 est un **douar de la commune de Derdara**, pas la commune.
   - Elle a été détectée par un contrôle statistique : elle était à 36,7 km des autres communes de son cercle HCP (115106), contre 19 km au plus pour toutes les autres.
   - La commune est Q6751865 « Mançoura » : province de Chefchaouen, population 13 526, identique au RGPH.
2. **Mauvaise interprétation du modèle capacitaire (communication).**
   - Le PowerPoint et le script oral disaient « avec capacités, S3 sert 82,9 % ».
   - Or 82,9 % est la demande des communes **entièrement** servies. La demande réellement servie est **91,5 %**.
3. **Valeur codée en dur dans l'interface.** La page Comparaison affichait « zones couvertes … /20 » au lieu de « /45 ».
4. **Risque d'écrasement des données réelles.** `generate_synthetic_data.py` écrivait encore dans `data/processed/`. Le relancer aurait remplacé les 45 communes par les 20 zones fictives.
5. **Terminologie de l'indice.**
   - Le nom « IVS-démo / proxy » restait ambigu.
   - L'indice est désormais présenté comme l'**Indice Composite de Vulnérabilité (ICV) construit pour SanteOptim-TTA**, explicitement distinct de l'IVS-TTA officiel.
   - La colonne technique `ivs_demo` est conservée pour la compatibilité.
6. **Temps non qualifiés d'« estimés »** à plusieurs endroits de l'interface (bandeau, curseur du seuil, tableaux).
7. **Absence d'analyse statistique et d'incertitude.**
   - Aucune statistique descriptive, aucune corrélation, aucun test de robustesse de l'indice.
   - Aucune mesure de l'effet des hypothèses de temps sur les taux annoncés.
8. **Tests incomplets.**
   - Les 56 vérifications annoncées (39 backend + 17 navigateur) ne testaient pas sur une instance contrôlée :
     - la contrainte budgétaire active ;
     - le départage par le coût ;
     - le seuil à la limite.
   - Elles ne testaient pas non plus :
     - les données invalides ou manquantes ;
     - l'imbrication des scénarios ;
     - le recalcul indépendant des couvertures ;
     - le contrat de données entre frontend et backend.
9. **Points méthodologiques à signaler (non corrigeables sans nouvelles données).**
   - Le seuil « forte vulnérabilité ≥ 0,6 » est **relatif**, puisque l'indice est normalisé sur les 45 communes. Il retient 16 communes, contre 15 pour le tercile supérieur.
   - La demande est déjà modulée par l'ICV. L'option « demande × (1 + ICV) » compte donc la vulnérabilité **deux fois** : c'est voulu, et c'est documenté.
   - Les **nouveaux sites** (constructions) ne sont pas modélisés : aucun emplacement candidat réel n'est disponible. Seules les **améliorations de structures existantes** (CSR-1 → CSR-2) sont proposées.

## 3. Corrections effectuées

| # | Correction | Fichiers |
|---|---|---|
| 1 | Correction documentée de Mansoura (fichier collecté **non modifié**) ; vérification Wikidata des 45 communes | `data/external/corrections_coordonnees.csv`, `data/external/verification/wikidata_verification_communes.csv`, `scripts/build_real_dataset.py` |
| 2 | Ajout de « demande réellement servie » (91,5 % pour S3) ; textes corrigés | `backend/services/scenarios.py`, `frontend/src/pages/Comparison.jsx`, `presentation/*` |
| 3 | « /20 » remplacé par le nombre réel de communes | `frontend/src/pages/Comparison.jsx` |
| 4 | Générateur synthétique redirigé vers `data/archive/synthetique_v1/` ; anciennes versions archivées (`data/archive/processed_v2_avant_audit/`, `results/archive_v2_avant_audit/`) | `scripts/generate_synthetic_data.py` |
| 5 | Terminologie ICV dans l'interface, la documentation et le PowerPoint | multiples |
| 6 | Mentions « temps estimés » (bandeau, curseur, tableaux, carte) | `frontend/src/App.jsx`, pages |
| 7 | Module statistique, endpoint `GET /api/statistics`, panneaux statistiques (Diagnostic) et d'incertitude (Comparaison), script d'audit | `backend/services/statistics.py`, `backend/routes/api.py`, `frontend/src/components/StatsPanels.jsx`, `scripts/audit_scientifique.py` |
| 8 | 30 tests backend et 5 vérifications navigateur ajoutés | `backend/tests/test_audit.py`, `tests_e2e/e2e_check.py` |
| 9 | Population couverte / non couverte et communes très vulnérables non couvertes ajoutées à la comparaison | `backend/services/scenarios.py`, `Comparison.jsx` |

## 4. Résultats recalculés (seuil de 20 min vers une structure de niveau 2, temps estimés)

| | Actuel | S1 (20 MMAD, K = 2) | S2 (40 MMAD, K = 4) | S3 (70 MMAD, K = 7) |
|---|---|---|---|---|
| Communes mises à niveau | — | Iounane, Mansoura | + Bni Smih, Bni Quolla | + Derdara, Oued Malha, Asjen |
| Coût (MMAD fictifs) | 0 | 20 | 38 | 66 |
| Couverture de la **demande** | 78,0 % | 83,1 % | 87,3 % (87,25) | 92,7 % |
| Couverture de la **population** | 79,0 % | 83,8 % | 87,8 % | 92,8 % |
| Population couverte | 542 641 | 575 661 | 603 130 | 637 960 |
| Population non couverte | 144 649 | 111 629 | 84 160 | 49 330 |
| Communes couvertes | 32/45 | 34/45 | 36/45 | 39/45 |
| Communes très vulnérables couvertes | 10/16 | 11/16 | 11/16 | 13/16 |
| Coût par 1 000 habitants gagnés | — | 0,61 | 0,63 | 0,69 |
| **IC 95 % (Monte Carlo, temps incertains)** | 75,0 – 85,5 % | 80,1 – 90,5 % | 84,2 – 92,6 % | 89,6 – 96,4 % |
| Demande réellement servie (modèle capacitaire) | — | 81,9 % | 86,0 % | 91,5 % |

**Lecture.**
- Les scénarios sont **comparables** : même seuil, mêmes structures existantes, même définition de la couverture.
- Ils sont **imbriqués** : les sites de S1 sont inclus dans S2, et ceux de S2 dans S3.
- Le coût par habitant gagné augmente : les **rendements sont décroissants**.
- Six communes ne sont couvertes dans aucun scénario : Amtar, Bni Ahmed Gharbia, Bni Salah, Laghdir, Tassift et Mzefroune.
- La correction de Mansoura ne change pas les taux. En revanche, son temps estimé passe de 37,7 à 42,0 min, et Mansoura devient la **1re commune prioritaire**.

**Robustesse de la décision (S2).** Le scénario a été ré-optimisé 200 fois, avec un détour multiplié par U(0,85 ; 1,15) et une vitesse multipliée par U(0,8 ; 1,2).
- Bni Smih, Iounane et Mansoura sont choisies dans **100 %** des cas.
- Bni Quolla est choisie dans 84 % des cas, Asjen dans 11 %.

## 5. Analyse statistique (n = 45 communes)

**Statistiques descriptives** (indicateurs HCP 2024 réels) :

| Indicateur | Moyenne | Écart-type | Médiane | Min – Max |
|---|---|---|---|---|
| IPM | 0,059 | 0,023 | 0,061 | 0,009 – 0,122 |
| Taux de pauvreté (%) | 14,7 | 5,7 | 15,0 | 2,5 – 30,1 |
| Taux de vulnérabilité (%) | 23,4 | 6,2 | 23,4 | 2,3 – 33,8 |
| Privation eau (%) | 49,8 | 21,1 | 50,9 | 0,5 – 90,8 |
| ICV | 0,55 | 0,16 | 0,56 | 0,00 – 0,87 |
| Temps estimé niveau 2 (min) | 15,0 | 12,1 | 7,1 | 6,5 – 49,7 |

- La privation d'accès à l'eau est l'indicateur le plus dispersé (CV = 0,42).
- L'ICV est asymétrique à gauche (asymétrie = −1,37) : les deux communes urbaines sont très en dessous des autres.

**Cohérence de l'indice.**
- Alpha de Cronbach = **0,78** : cohérence interne acceptable.
- Le premier axe de l'ACP explique **60,8 %** de la variance.
- Corrélations de Spearman entre indicateurs : de 0,11 (eau / scolarité, n.s.) à 0,61 (IPM / scolarité, p < 0,001).
- Les 4 indicateurs apportent donc des informations en partie distinctes.

**Robustesse du classement.**

| Variante testée | Spearman avec la référence | Communes en commun dans le top 10 |
|---|---|---|
| Poids aléatoires (2 000 tirages de Dirichlet) | médiane 0,90 (5e centile 0,77) | — |
| Standardisation z | 0,997 | 9/10 |
| Agrégation par rangs | 0,985 | 7/10 |
| Moyenne géométrique | 0,973 | 9/10 |
| Poids issus de l'ACP | 0,977 | 8/10 |
| IPM seul | 0,71 | 5/10 |

Ouaouzgane, Bni Mansour, Derdara et Mansoura restent dans le top 10 dans au moins 96 % des tirages.

**Accès et inégalités.**
- Corrélation vulnérabilité / temps estimé : ρ = 0,25 (p = 0,09) ; relation positive mais **non significative** à 5 %.
- Indice de Gini des temps, pondéré par la population : 0,37.
- Le temps estimé diffère selon la province (Mann-Whitney p = 0,006) ; l'ICV ne diffère pas (p = 0,81).

**Sensibilité au seuil** (situation actuelle) : 71,0 % à 10 min ; 73,4 % à 15 min ; 78,0 % à 20 min ; 85,5 % à 25 min ; 87,3 % à 30 min ; 98,8 % à 45 min.

## 6. Tests exécutés (résultats réels)

- `pytest` : **69 tests réussis** sur 69 (39 initiaux, adaptés, et 30 tests d'audit). Fichier : `results/test_results_backend.txt`.
- Tests de l'interface dans Chrome : **22 vérifications réussies** sur 22. Fichier : `results/test_results_e2e.txt`.
- `scripts/audit_scientifique.py` : tous les contrôles sont « OK ». Fichier : `results/audit/synthese_audit.md`.
- Les 8 endpoints sont testés : health, zones, sites, dashboard, scenarios, optimize, compare-scenarios et statistics.
- Le lancement sous Windows reste **non testé** (environnement Linux).

## 7. Limites qui subsistent

1. Les **temps sont estimés** (vol d'oiseau × détour ÷ vitesse supposée) entre chefs-lieux. Ce ne sont pas des temps routiers observés, et les douars ne sont pas pris en compte. L'IC 95 % de la situation actuelle (75–86 %) montre que les taux dépendent fortement de cette hypothèse.
2. Les établissements sont placés au chef-lieu de leur commune, faute de coordonnées publiées.
3. Les **coûts et les capacités sont fictifs**. Les montants en MMAD ne sont pas des estimations budgétaires.
4. L'**ICV n'est pas l'IVS-TTA officiel** (formule non disponible). Son seuil de 0,6 est relatif.
5. La population vient d'une source secondaire citant le HCP. Elle concorde avec Wikidata, mais il reste à la recouper sur la note officielle du HCP.
6. La demande (1,2 consultation par habitant) est une hypothèse.
7. Les nouveaux sites (constructions) et les unités mobiles ne sont pas modélisés.
8. Les p-valeurs sont calculées par approximation (loi normale ou de Student), sans scipy. Avec n = 45 et une analyse exploratoire, elles sont indicatives.
