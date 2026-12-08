# SantéOptim-TTA V2 — prototype de démonstration

Prototype d’aide à la décision pour l’accessibilité aux soins dans les provinces de Chefchaouen et Ouezzane (Maroc). Cette V2 intègre le module ÉCLAIREUR, des analyses exploratoires, l’optimisation et un jumeau numérique de scénario.

> **Démonstrateur, non outil clinique ni prévision officielle.** Les données observées et leurs sources sont référencées dans `data/external/SOURCE.md`. Les temps, capacités, coûts, demande journalière et paramètres de projection restent des hypothèses. La cible ML est synthétique.

## Geographic data and planning scenarios

The project retains historical screens and modules while adding HCP data, douars and a road graph. Copies of earlier douar/road sources remain in `data/v3_sources/`; source files are preserved. The navigation label for this area is ?Reseau & scenarios?.

Construire les artefacts géospatiaux après installation des dépendances :

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\backend\.venv\Scripts\python.exe scripts\build_v3_geospatial.py
```

Le pipeline conserve les 1 301 douars HCP et ajoute 14 proxies communaux synthétiques des écarts agrégés, soit 1 315 points spatiaux couvrant 45 communes. Les 885 coordonnées manquantes sont synthétiques; 416 coordonnées source sont candidates non vérifiées. Vitesses, topologie simplifiée, relief et raccordements sont des hypothèses.

L’API V3 expose `/api/v3/health`, `/api/v3/eclaireur/benchmark`, `/api/v3/map/douars`, `/api/v3/map/roads`, `/api/v3/isochrone/{site_id}`, `/api/v3/mobile-route` et `/api/v3/health-twin`. Lancer avec `run_backend.bat` et `run_frontend.bat`.

Le benchmark compare quatre stratégies appariées sur un jeu de test commun. Les issues sanitaires sont simulées; le Brier peut empirer. Les coûts mobiles et fixe sont des hypothèses sur un plafond de 30 MMAD et cinq ans; les coûts d’exploitation des structures existantes sont inconnus. Résultats et limites dans `AUDIT_FINAL_V3.md`.

## Fonctionnalités

- Interface React : tableau de bord, diagnostic territorial, simulation MCLP, comparaison, carte interactive, ÉCLAIREUR, analyses ML, SantéTwin et optimisation avancée.
- **ÉCLAIREUR** : valeur attendue de l’information sous prior Beta-Bernoulli, mise à jour après collecte documentée et planification d’une flotte mobile. Les observations simulées ont un poids nul. L’actualisation est sans persistance.
- **ML exploratoire** : modèle Ridge sur `demande_simulee`, diagnostic leave-one-out, plage bootstrap de sensibilité, clustering descriptif et explications SHAP du surrogate synthétique. Ces résultats ne prédisent pas les consultations réelles.
- **Optimisation** : MCLP existant, P-médiane, P-centre, critère de stress et mesure d’équité entre provinces. L’analyse multiobjectif échantillonne une grille finie; elle ne garantit pas une frontière globale.
- **SantéTwin-TTA** : scénarios démographiques et sanitaires 2024–2030, sans prétention de prévision officielle.
- **Carte** : chefs-lieux communaux; fonds OpenStreetMap en ligne et vue de repli hors ligne.

## Démarrage sous Windows

Prerequisites: the project Python environment (`backend/.venv`) and Node.js 18+ with `frontend/node_modules`. Recommended launch: `START_SANTEOPTIM.bat`; open `http://127.0.0.1:5175` (Swagger: `http://127.0.0.1:8001/docs`). Stop with `STOP_SANTEOPTIM.bat`. The legacy `run_backend.bat` and `run_frontend.bat` scripts remain available on their original ports.

Installation manuelle :

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
# Dépendances de tests navigateur
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m uvicorn main:app --reload --port 8000
# Dans un second terminal
cd frontend
npm ci
npm run dev
```

Les versions résolues sont dans `backend/requirements-lock.txt`. Les environnements `.venv` et `node_modules` sont locaux et ignorés par Git.

## Vérification reproductible

```powershell
cd backend
.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm run build
cd ..
.\backend\.venv\Scripts\python.exe scripts/audit_data.py
.\backend\.venv\Scripts\python.exe scripts/inventory_project.py
.\backend\.venv\Scripts\python.exe tests_e2e/e2e_v2_modules.py
```

Au 7 décembre 2026 : **91 tests backend réussis**, **22 vérifications Chrome historiques** et **9 vérifications interactives des modules V2**. Le build de production frontend passe. Rapports dans `results/`; Chrome est requis pour Playwright.

## API V2

| Méthode | Route | Usage |
|---|---|---|
| GET | `/api/map` | Zones et sites avec notes de provenance |
| GET | `/api/eclaireur/candidates` | Priorité de collecte en scénario |
| POST | `/api/eclaireur/active-learning` | Mise à jour et choix des prochaines enquêtes |
| POST | `/api/eclaireur/mobile-route` | Tournée simple ou flotte |
| GET | `/api/ml/surrogate`, `/api/ml/clusters`, `/api/ml/shap` | Analyses sur cible synthétique |
| POST | `/api/optimization/p-median`, `/api/optimization/p-center` | Optimisation spatiale de scénario |
| POST | `/api/optimization/frontier` | Échantillonnage multiobjectif fini |
| GET | `/api/health-twin` | Scénarios SantéTwin 2024–2030 |
| GET | `/api/health` | État de l’application |

Les routes historiques sont aussi disponibles; voir `/docs` pour les paramètres détaillés.

## Documentation et limites

For the current scientific and data limits, read `AUDIT_FINAL_V5.md`, `FINAL_RESULTS.md`, and `documentation/scientific_methods_final.md`. Validate coordinates, travel times, service activity, capacity, staffing, schedules, and costs with institutional sources before any real-world decision. The current simulations are not operational recommendations.

Avant toute décision réelle, valider les coordonnées, temps routiers, fréquentation, capacités, effectifs et coûts auprès des sources institutionnelles. Définir le protocole éthique de collecte terrain et valider les modèles sur des observations indépendantes. Les résultats actuels ne sont pas des recommandations opérationnelles.

## Audit scientifique V2

Consulter `AUDIT_FINAL_V5.md` pour les preuves de code, les scores, les hypothêses simulées, les tests et les limites. Ce prototype reste en développement et ne constitue pas une recommandation sanitaire opérationnelle.

Le dossier `SanteOptim-TTA-V2-Audit-Final.zip` est l'archive de transmission; environnements, dépendances installées, caches, captures temporaires et `.git` en sont exclus.

## Geographic data and planning scenarios

The project retains historical screens and modules while adding HCP data, douars and a road graph. Copies of earlier douar/road sources remain in `data/v3_sources/`; source files are preserved. The navigation label for this area is ?Reseau & scenarios?.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\backend\.venv\Scripts\python.exe scripts\build_v3_geospatial.py
```

Le pipeline conserve les 1 301 douars source et ajoute 14 proxies communaux synthétiques des écarts communaux pour couvrir les 45 communes (1 315 points au total). Les 885 coordonnées douar générées sont synthétiques; 416 coordonnées source sont candidates non vérifiées. Les proxies ne sont pas des douars. Vitesses, topologie simplifiée, relief et raccordements sont des hypothèses.

L’API V3 expose `/api/v3/health`, `/api/v3/eclaireur/benchmark`, `/api/v3/map/douars`, `/api/v3/map/roads`, `/api/v3/isochrone/{site_id}`, `/api/v3/mobile-route` et `/api/v3/health-twin`. Lancer avec `run_backend.bat` et `run_frontend.bat`.

Le benchmark compare quatre stratégies appariées sur un jeu test commun. Les issues sanitaires sont simulées; le Brier peut empirer. Coûts fixes et mobiles sont des hypothèses sous un plafond de 30 MMAD sur cinq ans; les OPEX des structures existantes sont inconnus. Les limites figurent dans `AUDIT_FINAL_V3.md`.



Archive indépendante : `SanteOptim-TTA-V3-Final.zip`. Elle est générée par `scripts/create_v3_archive.py` et exclut `.venv`, `node_modules`, `.git`, `dist`, caches, rendus temporaires et archives imbriquées.

## ÉCLAIREUR V4 — évaluation scientifique

Le benchmark indépendant se lance depuis le frontend **V3 — Évaluation & réseau** via **Exécuter V4 (300 graines)**, ou par `POST /api/v3/eclaireur/v4/benchmark` (minimum 100 réplications par split). Les résultats sont dans `results/v4/`. Aucun gain décisionnel face à l’absence d’apprentissage n’a été démontré. Voir `ECLAIREUR_SCIENTIFIC_REPORT.md` et `AUDIT_FINAL_V4.md`.

## ÉCLAIREUR V5 — tournées mobiles adaptatives (expérimental)

Le benchmark est exposé par `POST /api/v3/eclaireur/mobile-v5/benchmark` (100 graines minimum pour chacun des splits développement, validation et test). Il compare six politiques longitudinales sur des arrivées simulées, des douars source et deux proxies synthétiques signalés. Les observations par période sont dans `results/v5/mobile_adaptive_per_seed.csv`; synthèse et limites : `AUDIT_FINAL_V5.md` et `ECLAIREUR_MOBILE_V5_REPORT.md`. Aucun bénéfice robuste contre l’optimisation sans apprentissage n’a été démontré; V5 n’est pas connecté au frontend de décision ni à SantéTwin.

## Données HCP RGPH 2024 (mise à jour 2026-12-08)

Source: `data/external/hcp_rgph2024_tta_communes.xlsx`; extraction script: `scripts/import_hcp_rgph2024.py`; output: `data/processed/rgph2024_commune_demographics.csv`. The extract matches 45 communes by code and totals 687,290 legal residents and 684,090 municipal residents. Suppressed/missing values remain null; the source workbook was preserved. Provenance and hashes are listed in `data/external/SOURCE.md`.

L'interface expose aussi le benchmark longitudinal mobile et les analyses spatiales. Le test V5 rapporté ne démontre pas de gain robuste d'ECLAIREUR par rapport à l'optimisation sans apprentissage. Toutes les issues correspondantes sont simulées. Voir `AUDIT_FINAL_V5.md` pour la matrice de preuves et les limites restantes.
# Finalisation — lancement et modules de démonstration

Lancer l'application avec `START_SANTEOPTIM.bat` (interface `http://127.0.0.1:5175`, API `http://127.0.0.1:8001/docs`) et arrêter les processus créés par ce script avec `STOP_SANTEOPTIM.bat`. Ces ports distincts évitent d'interrompre d'autres instances locales.

Les ajouts récents sont documentés dans [`AUDIT_FINAL_V5.md`](AUDIT_FINAL_V5.md), [`FINAL_RESULTS.md`](FINAL_RESULTS.md) et [`documentation/scientific_methods_final.md`](documentation/scientific_methods_final.md). La page ÉCLAIREUR expose le CVRP multi-véhicules OR-Tools sur le graphe de routes estimé; SantéTwin ajoute une simulation annuelle interactive; l'analyse statistique inclut une courbe de Lorenz pondérée par population. Les hypothèses de demande mobile, de capacité, de déplacement, de coûts et d'investissement restent clairement simulées/estimées. L'apprentissage actif n'a pas montré de gain robuste dans le benchmark conservé.

Les captures navigateur et figures destinées à la démonstration se trouvent dans `results/demo_captures/` et `results/demo_figures/`. Scripts reproductibles: `tests_e2e/final_demo_capture.py`, `scripts/create_final_figures.py` et `scripts/create_contact_sheet.py`.
