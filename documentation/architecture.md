# Architecture technique

```
[CSV data/processed] --pandas--> [services/data_loader.py : validation]
                                   |
              +--------------------+--------------------+
              v                    v                    v
     indicators.py          optimizer.py (PuLP/CBC)   scenarios.py
              \____________________|____________________/
                                   v
                     routes/api.py (FastAPI, Pydantic)
                                   |  JSON (REST, CORS localhost:5173)
                                   v
              frontend React (api.js -> useApi -> pages -> Recharts)
```
- **Séparation** : routes (HTTP) / models (validation) / services (calcul).
- **Erreurs** : 422 pour paramètres invalides (message en français), 404 scénario inconnu, 500 données incohérentes ; le frontend affiche un message et un bouton « Réessayer ».
- **Chargement** : les CSV sont lus une fois (cache) ; une optimisation prend ~10–30 ms.
- **Choix de simplicité** : pas de base de données, pas de routeur React, pas de bibliothèque d'état — inutile pour un prototype.


---
## Mise à jour du 07/12/2026 : passage aux données réelles
Les 20 zones fictives sont remplacées par les **45 communes réelles** (Chefchaouen et Ouezzane). Données réelles collectées : population RGPH 2024, coordonnées Wikidata, pauvreté multidimensionnelle HCP 2024 et établissements ESSP 2025 / hôpitaux 2024 (MSPS). Ce qui reste simulé est listé et justifié dans `real_data_methodology.md`. Les sources sont décrites dans `data/external/SOURCE.md`. Les passages ci-dessus qui parlent de « zones synthétiques » décrivent la première version.
