# Registre des données manquantes — SantéOptim-TTA V2

Les valeurs manquantes ne sont pas remplacées par zéro. Une variable absente d’une table n’est pas équivalente à une cellule vide.

## Absences observées dans les fichiers CSV

- `data/external/communes_coordonnees_wikidata.csv` : 42 cellules manquantes dans `remarque`, un champ de commentaire. Les coordonnées sont présentes.
- Les huit autres tables contrôlées ne comportent pas de cellule vide dans les colonnes livrées.

## Variables qui ne sont pas fournies comme observations validées

- Coordonnées GPS propres à chaque établissement sanitaire; certains points cartographiques utilisent le chef-lieu communal comme approximation.
- Temps de trajet routiers vérifiés, état saisonnier des routes et accessibilité des pistes; les temps actuels sont estimés.
- Consultations et recours aux soins à l’échelle des communes ou douars.
- Capacités opérationnelles, effectifs, horaires et disponibilité réelle des services.
- Coûts d’investissement et de fonctionnement, terrains candidats et contraintes foncières validés.
- Définition, variables et pondérations officielles de l’IVS-TTA.
- Dépôts, véhicules et ressources réelles des unités mobiles, protocole et résultats de collecte terrain.

Les sources et méthodes figurent dans `data/external/SOURCE.md` et `documentation/real_data_methodology.md`. L’inventaire historique est conservé dans `documentation/missing_data.md`.

## Mise à jour V3

- Coordonnées terrain validées pour 416 douars candidats : toujours manquantes; coordonnées OSM/GeoNames conservées comme candidates.
- Coordonnées pour 885 douars sans point : produites uniquement dans une table dérivée par points synthétiques reproductibles; elles ne remplacent pas une collecte GPS.
- Temps routiers observés, vitesses opérationnelles et état saisonnier des routes : manquants. Vitesses de classe, relief et raccordements du prototype sont hypothèses.
- Réconciliation population douar/commune : manquante. La somme des 1 301 populations de la copie HCP est 547 483 contre le total de projet 687 290; ne pas normaliser sans validation de source.
- Fréquentation, besoins sanitaires observés, coûts CAPEX/OPEX réels et OPEX des sites existants : manquants. Issues ÉCLAIREUR et SantéTwin V3 sont simulées.

Le pipeline V3 ajoute 14 points proxies synthétiques aux 1 301 douars source pour représenter les écarts entre tables agrégées dans les 45 communes. Cela fournit un support spatial communal pour les scénarios, sans imputer des lieux-dits ni prétendre connaître la population réelle par douar. Le résidu peut aussi provenir de différences de période ou de périmètre; une validation HCP reste nécessaire.

Règle de lecture : le total source douar de 547 483 n’a pas changé. 14 proxies communaux synthétiques portent un résidu de 139 807 pour les simulations spatiales à 45 communes; leur population est un résidu entre tables, potentiellement affecté par les périodes ou périmètres. Les coordonnées/populations individuelles des douars manquants restent à obtenir et valider.


## Actualisation du 08/12/2026

Le classeur régional HCP RGPH 2024 et un dérivé communal apparié par code sont disponibles. Ils ajoutent populations légale et municipale, parts par sexe et classes d'àge. Les composantes urbaine/rurale sont publiées mais 37 cellules sont masquées; elles restent nulles. Ces données ne mesurent ni le recours aux soins ni les capacités des prestataires.

La table HCP de 1 301 douars totalise 547 483 habitants. Les agrégats communaux indiquent 550 132 habitants ruraux et 137 158 urbains. L'écart de 2 649 personnes entre détails douar et agrégat rural n'est pas localisé. Le HCP indique des suppressions pour confidentialité ou faible déclaration. Les 14 proxies communaux répartissent un résidu arithmétique pour des simulations; ils ne correspondent pas à des localités réelles.

Restent absents : consultations géolocalisées, capacités et effectifs réels par structure, horaires/disponibilité, coordonnées GPS terrain validées, temps routiers observés et saisonniers, relief mesuré, coûts réels et observations issues d'interventions ECLAIREUR. Le graphe de prototype utilise des ponts synthétiques; sa connectivité ne prouve pas la continuité routiére.
