# Feuille de route SantéOptim-TTA

## Réalisé dans le prototype V2
- ✅ Recherche, contrôle et extraction de l’archive dans un dépôt V2 isolé; originaux préservés.
- ✅ Environnement Python, dépendances verrouillées, environnement npm et Git dédié.
- ✅ Inventaire des fichiers et audit de 9 tables CSV; validation des relations entre zones, sites et distances.
- ✅ ÉCLAIREUR : classement VOI, mise à jour Active Learning, planification de flotte et réoptimisation.
- ✅ API et interface pour carte, ML, clustering, SHAP et SantéTwin.
- ✅ P-médiane, P-centre, scénario robuste et indicateurs d’équité provinciale.
- ✅ Tests backend : 91 réussis; contrôles Chrome : 22 historiques et 9 sur les nouveaux modules.
- ✅ Build frontend de production, cahier des charges, dictionnaires, registres, décisions et présentation V2.

## Prochaines étapes scientifiques
- 🟠 Remplacer les temps géodésiques par des temps routiers validés et contrôler les coordonnées des structures.
- 🟠 Obtenir fréquentation, capacités, effectifs, horaires et coûts auprès des autorités compétentes.
- 🟠 Définir un protocole de terrain ÉCLAIREUR (indicateur, consentement, protection, provenance et date).
- 🟠 Valider les indicateurs et modèles sur des observations indépendantes.
- ⬜ Ajouter authentification et persistance versionnée si le prototype devient multi-utilisateur.
- ⬜ Mener les phases d’évaluation terrain, calibration, validation institutionnelle et documentation scientifique.

## Conditions d’un pilote
Valider les hypothèses de trajet, demande, capacité et coûts; faire approuver le protocole de collecte; vérifier la qualité des coordonnées et la couverture; faire examiner les résultats par les équipes sanitaires. Le prototype ne formule actuellement aucune recommandation opérationnelle validée.

## Extension V3 (08.12.2026)
- ✅ Sources historiques de douars et routes copiées dans `data/v3_sources/`; originaux préservés.
- ✅ Graphe NetworkX compact et matrice de plus courts chemins pour 1 301 douars; statuts source, estimation et synthèse séparés.
- ✅ Comparaison ÉCLAIREUR A/B/C/D appariée à 100 graines, jeu test commun et plafond budgétaire global explicite.
- ✅ Carte V3 avec points douar, réseau simplifié, isochrones par seuil de temps et tournées multi-unités.
- ✅ SantéTwin par scénarios annuels jusqu’en 2030, chocs, observations typées et allocation annuelle gloutonne.
- ✅ Tests backend : 103 passés, dont contrôles V3; build Vite de production réussi.
- ✅ Rapport d’audit et présentation V3 produits.

## Limites et suites prioritaires
- 🟠 Réconcilier les 547 483 habitants de la table douar avec le total de périmètre de 687 290 et les totaux communaux.
- 🟠 Valider sur le terrain les 416 coordonnées candidates; relever GPS et populations des 885 autres douars.
- 🟠 Obtenir les coûts réels CAPEX/OPEX, fréquentation, temps et vitesses routiers; valider les capacités.
- 🟠 Améliorer/calibrer Active Learning : sur les 100 graines, baisse du score de dispersion mais Brier test et VOI décisionnelle se dégradent.
- 🟠 Raffiner la topologie du graphe et comparer la tournée nearest-next à une solution VRP exacte sur petits cas.
- ⬜ Validation clinique, institutionnelle et terrain avant toute recommandation opérationnelle.
