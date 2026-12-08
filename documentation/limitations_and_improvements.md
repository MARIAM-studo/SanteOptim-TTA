# Limites et pistes d'amélioration

## Limites
1. **Données synthétiques** : aucun résultat ne décrit la réalité de Chefchaouen ou d'Ouezzane.
2. **IVS-demo ≠ IVS-TTA** : formule officielle non fournie ; indice à poids égaux provisoire.
3. **Pas de géographie réelle** : plan abstrait ; pas de carte ; temps de trajet calculés à vol d'oiseau × facteur de détour.
4. **Couverture binaire** : seuil strict (44 min = couvert, 46 min = non couvert).
5. **Zone = point** : la dispersion des douars à l'intérieur d'une zone est ignorée.
6. **MCLP de base sans capacités** : « couvert » ≠ « pris en charge » ; d'où l'extension capacitaire séparée.
7. **Coûts d'installation seulement** : pas de fonctionnement, de personnel ni d'équipement.
8. **Statique** : pas de saisonnalité (neige, crues), pas d'évolution démographique.
9. Source de population réelle **secondaire**, Ouezzane absente.
10. Prototype **non déployé**, non validé par des professionnels de santé.

## Pistes d'amélioration
- Intégrer la formule officielle IVS-TTA et les données réelles par commune/douar (HCP).
- Liste géolocalisée des ESSP (ministère de la Santé) et sites candidats réels.
- Temps de trajet réels (réseau routier OpenStreetMap, routage), avec scénario hivernal.
- Couverture graduelle (décroissance avec la distance), modèles p-médian ou de couverture multiple (backup coverage).
- Personnel médical comme ressource ; coûts de fonctionnement pluriannuels.
- Carte interactive avec géométries officielles et sources affichées.
- Atelier de validation avec la délégation provinciale de la santé.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
