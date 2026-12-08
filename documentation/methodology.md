# Méthodologie générale

1. **Données** (`synthetic_data_methodology.md`) : 20 zones, 3 structures existantes, 8 sites candidats, matrice des temps — synthétiques, graine 2024.
2. **Diagnostic** (`indicators_methodology.md`) : vulnérabilité (IVS-démo), éloignement, score de priorité, couverture actuelle.
3. **Optimisation** (`mclp_methodology.md`) : MCLP avec budget et nombre de sites ; extension capacitaire.
4. **Scénarios** (`scenarios_methodology.md`) : 3 niveaux de ressources, même seuil, + sensibilité.
5. **Restitution** : API FastAPI → interface React.

Traçabilité : chaque résultat de `results/` est produit par un script de `scripts/` à partir des CSV de `data/processed/`, eux-mêmes produits par `scripts/generate_synthetic_data.py`.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
