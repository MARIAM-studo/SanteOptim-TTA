# Contrôle qualité (Étape 9)

| Domaine | Vérification | Méthode | Résultat |
|---|---|---|---|
| Données | Manquants, doublons, négatifs, identifiants, matrice complète | `scripts/audit_data.py` + validation au démarrage | OK |
| Calculs | Totaux, bornes, classement | `tests/test_indicators.py` | OK |
| MCLP | Optimalité vs énumération exhaustive (5 cas) | `tests/test_optimizer.py` | OK |
| MCLP | Contraintes K et budget, cohérence couverture/temps | idem | OK |
| MCLP | Cas limites : aucun site, budget insuffisant, K=0, seuil faible/élevé, monotonie | idem | OK |
| MCLP | Données incohérentes et paramètres invalides | idem | OK (erreurs explicites) |
| Capacitaire | Capacités respectées, demande servie ≤ demande couverte | idem | OK |
| API | 7 endpoints, erreurs 404/422 | `tests/test_api.py` | OK |
| Frontend | 4 pages, formulaires, boutons, mise à jour des résultats, filtres | `tests_e2e/e2e_check.py` (Chrome headless) | 17/17 OK |
| Frontend | Responsive mobile (390 px), menu burger | idem | OK |
| Frontend | API injoignable → message d'erreur | idem | OK |
| Frontend | Erreurs JavaScript console | idem | 0 |
| Build | `npm run build` | Vite | OK (avertissement taille de bundle, sans impact) |

Total : **39 tests backend + 17 vérifications navigateur, tous réussis** (07/12/2026, Linux). Le lancement sous Windows n'a **pas** pu être testé directement : les scripts `.bat` et les commandes du README sont fournis mais à vérifier sur votre PC.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
