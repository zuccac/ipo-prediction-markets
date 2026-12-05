import sys, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.dates as mdates
import paths; from series import load, hourly_wide
S=load(); T=S["timing"]; d=S["raw"]
BLUE,ORANGE,GREY,TXT,TXT2="#257de0","#f47230","#8c8c8c","#191919","#666666"
plt.rcParams.update({"text.usetex":False,"text.parse_math":False,"font.family":"DejaVu Sans","font.size":9,"axes.edgecolor":"#bdbdbd","axes.labelcolor":TXT2,"xtick.color":TXT2,"ytick.color":TXT2,
  "axes.spines.top":False,"axes.spines.right":False,"axes.grid":True,"grid.color":"#ececec","grid.linewidth":.8,"axes.titlesize":10,"axes.titleweight":"bold","axes.titlelocation":"left"})
from deal import SHARES, REAL
NA,NS=SHARES['anthropic'],SHARES['spacex']; UTC=lambda s:pd.Timestamp(s,tz="UTC")
def ref(ax,y,x0,x1,lab,ls="--",col=GREY,va="bottom"):
    ax.hlines(y,x0,x1,colors=col,linestyles=ls,linewidth=1.2); ax.text(x1,y,lab,ha="right",va=va,fontsize=8,color=TXT2)
def vline(ax,t,lab,y=None):
    ax.axvline(t,color="#cfcfcf",linewidth=1,zorder=0)
    if lab: ax.text(t,ax.get_ylim()[1] if y is None else y,lab,rotation=90,ha="right",va="top",fontsize=7,color=TXT2)
# ---------- Figure 1: forecast vs deal terms, both IPOs
fig,axs=plt.subplots(1,2,figsize=(10,3.8))
a=S["ant"][UTC("2026-10-15"):UTC("2026-11-19 16:00")]; s=S["spx"][UTC("2026-04-25"):UTC("2026-06-12 15:00")]
ax=axs[0]; ax.plot(s.index,s.values,color=BLUE,lw=2); ax.set_title("SpaceX"); ax.set_ylabel("Median forecast of first-day market cap ($T)")
ref(ax,2.105,s.index[0],s.index[-1],"First-day close $2.10T",va="bottom")
ref(ax,135*NS/1000,UTC("2026-06-03 20:31"),s.index[-1],"Offer $135 = $1.77T",ls=":")
ax.set_ylim(1.6,2.6)
for t,l in [("2026-05-20 20:40","Public S-1"),("2026-06-03 20:31","Terms"),("2026-06-11 19:03","Priced")]: vline(ax,UTC(t),l)
ax=axs[1]; ax.plot(a.index,a.values,color=ORANGE,lw=2); ax.set_title("Anthropic")
ref(ax,REAL["anthropic"],a.index[0],a.index[-1],"First-day close $1.28T",va="top")
ax.fill_between([UTC("2026-11-10 11:29"),UTC("2026-11-18 21:53")],70*NA/1000,78*NA/1000,color="#e6e6e6",lw=0)
ax.text(UTC("2026-11-10 14:00"),74*NA/1000,"Range $70–78",fontsize=8,color=TXT2,va="center")
ref(ax,83*NA/1000,UTC("2026-11-18 21:53"),a.index[-1],"Offer $83",ls=":")
ax.set_ylim(0.8,2.2)
for t,l in [("2026-10-26 13:00","Public S-1"),("2026-11-10 11:29","Range"),("2026-11-18 21:53","Priced")]: vline(ax,UTC(t),l)
for ax in axs: ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b")); ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=6))
fig.text(0.01,0.01,"Hourly median of Polymarket's most liquid valuation ladder (SpaceX: 'above $X' strikes; Anthropic: $0.25T brackets). Caps on all shares outstanding.",fontsize=7,color=TXT2)
fig.tight_layout(rect=(0,0.04,1,1)); fig.savefig(paths.out("fig1_forecast_vs_terms.png"),dpi=200); plt.close()
# ---------- Figure 2: implied first-day return over the latest deal price, by days to first trade
fig,ax=plt.subplots(figsize=(7.5,3.8))
LIST={"A":UTC("2026-11-19 16:48"),"S":UTC("2026-06-12 15:46")}
us=S["spx"][UTC("2026-06-03 21:00"):LIST["S"]]/(135*NS/1000)-1
ua=S["ant"][UTC("2026-11-10 12:00"):LIST["A"]]
base=pd.Series(np.where(ua.index<UTC("2026-11-18 21:53"),78*NA/1000,83*NA/1000),index=ua.index); ua=ua/base-1
xs=-(LIST["S"]-us.index).total_seconds()/86400; xa=-(LIST["A"]-ua.index).total_seconds()/86400
ax.plot(xs,100*us.values,color=BLUE,lw=2,label="SpaceX (over $135 offer)")
ax.plot(xa,100*ua.values,color=ORANGE,lw=2,label="Anthropic (over top of range, then over $83 offer)")
ax.axhline(19.2,color=BLUE,ls=":",lw=1.2); ax.text(-9.6,19.6,"SpaceX realized +19%",color=TXT2,fontsize=8,va="bottom")
ax.axhline(17.1,color=ORANGE,ls=":",lw=1.2); ax.text(-9.6,16.6,"Anthropic realized +17%",color=TXT2,fontsize=8,va="top")
ax.axvline(-(LIST["A"]-UTC("2026-11-18 21:53")).total_seconds()/86400,color="#cfcfcf",lw=1,zorder=0); ax.text(-0.85,49,"Anthropic priced",rotation=90,fontsize=7,color=TXT2,va="top",ha="right")
ax.set_xlim(-9.8,0.1); ax.set_ylim(0,50); ax.set_xlabel("Days before first trade"); ax.set_ylabel("Market-implied first-day return (%)")
ax.legend(frameon=False,loc="lower left",fontsize=8)
fig.tight_layout(); fig.savefig(paths.out("fig2_implied_return.png"),dpi=200); plt.close()
# ---------- Figure 3: Anthropic event window
fig,axs=plt.subplots(2,1,figsize=(7.5,5),sharex=True,gridspec_kw={"height_ratios":[1.4,1]})
t0,t1=UTC("2026-11-08"),UTC("2026-11-19 20:00")
a=S["ant"][t0:t1]; p=T["Will Anthropic IPO by November 30, 2026?"][t0:t1]
axs[0].plot(a.index,a.values,color=ORANGE,lw=2); axs[0].set_ylabel("Median first-day cap ($T)"); axs[0].set_title("Anthropic, 8–19 November")
axs[0].axhline(REAL["anthropic"],color=GREY,ls="--",lw=1.2); axs[0].text(t1,REAL["anthropic"],"Close $1.28T",ha="right",va="top",fontsize=8,color=TXT2)
axs[1].plot(p.index,100*p.values,color=ORANGE,lw=2); axs[1].set_ylabel("P(IPO by 30 Nov), %"); axs[1].set_ylim(70,101)
axs[0].set_ylim(1.2,1.7)
for t,l,ha,y,va in [("2026-11-09 20:30","Bloomberg: waiting period ends","right",1.21,"bottom"),("2026-11-10 01:22","Reuters range leak","left",1.21,"bottom"),("2026-11-10 11:29","Range filed","left",1.21,"bottom"),("2026-11-18 21:53","Priced $83","right",1.69,"top"),("2026-11-19 16:48","First trade","right",1.69,"top")]:
    for ax in axs: ax.axvline(UTC(t),color="#cfcfcf",lw=1,zorder=0)
    axs[0].text(UTC(t),y,l,rotation=90,ha=ha,va=va,fontsize=7,color=TXT2)
axs[1].xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
fig.tight_layout(); fig.savefig(paths.out("fig3_anthropic_window.png"),dpi=200); plt.close()
# ---------- Figure 4: Cerebras
w=hourly_wide(d[d.event=="cerebras-ipo-closing-market-cap"]); t0,t1=UTC("2026-05-07 12:00"),UTC("2026-05-14 16:00")
vb=[c for c in w.columns if "No IPO" not in c]; P=w[vb].div(w[vb].sum(axis=1),axis=0)["$50B+"][t0:t1]
fig,ax=plt.subplots(figsize=(7.5,3.2))
ax.plot(P.index,100*P.values,color="#00b894",lw=2); ax.set_ylabel("P(first-day cap ≥ $50bn), %"); ax.set_title("Cerebras, 7–14 May"); ax.set_ylim(0,100)
for t,l in [("2026-05-08 18:59","Bloomberg: range to rise"),("2026-05-10 21:39","Reuters: $150–160"),("2026-05-11 12:04","Range raised"),("2026-05-13 20:11","Priced $185"),("2026-05-14 14:51","Indicated open")]:
    ax.axvline(UTC(t),color="#cfcfcf",lw=1,zorder=0); ax.text(UTC(t),99,l,rotation=90,ha="right",va="top",fontsize=7,color=TXT2)
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
fig.text(0.01,0.01,"Earlier event ($10bn brackets to $50bn+), normalized over value brackets. Realized $66.9bn.",fontsize=7,color=TXT2)
fig.tight_layout(rect=(0,0.04,1,1)); fig.savefig(paths.out("fig4_cerebras.png"),dpi=200); plt.close()
print("ok")
