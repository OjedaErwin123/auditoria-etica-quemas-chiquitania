import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, pandas as pd
from matplotlib.patches import FancyBboxPatch
INK="#0b0b0b"; INK2="#52514e"; GRID="#e4e3df"
S1,S2,S3="#2a78d6","#eb6834","#1baf7a"
SEQ=["#b9d3f2","#7aaee8","#3f86dc","#1c5aa6"]
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.edgecolor":INK2,"axes.labelcolor":INK,
  "xtick.color":INK2,"ytick.color":INK2,"axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,
  "grid.color":GRID,"grid.linewidth":.6,"axes.axisbelow":True})
F="../../figuras/"

# ---- Fig 1: pipeline
fig,ax=plt.subplots(figsize=(14,3.4)); ax.axis("off"); ax.set_xlim(0,14); ax.set_ylim(0,3.2)
cajas=[("API FIRMS\nMODIS_SP y\nVIIRS_SNPP_SP\njul–oct 2019",S1),("Filtrado\nAqua y S-NPP\nzona · type = 0\nconfianza VIIRS",S1),
       ("Pasadas\nreconstrucción\ny pareo\n|Δt| ≤ 50 min",S1),("Eventos (Y)\nDBSCAN\npor pasada\nFRP = Σ FRP",S3),
       ("Emparejamiento\n(Ŷ) por\nsolapamiento\nde huellas",S3),("Métricas\nTPR por grupo\nΔ_EO · bootstrap\npor días",S2),
       ("Robustez\n18 configuraciones\ndiagnósticos\nmitigación IPW",S2)]
w=1.75; g=(14-7*w)/8
for i,(t,c) in enumerate(cajas):
    x=g+i*(w+g)
    ax.add_patch(FancyBboxPatch((x,0.7),w,1.8,boxstyle="round,pad=0.02,rounding_size=0.12",fc="white",ec=c,lw=1.6))
    ax.text(x+w/2,1.6,t,ha="center",va="center",fontsize=8.6,color=INK)
    if i<6: ax.annotate("",xy=(x+w+g-0.02,1.6),xytext=(x+w+0.02,1.6),arrowprops=dict(arrowstyle="-|>",color=INK2,lw=1))
ax.text(g,2.85,"Datos",color=S1,fontsize=9,weight="bold"); ax.text(g+3*(w+g),2.85,"Definición de Y y Ŷ",color=S3,fontsize=9,weight="bold")
ax.text(g+5*(w+g),2.85,"Inferencia",color=S2,fontsize=9,weight="bold")
fig.savefig(F+"fig1_pipeline.png",dpi=200,bbox_inches="tight"); plt.close()

# ---- Fig 3: TPR por cuartil y por estrato
q=["Q1\n(menor FRP)","Q2","Q3","Q4\n(mayor FRP)"]
tpr=[.040,.145,.295,.617]; lo=[.031,.114,.245,.555]; hi=[.052,.184,.351,.676]
est={"píxel ≤ 1.5 km (nadir)":([.062,.226,.434,.764],S1),"1.5–3 km":([.026,.099,.239,.605],S2),"> 3 km (borde de franja)":([.017,.047,.083,.349],S3)}
fig,ax=plt.subplots(1,2,figsize=(11,4.2))
x=np.arange(4)
ax[0].bar(x,tpr,width=.55,color=SEQ,edgecolor="white",linewidth=2)
ax[0].errorbar(x,tpr,yerr=[np.subtract(tpr,lo),np.subtract(hi,tpr)],fmt="none",ecolor=INK,capsize=4,lw=1)
for i,v in enumerate(tpr): ax[0].text(i,hi[i]+.02,f"{v:.1%}",ha="center",fontsize=9,color=INK)
ax[0].set(xticks=x,xticklabels=q,ylim=(0,.85),ylabel="TPR = P(Ŷ=1 | Y=1, G=g)",title="(a) TPR por cuartil de FRP (IC 95%)")
for k,(v,c) in est.items():
    ax[1].plot(x,v,"-o",color=c,lw=2,ms=7,label=k,markeredgecolor="white",markeredgewidth=1.5)
ax[1].set(xticks=x,xticklabels=q,ylim=(0,.85),title="(b) TPR por cuartil dentro de cada estrato\nde tamaño de píxel MODIS")
ax[1].legend(frameon=False,fontsize=9,loc="upper left")
fig.tight_layout(); fig.savefig(F+"fig3_tpr.png",dpi=200); plt.close()

# ---- Fig 5: sensibilidad
s=pd.read_csv("../../resultados/sensibilidad.csv")
s=s.iloc[::-1].reset_index(drop=True)
fig,ax=plt.subplots(figsize=(8,6))
y=np.arange(len(s))
for i,r in s.iterrows():
    c=S2 if r.es_base else S1
    ax.plot([r.IC95_bajo,r.IC95_alto],[i,i],color=c,lw=2)
    ax.plot(r.delta_EO,i,"o",color=c,ms=7 if r.es_base else 6,markeredgecolor="white")
ax.set_yticks(y); ax.set_yticklabels([f"{r.regla} · k={r.k} · eps={r.eps_cluster_km}"+("  (base)" if r.es_base else "") for _,r in s.iterrows()],fontsize=8.5)
ax.axvline(0,color=INK2,lw=1); ax.set_xlim(-.02,.72); ax.set_xlabel("Δ_EO = máx TPR_g − mín TPR_g  (IC 95%, bootstrap por días)")
ax.set_title("Sensibilidad de Δ_EO a las decisiones metodológicas (18 configuraciones)",fontsize=10.5)
ax.grid(axis="y",visible=False)
fig.tight_layout(); fig.savefig(F+"fig5_sens.png",dpi=200); plt.close()

# ---- Fig 6: mitigación
r=pd.read_csv("../../resultados/mitigacion_resumen.csv",index_col=0)
fig,ax=plt.subplots(figsize=(9,4.2)); w=.26
for j,(pref,lab,c) in enumerate([("real","Distribución real (VIIRS)",INK2),("MODIS","Vista por el sistema (sin corregir)",S2),("IPW","Corregida por IPW",S1)]):
    v=[r.loc[f"{pref}_Q{i}","media"] for i in range(1,5)]
    lo_=[r.loc[f"{pref}_Q{i}","IC95_bajo"] for i in range(1,5)]; hi_=[r.loc[f"{pref}_Q{i}","IC95_alto"] for i in range(1,5)]
    ax.bar(x+(j-1)*w,v,width=w-.03,color=c,label=lab,edgecolor="white")
    if pref!="real": ax.errorbar(x+(j-1)*w,v,yerr=[np.subtract(v,lo_),np.subtract(hi_,v)],fmt="none",ecolor=INK,capsize=3,lw=.9)
ax.set(xticks=x,xticklabels=q,ylabel="Participación de eventos",ylim=(0,.68),
       title="Distorsión de una asignación de recursos basada en el sistema, y su corrección (validación cruzada por días)")
ax.title.set_fontsize(10)
ax.legend(frameon=False,fontsize=9,loc="upper left")
fig.tight_layout(); fig.savefig(F+"fig6_mitig.png",dpi=200); plt.close()
print("ok")
