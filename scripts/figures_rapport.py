"""Génère les courbes du rapport (couverture, scénarios, robustesse, ICV, Lorenz, Brier...).
Usage : python scripts/figures_rapport.py  ->  1_Livrables/figures_regenerees/
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, pandas as pd, numpy as np
from PIL import Image
plt.rcParams.update({"font.size":8,"axes.spines.top":False,"axes.spines.right":False,"font.family":"DejaVu Sans","axes.titlesize":8.5,"axes.titleweight":"bold"})
C1,C2,C3,G,OR="#0E7F74","#DCA65C","#C8553D","#8FA8A0","#DCA65C"
from pathlib import Path
# Racine du dépôt (ce script se lance depuis n'importe où)
P=str(Path(__file__).resolve().parents[1])+"/"
OUT=Path(P)/"1_Livrables"/"figures_regenerees"; OUT.mkdir(parents=True,exist_ok=True)
def save(n): plt.tight_layout(); plt.savefig(OUT/f"c_{n}.png",dpi=130); plt.close()
S=(4.3,2.3)
# a couverture par scénario
fig,ax=plt.subplots(figsize=S)
lab=["Actuel","S1","S2","S3"]; ref=[78.03,83.10,87.25,92.69]; lo=[74.99,80.06,84.21,89.64]; hi=[85.48,90.55,92.63,96.35]
ax.bar(lab,ref,color=[G,C1,C1,C2],yerr=[[r-l for r,l in zip(ref,lo)],[h-r for r,h in zip(ref,hi)]],capsize=3,ecolor="#333")
for i,v in enumerate(ref): ax.text(i,v-5,f"{v:.1f}",ha="center",color=("#172331" if i in (0,3) else "w"),fontsize=8,fontweight="bold")
ax.set_ylim(60,100); ax.set_ylabel("Demande couverte (%)"); ax.set_title("Couverture par scénario (IC 95 %)"); save("a")
# b simple vs capacitaire
fig,ax=plt.subplots(figsize=S); x=np.arange(3)
ax.bar(x-0.2,[83.1,87.25,92.69],0.4,color=C1,label="Simple"); ax.bar(x+0.2,[73.32,77.47,82.90],0.4,color=C3,label="Capacitaire")
ax.axhline(78.03,ls="--",color=G,lw=1); ax.set_xticks(x); ax.set_xticklabels(["S1","S2","S3"]); ax.set_ylim(60,100)
ax.legend(frameon=False,fontsize=7,loc="upper left"); ax.set_ylabel("Demande couverte (%)"); ax.set_title("Couverture simple et capacitaire"); save("b")
# c rendements décroissants
fig,ax=plt.subplots(figsize=S); K=list(range(9)); cov=[78.03,80.95,83.10,85.19,87.25,89.15,90.97,92.69,94.31]
ax.plot(K,cov,"-o",color=C1,ms=4); ax.set_xlabel("Nombre de sites améliorés K"); ax.set_ylabel("Demande couverte (%)"); ax.grid(alpha=.3); ax.set_title("Rendements décroissants"); save("c")
# d seuil
fig,ax=plt.subplots(figsize=S); t=[10,15,20,25,30,45]; ct=[70.96,73.42,78.03,85.48,87.30,98.77]
ax.plot(t,ct,"-o",color=C1,ms=4); ax.set_xlabel("Seuil d'accessibilité (min)"); ax.set_ylabel("Demande couverte (%)"); ax.grid(alpha=.3); ax.set_title("Couverture actuelle selon le seuil")
for a,b in zip(t,ct): ax.annotate(f"{b:.1f}",(a,b),textcoords="offset points",xytext=(0,5),ha="center",fontsize=7)
save("d")
# e priorités
fig,ax=plt.subplots(figsize=S)
nm=["Mansoura","Amtar","Oued Malha","Laghdir","Derdara","Bni Smih","Iounane","Bni Quolla","Mzefroune","Tassift"]; sc=[.769,.724,.687,.668,.643,.612,.586,.503,.501,.496]
ax.barh(nm[::-1],sc[::-1],color=C1); ax.set_xlim(.4,.8); ax.set_xlabel("Score de priorité"); ax.set_title("Dix communes prioritaires"); save("e")
# f robustesse
fig,ax=plt.subplots(figsize=S); sn=["Bni Smih","Iounane","Mansoura","Bni Quolla","Asjen","Oued Malha"]; fr=[100,100,100,84.5,11,4.5]
ax.barh(sn[::-1],fr[::-1],color=[G if f<50 else C1 for f in fr[::-1]]); ax.set_xlabel("Fréquence de sélection (%)"); ax.set_title("Robustesse de S2 (200 tirages)"); save("f")
# g Lorenz
p=pd.read_csv(P+"results/priority_ranking.csv").sort_values("temps_structure_existante_min")
x=np.r_[0,np.cumsum(p.population)/p.population.sum()]; w=p.population*p.temps_structure_existante_min; y=np.r_[0,np.cumsum(w)/w.sum()]
fig,ax=plt.subplots(figsize=S); ax.plot(x,y,color=C1,lw=2,label="Lorenz (temps d'accès)"); ax.plot([0,1],[0,1],"--",color=G,label="Égalité parfaite")
ax.fill_between(x,y,x,color=C2,alpha=.2); ax.text(.5,.12,"Gini = 0,374",fontsize=9,color=C1,fontweight="bold",ha="center")
ax.set_xlabel("Part cumulée de la population"); ax.set_ylabel("Part cumulée du temps d'accès"); ax.legend(frameon=False,fontsize=7,loc="upper left"); ax.set_title("Courbe de Lorenz des temps d'accès"); save("g")
# h ICV trié
z=pd.read_csv(P+"data/processed/zones.csv").sort_values("ivs_demo",ascending=False)
fig,ax=plt.subplots(figsize=S); col=[C2 if v>=.6 else C1 for v in z.ivs_demo]
ax.bar(range(len(z)),z.ivs_demo,color=col,width=.85); ax.axhline(.6,ls="--",color="#333",lw=1); ax.text(44,.62,"seuil 0,6",ha="right",fontsize=7)
ax.set_xlabel("Communes (45) classées par ICV"); ax.set_ylabel("ICV"); ax.set_xticks([]); ax.set_title("Indice de vulnérabilité par commune"); save("h")
# i V3 Brier et couverture
v=pd.read_csv(P+"results/v3/eclaireur_4_strategies_per_seed.csv"); print(v.strategy.unique())
B={"A":0.2358,"B":0.2358,"C":0.2876,"D":0.3217}
fig,ax=plt.subplots(figsize=S); ords=list(B); xs=np.arange(4)
ax.bar(xs,[B[o] for o in ords],color=[C1,C1,G,C3]); ax.set_xticks(xs); ax.set_xticklabels(ords)
ax.set_ylim(.2,.34); ax.set_ylabel("Brier test (moyenne)"); ax.set_title("Benchmark V3 : Brier par bras")
for i,o in enumerate(ords): ax.text(i,B[o]+.003,f"{B[o]:.4f}",ha="center",fontsize=7)
save("i")
# j,k,l images projet
for src,n in [("eclaireur_test_consultations","j"),("eclaireur_test_vulnerable_coverage","k"),("eclaireur_paired_difference","l")]:
    im=Image.open(P+f"results/demo_figures/{src}.png").convert("RGB"); im=im.resize((1200,int(im.size[1]*1200/im.size[0])),Image.LANCZOS); im.save(OUT/f"c_{n}.jpg",quality=90)
