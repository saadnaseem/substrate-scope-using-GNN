import os, json, pickle, warnings
import numpy as np, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from rdkit import DataStructs, Chem, RDLogger
from rdkit.Chem import AllChem
from sklearn.metrics import (roc_curve, precision_recall_curve, roc_auc_score,
    average_precision_score, confusion_matrix, brier_score_loss, matthews_corrcoef, f1_score)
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
POS='#0571b0'; NEG='#e66101'
ORG={'putida':dict(name="P. putida KT2440",c='#1b7837',tag='A'),
     'ecoli':dict(name="E. coli Nissle 1917",c='#762a83',tag='B'),
     'sacc':dict(name="S. cerevisiae",c='#b35806',tag='C')}
CLASS_ORDER=["Sugar / Polyol","Organic Acid","Amino Acid","Aromatic","Amine","Fatty Acid","Other"]
PROVCOL={'carbon plate':'#1a9850','off-scope plate':'#d73027','not on a PM plate':'#3288bd'}
PROVLBL={'carbon plate':'Biolog carbon','off-scope plate':'off-scope (N,P/S)','not on a PM plate':'lit. augmentation'}
mg=AllChem.GetMorganGenerator(radius=2,fpSize=2048,includeChirality=True)
def lab(ax,L,dx=-0.16,dy=1.08): ax.text(dx,dy,L,transform=ax.transAxes,fontsize=11,fontweight='bold',va='top',ha='right')
def canon(s):
    m=Chem.MolFromSmiles(str(s)); return Chem.MolToSmiles(m) if m else None
def fp(s):
    m=Chem.MolFromSmiles(str(s)); return mg.GetFingerprint(m) if m else None
def ece_bins(y,p,bins=8):
    edges=np.linspace(0,1,bins+1); tot=0.; rows=[]
    for i in range(bins):
        m=(p>=edges[i])&(p<edges[i+1]) if i<bins-1 else (p>=edges[i])&(p<=edges[i+1])
        if m.sum()==0: rows.append((np.nan,np.nan,0)); continue
        rows.append((p[m].mean(),y[m].mean(),int(m.sum()))); tot+=m.sum()/len(y)*abs(y[m].mean()-p[m].mean())
    return tot,rows
def prov_series(key,v):
    if key=='sacc':
        return v['category'].map({'Carbon':'carbon plate','Nitrogen':'off-scope plate','Phosphorus_Sulfur':'off-scope plate'}).fillna('off-scope plate')
    return v['scope']

RES=[]
def panel_roc(ax,y,p,title,color,extra=None):
    fpr,tpr,_=roc_curve(y,p); a=roc_auc_score(y,p)
    ax.plot(fpr,tpr,color=color,lw=2,label=f'AUROC = {a:.3f}')
    if extra:
        for (yy,pp,ll,cc) in extra:
            f2,t2,_=roc_curve(yy,pp); ax.plot(f2,t2,color=cc,lw=1.5,ls='--',label=f'{ll} = {roc_auc_score(yy,pp):.3f}')
    ax.plot([0,1],[0,1],color='#999',ls=':',lw=1,label='chance = 0.500')
    ax.set_xlabel('false positive rate'); ax.set_ylabel('true positive rate')
    ax.legend(frameon=False,loc='lower right'); ax.set_title(title); ax.set_xlim(-.02,1.02); ax.set_ylim(-.02,1.02)
    return a
def panel_pr(ax,y,p,color,title='Precision–recall'):
    pr,rc,_=precision_recall_curve(y,p); ap=average_precision_score(y,p); prev=y.mean()
    ax.plot(rc,pr,color=color,lw=2,label=f'AUPRC = {ap:.3f}')
    ax.axhline(prev,color='#999',ls=':',lw=1.2,label=f'prevalence = {prev:.3f}')
    ax.set_xlabel('recall'); ax.set_ylabel('precision'); ax.legend(frameon=False,loc='lower left')
    ax.set_title(f'{title}\nlift over prevalence = {ap/prev:.2f}×'); ax.set_ylim(0,1.02)
    return ap,prev
def panel_cal(ax,y,p,color):
    e,rows=ece_bins(y,p)
    cf=[r[0] for r in rows]; ac=[r[1] for r in rows]; nn=[r[2] for r in rows]
    ax.plot([0,1],[0,1],color='#999',ls=':',lw=1)
    ax.plot(cf,ac,'o-',color=color,lw=1.8,ms=5)
    for c,a,n in zip(cf,ac,nn):
        if n: ax.annotate(str(n),(c,a),textcoords='offset points',xytext=(3,-9),fontsize=6,color='#555')
    br=brier_score_loss(y,p)
    ax.set_xlabel('mean predicted probability'); ax.set_ylabel('observed fraction growth')
    ax.set_title(f'Calibration\nECE = {e:.3f} · Brier = {br:.3f}'); ax.set_xlim(0,1); ax.set_ylim(0,1)
    return e,br
def panel_scores(ax,y,p,title='Score separation by true class'):
    bins=np.linspace(0,1,19)
    ax.hist(p[y==0],bins=bins,color=NEG,alpha=.68,label=f'no growth (n={(y==0).sum()})')
    ax.hist(p[y==1],bins=bins,color=POS,alpha=.68,label=f'growth (n={(y==1).sum()})')
    ax.axvline(.5,color='k',ls='--',lw=1)
    d=p[y==1].mean()-p[y==0].mean()
    ax.set_xlabel('predicted P(growth)'); ax.set_ylabel('compounds')
    ax.legend(frameon=False,loc='upper right',fontsize=6.8); ax.set_title(f'{title}\nΔmean = {d:+.3f}')
    return d
def panel_cm(ax,y,p,thr=.5):
    yp=(p>=thr).astype(int); cm=confusion_matrix(y,yp)
    ax.imshow(cm,cmap='Blues',vmin=0,vmax=cm.max()*1.15)
    for i in range(2):
        for j in range(2):
            ax.text(j,i,f"{cm[i,j]}",ha='center',va='center',fontsize=14,fontweight='bold',
                    color=('white' if cm[i,j]>cm.max()*.6 else '#08306b'))
    ax.set_xticks([0,1]); ax.set_xticklabels(['pred 0','pred 1']); ax.set_yticks([0,1]); ax.set_yticklabels(['true 0','true 1'])
    mcc=matthews_corrcoef(y,yp); f1=f1_score(y,yp); acc=(yp==y).mean()
    ax.set_title(f'Confusion @ 0.5\nacc {acc:.3f} · F1 {f1:.3f} · MCC {mcc:.3f}')
    return acc,f1,mcc

# =====================================================================
def figure3_putida():
    key='putida'; meta=ORG[key]
    v=store[key]['feat']; v=v[v['valid']].copy(); v['prov']=prov_series(key,v)
    seeds=np.array(store[key]['seed_auroc'])
    g=store[key]['gnn_insample'].copy(); g['canon']=[canon(s) for s in g['SMILES']]
    mm=g.merge(v[['canon','prov','klass','activity']].drop_duplicates('canon').rename(columns={'activity':'a2'}),on='canon',how='left')
    mm=mm.dropna(subset=['pred_insample'])
    y=mm['activity'].values.astype(int); p=mm['pred_insample'].values.astype(float)
    fig=plt.figure(figsize=(11,6.9)); gs=GridSpec(2,3,figure=fig,hspace=.55,wspace=.36)
    fig.suptitle(f"Figure A3  |  P. putida KT2440 — predictive performance and its decomposition",
                 fontsize=11.5,fontweight='bold',y=.99)
    # a seed distribution
    ax=fig.add_subplot(gs[0,0]); lab(ax,'a')
    ax.hist(seeds,bins=np.arange(.75,.96,.025),color=meta['c'],alpha=.85,edgecolor='white')
    from matplotlib.ticker import MaxNLocator
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.axvline(seeds.mean(),color='k',ls='-',lw=1.8,label=f'10-seed mean = {seeds.mean():.3f}')
    ax.axvline(.86,color='#d73027',ls='--',lw=1.8,label='reported = 0.860')
    ci=(seeds.mean()-2.262*seeds.std(ddof=1)/np.sqrt(10),seeds.mean()+2.262*seeds.std(ddof=1)/np.sqrt(10))
    ax.axvspan(*ci,color=meta['c'],alpha=.13)
    ax.set_xlabel('held-out AUROC'); ax.set_ylabel('seeds')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.16),frameon=False,fontsize=6.8,ncol=2)
    ax.set_title(f'Seed variance (10 random splits)\nmean {seeds.mean():.3f} ± {seeds.std(ddof=1):.3f}, range {seeds.min():.3f}–{seeds.max():.3f}')
    # b in-sample vs held-out
    ax=fig.add_subplot(gs[0,1]); lab(ax,'b')
    ins=roc_auc_score(y,p)
    sub=mm[mm['prov']=='carbon plate']; ins_c=roc_auc_score(sub['activity'].astype(int),sub['pred_insample'])
    provonly=roc_auc_score(v['activity'],(v['prov']!='carbon plate').astype(int))
    names=['label\nsource','held-out\n10 seeds','in-sample\ncarbon','in-sample\nall']
    vals=[provonly,seeds.mean(),ins_c,ins]
    cols=['#d73027','#1a9850','#74add1','#bdbdbd']
    ax.bar(range(4),vals,color=cols,width=.64,edgecolor='white')
    ax.errorbar(1,seeds.mean(),yerr=seeds.std(ddof=1),color='k',capsize=4,lw=1.2)
    for i,x in enumerate(vals): ax.text(i,x+.012,f"{x:.3f}",ha='center',fontsize=7.6,fontweight='bold')
    ax.axhline(.5,color='#999',ls=':',lw=1)
    ax.set_xticks(range(4)); ax.set_xticklabels(names,fontsize=7); ax.set_ylabel('AUROC')
    ax.set_ylim(0,1.05); ax.set_title('Where the signal comes from')
    # c score by provenance
    ax=fig.add_subplot(gs[0,2]); lab(ax,'c')
    data=[]; labs=[]; cs=[]
    for pv in ['carbon plate','not on a PM plate','off-scope plate']:
        s=mm[mm['prov']==pv]['pred_insample'].dropna().values
        if len(s): data.append(s); labs.append(f"{PROVLBL[pv]}\n(n={len(s)})"); cs.append(PROVCOL[pv])
    bp=ax.boxplot(data,patch_artist=True,widths=.55,showfliers=False)
    for b,c in zip(bp['boxes'],cs): b.set_facecolor(c); b.set_alpha(.75); b.set_edgecolor('k')
    for m in bp['medians']: m.set_color('k'); m.set_linewidth(1.6)
    for i,s in enumerate(data): ax.scatter(np.random.normal(i+1,.06,len(s)),s,s=7,c='k',alpha=.32,zorder=3)
    ax.set_xticklabels([l.replace(' ','\n',1) for l in labs],fontsize=6.4); ax.set_ylabel('predicted P(growth)')
    ax.set_title('Model output tracks label source\n(in-sample predictions)')
    # d ROC
    ax=fig.add_subplot(gs[1,0]); lab(ax,'d')
    panel_roc(ax,y,p,'ROC — in-sample (optimistic)',meta['c'],
              extra=[(sub['activity'].astype(int).values,sub['pred_insample'].values,'carbon-only','#74add1')])
    # e PR
    ax=fig.add_subplot(gs[1,1]); lab(ax,'e')
    ap,prev=panel_pr(ax,y,p,meta['c'],'Precision–recall (in-sample)')
    # f class-wise prevalence vs model score
    ax=fig.add_subplot(gs[1,2]); lab(ax,'f')
    rows=[]
    for k in CLASS_ORDER:
        s=mm[mm['klass']==k]
        if len(s)>=3: rows.append((k,len(s),s['activity'].astype(float).mean(),s['pred_insample'].mean()))
    rr=pd.DataFrame(rows,columns=['k','n','obs','pred'])
    x=np.arange(len(rr)); w=.38
    ax.bar(x-w/2,rr['obs'],w,color='#4d4d4d',label='observed prevalence')
    ax.bar(x+w/2,rr['pred'],w,color=meta['c'],label='mean predicted P')
    ax.set_xticks(x); ax.set_xticklabels([f"{k.split(' /')[0][:9]}\n{n}" for k,n in zip(rr['k'],rr['n'])],fontsize=6.2,rotation=0)
    ax.set_ylabel('fraction / probability'); ax.legend(frameon=False,loc='upper right',fontsize=6.8)
    ax.set_ylim(0,1.15); ax.set_title('Observed vs predicted, by chemical class')
    p_=os.path.join(OUT,"FigA3_putida_performance.png"); fig.savefig(p_); plt.close(fig)
    print("wrote",os.path.basename(p_))
    RES.append(dict(organism='putida',auroc_heldout_mean=round(seeds.mean(),4),auroc_heldout_sd=round(seeds.std(ddof=1),4),
        auroc_heldout_min=round(seeds.min(),4),auroc_heldout_max=round(seeds.max(),4),
        auroc_insample=round(ins,4),auroc_insample_carbon=round(ins_c,4),auroc_provenance_only=round(provonly,4),
        auprc_insample=round(ap,4),prevalence=round(prev,4),n=len(y)))

def figure3_other(key):
    meta=ORG[key]
    ev=store[key]['evald'].copy()
    y=ev['y'].values.astype(int); p=ev['p'].values.astype(float)
    tr=store[key]['train'].copy(); tr.columns=['SMILES','y']
    trc=set(canon(s) for s in tr['SMILES']); trf=[f for f in (fp(s) for s in tr['SMILES']) if f]
    evc=[canon(s) for s in ev['SMILES']]; evf=[fp(s) for s in ev['SMILES']]
    ident=np.array([ (c in trc) for c in evc ])
    mt=np.array([max(DataStructs.BulkTanimotoSimilarity(f,trf)) if f else np.nan for f in evf])
    v=store[key]['feat']; v=v[v['valid']].copy(); v['prov']=prov_series(key,v)
    cmap_klass=dict(zip(v['canon'],v['klass']))
    kl=[cmap_klass.get(c,'Other') for c in evc]
    fig=plt.figure(figsize=(11,6.9)); gs=GridSpec(2,3,figure=fig,hspace=.55,wspace=.36)
    fig.suptitle(f"Figure {meta['tag']}3  |  {meta['name']} — predictive performance, calibration and leakage",
                 fontsize=11.5,fontweight='bold',y=.99)
    ax=fig.add_subplot(gs[0,0]); lab(ax,'a')
    extra=None
    if key=='sacc':
        co=store['sacc']['carbon_preds']; ct=store['sacc']['carbon_test']
        extra=[(ct['activity'].values.astype(int),co['activity'].values.astype(float),'carbon-only scaffold','#1a9850')]
    a=panel_roc(ax,y,p,'ROC — published 80/20 split',meta['c'],extra=extra)
    ax=fig.add_subplot(gs[0,1]); lab(ax,'b'); ap,prev=panel_pr(ax,y,p,meta['c'])
    ax=fig.add_subplot(gs[0,2]); lab(ax,'c'); e,br=panel_cal(ax,y,p,meta['c'])
    ax=fig.add_subplot(gs[1,0]); lab(ax,'d'); d=panel_scores(ax,y,p)
    ax=fig.add_subplot(gs[1,1]); lab(ax,'e'); acc,f1,mcc=panel_cm(ax,y,p)
    # f applicability domain + leakage
    ax=fig.add_subplot(gs[1,2]); lab(ax,'f')
    corr=((p>=.5).astype(int)==y)
    ax.scatter(mt[~ident&corr],p[~ident&corr],s=22,facecolors='none',edgecolors='#1a9850',lw=1,label='novel · correct')
    ax.scatter(mt[~ident&~corr],p[~ident&~corr],s=22,facecolors='none',edgecolors='#d73027',lw=1,label='novel · wrong')
    ax.scatter(mt[ident&corr],p[ident&corr],s=26,c='#1a9850',alpha=.85,label='identical in train · correct')
    ax.scatter(mt[ident&~corr],p[ident&~corr],s=26,c='#d73027',alpha=.85,label='identical in train · wrong')
    ax.axhline(.5,color='k',ls='--',lw=.9); ax.axvline(1.0,color='#666',ls=':',lw=1)
    ax.set_xlabel('max Tanimoto to training set'); ax.set_ylabel('predicted P(growth)')
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.16),frameon=False,fontsize=5.8,ncol=2,handletextpad=.3,columnspacing=.8)
    ax.set_title(f'Applicability domain & leakage\n{ident.sum()}/{len(y)} = {ident.mean():.0%} identical to a training structure',
                 color='#d73027')
    p_=os.path.join(OUT,f"Fig{meta['tag']}3_{key}_performance.png"); fig.savefig(p_); plt.close(fig)
    print("wrote",os.path.basename(p_))
    r=dict(organism=key,n=len(y),prevalence=round(prev,4),auroc=round(a,4),auprc=round(ap,4),
           lift=round(ap/prev,3),ece=round(e,4),brier=round(br,4),acc=round(acc,4),f1=round(f1,4),mcc=round(mcc,4),
           delta_mean=round(d,4),identical_in_train=int(ident.sum()),frac_identical=round(float(ident.mean()),4),
           mean_maxTanimoto=round(float(np.nanmean(mt)),4))
    if key=='sacc':
        co=store['sacc']['carbon_preds']; ct=store['sacc']['carbon_test']
        yy=ct['activity'].values.astype(int); pp=co['activity'].values.astype(float)
        r['carbon_only_auroc']=round(roc_auc_score(yy,pp),4)
        r['carbon_only_auprc']=round(average_precision_score(yy,pp),4)
        r['carbon_only_prev']=round(float(yy.mean()),4)
        r['carbon_only_n']=len(yy)
    RES.append(r)

figure3_putida()
for k in ['ecoli','sacc']: figure3_other(k)
df=pd.DataFrame(RES); df.to_csv(f"{S}/fig3_metrics.csv",index=False)
df.to_csv(os.path.join(OUT,"_metrics_performance.csv"),index=False)
print("\n=========== PERFORMANCE SUMMARY ===========")
print(df.T.to_string())
