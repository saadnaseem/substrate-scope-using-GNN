import os, json, pickle, warnings
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from matplotlib.colors import LinearSegmentedColormap
from rdkit import DataStructs, Chem, RDLogger
from sklearn.metrics import (roc_curve, precision_recall_curve, roc_auc_score,
    average_precision_score, confusion_matrix, brier_score_loss, matthews_corrcoef, f1_score)
from sklearn.decomposition import PCA
from sklearn.manifold import TSNE
RDLogger.DisableLog('rdApp.*'); warnings.filterwarnings('ignore')

S="<TMPDIR>/3d4d15a4-2135-404c-ab2d-314ec6cdc3d3/scratchpad"
ROOT="<REPO>"
OUT=os.path.join(ROOT,"GNN_manuscript /Figures/generated_20260908")
store=pickle.load(open(f"{S}/store.pkl","rb"))

plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Helvetica','Arial','DejaVu Sans'],
 'font.size':8.5,'axes.titlesize':9.5,'axes.labelsize':8.5,'axes.titleweight':'bold',
 'xtick.labelsize':7.5,'ytick.labelsize':7.5,'legend.fontsize':7.2,
 'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.8,
 'figure.dpi':160,'savefig.dpi':300,'savefig.bbox':'tight','axes.grid':False})
POS='#0571b0'; NEG='#e66101'; GREY='#9a9a9a'
ORG={'putida':dict(name="P. putida KT2440",c='#1b7837',tag='A'),
     'ecoli':dict(name="E. coli Nissle 1917",c='#762a83',tag='B'),
     'sacc':dict(name="S. cerevisiae",c='#b35806',tag='C')}
CLASS_ORDER=["Sugar / Polyol","Organic Acid","Amino Acid","Aromatic","Amine","Fatty Acid","Other"]
CLASS_COL=dict(zip(CLASS_ORDER,['#4575b4','#91bfdb','#fdae61','#fc8d59','#d73027','#7b3294','#bdbdbd']))
def lab(ax,L,dx=-0.15,dy=1.07):
    ax.text(dx,dy,L,transform=ax.transAxes,fontsize=11,fontweight='bold',va='top',ha='right')
def canon(s):
    m=Chem.MolFromSmiles(str(s)); return Chem.MolToSmiles(m) if m else None
def maxtan(q,ref): return np.array([max(DataStructs.BulkTanimotoSimilarity(x,ref)) for x in q])
def ece_bins(y,p,bins=8):
    edges=np.linspace(0,1,bins+1); tot=0.; rows=[]
    for i in range(bins):
        m=(p>=edges[i])&(p<edges[i+1]) if i<bins-1 else (p>=edges[i])&(p<=edges[i+1])
        if m.sum()==0: rows.append((np.nan,np.nan,0)); continue
        rows.append((p[m].mean(),y[m].mean(),int(m.sum()))); tot+=m.sum()/len(y)*abs(y[m].mean()-p[m].mean())
    return tot,rows

# provenance label per organism
def prov_series(key,v):
    if key=='sacc':
        return v['category'].map({'Carbon':'carbon plate','Nitrogen':'off-scope plate','Phosphorus_Sulfur':'off-scope plate'}).fillna('off-scope plate')
    return v['scope']
PROVCOL={'carbon plate':'#1a9850','off-scope plate':'#d73027','not on a PM plate':'#3288bd'}
PROVLBL={'carbon plate':'Biolog carbon well','off-scope plate':'off-scope plate (N, P/S)','not on a PM plate':'literature augmentation'}

SUM=[]
# ======================================================================
# FIGURE 2 — chemical space, similarity, provenance confounding
# ======================================================================
def figure2(key):
    meta=ORG[key]; v=store[key]['feat']; v=v[v['valid']].copy().reset_index(drop=True)
    v['prov']=prov_series(key,v)
    fps=list(v['_fp']); y=v['activity'].values
    X=np.array([np.frombuffer(bytes(DataStructs.BitVectToBinaryText(f)),dtype=np.uint8) for f in fps])
    Xb=np.unpackbits(X,axis=1)[:,:2048].astype(float)
    pca=PCA(n_components=2,random_state=0); P=pca.fit_transform(Xb)
    # Jaccard distance for tsne
    n=len(fps); D=np.zeros((n,n))
    for i in range(n): D[i,:]=1-np.array(DataStructs.BulkTanimotoSimilarity(fps[i],fps))
    np.fill_diagonal(D,0)
    T=TSNE(n_components=2,metric='precomputed',init='random',random_state=0,
           perplexity=min(30,max(5,n//12))).fit_transform(D)

    fig=plt.figure(figsize=(11,6.8)); gs=GridSpec(2,3,figure=fig,hspace=.5,wspace=.33)
    fig.suptitle(f"Figure {meta['tag']}2  |  {meta['name']} — chemical space, similarity structure and provenance confounding",
                 fontsize=11.5,fontweight='bold',y=.99)

    # a PCA by activity
    ax=fig.add_subplot(gs[0,0]); lab(ax,'a')
    for a,c,l in [(0,NEG,'no growth'),(1,POS,'growth')]:
        m=y==a; ax.scatter(P[m,0],P[m,1],s=14,c=c,alpha=.65,edgecolors='none',label=l)
    ax.set_xlabel(f'PC1 ({pca.explained_variance_ratio_[0]:.1%})'); ax.set_ylabel(f'PC2 ({pca.explained_variance_ratio_[1]:.1%})')
    ax.legend(frameon=False,loc='best'); ax.set_title(f'ECFP4 PCA — {pca.explained_variance_ratio_.sum():.1%} of variance')

    # b tSNE by activity
    ax=fig.add_subplot(gs[0,1]); lab(ax,'b')
    for a,c,l in [(0,NEG,'no growth'),(1,POS,'growth')]:
        m=y==a; ax.scatter(T[m,0],T[m,1],s=14,c=c,alpha=.65,edgecolors='none',label=l)
    ax.set_xlabel('t-SNE 1'); ax.set_ylabel('t-SNE 2'); ax.set_xticks([]); ax.set_yticks([])
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.10),fontsize=6.8,frameon=False,ncol=2)
    ax.set_title('t-SNE (Tanimoto) by label')

    # c same tSNE by PROVENANCE  <-- the confound made visible
    ax=fig.add_subplot(gs[0,2]); lab(ax,'c')
    for pv in ['carbon plate','off-scope plate','not on a PM plate']:
        m=(v['prov']==pv).values
        if m.sum()==0: continue
        ax.scatter(T[m,0],T[m,1],s=16,c=PROVCOL[pv],alpha=.72,edgecolors='none',label=f"{PROVLBL[pv]} (n={m.sum()})")
    ax.set_xlabel('t-SNE 1'); ax.set_ylabel('t-SNE 2'); ax.set_xticks([]); ax.set_yticks([])
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.10),fontsize=6.2,frameon=False,ncol=1,handletextpad=.4)
    ax.set_title('Same embedding, coloured by label source')

    # d pairwise tanimoto
    ax=fig.add_subplot(gs[1,0]); lab(ax,'d')
    iu=np.triu_indices(n,1); sims=(1-D)[iu]
    ax.hist(sims,bins=60,color=meta['c'],alpha=.85,edgecolor='none')
    ax.axvline(sims.mean(),color='k',ls='--',lw=1)
    ax.set_xlabel('pairwise Tanimoto (ECFP4)'); ax.set_ylabel('pairs')
    ax.set_title(f'Library diversity\nmean {sims.mean():.3f} · {(sims>0.7).mean():.2%} of pairs > 0.7')

    # e prevalence heatmap class x provenance
    ax=fig.add_subplot(gs[1,1]); lab(ax,'e')
    provs=[p for p in ['carbon plate','off-scope plate','not on a PM plate'] if (v['prov']==p).sum()>0]
    M=np.full((len(CLASS_ORDER),len(provs)),np.nan); Cnt=np.zeros_like(M)
    for i,k in enumerate(CLASS_ORDER):
        for j,p in enumerate(provs):
            s=v[(v['klass']==k)&(v['prov']==p)]
            if len(s): M[i,j]=s['activity'].mean(); Cnt[i,j]=len(s)
    cmap=LinearSegmentedColormap.from_list('pv',['#f7f7f7','#fddbc7','#ef8a62','#b2182b'])
    im=ax.imshow(M,cmap=cmap,vmin=0,vmax=1,aspect='auto')
    for i in range(len(CLASS_ORDER)):
        for j in range(len(provs)):
            if not np.isnan(M[i,j]):
                ax.text(j,i,f"{M[i,j]:.2f}\n({int(Cnt[i,j])})",ha='center',va='center',fontsize=6.2,
                        color=('white' if M[i,j]>.6 else 'black'))
    ax.set_xticks(range(len(provs))); ax.set_xticklabels(['Biolog\ncarbon' if p=='carbon plate' else ('off-scope\n(N,P/S)' if p=='off-scope plate' else 'lit.\naugment.') for p in provs],fontsize=6.6)
    ax.set_yticks(range(len(CLASS_ORDER))); ax.set_yticklabels(CLASS_ORDER,fontsize=7)
    cb=plt.colorbar(im,ax=ax,orientation='horizontal',fraction=.055,pad=.30)
    cb.set_label('prevalence',fontsize=7); cb.ax.tick_params(labelsize=6.5)
    ax.set_title('Prevalence: chemistry × label source')

    # f train/test similarity (leakage)
    ax=fig.add_subplot(gs[1,2]); lab(ax,'f')
    if key in ('ecoli','sacc'):
        tr=store[key]['train'].copy(); tr.columns=['SMILES','y']
        ev=store[key]['evald'].copy()
        trc=[canon(s) for s in tr['SMILES']]; evc=[canon(s) for s in ev['SMILES']]
        trf=[]; 
        from rdkit.Chem import AllChem
        mg=AllChem.GetMorganGenerator(radius=2,fpSize=2048,includeChirality=True)
        for s in tr['SMILES']:
            m=Chem.MolFromSmiles(str(s)); trf.append(mg.GetFingerprint(m) if m else None)
        evf=[]
        for s in ev['SMILES']:
            m=Chem.MolFromSmiles(str(s)); evf.append(mg.GetFingerprint(m) if m else None)
        trf=[f for f in trf if f]; keep=[i for i,f in enumerate(evf) if f]
        mt=maxtan([evf[i] for i in keep],trf)
        ident=sum(1 for i in keep if evc[i] in set(trc))
        ax.hist(mt,bins=24,color=meta['c'],alpha=.85,edgecolor='none')
        ax.axvline(1.0,color='#d73027',ls='-',lw=2)
        ax.set_xlabel('max Tanimoto to training set'); ax.set_ylabel('test compounds',labelpad=6)
        ax.set_title(f'Published split leakage\n{ident}/{len(keep)} = {ident/len(keep):.0%} identical structure in train',
                     color=('#d73027' if ident else '#1a9850'))
        SUM.append(dict(organism=key,metric='test_identical_in_train_frac',value=round(ident/len(keep),4)))
        SUM.append(dict(organism=key,metric='test_mean_maxTanimoto',value=round(float(mt.mean()),4)))
    else:
        lk=store['sacc']['leak'] if False else None
        # putida: no published split file; show scaffold-group structure instead
        sc=v['scaffold'].fillna('')
        acyc=(sc=='').sum()
        grp=sc[sc!=''].value_counts()
        ax.bar([0,1],[acyc,len(v)-acyc],color=['#bdbdbd',meta['c']],width=.6)
        ax.text(0,acyc+4,f"{acyc}\n({acyc/len(v):.0%})",ha='center',fontsize=7.5,fontweight='bold')
        ax.text(1,len(v)-acyc+4,f"{len(v)-acyc}\n({1-acyc/len(v):.0%})",ha='center',fontsize=7.5,fontweight='bold')
        ax.set_xticks([0,1]); ax.set_xticklabels(['acyclic\n(empty scaffold)','ring-containing'],fontsize=7.5)
        ax.set_ylabel('compounds',labelpad=2); ax.set_ylim(0,len(v)*.9)
        ax.set_title(f'Why scaffold split degenerates\n{grp.size} non-empty scaffold groups')
    p=os.path.join(OUT,f"Fig{meta['tag']}2_{key}_chemical_space.png")
    fig.savefig(p); plt.close(fig); print("wrote",os.path.basename(p))
    return dict(pca_var=float(pca.explained_variance_ratio_.sum()),mean_tan=float(sims.mean()),
                frac_gt7=float((sims>0.7).mean()))

st2={}
for k in ['putida','ecoli','sacc']: st2[k]=figure2(k)
json.dump(st2,open(f"{S}/fig2_stats.json","w"),indent=1)
pd.DataFrame(SUM).to_csv(f"{S}/fig2_metrics.csv",index=False)
print(json.dumps(st2,indent=1))
print(pd.DataFrame(SUM).to_string())
