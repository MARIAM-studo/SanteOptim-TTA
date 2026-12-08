# Audit final V5 — interventions mobiles adaptatives

Date : 8 décembre 2026. Le périmètre V5 est une nouvelle expérience longitudinale ÉCLAIREUR. Les analyses et fichiers V2–V4 sont conservés.

## Implémentation vérifiable

- `backend/services/eclaireur_mobile_v5.py` : trajectoires communes de demande simulée, sélection d'arrêts, mise à jour Gamma-Poisson, réallocation des unités, mesures de tournée et benchmark longitudinal.
- `backend/routes/v3.py` expose `POST /api/v3/eclaireur/mobile-v5/benchmark` (100 graines minimum par split).
- Données spatiales : `data/processed/v3/douars_v3.csv`, `road_graph_v3.graphml`, matrices V3. 129 arrêts représentés par des points douar HCP source (3 par commune disponible) et 2 par les proxies communaux résiduels explicitement synthétiques; les populations sont redimensionnées aux totaux communaux (687 290). Les unités commencent à deux dépôts sanitaires existants, un par province, choisis via la matrice de temps réseau.
- Scénarios appariés : 300 graines, blocs disjoints développement 41000–41099, validation 51000–51099, test 61000–61099. Les 6 politiques reçoivent la même trajectoire latente et les mêmes arrivées par graine.
- Contrôle de ressources identique : 2 unités, 8 vagues × 20 jours, maximum 480 min/jour, arrêt de 60 min, consultation de 20 min. Coût assumé identique : CAPEX 1,6 MMAD + OPEX 1,6 MMAD = plafond/coût total de scénario **3,2 MMAD**.
- Les lignes détaillées par graine/bras, y compris l'identifiant, période et arrivées/consultations simulées par site visité, sont dans `results/v5/mobile_adaptive_per_seed.csv`.

## Résultats du test indépendant (100 graines)

| Stratégie | Consultations cumulées | Demande non satisfaite | Couverture vulnérable | MMAD/consultation | Distance km | Temps h | Réduction variance Gamma | Écart équité max−min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fixe non adaptative | 241,82 | 5 552,30 | 0,07382 | 0,01393 | 7 883,00 | 1 100,36 | 0,00721 | 0,7801 |
| Optimisée sans apprentissage | 241,82 | 5 552,30 | 0,07382 | 0,01393 | 7 883,00 | 1 100,36 | 0,00721 | 0,7801 |
| Adaptative aléatoire | 160,94 | 5 633,18 | 0,01732 | 0,02148 | 7 742,09 | 1 153,66 | 0,01344 | 0,6800 |
| Thompson Sampling | 220,26 | 5 573,86 | 0,06041 | 0,01565 | 8 002,75 | 1 113,34 | 0,01243 | 0,6873 |
| UCB | 236,00 | 5 558,12 | 0,06739 | 0,01443 | 7 960,94 | 1 108,25 | 0,01017 | 0,7479 |
| ÉCLAIREUR bénéfice/équité | 238,32 | 5 555,80 | 0,06926 | 0,01427 | 7 886,56 | 1 105,99 | 0,00814 | 0,7812 |

La méthode adaptative retenue sur validation est ÉCLAIREUR bénéfice/équité (meilleure moyenne de consultations parmi les quatre politiques adaptatives). Sur le test, contre l'optimisation sans apprentissage, la différence appariée est **−3,50 consultations**, IC95 % **[−6,44 ; −0,56]**, n=100. Le bras adaptatif retenu est aussi moins performant contre Thompson et UCB; son avantage contre la collecte aléatoire est important, mais la comparaison pertinente au meilleur plan sans apprentissage reste négative. Ce résultat ne justifie pas la promotion du module.

Le 10e percentile de couverture communale est nul pour les six stratégies. La couverture du quartile vulnérable est plus faible pour ÉCLAIREUR (6,93 %) que pour le plan sans apprentissage (7,38 %). L'écart max−min communal est pratiquement identique (0,7812 contre 0,7801); la fonction d'équité ne produit donc pas le bénéfice espéré. Les bras fixe et réoptimisé sans apprentissage sont identiques car le profil spatial connu reste invariant : seule une saisonnalité commune est prévisible sans observation locale.

Le regret est un **écart à une borne optimiste sans temps de trajet**, où chaque unité pourrait théoriquement servir huit arrêts par jour; ce n'est pas le regret exact de l'optimum VRP. La mise à jour Gamma-Poisson et le ratio d'équité sont des approximations. L'incertitude réduite est la variance marginale Gamma et n'exprime pas toute l'incertitude prédictive.
## Explication des limites

1. Les besoins, taux temporels, saisonnalité, arrivées, consultations et non-recours sont synthétiques. Le taux de base 0,001/personne/vague et le processus lognormal AR(1) (ρ=0,65, innovation SD=0,35) ne sont pas estimés sur données sanitaires marocaines.
2. Les visites de 60 min et consultations de 20 min sont des hypothèses. L'OPEX plat V3 n'intègre ni carburant ni maintenance variable selon la distance.
3. Trois douars par commune sont une simplification spatiale; deux localités sont des proxies et signalées synthétiques. Les temps utilisent les vitesses/reliefs estimés V3.
4. Le VRP est une heuristique gloutonne, avec jusqu'à 2 dépôts régionaux. Le test couvre 100 trajectoires indépendantes après sélection sur 100 graines validation; aucun réglage de paramètre sur le test n'a été effectué.
5. ÉCLAIREUR ne démontre ni hausse robuste des consultations ni meilleure couverture vulnérable. Le gain aléatoire non significatif ne justifie pas de liaison au jumeau numérique.

## Décision d'intégration

Le service expérimental est exposé au backend, mais V5 n'a pas été connecté à SantéTwin, à l'optimiseur d'investissement fixe ni au frontend d'aide à la décision. Cette absence de branchement est conforme au critère d'intégration demandé : aucun bénéfice robuste n'a été démontré. V2–V4 restent accessibles; les résultats négatifs V4 demeurent dans leurs fichiers.

## Vérifications

- Benchmark 3×100 graines : exécuté; artefacts JSON et CSV créés.
- `py_compile` du service et de la route : réussi.
- Tests spécifiques `backend/tests/test_eclaireur_mobile_v5.py` : vérification de reproductibilité, évolution temporelle, budgets communs et séparation des graines; suite complète : 110 tests passés et 7 avertissements de dépendances.
- Build frontend : aucun changement nécessaire puisque V5 n'est pas promu; l'interface V4 existante est conservée.
- Archive de transmission : `SanteOptim-TTA-V5-Final.zip`, vérifiée sans environnements virtuels, caches, `node_modules` ou ZIP imbriqués.
