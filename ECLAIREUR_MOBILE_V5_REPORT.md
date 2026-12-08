# ÉCLAIREUR V5 — tournées adaptatives longitudinales

**Statut : prototype expérimental.** Cette simulation ne constitue pas une étude clinique et n'établit pas la demande sanitaire réelle.

## Question évaluée

La V4 cherchait surtout à déplacer les investissements fixes; 100 graines ne montraient aucun changement de sites entre D et B. V5 étudie une autre cible : le rendement opérationnel de tournées mobiles répétées, avec observation des arrivées à chaque intervention et réallocation des tournées aux périodes suivantes.

## Plan expérimental reproductible

Six bras appariés : (1) tournée fixe, répétée; (2) tournée gloutonne réoptimisée avec le profil de besoins initial, sans apprentissage; (3) collecte aléatoire adaptative; (4) Thompson Sampling sur un posterior Gamma-Poisson; (5) UCB; (6) ÉCLAIREUR qui combine consultations attendues, vulnérabilité, déficit de couverture communal et incertitude. Les mêmes besoins simulés de chaque graine sont fournis à chaque bras.

Il y a 8 périodes, chacune représentant 20 jours d'intervention; 2 unités, chacune limitée à 480 minutes de tournée par jour; une intervention dure 60 minutes par arrêt et le temps moyen d'une consultation est supposé égal à 20 minutes. Chaque visite peut donc recevoir les arrivées et consultations enregistrées. Chaque strate reçoit le même plafond/coût total supposé : 2 véhicules × 0,8 MMAD de CAPEX + 2 véhicules × 0,005 MMAD/jour × 160 jours = **3,2 MMAD**. La durée totale est un scénario de huit vagues; le coût reste une hypothèse héritée de V3, hors carburant, maintenance différenciée et devis d'achat.

Trois blocs disjoints de 100 graines : développement 41000–41099, validation 51000–51099, test final 61000–61099. Les constantes n'ont pas été ajustées sur le test. Le meilleur des quatre bras adaptatifs est sélectionné en validation selon le nombre cumulé de consultations; les critères d'équité et de couverture vulnérable restent des résultats secondaires, publiés pour empêcher de masquer leurs compromis.

## Données géographiques et demande

Les arrêts sont choisis parmi les douars HCP source, au plus trois par commune par quantiles de population, sur des nœuds `douar:<id>` du graphe V3. Les poids des arrêts échantillonnés sont redimensionnés pour retrouver la population totale communale; cela conserve les 45 communes et 687 290 habitants sans prétendre que trois points décrivent toute la géographie. Deux communes sans douar source dans l'extrait utilisent les proxies résiduels synthétiques déjà identifiés dans V3, conservés comme tels. Les unités démarrent à des établissements existants régionaux retenus selon la matrice de temps réseau. Les longueurs et temps de parcours suivent les plus courts chemins NetworkX du graphe V3, dont les vitesses, relief et raccordements sont des estimations/simulations.

La demande d'arrivée est simulée : taux de base 0,001 par personne et vague, multiplicateur de vulnérabilité 0,75–1,25, saisonnalité logarithmique d'amplitude 0,10, choc local log-rate AR(1) de coefficient 0,65 et écart-type d'innovation 0,35, borné à ±1,2. Le processus persistant rend une mesure de la vague précédente potentiellement utile à la suivante; ces paramètres ne sont pas estimés sur des données marocaines. Les comptes simulés sont des arrivées observées uniquement aux arrêts sélectionnés; les points non visités restent inconnus. Les besoins non servis sont comptés dans le scénario latent, pas observés par la politique.

Le posterior Gamma-Poisson commence par Gamma(2,2) et rabat 65 % de la preuve historique avant une nouvelle mesure; c'est une approximation d'adaptation à la non-stationnarité. Thompson tire une valeur par zone du posterior. UCB ajoute une borne d'incertitude. ÉCLAIREUR ajoute une priorité d'équité fondée sur le ratio de service communal/population. Les routes sont des heuristiques gloutonnes de densité de score par coût marginal de trajet; ce n'est pas un optimum certifié de VRP.

## Résultats et décision

Résultats exécutés et graines détaillées : `ECLAIREUR_MOBILE_V5_BENCHMARK.json` et `results/v5/mobile_adaptive_per_seed.csv`; le CSV de validation se trouve dans `results/v5/mobile_adaptive_validation.csv`. L'audit consigne les moyennes et IC95 % appariés définitifs.

L'expérience ne démontre pas d'avantage d'ÉCLAIREUR contre l'optimisation sans apprentissage : la stratégie retenue en validation réalise 238,32 consultations contre 241,82 (différence appariée −3,50, IC95 % [−6,44 ; −0,56]). Le gain contre la collecte aléatoire est positif (+77,38 consultations, IC95 % [69,14 ; 85,62]), mais il ne compense pas la comparaison négative au plan sans apprentissage. Contre Thompson, le gain est +18,06 [12,32 ; 23,80]; contre UCB +2,32 [−0,29 ; +4,93], non significatif. La couverture vulnérable reste légèrement plus basse qu'au plan sans apprentissage (6,93 % contre 7,38 %) et le 10e percentile d'équité est nul. L'écart max-min d'équité est pratiquement identique (0,7812 contre 0,7801), le coût par consultation est supérieur (0,01427 contre 0,01393 MMAD). Ces compromis sont rapportés sans correction du générateur.

Le regret est une **écart à une borne optimiste sans temps de trajet**, où chaque unité pourrait servir huit arrêts par jour. Il est non négatif mais n'est pas le regret exact face à l'optimum VRP. L'incertitude est la variance marginale du posterior Gamma-Poisson et ne capture pas toute l'incertitude de modèle.

## Conséquence fonctionnelle

Les observations longitudinales sont écrites par strate/graine/période dans le CSV avec identifiant, statut de source, présentations simulées et consultations simulées. Aucun bras V5 n'est connecté à SantéTwin ou à l'optimiseur fixe comme recommandation opérationnelle : un benchmark négatif/inconclusif ne justifie pas un nouveau flux de décision. Le module V2/V3/V4 reste disponible et V5 reste une expérience isolée dans le backend. Pour un futur branchement, il faudrait d'abord valider les taux d'arrivée, le temps de consultation, la capacité réelle, les coûts, le protocole de collecte et un pilote prospectif.
