# Registre des décisions — SantéOptim-TTA V2

## D01 — Copie de travail V2 isolée
Extraction dans un nouveau dossier et dépôt Git dédié; l’archive et les données sources sont préservées.

## D02 — Provenance explicite
Les valeurs sont distinguées entre observées, calculées, estimées, simulées et manquantes. Justification : les sources ne permettent pas une recommandation clinique.

## D03 — ÉCLAIREUR et données terrain
Prior Beta(1,1) transparent pour la démonstration. Les observations simulées ont un poids nul; les lignes marquées observées exigent source et date. Aucun stockage n’est activé.

## D04 — Tournées mobiles
Heuristique déterministe gloutonne avec 2-opt, distance géodésique et détour hypothétique. La flotte est planifiée séquentiellement; les arrêts non affectés restent visibles. Ce n’est pas un optimum VRP exact.

## D05 — Modèle ML
Le surrogate Ridge apprend uniquement `demande_simulee`, une cible construite. La validation leave-one-out et les plages bootstrap sont des diagnostics du scénario, pas des performances de prévision sanitaire. SHAP explique le surrogate synthétique.

## D06 — Optimisation avancée
P-médiane et P-centre avec sites existants fixes, facteurs de temps défavorable hypothétiques et mesure d’écart moyen entre provinces. La grille multiobjectif est finie et non exhaustive.

## D07 — SantéTwin-TTA
Paramètres de croissance, de stress de demande et d’extension de capacité affichés comme hypothèses jusqu’en 2030; aucune projection officielle ni causalité d’intervention n’est revendiquée.

## Décisions techniques et scientifiques V3 (2026-12-08)

- Préserver les sources et exploiter les copies trouvées localement; aucune donnée originale n’est modifiée.
- Garder les populations douar HCP telles quelles malgré la non-concordance des agrégats V2, et consigner les écarts sans recalibration.
- Construire un graphe NetworkX compact sur les extrémités OSM afin de limiter l’empreinte mémoire; topologie non certifiée aux intersections internes.
- Estimer les temps avec vitesses par classe et surface de relief synthétique; arcs synthétiques typés.
- Évaluer A/B/C/D par graines appariées, issues Bernoulli synthétiques, test commun 20 % exclu des prélèvements et plafond commun 30 MMAD sur cinq ans. Ne pas forcer un gain de Brier ni de VOI.
- Fixe/mobile : heuristique greedy de couverture douar à 60 min aller-retour et coûts candidats sur cycle de vie; pas de MILP conjoint certifié. Les itinéraires API sont un nearest-next NetworkX.
- SantéTwin accepte uniquement les lignes étiquetées `observed` (source/date requis) ou `simulated` (graine requise); sorties restent des scénarios.
