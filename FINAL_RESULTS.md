# Résultats de finalisation — SantéOptim-TTA

Date de production: 8 décembre 2026. Projet: prototype de recherche et démonstration, non déployé en contexte clinique.

## Résultats et contrôles reproductibles

- **Tests backend:** suite complète **131 passed**, 10 avertissements (Starlette/httpx, SWIG, StandardScaler et SHAP), exécutée depuis la racine avec un répertoire temporaire interne. Après alignement du temps maximal du VRP et du MILP, 5 tests API/Twin ciblés ont aussi réussi.
- **Tests ciblés VRP/Twin/MILP:** 14 passed après correction du test de choc du Twin (test à l'année 2028, correspondant au scénario).
- **Build React:** Vite 6.4.6, 509 modules transformés; build de production final réussi.
- **Playwright:** 15/15 vérifications réussies : dix pages rendues et capturées, exécution OR-Tools, passage des tournées au MILP conjoint, simulation annuelle SantéTwin, affichage mobile et absence d'exception JavaScript. Aucune réponse HTTP >=400; un message console 404 sans réponse correspondante reste non attribué.
- **VRP sur données locales:** smoke test sur artefacts de réseau a donné une solution faisable pour un douar au plafond porté à 600 min (522,54 min estimées, 71,12 km, 2 consultations supposées); à 480 min le stop est refusé selon la contrainte.
- **MILP fixe-mobile:** test exact optimal sur une petite instance, allocation sans double comptage, trois politiques sous budget égal. Essai projet communiqué par l'agent: `Optimal`, deux sites choisis, 28 MMAD de coût estimé sur 30 MMAD; coûts historiques OPEX exclus.
- **Figures:** trois graphiques PNG/SVG créés depuis le benchmark V5 historique et une planche-contact générée à partir de 15 captures.

## Résultats historiques qui restent négatifs

Dans le test V5, l'adaptatif orienté bénéfice/équité a servi 238,32 consultations simulées contre 241,82 pour les tournées optimisées sans apprentissage; différence appariée moyenne −3,50, IC 95 % [−6,44; −0,56]. L'apprentissage actif n'est donc pas promu comme avantage démontré. La dégradation historique du Brier V4 et l'absence de changement des investissements fixes sont conservées dans les rapports V4/V5. Les nouvelles fonctionnalités opérationnelles portent sur le routage et la planification/scénarisation; elles ne réécrivent pas ces historiques.

## Données/provenance

Le classeur HCP RGPH 2024 et l'extraction communale produisent 45 lignes appariées, population légale 687 290 et population municipale 684 090. Les 1 301 douars et les données géographiques sont de provenance mixte; coordonnées/temps issus d'OSM ou approximés/générés, demande, capacités de démonstration, budgets et coûts de tournée sont hypothèses. Les sources brutes n'ont pas été écrasées.

## Limites ouvertes

1. La frontière robuste est un ensemble fini de points non dominés issus de MILP à somme pondérée, pas une frontière Pareto exhaustive; le coût/incertitude d'accès s'appuie sur hypothèses.
2. Le VRP utilise les graphes et temps estimés; son propre solveur ne porte pas de budget cycle de vie.
3. L'interface convertit les arrêts desservis du VRP en packages agrégés par commune, puis compare fixe/mobile/mixte avec le MILP; les noms commune/douar doivent correspondre et les coûts d'unités/route sont des champs hypothétiques.
4. SantéTwin compare des trajectoires annuelles paramétrables jusqu'en 2030, avec chocs et reallocation heuristique; ce n'est pas un forecast calibré, ne modélise pas la qualité clinique, et ignore l'OPEX historique non documenté.
5. 2SFCA/E2SFCA et validation de demande sanitaire observée sont impossibles sans capacité/horaires/effectifs/consultations localisées.
6. Coordonnées de douars générées et connecteurs routiers synthétiques ne permettent pas de revendiquer une desserte réelle ou la praticabilité des trajets.

## Reproduction

Depuis PowerShell, à la racine:

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -q --basetemp results\pytest-tmp
cd frontend; npm.cmd run build
backend\.venv\Scripts\python.exe tests_e2e\final_demo_capture.py
backend\.venv\Scripts\python.exe scripts\create_final_figures.py
backend\.venv\Scripts\python.exe scripts\create_contact_sheet.py
```

Le benchmark V5 et son protocole sont conservés dans `ECLAIREUR_MOBILE_V5_BENCHMARK.json` et `ECLAIREUR_MOBILE_V5_REPORT.md`.
