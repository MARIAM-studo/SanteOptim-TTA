# Analyse statistique : méthodes

Code : `backend/services/statistics.py` (numpy et pandas, sans scipy). API : `GET /api/statistics?seuil_minutes=20&tirages=500`. Script complet : `python scripts/audit_scientifique.py`, qui écrit dans `results/audit/`.

| Analyse | Méthode | Pourquoi |
|---|---|---|
| Statistiques descriptives | n, moyenne, écart-type, quartiles, min-max, coefficient de variation, asymétrie | Décrire la distribution de chaque indicateur sur les 45 communes |
| Comparaison des provinces | Test de Mann-Whitney (approximation normale), taille d'effet r = \|z\|/√n | Test non paramétrique, adapté à de petits effectifs (28 contre 17) sans hypothèse de normalité |
| Corrélations | Spearman (rangs), p-valeur par la statistique t (approximation de Student, Abramowitz et Stegun 26.7.8) | Relations monotones, robustes aux valeurs extrêmes (communes urbaines) |
| Cohérence interne de l'indice | Alpha de Cronbach, ACP sur les indicateurs standardisés | Vérifier que les 4 indicateurs mesurent une même dimension, sans être redondants |
| Robustesse aux poids | Monte Carlo : 2 000 vecteurs de poids tirés d'une loi de Dirichlet(1,1,1,1) ; Spearman contre le classement de référence ; fréquence de présence dans le top 10 | Le choix de poids égaux est conventionnel : on mesure son influence |
| Robustesse à la méthode d'agrégation | Standardisation z, rangs, moyenne géométrique, poids ACP, IPM seul | Vérifier que le classement ne dépend pas d'un choix technique |
| Incertitude des temps | Monte Carlo : t' = (t − 5) × m_détour / m_vitesse + 5, avec m_détour ~ U(0,85 ; 1,15) et m_vitesse ~ U(0,8 ; 1,2) ; IC à 95 % = centiles 2,5 et 97,5 | Les temps sont estimés : on propage leur incertitude jusqu'aux taux de couverture |
| Robustesse de la décision | 200 ré-optimisations du MCLP sous ces tirages ; fréquence de sélection de chaque site | Savoir si la recommandation reste la même quand les hypothèses changent |
| Inégalités d'accès | Indice de Gini des temps pondéré par la population ; comparaison des temps moyens (très vulnérables contre autres) | Équité de l'accès |

**Interprétation.**
- Les intervalles Monte Carlo traduisent l'**incertitude des hypothèses**. Ce ne sont pas des intervalles d'échantillonnage : les 45 communes forment une population exhaustive, pas un échantillon.
- Les p-valeurs sont **exploratoires** et ne sont pas corrigées pour les comparaisons multiples.
