<div align="center">

# 🩺 SantéOptim-TTA

### *L'intelligence statistique au service de l'équité sanitaire territoriale*

**MESURER · OPTIMISER · ANTICIPER**

Datathon 2026 · Data-Territoires · Haut-Commissariat au Plan (HCP)

**Équipe TERRAVOX** — Benomar Mohamed Yassine · Nissar Abir · El Hatmi Mariam · Brisl Aziza
*Encadrante : Mme Rahou Fatima Zahra*

[📄 Rapport](1_Livrables/SanteOptim-TTA-Rapport.pdf) &nbsp;·&nbsp; [🎤 Présentation (PDF)](1_Livrables/SanteOptim-TTA-Presentation.pdf) &nbsp;·&nbsp; [📊 Présentation (PPTX)](1_Livrables/SanteOptim-TTA-Presentation.pptx)

</div>

---

## 🌍 Le défi

Dans le Rif, à **Chefchaouen et Ouezzane**, **80 % des habitants vivent en milieu rural**. Entre un douar de montagne et la structure de santé la plus proche, la distance ne se mesure pas en kilomètres mais en minutes, en relief et en routes parfois fragiles.

> **Question centrale :** comment mieux répartir des moyens limités pour rapprocher les soins de ceux qui en sont le plus éloignés ?

SantéOptim-TTA transforme les données du recensement (RGPH 2024) en **décisions territoriales lisibles** : où investir, dans quel ordre, et avec quelle fiabilité.

<div align="center">

| 🏘️ **45** communes | 👥 **687 290** habitants | 🏥 **97** structures de santé |
|:---:|:---:|:---:|
| 📍 **1 315** points de demande | 🛣️ **19 478** nœuds routiers | 🔗 **38 741** arcs |

</div>

## 🧭 Notre approche en trois temps

| | Étape | Ce que nous faisons |
|:---:|---|---|
| **1** | **MESURER** | Indice composite de vulnérabilité (ICV), temps d'accès réseau, inégalités (Gini), autocorrélation spatiale. |
| **2** | **OPTIMISER** | Couverture maximale sous budget (MCLP), tournées de cliniques mobiles (VRP), arbitrage fixe / mobile. |
| **3** | **ANTICIPER** | Jumeau numérique SantéTwin 2024–2030, modèles explicables (SHAP), apprentissage adaptatif ÉCLAIREUR. |

## 🔎 1 · Mesurer : où le territoire est-il le plus fragile ?

Seize communes dépassent le seuil de vulnérabilité de 0,6. Les temps d'accès sont inégalement répartis (Gini = 0,374) : une partie de la population concentre l'essentiel des trajets longs.

<p align="center">
<img src="1_Livrables/images/c_h.png" width="48%" alt="ICV par commune">
<img src="1_Livrables/images/c_g.png" width="48%" alt="Courbe de Lorenz et Gini">
</p>

**Premières priorités :** Mansoura, Amtar, Oued Malha, Laghdir, Derdara.

<p align="center"><img src="1_Livrables/images/c_e.png" width="60%" alt="Dix communes prioritaires"></p>

## ⚙️ 2 · Optimiser : chaque dirham compte

Trois scénarios d'investissement ont été comparés. La couverture de la demande à 20 minutes passe de **78,0 %** aujourd'hui à **92,7 %** avec le scénario le plus ambitieux.

<div align="center">

| Scénario | Budget | Couverture à 20 min |
|:---:|:---:|:---:|
| Situation actuelle | — | 78,0 % |
| **S1** | 20 MMAD | 83,1 % |
| **S2** | 40 MMAD | 87,2 % |
| **S3** | 70 MMAD | **92,7 %** |

</div>

<p align="center">
<img src="1_Livrables/images/c_a.png" width="48%" alt="Couverture par scénario">
<img src="1_Livrables/images/c_b.png" width="48%" alt="Couverture simple et capacitaire">
</p>

Le réalisme compte : lorsque les capacités des structures sont prises en compte, la couverture réelle baisse d'environ 4 à 6 points. **La distance n'est pas le seul frein.**

<p align="center">
<img src="1_Livrables/images/c_c.png" width="48%" alt="Rendements décroissants">
<img src="1_Livrables/images/c_d.png" width="48%" alt="Couverture selon le seuil">
</p>

### 🛡️ Des recommandations qui résistent à l'incertitude

Sur 200 tirages de Monte Carlo, trois sites sont retenus à chaque fois : **Bni Smih, Iounane et Mansoura**.

<p align="center"><img src="1_Livrables/images/c_f.png" width="55%" alt="Robustesse des sites de S2"></p>

## 🔭 3 · Anticiper : tester avant de décider

Le jumeau numérique **SantéTwin** simule 2024–2030 et compare trois politiques : fixe seul, mobile seul, mixte adaptatif. L'allocation conjointe fixe / mobile montre qu'un budget unique peut servir toute la demande simulée en combinant structures et unités mobiles.

### 🧪 Un résultat négatif, assumé

Le module d'apprentissage adaptatif **ÉCLAIREUR** ne démontre **pas de gain robuste** face à l'optimisation sans apprentissage. Nous le publions tel quel : une conclusion honnête vaut mieux qu'un effet de vitrine.

<p align="center">
<img src="1_Livrables/images/c_i.png" width="40%" alt="Brier par bras">
<img src="1_Livrables/images/c_l.jpg" width="48%" alt="Différence appariée V5">
</p>

## 💻 L'application

Une plateforme web pour explorer le territoire, lancer des simulations et comparer des scénarios sans écrire une ligne de code.

<p align="center">
<img src="results/demo_captures/02_dashboard.png" width="48%" alt="Tableau de bord">
<img src="results/demo_captures/03_diagnostic.png" width="48%" alt="Diagnostic">
</p>
<p align="center">
<img src="results/demo_captures/09_simulation.png" width="48%" alt="Simulation">
<img src="results/demo_captures/10_comparaison.png" width="48%" alt="Comparaison de scénarios">
</p>

## ⚖️ Transparence des données

| Observé | Hypothèse ou simulation |
|---|---|
| Populations (RGPH 2024), localisation des structures | Temps de trajet, capacités, coûts, demande journalière |

SantéOptim-TTA est un **prototype d'aide à la décision** : ses résultats ne sont ni des prévisions officielles ni un outil clinique.

## 🗂️ Explorer le dépôt

| Dossier | Contenu |
|---|---|
| [`1_Livrables/`](1_Livrables) | Rapport, présentation (PDF et PPTX), page de garde |
| `backend/` | API FastAPI : optimisation, statistiques, ML, tournées, jumeau numérique |
| `frontend/` | Application React |
| `scripts/` | Construction des données et des figures |
| `data/` · `results/` | Données et résultats |
| `documentation/` | Méthodologie, audits, [guide technique d'installation](documentation/README_technique.md) |

**Lancer l'application :** voir le [guide technique](documentation/README_technique.md) (`START_SANTEOPTIM.bat` sous Windows).

---

<div align="center">

*« Transformer la connaissance des territoires en décisions qui rapprochent les soins. »*

**TERRAVOX** · Datathon 2026 · Data-Territoires

</div>
