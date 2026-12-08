# Sources copiees pour la V3

Copies en lecture seule issues de l'ancien dossier `Desktop/SanteOptim-TTA`. Les originaux n'ont pas ete deplaces ni modifies. Les repertoires source observes incluaient `01_BASE_MAITRE`, `02_CARTOGRAPHIE`, `04_TABLES_DETAIL/V3`, `04_TABLES_DETAIL/V5`, `04_TABLES_DETAIL/V7` et `05_SOURCES_ORIGINALES`.

| Fichier | Contenu et statut |
|---|---|
| `douars_1301_consolides.csv` | 1 301 douars; population RGPH 2024; separateur `;`; coordonnees candidates non verifiees. |
| `douars_1301_acces_sante.csv` | Table derivee d'accessibilite; pas une observation terrain. |
| `douars_416_points_osm_geonames.geojson` | Geometries ponctuelles candidates OSM/GeoNames. |
| `routes_osm_chefchaouen_ouezzane.gpkg` | Couche `routes`, 11 877 geometries OSM, EPSG:4326. Temps et vitesses non observes. |
| `communes_45_indicateurs.geojson` | Polygones et indicateurs de la version anterieure; population parfois non concordante. |
| `HCP_RGPH_2024_douars_TTA.xlsx` | Classeur HCP conserve comme source de provenance et pour verification future. |

Le pipeline lit ces copies et n'ecrit que dans `data/processed/v3/`.

## SHA-256 des copies de données

```
communes_45_indicateurs.geojson D74265C64F49950D88AD7B1F6DD98494BDE37F7D40ED4377CE326338791C72E9
douars_1301_acces_sante.csv FEB715837B5700E42CBF2AEF4BA8FEA442F601B6B611C411628E9F8629090C52
douars_1301_consolides.csv EE875C1843533FF31EB1D8C650676FB5707C79AD0ED9E50DD28CE8EE65024712
douars_416_points_osm_geonames.geojson 3E0BCD2E9CDD33AD15D6A482BF2721C338DB6CCEA7FFF4DBBC6CA759BB1CB27D
HCP_RGPH_2024_douars_TTA.xlsx 9602DB7ADCC69C3C9A1EF397FB14F6F77F301D9AAFEE42FABA338F4205B52A04
routes_osm_chefchaouen_ouezzane.gpkg 080B6EAD08D481F15664FE92FA46E3C137EAE6C2986C8E4F4918319C66E81E25
```
