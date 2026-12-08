# Synthèse chiffrée de l'audit (générée par scripts/audit_scientifique.py)

## 1. Données
- 45 communes utilisées comme unités territoriales : OK (28 + 17)
- Population : 687 290 ; sommes provinciales = totaux publiés : OK
- Population RGPH identique à Wikidata (P1082) : 45/45
- IPM = H x A (contrôle interne HCP) : écart max 0.00048 (OK, arrondis)
- Établissements : 97 = 95 ESSP + 2 hôpitaux : OK
- Cohérence géographique (après correction de Mansoura) : distance max au voisin du même cercle = ('Ouaouzgane', 19.1)

## 2. Indice composite de vulnérabilité (ICV)
- Formule recalculée = valeurs du fichier : écart max 0.0000 (OK) ; sens croissant : OK
- Alpha de Cronbach = 0.78 ; axe 1 de l'ACP = 60.8 % de la variance
- Poids aléatoires (Dirichlet, 2000 tirages) : Spearman médian 0.904, 5e centile 0.775
  - zscore : Spearman 0.997, 9/10 communes en commun dans le top 10
  - rang : Spearman 0.985, 7/10 communes en commun dans le top 10
  - geometrique : Spearman 0.973, 9/10 communes en commun dans le top 10
  - poids_ACP : Spearman 0.977, 8/10 communes en commun dans le top 10
  - IPM_seul : Spearman 0.71, 5/10 communes en commun dans le top 10

## 3. Temps de déplacement
- Recalcul de la matrice 45 x 45 : écart max 0.050 km et 0.050 min (OK, arrondi à 0,1)
- Couverture actuelle selon le seuil : {10: 0.7096, 15: 0.7342, 20: 0.7803, 25: 0.8548, 30: 0.873, 45: 0.9877}
- Actuel : 78.0 % (IC95 Monte Carlo 75.0 – 85.5 %)
- S1 : 83.1 % (IC95 Monte Carlo 80.1 – 90.5 %)
- S2 : 87.2 % (IC95 Monte Carlo 84.2 – 92.6 %)
- S3 : 92.7 % (IC95 Monte Carlo 89.6 – 96.4 %)

## 4-6. MCLP : recalcul indépendant et optimalité
- Situation actuelle recalculée : 78.03 % de la demande, 78.95 % de la population
- S1 : moteur C07 C09 = énumération C07 C09 -> OK ; couverture 83.10 % (indépendant 83.10 %) ; population 83.76 % ; coût 20.0 <= 20.0 ; 11/16 très vulnérables
- S2 : moteur C05 C07 C09 C14 = énumération C05 C07 C09 C14 -> OK ; couverture 87.25 % (indépendant 87.25 %) ; population 87.75 % ; coût 38.0 <= 40.0 ; 11/16 très vulnérables
- S3 : moteur C05 C06 C07 C09 C10 C12 C14 = énumération C05 C06 C07 C09 C10 C12 C14 -> OK ; couverture 92.69 % (indépendant 92.69 %) ; population 92.82 % ; coût 66.0 <= 70.0 ; 13/16 très vulnérables
- Robustesse de S2 (200 ré-optimisations, détour x U(0,85;1,15), vitesse x U(0,8;1,2)) : Bni Smih 100 %, Iounane 100 %, Mansoura 100 %, Bni Quolla 84 %, Asjen 11 %, Oued Malha 4 %

## Statistiques
- ivs_demo : médiane Chefchaouen 0.554 vs Ouezzane 0.572 ; Mann-Whitney p = 0.8149
- ipm : médiane Chefchaouen 0.056 vs Ouezzane 0.065 ; Mann-Whitney p = 0.1899
- taux_pauvrete_pct : médiane Chefchaouen 13.498 vs Ouezzane 16.176 ; Mann-Whitney p = 0.2611
- temps_structure_niveau2_min : médiane Chefchaouen 7.1 vs Ouezzane 6.7 ; Mann-Whitney p = 0.0062
- Gini des temps (pondéré par la population) = 0.374 ; Spearman vulnérabilité / temps = 0.254 (p = 0.0928)
