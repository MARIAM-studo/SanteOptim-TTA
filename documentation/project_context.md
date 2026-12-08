# Contexte du projet SanteOptim-TTA (Étape 0)

## Problème
L'accès aux soins est inégal entre les territoires des provinces de **Chefchaouen** et d'**Ouezzane** (région Tanger-Tétouan-Al Hoceïma, Maroc) : relief montagneux, habitat dispersé en douars, routes lentes. Certaines zones cumulent **éloignement** et **vulnérabilité**.

## Objectif
Un outil d'**aide à la décision** (prototype de hackathon) qui :
1. décrit les disparités territoriales (diagnostic) ;
2. classe les zones prioritaires ;
3. mesure l'accessibilité (temps vers la structure la plus proche) ;
4. simule l'implantation de nouveaux sites via un modèle **MCLP** ;
5. compare des scénarios de ressources (limitées / intermédiaires / renforcées).

## Diagnostic de l'environnement (07/12/2026)
| Élément examiné | Constat |
|---|---|
| Dossier de travail / fichiers du projet | **Vide** : aucun rapport, PDF, Excel, CSV ou fichier géographique fourni |
| Méthode IVS-TTA (formule, variables, poids) | **Non fournie** → indice provisoire `ivs_demo` (voir `indicators_methodology.md`) |
| Liste des établissements de santé | Non fournie → structures existantes et sites candidats **fictifs** |
| Population | Trouvée (source secondaire citant le HCP) pour **Chefchaouen** uniquement ; Ouezzane manquante |
| Géométries / GPS | Aucune → **aucune carte** ; représentation schématique sur un plan abstrait |
| Analyses déjà réalisées | Aucune transmise ; rien à réutiliser |

## Conséquence
Le prototype démontre la **méthode** (chaîne données → indicateurs → MCLP → scénarios → interface), pas une réalité de terrain. Tous les résultats affichés sont des **simulations sur données synthétiques**. Le système n'est **pas déployé** dans des établissements de santé.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
