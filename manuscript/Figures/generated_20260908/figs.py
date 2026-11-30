import os, json, pickle, warnings, collections
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from rdkit import DataStructs
from sklearn.metrics import (roc_curve, precision_recall_curve, roc_auc_score,
    average_precision_score, confusion_matrix, brier_score_loss, matthews_corrcoef, f1_score)
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
warnings.filterwarnings('ignore')

S="<TMPDIR>/3d4d15a4-2135-404c-ab2d-314ec6cdc3d3/scratchpad"
ROOT="<REPO>"
OUT=os.path.join(ROOT,"GNN_manuscript /Figures/generated_20260908")
store=pickle.load(open(f"{S}/store.pkl","rb"))

plt.rcParams.update({
 'font.family':'sans-serif','font.sans-serif':['Helvetica','Arial','DejaVu Sans'],
 'font.size':8.5,'axes.titlesize':9.5,'axes.labelsize':8.5,'axes.titleweight':'bold',
 'xtick.labelsize':7.5,'ytick.labelsize':7.5,'legend.fontsize':7.5,
 'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.8,
 'figure.dpi':160,'savefig.dpi':300,'savefig.bbox':'tight','axes.grid':False})

POS='#0571b0'; NEG='#e66101'; GREY='#8a8a8a'
ORG={'putida':dict(name="P. putida KT2440",c='#1b7837',tag='A'),
     'ecoli':dict(name="E. coli Nissle 1917",c='#762a83',tag='B'),
     'sacc':dict(name="S. cerevisiae",c='#b35806',tag='C')}
CLASS_ORDER=["Sugar / Polyol","Organic Acid","Amino Acid","Aromatic","Amine","Fatty Acid","Other"]
CLASS_COL=dict(zip(CLASS_ORDER,['#4575b4','#91bfdb','#fee090','#fc8d59','#d73027','#7b3294','#bdbdbd']))

def lab(ax,L,dx=-0.14,dy=1.06):
    ax.text(dx,dy,L,transform=ax.transAxes,fontsize=11,fontweight='bold',va='top',ha='right')

def tanimoto_matrix(fps):
    n=len(fps); M=np.ones((n,n))
    for i in range(n):
        sims=DataStructs.BulkTanimotoSimilarity(fps[i],fps)
        M[i,:]=sims
    return M

def max_tan_to(query_fps, ref_fps):
    return np.array([max(DataStructs.BulkTanimotoSimilarity(q,ref_fps)) if len(ref_fps) else np.nan
                     for q in query_fps])

def ece(y,p,bins=8):
    edges=np.linspace(0,1,bins+1); e=0.0; N=len(y); rows=[]
    for i in range(bins):
        m=(p>=edges[i])&(p<edges[i+1]) if i<bins-1 else (p>=edges[i])&(p<=edges[i+1])
        if m.sum()==0: rows.append((np.nan,np.nan,0)); continue
        conf=p[m].mean(); acc=y[m].mean(); e+=m.sum()/N*abs(acc-conf)
        rows.append((conf,acc,m.sum()))
    return e, rows

METRICS=[]
def record(**kw): METRICS.append(kw)

# ======================================================================
# FIGURE 1 per organism: dataset composition, scope, label integrity
# ======================================================================
def figure1(key):
    d=store[key]['feat']; meta=ORG[key]
    v=d[d['valid']].copy()
    fig=plt.figure(figsize=(11,6.6))
    gs=GridSpec(2,3,figure=fig,hspace=.52,wspace=.34)
    fig.suptitle(f"Figure {meta['tag']}1  |  {meta['name']} — dataset composition, assay scope and label integrity",
                 fontsize=11.5,fontweight='bold',y=.99)

    # (a) assay scope
    ax=fig.add_subplot(gs[0,0]); lab(ax,'a')
    if 'scope' in v.columns:
        order=['carbon plate','off-scope plate','not on a PM plate']
        cnt=[ (v['scope']==o).sum() for o in order ]
        prev=[ v.loc[v['scope']==o,'activity'].mean() if (v['scope']==o).sum() else np.nan for o in order ]
        cols=['#1a9850','#d73027','#bdbdbd']
        b=ax.bar(range(3),cnt,color=cols,width=.62,edgecolor='white')
        for i,(c,pv) in enumerate(zip(cnt,prev)):
            if c: ax.text(i,c+3,f"n={c}\nprev={pv:.2f}",ha='center',fontsize=7)
        ax.set_xticks(range(3)); ax.set_xticklabels(['Carbon\n(PM1/PM2A)','Off-scope\n(N, P/S, peptide)','Not on\nany PM plate'],fontsize=7.2)
        ax.set_ylabel('compounds'); ax.set_ylim(0,max(cnt)*1.32)
        off=cnt[1]/sum(cnt)
        ax.set_title(f'Assay scope — {off:.0%} off-scope',color=('#d73027' if off>.1 else '#1a9850'))
    else:
        cat=store[key]['feat']['category'].value_counts()
        cols={'Carbon':'#1a9850','Nitrogen':'#d73027','Phosphorus_Sulfur':'#762a83'}
        prevs=store[key]['feat'].groupby('category')['activity'].mean()
        b=ax.bar(range(len(cat)),cat.values,color=[cols.get(c,GREY) for c in cat.index],width=.62,edgecolor='white')
        for i,c in enumerate(cat.index):
            ax.text(i,cat.values[i]+3,f"n={cat.values[i]}\nprev={prevs[c]:.2f}",ha='center',fontsize=7)
        ax.set_xticks(range(len(cat))); ax.set_xticklabels([c.replace('_','/\n') for c in cat.index],fontsize=7.2)
        ax.set_ylabel('wells'); ax.set_ylim(0,cat.values.max()*1.32)
        off=1-cat.get('Carbon',0)/cat.sum()
        ax.set_title(f'Assay scope — {off:.0%} off-scope',color='#d73027')

    # (b) prevalence by stratum / plate
    ax=fig.add_subplot(gs[0,1]); lab(ax,'b')
    if 'plate' in d.columns:
        g=d.groupby('plate').agg(n=('activity','size'),prev=('activity','mean')).sort_values('prev')
        ax.barh(range(len(g)),g['prev'],color=[('#1a9850' if p in ('PM1','PM2A') else '#d73027') for p in g.index],height=.6)
        for i,(p,r) in enumerate(g.iterrows()):
            inside=r['prev']>0.28
            ax.text(r['prev']-.02 if inside else r['prev']+.015,i,f"{r['prev']:.2f} (n={int(r['n'])})",
                    va='center',ha='right' if inside else 'left',fontsize=6.8,
                    color='white' if inside else 'black',fontweight='bold' if inside else 'normal')
        ax.set_yticks(range(len(g))); ax.set_yticklabels(g.index)
        ax.set_xlabel('fraction scored as growth'); ax.set_xlim(0,1.05)
        ax.set_title(f'Prevalence by plate\nspread = {g["prev"].max()-g["prev"].min():.2f}')
    else:
        sub=v.groupby('scope').agg(n=('activity','size'),prev=('activity','mean')).reindex(['carbon plate','off-scope plate','not on a PM plate']).dropna()
        ax.barh(range(len(sub)),sub['prev'],color=['#1a9850','#d73027','#bdbdbd'][:len(sub)],height=.6)
        for i,(p,r) in enumerate(sub.iterrows()):
            inside=r['prev']>0.28
            ax.text(r['prev']-.02 if inside else r['prev']+.015,i,f"{r['prev']:.2f} (n={int(r['n'])})",
                    va='center',ha='right' if inside else 'left',fontsize=6.8,
                    color='white' if inside else 'black',fontweight='bold' if inside else 'normal')
        ax.set_yticks(range(len(sub))); ax.set_yticklabels([s.replace(' plate','').replace('not on a PM','not on PM') for s in sub.index],fontsize=7)
        ax.set_xlabel('fraction scored as growth'); ax.set_xlim(0,1.05)
        ax.set_title(f'Prevalence by scope stratum\nspread = {sub["prev"].max()-sub["prev"].min():.2f}')

    # (c) chemical class x activity
    ax=fig.add_subplot(gs[0,2]); lab(ax,'c')
    kk=v['klass'].value_counts().reindex(CLASS_ORDER).fillna(0)
    pos=v[v['activity']==1]['klass'].value_counts().reindex(CLASS_ORDER).fillna(0)
    ax.barh(range(len(CLASS_ORDER)),kk.values,color='#e0e0e0',height=.62,label='no growth')
    ax.barh(range(len(CLASS_ORDER)),pos.values,color=[CLASS_COL[c] for c in CLASS_ORDER],height=.62,label='growth')
    for i,c in enumerate(CLASS_ORDER):
        if kk[c]>0: ax.text(kk[c]+1.5,i,f"{int(pos[c])}/{int(kk[c])}",va='center',fontsize=6.8)
    ax.set_yticks(range(len(CLASS_ORDER))); ax.set_yticklabels([c.replace(' / ','/') for c in CLASS_ORDER],fontsize=7.2)
    ax.invert_yaxis(); ax.set_xlabel('compounds (filled = growth)')
    ax.set_xlim(0,kk.max()*1.28); ax.set_title('Chemical class composition')

    # (d) structure-level integrity
    ax=fig.add_subplot(gs[1,0]); lab(ax,'d')
    rows=len(v); uniq=v['canon'].nunique()
    g=v.groupby('canon')['activity'].agg(['nunique','size'])
    conf=(g['nunique']>1).sum(); confrows=g.loc[g['nunique']>1,'size'].sum()
    dup=(g['size']>1).sum(); duprows=g.loc[g['size']>1,'size'].sum()
    names=['rows','unique\nstruct.','dup.\nstruct.','rows in\ndup.','conflict\nstruct.','rows in\nconflict']
    vals=[rows,uniq,dup,duprows,conf,confrows]
    cols=['#4d4d4d','#1a9850','#fdae61','#fdae61','#d73027','#d73027']
    ax.bar(range(6),vals,color=cols,width=.66,edgecolor='white')
    for i,x in enumerate(vals): ax.text(i,x+rows*.015,str(int(x)),ha='center',fontsize=7,fontweight='bold')
    ax.set_xticks(range(6)); ax.set_xticklabels(names,fontsize=6.6); ax.tick_params(axis='x',pad=1); ax.set_ylabel('count')
    ax.set_ylim(0,rows*1.2)
    ax.set_title(f'Structure integrity — {confrows/rows:.0%} of rows in label conflict',
                 color=('#d73027' if confrows/rows>.02 else '#1a9850'))
    record(organism=key,metric='rows',value=rows); record(organism=key,metric='unique_structures',value=uniq)
    record(organism=key,metric='conflicting_structures',value=int(conf))
    record(organism=key,metric='rows_in_conflict',value=int(confrows))

    # (e) physchem
    ax=fig.add_subplot(gs[1,1]); lab(ax,'e')
    for a,c,l in [(0,NEG,'no growth'),(1,POS,'growth')]:
        s=v[v['activity']==a]
        ax.scatter(s['MW'],s['cLogP'],s=15,c=c,alpha=.62,edgecolors='none',label=l)
    ax.set_xlabel('molecular weight (Da)'); ax.set_ylabel('cLogP')
    ax.legend(frameon=False,loc='upper right')
    mw=v.groupby('activity')['MW'].median()
    ax.set_title(f'Physicochemical space\nmedian MW {mw.get(1,np.nan):.0f} (growth) vs {mw.get(0,np.nan):.0f}')

    # (f) attrition
    ax=fig.add_subplot(gs[1,2]); lab(ax,'f')
    if key=='sacc':
        at=store[key]['attrition']
        SHORT={'wells on the four plates':'wells\non plates',
               'rows in the resolved-name table':'resolved\nnames',
               'name-aligned to a (plate, well)':'aligned to\n(plate,well)',
               'SMILES resolved (Resolve_Status == ok)':'SMILES\nresolved',
               'non-null SMILES':'non-null\nSMILES',
               'carbon-source wells (mission scope)':'carbon\nwells',
               'carbon wells with a SMILES':'carbon +\nSMILES',
               'unique carbon structures':'unique\ncarbon',
               'unique carbon structures, positive':'positives'}
        at=at[at['step']!='unique carbon structures, positive']
        st=[SHORT.get(x,x) for x in at['step']]; nn=at['n'].tolist()
        npos=int(store[key]['attrition'].set_index('step').loc['unique carbon structures, positive','n'])
    else:
        st=['raw\nrows','valid\nSMILES','unique\nstruct.','carbon\nplate','carbon +\nunique']
        cu=v[v['scope']=='carbon plate']['canon'].nunique() if 'scope' in v else np.nan
        nn=[len(d),int(v.shape[0]),uniq,int((v['scope']=='carbon plate').sum()) if 'scope' in v else np.nan,cu]
    ax.plot(range(len(nn)),nn,'o-',color=meta['c'],lw=1.8,ms=5)
    for i,x in enumerate(nn): ax.text(i,x+max(nn)*.03,str(int(x)),ha='center',fontsize=7,fontweight='bold')
    ax.set_xticks(range(len(st))); ax.set_xticklabels(st,fontsize=5.9,rotation=0)
    ax.set_ylabel('compounds'); ax.set_ylim(0,max(nn)*1.22)
    extra=f"\n{npos} positives ({npos/nn[-1]:.0%} prevalence)" if key=='sacc' else ""
    ax.set_title(f'Attrition to analysable set\n{nn[-1]}/{nn[0]} = {nn[-1]/nn[0]:.0%} retained{extra}')

    p=os.path.join(OUT,f"Fig{meta['tag']}1_{key}_dataset_composition.png")
    fig.savefig(p); plt.close(fig); print("wrote",os.path.basename(p))

for k in ['putida','ecoli','sacc']: figure1(k)
pd.DataFrame(METRICS).to_csv(f"{S}/metrics_fig1.csv",index=False)
print("\n--- fig1 metrics ---"); print(pd.DataFrame(METRICS).pivot(index='metric',columns='organism',values='value').to_string())
