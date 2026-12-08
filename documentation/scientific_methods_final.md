# Méthodes scientifiques et formulations du prototype

## Portée des preuves

Les calculs territoriaux utilisent principalement 45 communes. La population de base est rapprochée au RGPH 2024; la demande de soins, les capacités de planification, les coûts et une partie des coordonnées/temps sont des hypothèses ou des simulations. Les sorties de ce dépôt ne constituent ni une prévision clinique ni une recommandation à déployer.

## Accessibilité et inégalité

Pour une commune $i$, le temps $t_i$ est le minimum disponible vers les structures existantes dans la matrice d'accessibilité. La courbe de Lorenz population-pondérée trie les communes selon $t_i$, puis cumule $X_k=\sum_{j\le k} p_j/\sum_j p_j$ et $Y_k=\sum_{j\le k}p_jt_j/\sum_jp_jt_j$, où $p_j$ est la population. Le Gini est $G=1-\sum_k(X_k-X_{k-1})(Y_k+Y_{k-1})$. Il décrit une distribution de temps estimés; il n'implique pas une inégalité d'utilisation ou de résultats sanitaires.

## MCLP robuste et critères multiples

Pour chaque commune $i$, site candidat $j$, scénario $s$, $x_j\in\{0,1\}$ représente une ouverture, $y_{is}\in\{0,1\}$ la couverture à seuil $T$, $d_i$ la demande simulée et $c_j$ le coût de cycle de vie. Si $a_{ijs}=1$ lorsque $t_{ijs}\le T$, les contraintes exactes OR sont $y_{is}\le\sum_{j:a_{ijs}=1}x_j$ et $y_{is}\ge x_j$ pour chaque site couvrant la commune, avec les sites existants fixés. Le modèle impose $\sum_jc_jx_j\le B$ et une limite de nombre de sites. La robustesse utilise la pire couverture parmi des scénarios de temps nominal/défavorable.

La route `/api/optimization/robust-frontier` échantillonne 20 couples de poids d'une somme pondérée normalisée couverture-coût-écart de couverture par province, résout chaque MILP puis filtre les points dominés. Ce n'est pas une frontière globale exacte; des points Pareto non supportés peuvent être absents. Le coût opérationnel des structures existantes est indisponible et exclu. Les capacités fixes ne sont pas représentées dans ce modèle MCLP robuste.

## VRP mobile OR-Tools

Le service `mobile_vrp.solve_mobile_vrp` utilise un problème prize-collecting multi-véhicules. Chaque véhicule possède une origine, une capacité de consultations et une durée maximale. Pour un arrêt $i$, le bénéfice de sélection est proportionnel à $q_i[1+w_vv_i+w_aa_i]$, où $q_i$ est une demande estimée, $v_i$ un proxy communal de vulnérabilité et $a_i$ un temps d'accès estimé normalisé. Les coûts de déplacement emploient le temps et la distance des plus courts chemins du graphe OSM-derived, qui inclut des connecteurs, vitesses et facteurs de relief synthétiques. Le solveur s'arrête à la limite de calcul demandée; une solution faisable n'est pas une preuve d'optimalité globale.

La demande par douar affichée dans l'interface est un taux modifiable multiplié par la population RGPH; elle est simulée. Les douars-proxies de résidu synthétiques sont exclus des arrêts source.

## Allocation conjointe fixes-mobiles

Le MILP exact à petite échelle choisit des sites candidats et des packages de tournées déjà validés. La couverture/consultation de chaque commune est bornée par sa demande et allouée entre les structures et tournées afin d'éviter le double comptage. Les coûts de cycle de vie incluent CAPEX de sites/véhicules, taux d'OPEX supposé sur l'horizon et coût annuel des tournées. Chaque solution fixe seule, mobile seule ou mixte est résolue sous le même plafond budgétaire. Le raccordement de packages de tournée au jeu d'unités communales reste une tâche d'intégration: les arrêts du VRP sont des douars, alors que le MILP d'allocation est à l'échelle des communes.

## SantéTwin annuel

Sur $y=2024,\dots,2030$, population et demande de scénario croissent géométriquement: $P_{iy}=P_{i0}(1+g)^{y-2024}$; la demande de base simulée est multipliée par le même facteur et par un multiplicateur de choc. Les investissements de sites candidats sont réévalués annuellement selon leur service marginal pondéré par vulnérabilité rapporté à leur coût; les unités mobiles servent ensuite les demandes résiduelles en ordre de priorité. Chaque commune ne peut recevoir plus que sa demande annuelle. Les politiques partagent le même budget plafond de cycle de vie et enveloppe annuelle, avec report des crédits inutilisés.

Les quatre profils `fixed_only`, `mobile_only`, `adaptive_mixed`, `eclaireur_experimental` sont des politiques de scénario, pas des solutions d'optimisation exacte annuelle. Les observations acceptées par le Twin sont explicitement simulées et modifient des priorités; elles ne forment pas une boucle de données terrain persistante. OPEX des établissements historiques exclu.

## Résultats ML et apprentissage actif

La cible du surrogate existant est une demande construite par formule de scénario. Les scores de validation/cross-validation indiquent la capacité à reconstruire cette cible dans le petit jeu territorial, pas une capacité de prévision clinique. Les avertissements de SHAP/sklearn et le faible effectif géographique demeurent documentés. Le benchmark longitudinal V5 compare des scénarios latents appariés et conserve un résultat négatif de l'approche orientée équité face au routage optimisé sans apprentissage; l'Active Learning reste expérimental.

## Méthodes non estimables à ce stade

2SFCA/E2SFCA interprétable est bloquée par l'absence de capacité, horaires, effectifs et disponibilité observés par établissement. Une validation de demande réelle, des intervalles fréquentistes calibrés aux observations terrain, et une hiérarchie bayésienne spatiale demandent des séries de consultations ou enquêtes valides. Le projet n'impute pas ces données par des zéros.
