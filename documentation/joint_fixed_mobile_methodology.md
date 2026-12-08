# Optimisation conjointe fixe-mobile

## Périmètre

`backend/services/joint_allocation.py` résout un plan annuel conjoint pour les structures fixes et des options de tournées mobiles. Les options de tournée arrivent en entrée comme packages prévalidés par un solveur VRP. Le modèle choisit au plus une tournée par véhicule disponible, respecte leur capacité annuelle et leur durée maximale quotidienne, et répartit la demande entre les sites et les tournées.

La demande du projet est simulée. Les capacités, temps et coûts peuvent eux aussi être des hypothèses. Le résultat est une optimisation de scénario, pas un plan opérationnel validé.

## Variables et paramètres

- (D_i) : demande annuelle simulée de la zone (i).
- (v_i) : indice de vulnérabilité de la zone, compris entre 0 et 1.
- (a_{ij}) : 1 si le temps fourni entre la zone (i) et le site (j) respecte le seuil d'accès.
- (x_j) : 1 si l'on ouvre/renforce le site candidat (j).
- (u_k) : 1 si le véhicule (k) est activé.
- (y_r) : 1 si l'on choisit l'option de tournée (r), rattachée à un seul véhicule.
- (f_{ij}) et (m_{ir}) : consultations annuelles attribuées respectivement au site fixe et à la tournée.

Les sites existants sont obligatoires et leur coût marginal est nul dans le budget, faute d'OPEX observé. Leur capacité annuelle reste une contrainte.

## Formulation

Le coût de cycle de vie sur (H) ans est :

[
L_j^{fixe}=CAPEX_j+H\,OPEX_j,\qquad
L_k^{véhicule}=CAPEX_k+H\,OPEX_k,\qquad
L_r^{route}=H\,OPEX_r.
]

La contrainte de budget commune est :

[
\sum_j L_j^{fixe}x_j+\sum_k L_k^{véhicule}u_k+\sum_r L_r^{route}y_r\le B.
]

Les capacités et conditions d'ouverture sont :

[
0\le f_{ij}\le D_i a_{ij}o_j,\quad
\sum_i f_{ij}\le cap_j o_j,
\]

où (o_j=1) pour un site existant et (o_j=x_j) pour un candidat. Pour une tournée :

[
0\le m_{ir}\le D_i y_r\quad(i\in S_r),\qquad
\sum_{i\in S_r}m_{ir}\le cap_r y_r,
\]

avec (S_r) l'ensemble des arrêts de l'option. La capacité d'une tournée prévalidée est annuelle; sa durée totale doit rester sous `max_shift_minutes`.

La demande n'est attribuée qu'une fois :

[
\sum_j f_{ij}+\sum_r m_{ir}\le D_i\qquad\forall i.
]

Cette dernière contrainte empêche le double comptage entre les services fixes et mobiles.

L'objectif maximise la demande pondérée servie, normalisée par la demande pondérée totale, puis retranche éventuellement une pénalité sur l'écart de taux de couverture entre provinces. `equity_gap_max` impose une borne dure à cet écart. Le poids de vulnérabilité multiplie la contribution par (1+\gamma v_i). Un très faible terme de coût départage les solutions d'égale valeur sans remplacer la contrainte de budget.

## Comparaison des stratégies

`compare_joint_strategies` résout trois problèmes avec le même budget de cycle de vie :

- `fixed_only` : les sites candidats sont admissibles, les tournées sont désactivées.
- `mobile_only` : les sites existants restent disponibles, aucun candidat fixe ne peut être sélectionné.
- `mixed` : sites candidats et tournées sont admissibles.

Les coûts d'un site candidat comprennent l'investissement et l'OPEX sur l'horizon. L'OPEX absent peut être approximé par `site_opex_rate_assumed`; un champ `annual_opex_mmad` explicite dans la table des sites le remplace. Le coût d'un véhicule est compté une fois lorsqu'il est activé. Le coût annuel de l'option de tournée se capitalise sur l'horizon.

## Validation

Les tests synthétiques vérifient le budget identique, l'activation d'une tournée, le respect des capacités, l'absence de double comptage et le rejet d'arrêts inconnus ou de journées dépassant la limite. Ils testent l'exactitude du MILP pour ces packages et ces paramètres, pas la faisabilité du réseau réel.

## Limites

- Le MILP choisit parmi les options de tournée fournies; il ne calcule pas leur ordre d'arrêt ni leur chemin. La création des packages relève du module VRP.
- Le seuil fixe s'appuie sur les temps fournis; les temps actuels du projet sont estimés/simulés.
- L'OPEX des structures existantes manque et reste hors budget.
- Un plan annuel répété sur (H) ans est une hypothèse de coût, pas une programmation pluriannuelle avec capacités/population évolutives.
- Cette fonction ne fait pas de robustesse multi-scénarios. Les scénarios de demande, temps ou coût doivent être évalués séparément, ou intégrés dans une formulation robuste future.
