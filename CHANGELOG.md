# Historique des modifications

## 2026-12-07 — Prototype V2
- Copie isolée du projet, environnement Python, dépendances verrouillées et dépôt Git local.
- Inventaire récursif et audit de neuf tables CSV; dictionnaire courant, qualité et données manquantes documentés.
- Module ÉCLAIREUR livré : Active Learning, tournées de flotte, réoptimisation et interface; heuristique accélérée et testée.
- Carte interactive, ML exploratoire, clustering, SHAP, optimisation P-médiane/P-centre et SantéTwin-TTA.
- Résultats de validation : 91 tests backend, 22 tests navigateur historiques, 9 tests interactifs V2, build Vite réussi.
- Présentation `SanteOptim-TTA_V2_demo.pptx` créée séparément; fichiers originaux conservés.

## 2026-12-07 — audit approfondi V2

- Ajout de l'evaluation spatiale multi-modeles, SHAP local/global selectionnable, validation du clustering et detection d'anomalies.
- Ajout de l'experience ECLAIREUR simulee de bout en bout, du cout mobile hypothese et des comparaisons avant/apres.
- Ajout du MCLP robuste multiobjectif et connexion de la capacite mobile scenarisee a SanteTwin.
- Ajout de tests specifiques et de `AUDIT_FINAL_V2.md`.

## 2026-12-08 — Extension V3 géospatiale et expérimentale
- Copies en lecture seule des sources de douars, candidats GPS et routes OSM; ajout de provenance et statuts.
- Graphe NetworkX compact, 1 301 points douar traçables, plus courts chemins, matrice de 58 545 OD, endpoints cartographiques, isochrones de points et tournées.
- Benchmark ÉCLAIREUR A/B/C/D apparié à 100 graines, métriques de décision et résultats négatifs explicites.
- SantéTwin jusqu’en 2030, chocs sanitaires/démographiques, entrée d’observations typées et sélection gloutonne annuelle des sites.
- Écran React V3, tests dédiés, dictionnaire, qualité et rapport `AUDIT_FINAL_V3.md`.
- Création de `SanteOptim-TTA-V3-Final.zip` propre avec audit post-création de 214 fichiers et exclusions vérifiées.


## 2026-12-08 — Audit transversal et intégration contrôlée
- Point de restauration Git avant modifications (`codex/finalization-baseline`, commit `c15c41d`).
- Ajout du classeur communal HCP RGPH 2024 et d'une extraction reproductible des 45 communes appariées par code, incluant les tableaux par milieu. Sources brutes préservées.
- Réconciliation documentée des résidus douars/communes, avec suppression HCP pour confidentialité et faible déclaration.
- Ajout des statistiques spatiales Moran/LISA, de la sensibilité interactive des poids ICV et de l'affichage du benchmark longitudinal mobile.
- Résultat ECLAIREUR V5 négatif conservé. Suite backend : 115 tests réussis; build frontend réussi.
