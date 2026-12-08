# data/external — données externes RÉELLES (collectées le 07/12/2026)

Ces fichiers sont des copies fidèles des sources publiques ci-dessous (seule la mise en forme CSV a été faite).
Ils ne sont jamais modifiés par les scripts ; `scripts/build_real_dataset.py` les lit pour produire `data/processed/`.

| Fichier | Contenu | Producteur / source | Accès | Licence / statut | Limites |
|---|---|---|---|---|---|
| `chefchaouen_communes_rgph2024.csv` | Population 2024 des 28 communes de la province de Chefchaouen (total 412 713) | HCP, RGPH 2024 | citypopulation.de, page Chefchaouen (source secondaire citant le HCP) : https://citypopulation.de/en/morocco/tangertetouanalhoceima/admin/151__chefchaouen | Source secondaire | À recouper avec la note provinciale HCP. Contrôle : somme = total provincial publié |
| `ouezzane_communes_rgph2024.csv` | Population 2014 et 2024 des 17 communes de la province d'Ouezzane (total 2024 : 274 577) | HCP, RGPH 2014 et 2024 | citypopulation.de, page Ouezzane : https://www.citypopulation.de/en/morocco/tangertetouanalhoceima/admin/405__ouezzane | Source secondaire | Idem. Contrôle : somme = total provincial publié |
| `communes_coordonnees_wikidata.csv` | Longitude/latitude du chef-lieu de chaque commune (45) | Wikidata, propriété P625 | https://www.wikidata.org (identifiants Q… dans le fichier) | CC0 | Point = chef-lieu, pas le centre de la population. Mansoura : élément sans rattachement administratif, à vérifier. M'Tioua : point du chef-lieu El Jebha |
| `hcp_pauvrete_multidim_2024_communes.csv` | IPM, taux de pauvreté, intensité, taux de vulnérabilité et 10 privations, par commune, 2024 (+ lignes provinciales) | HCP, « Base de données de la cartographie de la pauvreté multidimensionnelle, RGPH 2024 & 2014 », mai 2025 | https://www.hcp.ma/region-drta/ (fichier Excel « La base de données (Excel) de la Cartographie de la pauvreté multidimensionnelle… Mai 2025 ») | Source officielle | Seule la feuille « Ensemble », année 2024, a été extraite. Valeurs arrondies à 3 décimales |
| `etablissements_sante_essp2025_hopitaux2024.csv` | 95 ESSP (CSU, CSR-1, CSR-2, DR, CRSR, CDTMR) + 2 hôpitaux provinciaux, avec leur commune | Ministère de la Santé et de la Protection sociale | data.gov.ma : « ESSP 2025 » (https://data.gov.ma/data/fr/dataset/0977885b-7596-4499-9880-bf9f375e3c72) et « Liste nominative des établissements hospitaliers par catégorie 2024 » | ODbL (open data) | **Pas de coordonnées GPS** des établissements dans la source : ils sont placés au chef-lieu de leur commune (approximation). Pas d'effectifs ni de capacités |

Légende des catégories : HP = hôpital provincial ; CSU-1/2 = centre de santé urbain niveau 1/2 ; CSR-1/2 = centre de santé rural niveau 1/2 ;
DR = dispensaire rural ; CRSR = centre de référence en santé reproductive ; CDTMR = centre de diagnostic des maladies respiratoires.

Données restées introuvables (donc simulées et étiquetées « hypothese ») : temps de trajet routiers réels, capacités annuelles,
coûts d'investissement, taux de recours aux soins, formule officielle de l'IVS-TTA. Voir `documentation/real_data_methodology.md`.

## Vérifications et corrections (audit du 07/12/2026)
- `verification/wikidata_verification_communes.csv` : nature, rattachement et population (P1082) des 45 entités Wikidata. Résultat : 45 communes, population identique au RGPH 2024 pour 45/45.
- `corrections_coordonnees.csv` : la seule correction concerne **Mansoura** (Q28884284, un douar, remplacé par Q6751865, la commune). Elle est appliquée par `scripts/build_real_dataset.py`. Le fichier `communes_coordonnees_wikidata.csv` reste tel que collecté.


## Sources HCP ajoutées (2026-12-08)

Le classeur régional `hcp_rgph2024_tta_communes.xlsx` est publié par le HCP sur https://www.hcp.ma/region-tanger/Indicateurs-demographiques-et-socioeconomiques-de-la-region-TTA-a-partir-du-RGPH-2024_a680.html. Son SHA-256 est `51e2c80e0fa7b1a3d498a0cc699b560a8cff4f90a61c10415762b7fc9990969c`. La source brute est conservée; l'extraction des 45 codes se reconstruit avec `scripts/import_hcp_rgph2024.py`.

`data/v3_sources/HCP_RGPH_2024_douars_TTA.xlsx` est le classeur regional HCP "Population et menages par douar selon les resultats du RGPH 2024", publie sur https://www.hcp.ma/region-tanger/RGPH-2024_r25.html. SHA-256 : `9602db7adcc69c3c9a1ef397fb14f6f77f301d9aafee42faba338f4205b52a04`. Il contient des lignes de Chefchaouen et Ouezzane supprimees par le HCP pour confidentialite ou faible declaration; les petits douars ne sont donc pas tous publies individuellement.
