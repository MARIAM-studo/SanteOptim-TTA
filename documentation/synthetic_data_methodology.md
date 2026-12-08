# Méthodologie des données synthétiques (Étape 2)

Script : `scripts/generate_synthetic_data.py` — graine aléatoire fixe **SEED = 2024** (mêmes fichiers à chaque exécution).
**Toutes les valeurs sont fictives** et ne décrivent pas Chefchaouen ni Ouezzane.

## 1. Zones (20)
- Typologie fixée : 2 urbaines, 4 périurbaines, 8 rurales, 6 rurales de montagne (ordre mélangé).
- Population tirée uniformément selon le type : urbain 25–45 k, périurbain 12–25 k, rural 6–16 k, montagne 3–10 k.
- Position dans un **plan abstrait 100 × 100 km** : urbaines au centre, montagne au nord-est. Ce ne sont pas des GPS.
- Sous-indicateurs (pauvreté, analphabétisme, accès à l'eau, part des 65 ans et +) tirés autour d'une moyenne qui se dégrade avec le niveau de ruralité, puis bornés.

## 2. Indice de vulnérabilité illustratif `ivs_demo`
`ivs_demo = moyenne( norm(pauvreté), norm(analphabétisme), 1 − norm(accès eau), norm(65+) )`, avec norm = min-max sur les 20 zones. Poids égaux **par hypothèse**. Il **ne remplace pas** l'IVS-TTA officiel, dont la formule n'a pas été fournie.

## 3. Demande simulée
`demande_i = population_i × 1,2 × (0,8 + 0,4 × ivs_demo_i)` (consultations/an).
Hypothèse : 1,2 consultation/habitant/an en moyenne, modulée de −20 % à +20 % selon la vulnérabilité (plus de besoins dans les zones vulnérables).

## 4. Sites
- 3 **structures existantes** fictives (E01–E03) placées près des 3 zones les plus peuplées, toujours ouvertes, coût 0.
- 8 **sites candidats** fictifs (C01–C08) placés près de zones rurales tirées au hasard : 3 centres de santé (14–20 MMAD, 35–50 k consult./an), 3 dispensaires (7–11 MMAD, 18–28 k), 2 unités mobiles (3–5 MMAD, 8–14 k).

## 5. Distances et temps
`distance_km = max(1, euclidienne × facteur_détour)` ; détour 1,25 (urbain) à 1,75 (montagne).
`temps_min = distance / vitesse × 60 + 5` ; vitesse 45 km/h (urbain) à 24 km/h (montagne).

## 6. Scénarios (hypothèses de démonstration)
| Scénario | Budget (MMAD fictifs) | K max | Seuil |
|---|---|---|---|
| S1 Ressources limitées | 20 | 2 | 45 min |
| S2 Ressources intermédiaires | 40 | 4 | 45 min |
| S3 Ressources renforcées | 70 | 6 | 45 min |
Le seuil est **identique** dans les trois scénarios pour que la comparaison isole l'effet des ressources. L'effet du seuil est étudié à part (analyse de sensibilité).

## Résultat obtenu
20 zones, 248 770 habitants simulés, 300 847 consultations/an simulées, 11 zones « fortement vulnérables » (ivs_demo ≥ 0,6).


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
