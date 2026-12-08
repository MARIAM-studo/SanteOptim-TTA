# Cahier des charges — prototype SantéOptim-TTA V2

Date : 7 décembre 2026. Dossier de travail isolé : `SanteOptim-TTA-V2`. Les fichiers de l'archive source demeurent inchangés.

## 1. Objectif et périmètre

Construire un prototype démontrable d'aide à la planification territoriale pour Chefchaouen et Ouezzane, avec priorité à ÉCLAIREUR. Le prototype compare des scénarios et facilite l'exploration des hypothèses; il ne fournit ni diagnostic individuel, ni recommandation clinique, ni décision d'implantation engageante.

Le jeu actuel comprend 45 communes, 95 ESSP et 2 hôpitaux. La population RGPH est réelle; vulnérabilité composite est calculée sur indicateurs HCP; coordonnées des chefs-lieux proviennent de Wikidata; demande, capacités, temps de trajet, coûts et candidats d'amélioration sont des hypothèses/scénarios. Aucune série de consultations locales observées n'est présente.

## 2. Règles de provenance et de sûreté scientifique

Chaque résultat doit être étiqueté `observed`, `calculated`, `estimated`, `simulated` ou `missing`. Une simulation ne devient jamais une observation par l'entraînement, l'agrégation ou une réponse d'API. Les valeurs manquantes restent manquantes; aucune imputation zéro silencieuse. Les performances de modèles entraînés sur la demande calculée sont qualifiées de diagnostics de reproduction du scénario, jamais de validation prédictive réelle. Les scores d'incertitude sont des intervalles de sensibilité tant qu'il n'existe pas de validation probabiliste externe.

Les limites de données (45 points communaux, pas de polygones administratifs fiables fournis, routes/temps non observés, capacités locales inconnues) accompagnent les cartes et résultats concernés. Les itinéraires et sites doivent porter un statut hypothétique lorsqu'ils ne sont pas confirmés. Aucune approbation foncière ou clinique n'est déduite.

## 3. Modules et critères d'acceptation

### 3.1 ÉCLAIREUR — priorité P0
- Valeur de l'information (VOI) : prior explicite pour indicateurs de terrain binaires/probabilistes, gain attendu de réduction d'incertitude, pénalité de déplacement configurable et reproductible.
- Active Learning : file de collecte transparente; les lignes simulées n'actualisent pas le posterior observé. Collecte ajoutée avec source/date/statut, puis recalcul de priorités et versionnage des jeux.
- Unités mobiles : capacité/temps de service et fenêtre journalière paramétrables; tournée de présélection avec distance géodésique/détour clairement simulée; algorithme VRP exact ou heuristique documentée; inclure les arrêts non servis et la faisabilité inconnue.
- Restituer valeur d'information, tournée, demandes d'entrée, hypothèses et limites via API et écran démontrable.

### 3.2 Modèles prédictifs et typologies — P1
- Définir la cible et son statut; bloquer l'entraînement opérationnel en l'absence de résultats sanitaires/consultations observés.
- Fournir un mode d'exercice/surrogate simulé explicitement étiqueté, validation croisée adaptée au faible effectif, baseline, métriques, calibration ou incertitude de sensibilité.
- Clustering descriptif reproductible, normalisation et profils; avertir qu'un cluster n'est pas une classe clinique.
- SHAP seulement si le modèle/dépendance est installé et compatible; autrement explications additives/permutation nommées correctement.

### 3.3 Optimisation — P1
- P-médiane (somme pondérée de distances/temps), P-centre (distance maximale), MCLP existant, version capacitaire; unités/poids et sites ouverts explicités.
- Robustesse : résultats sous scénarios de demande, temps et capacité; décrire scénarios retenus et critère robuste (pire cas ou regret), pas une robustesse non calculée.
- Multiobjectif : frontière ou méthode epsilon/pondération, coût/couverture/équité; calcul des écarts territoriaux, pas seulement une somme nationale.
- Petits cas résolus par énumération exhaustive comme oracle de tests; statut solveur et infeasibility lisibles.

### 3.4 SantéTwin-TTA — P2
- Projections de population/demande jusqu'en 2030 par scénarios de croissance explicitement hypothétiques, valeurs initiales sourcées, pas de présentation comme prévision officielle.
- Simuler des leviers (nouveau service, renfort, unité mobile, météo) via paramètres traçables; comparer base/scénario; éviter la double comptabilisation des personnes et demandes.
- Résultats annuels, incertitudes, hypothèses et avertissements exportables.

### 3.5 Cartographie interactive — P1
- Carte navigable avec légende, filtres, infobulles et distinction centres communaux/établissements/candidats/arrêts mobiles.
- N'utiliser que les coordonnées présentes et correctement étiquetées; signaler les positions au chef-lieu comme approximation. Ne pas inventer de polygones/itinéraires réseau. Afficher une vue analytique en solution de repli si tuiles Internet indisponibles.

### 3.6 Intégration et qualité — P0
- API FastAPI validée Pydantic, endpoints documentés, erreurs explicites, résultats JSON sérialisables, tests unités/intégration.
- Frontend React : navigation, chargement/erreur, appels API sans résultats codés en dur; interface tablette/mobile, provenance et statut visibles.
- Environnement isolé et versions de dépendances verrouillées; build/test reproductibles, Git isolé au projet V2.

## 4. Architecture cible

`backend/services/` contient logique métier pure et testée; `backend/routes/` valide les requêtes et expose les services; `backend/models/` définit les contrats; `frontend/src/pages/` présente Dashboard, Carte, ÉCLAIREUR, Optimisation, SantéTwin et Diagnostic; `data/raw` reste intact, `data/external` garde la provenance, `data/processed` contient transformations traçables, `results/` contient les sorties de démonstration. Paramètres d'hypothèses regroupés en configuration et seed.

## 5. Démonstration de fin

Un lancement backend + frontend, health-check API, scénarios comparés, écran ÉCLAIREUR (choix de lieux à visiter puis mise à jour de priorités avec une nouvelle observation explicitement marquée), carte des points existants, horizon 2030 en scénario, et réponse négative/documentée lorsqu'une fonctionnalité nécessiterait une observation absente. Aucun résultat artificiel ne doit être qualifié d'empirique.

## 6. Hors périmètre clinique

Aucune décision de traitement, triage de patient, diagnostic, prédiction d'état de santé individuel, ou transmission réelle de données médicales. Les questionnaires terrain futurs doivent être définis avec professionnels et gouvernance de données avant collecte.