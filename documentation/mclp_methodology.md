# Modèle MCLP (Étape 4) — `backend/services/optimizer.py`

## Idée en une phrase
Avec un budget et un nombre de sites limités, **où ouvrir de nouveaux sites pour que le maximum de demande se trouve à moins de X minutes d'une structure ?**

## Notations
| Symbole | Signification | Donnée |
|---|---|---|
| i | zone (20) | zones.csv |
| j | site candidat (8) | sites.csv (statut = candidat) |
| P_i | demande simulée de la zone i | demande_simulee |
| c_j | coût fictif d'installation | cout_installation_mmad |
| t_ij | temps de trajet | distances.csv |
| S | seuil d'accessibilité (min) | paramètre |
| a_ij | 1 si t_ij ≤ S | calculé |
| E_i | 1 si une structure **existante** couvre déjà i | calculé |
| K, B | nombre max de nouveaux sites, budget | paramètres |
| x_j | 1 si le site j est ouvert | variable binaire |
| y_i | 1 si la zone i est couverte | variable binaire |

## Formulation
```
max  Σ_i P_i·y_i  −  ε·Σ_j c_j·x_j
s.c. Σ_j x_j ≤ K                       (nombre de sites)
     Σ_j c_j·x_j ≤ B                   (budget)
     y_i ≤ E_i + Σ_j a_ij·x_j   ∀i     (couverture seulement si un site accessible est ouvert)
     x_j, y_i ∈ {0,1}
```
ε = 0,001 : départage. À demande couverte égale, le modèle choisit la solution la moins chère (ε × coût total < 1 consultation, donc la couverture n'est jamais sacrifiée).
Option `ponderation = demande_x_vulnerabilite` : P_i est remplacé par P_i × (1 + ivs_demo_i) pour favoriser les zones vulnérables.

Solveur : CBC (fourni avec PuLP 2.9.0, fonctionne sous Windows sans installation), repli HiGHS.

## Extension capacitaire (distincte)
```
max  Σ_i Σ_j P_i·z_ij − ε·Σ_j c_j·x_j
s.c. Σ_j z_ij ≤ 1                ∀i       (on ne sert pas plus que 100 % de la demande)
     z_ij ≤ x_j                  ∀(i,j) accessibles, j candidat
     Σ_i P_i·z_ij ≤ Cap_j·x_j    ∀j       (capacité ; x_j = 1 pour les existants)
     + contraintes K et budget ; 0 ≤ z_ij ≤ 1
```
z_ij = part de la demande de i servie par j (uniquement si a_ij = 1).

## Ce que le modèle de base NE fait PAS
Le MCLP de base **n'intègre pas les capacités** : « couverte » = « à moins de S minutes d'un site ouvert », pas « prise en charge ». Un **contrôle a posteriori** (affectation au site ouvert le plus proche) signale les surcharges. Exemple S3 : E02 à 124 %, C06 (unité mobile) à 197 % → d'où l'extension capacitaire.

## Vérification de l'optimalité
`tests/test_optimizer.py` compare le résultat du solveur à une **énumération exhaustive** des 2⁸ = 256 combinaisons de sites pour 5 jeux de paramètres : identiques.

## Tests réalisés (tous exécutés, 30/30 réussis)
Aucun site sélectionnable · budget insuffisant · K = 0 · seuil faible / élevé / très élevé · monotonie selon le seuil et selon K · contraintes K et budget respectées · cohérence couverture/temps · paramètres invalides (négatifs, K non entier, seuil nul) · pondération invalide · données incohérentes (population négative, site inconnu, zone dupliquée, matrice incomplète) · extension capacitaire respecte les capacités.

## Limites
- Couverture binaire (0/1) : une zone à 46 min est « non couverte », à 44 min « couverte ».
- Zone = point unique (pas de dispersion des douars à l'intérieur).
- Temps synthétiques, sans saisonnalité (neige, crues) ni transport réel.
- Coûts d'installation seulement (pas de fonctionnement ni de personnel).
- Résultats dépendants des hypothèses : à refaire intégralement avec données réelles.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
