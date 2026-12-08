# Planification des tournées médicales mobiles par VRP

## Implementation

Le service `backend/services/mobile_vrp.py` expose une formulation CVRP avec visites optionnelles via OR-Tools. La route `POST /api/v3/mobile-vrp` construit les matrices dirigees de temps et de distance a partir des plus courts chemins NetworkX du graphe routier du prototype. Elle retourne, par vehicule, les arrets, l'ordre, le temps estime, la distance, les consultations assignees et un GeoJSON LineString.

## Variables et objectif

Pour chaque vehicule `k`, `x[i,j,k]` indique si l'arc dirige `i -> j` est utilise. `y[i]` vaut 1 si le douar est visite. Le solveur minimise une fonction de cout avec penalite de non-visite :

`C = somme_arcs (100 * temps_route_min + 10 * distance_km) + somme_stops P[i] * (1 - y[i])`

`P[i] = 1 000 000 * q[i] * (1 + w_v * v[i] + w_a * a_norm[i])`

`q[i]` correspond au nombre estime de consultations, `v[i]` a la composante IVS communale utilisee comme proxy de vulnerabilite et `a_norm[i]` au temps d'acces estime normalise dans l'ensemble des candidats. Les poids `w_v` et `w_a` sont des parametres de scenario. Ce compromis privilegie les zones a demande estimee, vulnerabilite et acces defavorable, sans garantir une mesure normative d'equite.

## Contraintes

- Chaque route commence et termine a son depot.
- Les visites assignees a un vehicule respectent sa capacite en consultations.
- Le temps total inclut les trajets et une duree de service par consultation.
- Le temps de chaque route respecte la duree journaliere maximale.
- Une visite peut etre abandonnee si le budget temps ou la capacite ne permettent pas de la servir. La liste est retournee explicitement.
- Les arrets sont indivisibles: le modele ne repartit pas un meme douar entre plusieurs vehicules.

Les matrices sont dirigees. Une liaison routiere absente est representee par un cout tres eleve pour l'empêcher d'etre choisie. Le service rejette les matrices et capacites incoherentes. OR-Tools utilise une insertion de depart puis Guided Local Search sous limite de temps; la solution est une solution faisable, pas une preuve d'optimalite globale.

## Parametres de prototype exposes par l'API

- `douar_ids`: 1 a 100 douars sources connus; les proxies communaux synthetiques sont exclus.
- `estimated_consultations`: une estimation entiere par douar. Elle doit etre fournie explicitement et n'est pas interpretee comme une observation de consultations.
- `units`: 1 a 8 vehicules.
- `depot_site_ids`: un depot cartographie par vehicule; a defaut, les vehicules utilisent un depot deterministe commun.
- `capacity_consultations`: capacite par vehicule; valeur de prototype par defaut: 24 consultations.
- `max_route_time_min`: duree journaliere maximale; defaut de prototype: 480 minutes.
- `service_min_per_consultation`: duree de consultation; defaut de prototype: 20 minutes.
- `vulnerability_weight`, `access_weight`: coefficients non negatifs d'arbitrage.

Les valeurs par defaut sont des hypotheses de demonstration, pas des parametres valides par le Ministere.

## Limites scientifiques et d'usage

- Les vitesses, relief et certains liens du graphe sont synthetiques; le reseau contient des connecteurs artificiels. Les temps et distances restent des estimations.
- La composante de vulnerabilite est l'IVS communal du prototype, pas un score clinique observe au niveau du douar.
- La demande et les consultations sont fournies par l'appelant sous forme d'estimations ou de scenario. Le solveur ne genere aucune observation terrain.
- Les couts de flotte, CAPEX/OPEX, carburant, emissions, horaires, pauses, temps de chargement et capacites de personnels ne sont pas inclus dans cette formulation route.
- Une limite de temps de recherche signifie que le resultat indique faisabilite, pas optimalite certifiee.
- La contrainte de capacite compte les consultations estimees; elle ne modifie pas la demande et ne represente pas un diagnostic de saturation d'un centre.

## Verification

Les tests dans `backend/tests/test_mobile_vrp.py` couvrent la priorisation d'une visite, les capacites, limites de duree, flotte multi-vehicule, validation des entrees et l'endpoint API avec un petit graphe controle.
