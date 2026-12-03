import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np, pandas as pd, json
from matplotlib.patches import FancyBboxPatch
INK="#0b0b0b"; INK2="#52514e"; GRID="#e4e3df"
S1,S2,S3="#2a78d6","#eb6834","#1baf7a"
SEQ=["#b9d3f2","#7aaee8","#3f86dc","#1c5aa6"]
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"axes.edgecolor":INK2,"axes.labelcolor":INK,
  "xtick.color":INK2,"ytick.color":INK2,"axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,
  "grid.color":GRID,"grid.linewidth":.6,"axes.axisbelow":True})
import os
BASE=os.path.dirname(os.path.abspath(__file__))
F=os.path.join(BASE,"..","..","figuras")+"/"; D=os.path.join(BASE,"..","..","resultados")+"/"

# Fig 1
fig,ax=plt.subplots(figsize=(14,3.6)); ax.axis("off"); ax.set_xlim(0,14); ax.set_ylim(0,3.2)
cajas=[("API FIRMS\nMODIS_SP y\nVIIRS_SNPP_SP\n+ huellas MYD14\n(NASA CMR)",S1),("Filtrado\nAqua y S-NPP\nzona · type = 0\nconfianza VIIRS",S1),
       ("Pasadas y órbitas\npareo mutuo\n|Δt| ≤ 50 min",S1),("Eventos (Y)\nDBSCAN por pasada\nFRP = Σ FRP\nobservable si cae\nen huella MYD14",S3),
       ("Detección (Ŷ)\nsolapamiento\nde huellas\n(geometría orbital)",S3),("Inferencia\ncontraste C =\nTPR Q4 − TPR Q1\nbootstrap\ndía × celda",S2),
       ("Robustez\n22 configuraciones\nMonte Carlo (20)\ndiagnósticos · IPW",S2)]
w=1.75; g=(14-7*w)/8
for i,(t,c) in enumerate(cajas):
    x=g+i*(w+g)
    ax.add_patch(FancyBboxPatch((x,0.55),w,2.05,boxstyle="round,pad=0.02,rounding_size=0.12",fc="white",ec=c,lw=1.6))
    ax.text(x+w/2,1.58,t,ha="center",va="center",fontsize=8.3,color=INK)
    if i<6: ax.annotate("",xy=(x+w+g-0.02,1.58),xytext=(x+w+0.02,1.58),arrowprops=dict(arrowstyle="-|>",color=INK2,lw=1))
ax.text(g,2.85,"Datos",color=S1,fontsize=9,weight="bold"); ax.text(g+3*(w+g),2.85,"Definición de Y y Ŷ",color=S3,fontsize=9,weight="bold")
ax.text(g+5*(w+g),2.85,"Inferencia y validez",color=S2,fontsize=9,weight="bold")
fig.savefig(F+"fig1_pipeline.png",dpi=200,bbox_inches="tight"); plt.close()

# Fig 3
q=["Q1\n(menor FRP)","Q2","Q3","Q4\n(mayor FRP)"]
tpr=[.036,.141,.290,.628]; lo=[.028,.113,.246,.577]; hi=[.046,.175,.339,.678]
est={"píxel ≤ 1,5 km (cerca del nadir)":([.059,.221,.429,.763],S1),"1,5–3 km":([.023,.096,.231,.599],S2),"> 3 km (borde de franja)":([.014,.054,.091,.418],S3)}
fig,ax=plt.subplots(1,2,figsize=(11,4.2)); x=np.arange(4)
ax[0].bar(x,tpr,width=.55,color=SEQ,edgecolor="white",linewidth=2)
ax[0].errorbar(x,tpr,yerr=[np.subtract(tpr,lo),np.subtract(hi,tpr)],fmt="none",ecolor=INK,capsize=4,lw=1)
for i,v in enumerate(tpr): ax[0].text(i,hi[i]+.02,f"{v*100:.1f} %".replace(".",","),ha="center",fontsize=9,color=INK)
ax[0].set(xticks=x,xticklabels=q,ylim=(0,.85),ylabel="TPR relativa a VIIRS",title="(a) TPR por cuartil de FRP (IC 95 %, bootstrap por días)")
for k,(v,c) in est.items():
    ax[1].plot(x,v,"-o",color=c,lw=2,ms=7,label=k,markeredgecolor="white",markeredgewidth=1.5)
ax[1].set(xticks=x,xticklabels=q,ylim=(0,.85),title="(b) TPR por cuartil dentro de cada estrato\nde tamaño de píxel MODIS")
ax[1].legend(frameon=False,fontsize=9,loc="upper left")
fig.tight_layout(); fig.savefig(F+"fig3_tpr.png",dpi=200); plt.close()

# Fig 5
s=pd.read_csv(D+"sensibilidad.csv").iloc[::-1].reset_index(drop=True)
fig,ax=plt.subplots(figsize=(8,6.8)); y=np.arange(len(s))
ax.axvspan(0,0.10,color="#f3f2ef",zorder=0); ax.axvline(0.10,color=INK2,lw=1,ls="--")
ax.text(0.103,len(s)-0.4,"δ = 0,10",fontsize=8.5,color=INK2,va="top")
for i,r in s.iterrows():
    c=S2 if r.es_base else S1
    ax.plot([r.C_IC95_bajo,r.C_IC95_alto],[i,i],color=c,lw=2)
    ax.plot(r.C,i,"o",color=c,ms=7 if r.es_base else 6,markeredgecolor="white")
def lab(r):
    t=f"{r.regla} · k={r.k:g} · eps={r.eps_cluster_km:g}"
    extra=r.config.split("|")[3:]
    if extra: t+=" · "+", ".join(extra).replace("con_conf_baja","con conf. baja")
    return t+("  (base)" if r.es_base else "")
ax.set_yticks(y); ax.set_yticklabels([lab(r) for _,r in s.iterrows()],fontsize=8.3)
ax.set_xlim(0,.72); ax.set_xlabel("C = TPR(Q4) − TPR(Q1)  (IC 95 %, bootstrap día × celda; cortes de FRP fijos)")
ax.set_title("Sensibilidad del contraste prerregistrado (22 configuraciones)",fontsize=10.5)
ax.grid(axis="y",visible=False)
fig.tight_layout(); fig.savefig(F+"fig5_sens.png",dpi=200); plt.close()

# Fig 6
cal=pd.read_csv(D+"mitigacion_calibracion.csv")
tr=pd.read_csv(D+"mitigacion_truncamiento.csv").set_index("recorte").loc[0.02]
res=pd.read_csv(D+"mitigacion_resumen.csv",index_col=0)
fig,ax=plt.subplots(1,2,figsize=(11,4.2),gridspec_kw={"width_ratios":[1,1.35]})
ax[0].plot([0,1],[0,1],color=INK2,lw=1,ls="--")
ax[0].plot(cal["P_media"],cal["observada"],"o-",color=S1,lw=2,ms=6,markeredgecolor="white")
ax[0].set(xlabel="P̂ media del decil",ylabel="Detección observada",xlim=(0,1),ylim=(0,1),
          title="(a) Calibración en sep–oct\n(modelo ajustado en jul–ago)")
w=.26
for j,(pref,labl,c) in enumerate([("real","Real (VIIRS)",INK2),("MODIS","Vista por el sistema",S2),("IPW","Corregida por IPW",S1)]):
    v=[tr[f"{pref}_Q{i}"] for i in range(1,5)]
    ax[1].bar(x+(j-1)*w,v,width=w-.03,color=c,label=labl,edgecolor="white")
    if pref=="IPW":
        lo_=[res.loc[f"IPW_Q{i}","IC95_bajo"] for i in range(1,5)]; hi_=[res.loc[f"IPW_Q{i}","IC95_alto"] for i in range(1,5)]
        ax[1].errorbar(x+(j-1)*w,v,yerr=[np.subtract(v,lo_),np.subtract(hi_,v)],fmt="none",ecolor=INK,capsize=3,lw=.9)
ax[1].set(xticks=x,xticklabels=q,ylabel="Participación de eventos",ylim=(0,.68),title="(b) Distribución por cuartil de FRP en sep–oct")
ax[1].legend(frameon=False,fontsize=9,loc="upper left")
fig.tight_layout(); fig.savefig(F+"fig6_mitig.png",dpi=200); plt.close()
import shutil; shutil.copy(D+"diagnosticos.png",F+"fig4_diag.png")
print("ok")
