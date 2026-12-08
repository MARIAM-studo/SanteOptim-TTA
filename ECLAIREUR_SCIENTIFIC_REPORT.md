# Rapport scientifique — ÉCLAIREUR V4

Date d'exécution : 8 décembre 2026. Ce rapport documente une simulation logicielle, pas une étude d'efficacité clinique.

## Résumé des conclusions

Le simulateur V3 a été conservé et ses artefacts n'ont pas été réécrits. Une expérience V4 indépendante a été ajoutée. Sur le jeu de validation, la stratégie hybride a été choisie; sur 100 graines de test indépendantes, elle n'améliore pas le bénéfice décisionnel par rapport à B (fixe + mobile sans apprentissage). Son Brier et son erreur de calibration se dégradent également face à B. Nous ne concluons donc pas à une valeur ajoutée démontrée d'ÉCLAIREUR dans ces hypothèses.

Les causes sont structurelles : (1) six observations seulement pour 1 315 points, donc un classifieur de forte variance; (2) une partie du risque latent contient un bruit spatial indépendant des variables disponibles, non prédictible par le réapprentissage; (3) le réentraînement logistic sous petit échantillon déplace des probabilités déjà bien informées par le prior simulé; (4) seuls des douars accessibles au dépôt sont éligibles; (5) le choix des sites est une heuristique gloutonne sensible à de petits changements et le portefeuille est identique dans les bras comparés. Une réduction de la variance Beta sur les points visités ne prouve pas une amélioration prédictive ni décisionnelle.

## Audit de V2/V3

| Élément | Diagnostic et preuve dans le code | Conséquence |
|---|---|---|
| V2 génération | `backend/services/eclaireur_experiment.py`, `latent_probability = clip(0.08 + 0.84*vulnerability,...)`, puis tirage Bernoulli | Issue simulée, non observation clinique. |
| V2 acquisition | Même fichier : `health_eff` emploie `truth` pour classer les zones; ce risque latent n'est pas observable en déploiement | Fuite oracle dans le classement orienté bénéfice immédiat. À proscrire en réel. |
| V2 évaluation | Le Brier prior est calculé contre `truth` continue; le classifieur est entraîné sur les zones visitées puis évalué sur l'ensemble `x_all` | Pas de test indépendant; 0,0200 → 0,0428 est une comparaison potentiellement optimiste et différente du Brier binaire V3. |
| V2 calibration | Régression logistique ou classifieur constant à partir d'un petit échantillon; aucune validation/calibration hors échantillon | Calibration non établie. |
| V3 DGP | `eclaireur_v3.py::_run_seed`: `sigmoid(-1.15+1.6*x0+0.6*x1+N(0,0.45))`; une issue Bernoulli commune aux bras par graine | Reproductible et apparié; hétérogénéité résiduelle indépendante non apprenable avec les deux features. |
| V3 acquisition | Uncertainty `p(1-p)` multipliée par levier, comparée à collecte aléatoire | Ni EVSI exacte ni objectif de décision; l'entropie binaire induit le même classement que la variance Bernoulli. |
| V3 modèle | Logistic C=0.5 sur six labels; classe unique → constante; pas de calibration ni d'incertitude modèle | Petit échantillon, séparation instable, sélection non aléatoire; Brier peut empirer. |
| V3 décision | `_fixed_choice` maximise gloutonnement le besoin pondéré/cout; six arrêts mobiles; sites candidats et accessibilité limitent le portefeuille | Les prédictions peuvent changer sans franchir de seuil de sélection; aucun changement de site n'est plausible si le classement reste stable. |
| V3 mesures | Brier test binaire tenu à l'écart, bénéfice sur champ latent complet, regret relatif au meilleur bras observé | Brier V3 n'est pas comparable au Brier V2 continu; regret V3 n'est pas un regret oracle. Dispersion `p(1-p)` est aléatoire/irréductible, pas épistémique. |

Les résultats antérieurs V3 sont préservés dans `results/v3/` et l'audit V3 : Brier B=0,2358, C=0,2876, D=0,3217; VOI D−B=−0,003918; aucun changement de site entre B et D sur 100 graines.

## Protocole V4

- 300 scénarios indépendants, 100 par split et intervalles de graines disjoints : développement 12000–12099, validation 22000–22099, test final 32000–32099.
- Dans chaque graine, tous les bras partagent les mêmes covariables, risque latent, issues Bernoulli, split spatial aléatoire tenu à l'écart, matrice d'accessibilité et budget plafond de 30 MMAD sur cinq ans.
- Six observations au maximum (calé sur le benchmark V3), un coût mobile identique et le même algorithme glouton de sélection de sites dans chaque bras.
- Approches évaluées : incertitude, entropie, changement attendu du modèle, Thompson, UCB, EVSI proxy, décision-aware proxy et hybride. A/B/C/D V3 et collecte aléatoire sont également reportés.
- Sélection de la méthode uniquement sur le bénéfice décisionnel moyen de validation; une seule méthode retenue est ensuite comparée au test.
- Brier utilise les labels binaires du test. MAE/RMSE comparent aux probabilités latentes simulées. ECE utilise des bins de probabilité. Les IC des effets décisionnels sont des IC t appariés par graine.

Les scores nommés EVSI et decision-aware dans ce prototype sont des approximations à un pas du levier décisionnel (pas l'intégration exacte de la valeur optimale de toutes les politiques futures). Ils ne doivent pas être présentés comme une EVSI exacte. La variance Beta rapportée se réduit seulement aux unités échantillonnées et suppose des labels indépendants; elle ne mesure pas l'incertitude transmise par le modèle. Le champ `predictive_dispersion_change_not_epistemic` est explicitement nommé comme non épistémique.

Platt et isotonic sont ajustés sur les prédictions/outcomes hors échantillon du bloc de validation et évalués sur les prédictions du test final; les métriques brutes et calibrées figurent dans le JSON. Aucun ajustement n'utilise le test. Une correction IPW uniforme sur la collecte aléatoire a une probabilité d'inclusion constante, donc ne change pas les poids relatifs. Les politiques actives déterministes ont une positivité nulle sur une partie des zones : IPW/AIPW n'est pas identifiable dans ce plan; aucune correction inventée n'est appliquée.

## Résultats chiffrés

Les chiffres définitifs sont dans `ECLAIREUR_FINAL_BENCHMARK.json`; les comparaisons de méthodes sont dans `ECLAIREUR_METHOD_COMPARISON.csv`. La méthode retenue sur validation est `M_hybrid`. Le test ne montre aucun gain face à B : différence de bénéfice décisionnel = −0,000683, IC95 % [−0,000818; −0,000548], n=100. Face à la collecte aléatoire, la différence est positive (environ +0,00314), mais cette stratégie reste sous B; cela ne démontre donc pas l'utilité nette de la collecte. La fréquence de changement de site contre B est 0 %. Les budgets réalisés sont comparables dans les bras mobiles (17,5 MMAD sous le plafond 30); les coûts sont les mêmes hypothèses V3, non des devis validés.

Le benchmark V4 n'impose pas une amélioration du Brier, de la couverture ou de la valeur décisionnelle. Toute différence liée à l'apprentissage demeure une propriété de ce générateur synthétique et de ces heuristiques.

## Recommandations de recherche

Avant un pilote terrain : disposer d'un effectif d'observations nettement supérieur à six, définir une cible clinique observée (incidence ou besoin), recueillir des covariables cohérentes à la même granularité, valider calibration sur un échantillon distinct, et optimiser explicitement l'utilité attendue des portefeuilles avec tous les résultats possibles de chaque enquête. Tester par séparation géographique et par périodes, intégrer les coûts réels et évaluer la mobilité comme service à part entière. Les données synthétiques actuelles ne permettent aucune conclusion sanitaire causale.

## Artefacts / vérifications

Le module ajouté est `backend/services/eclaireur_v4.py`, la route `POST /api/v3/eclaireur/v4/benchmark`; il ne remplace pas le benchmark V3. Les tests nouveaux couvrent scores d'acquisition, disjonction des blocs et IC appariés. Le test complet, le build frontend et la recréation du paquet sont listés dans `AUDIT_FINAL_V4.md`.

### Calibration ajust�e hors �chantillon

Sur les probabilit�s test de l'approche retenue, Platt ajust� seulement sur validation donne Brier binaire 0,24282 et ECE 0,01583; isotonic donne 0,24248 et 0,03104; brut donne 0,24872 et 0,06444. Ces calibrateurs sont �valu�s apr�s la s�lection et n'ont pas pilot� la replanification: ils ne changent donc ni portefeuille ni b�n�fice d�cisionnel. R�sultats synth�tiques uniquement, sans preuve de calibration clinique.
