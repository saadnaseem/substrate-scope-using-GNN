"""Build per-organism analysis tables: labels, splits, predictions, fingerprints, classes."""
import os, re, json, collections, pickle
import numpy as np, pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors, Crippen, AllChem, MACCSkeys, DataStructs
from rdkit.Chem.Scaffolds import MurckoScaffold
RDLogger.DisableLog('rdApp.*')

ROOT="<REPO>"
OUT=os.path.join(ROOT,"GNN_manuscript /Figures/generated_20260908")
os.makedirs(OUT, exist_ok=True)

# ---------- chemical class (matches manuscript Table 1 scheme) ----------
SMARTS = [
 ("Amino Acid",   "[NX3;H2,H1;!$(NC=O)][CX4H]([*])[CX3](=O)[OX2H,OX1-]"),
 ("Sugar / Polyol","[CX4;H1,H2]([OX2H])[CX4;H1,H2][OX2H]"),
 ("Fatty Acid",   "[CX3](=O)[OX2H1][CH2][CH2][CH2][CH2][CH2]"),
 ("Organic Acid", "[CX3](=O)[OX2H1,OX1-]"),
 ("Aromatic",     "c1ccccc1"),
 ("Amine",        "[NX3;H2,H1,H0;!$(NC=O);!$(N=*)]"),
]
COMPILED=[(n,Chem.MolFromSmarts(s)) for n,s in SMARTS]
def chem_class(mol):
    if mol is None: return "Other"
    n=mol.GetNumAtoms()
    # long aliphatic chain acid -> fatty acid
    if mol.HasSubstructMatch(COMPILED[3][1]) and Chem.rdMolDescriptors.CalcNumAromaticRings(mol)==0:
        chain=max([len(m) for m in mol.GetSubstructMatches(Chem.MolFromSmarts("[CH2][CH2][CH2][CH2][CH2][CH2]"))] or [0])
        if chain>=6: return "Fatty Acid"
    # amino acid first (most specific)
    if mol.HasSubstructMatch(COMPILED[0][1]): return "Amino Acid"
    npolyol=len(mol.GetSubstructMatches(COMPILED[1][1]))
    naroma=Chem.rdMolDescriptors.CalcNumAromaticRings(mol)
    if naroma>0 and npolyol==0: return "Aromatic"
    if npolyol>=2: return "Sugar / Polyol"
    if mol.HasSubstructMatch(COMPILED[3][1]): return "Organic Acid"
    if npolyol>=1: return "Sugar / Polyol"
    if mol.HasSubstructMatch(COMPILED[5][1]): return "Amine"
    return "Other"

GREEK={'α':'a','β':'b','ß':'b','γ':'g','δ':'d','ε':'e','ω':'w','µ':'u'}
def nname(s):
    s=str(s)
    for g,r in GREEK.items(): s=s.replace(g,r)
    s=s.lower().strip().replace('acid','').replace('d,l','').replace('dl','')
    return re.sub(r'[^a-z0-9]','',s)

# ---------- PM plate reference ----------
pm=pd.read_csv(os.path.join(ROOT,'PM data/pm_plate_maps.csv'))
pm['k']=pm['compound'].map(nname)
plut=collections.defaultdict(set)
for _,r in pm.iterrows(): plut[r['k']].add((r['plate_id'],r['assay_category']))
CARBON={'PM1','PM2A'}
def scope(name):
    k=nname(name)
    if k not in plut: return "not on a PM plate","-"
    pl={p for p,_ in plut[k]}
    return ("carbon plate" if pl&CARBON else "off-scope plate"), "/".join(sorted(pl))

# ---------- featurise ----------
mgen=AllChem.GetMorganGenerator(radius=2,fpSize=2048,includeChirality=True)
def featurise(df, smiles_col="SMILES"):
    recs=[]
    for i,r in df.iterrows():
        smi=str(r[smiles_col]).strip()
        mol=Chem.MolFromSmiles(smi) if smi and smi.lower()!='nan' else None
        d=dict(r)
        d['valid']=mol is not None
        if mol is not None:
            d['canon']=Chem.MolToSmiles(mol)
            d['MW']=Descriptors.MolWt(mol); d['cLogP']=Crippen.MolLogP(mol)
            d['TPSA']=Descriptors.TPSA(mol); d['HBD']=Descriptors.NumHDonors(mol)
            d['HBA']=Descriptors.NumHAcceptors(mol); d['nRot']=Descriptors.NumRotatableBonds(mol)
            d['nO']=sum(1 for a in mol.GetAtoms() if a.GetSymbol()=='O')
            d['nN']=sum(1 for a in mol.GetAtoms() if a.GetSymbol()=='N')
            d['nC']=sum(1 for a in mol.GetAtoms() if a.GetSymbol()=='C')
            d['nRing']=Chem.rdMolDescriptors.CalcNumRings(mol)
            d['nArom']=Chem.rdMolDescriptors.CalcNumAromaticRings(mol)
            d['klass']=chem_class(mol)
            try: d['scaffold']=MurckoScaffold.MurckoScaffoldSmiles(mol=mol)
            except Exception: d['scaffold']=''
            d['_fp']=mgen.GetFingerprint(mol)
            d['_maccs']=MACCSkeys.GenMACCSKeys(mol)
        else:
            for c in ['canon','MW','cLogP','TPSA','HBD','HBA','nRot','nO','nN','nC','nRing','nArom','scaffold']: d[c]=np.nan
            d['klass']='invalid'; d['_fp']=None; d['_maccs']=None
        recs.append(d)
    return pd.DataFrame(recs)

store={}

# ================= P. putida =================
raw=pd.read_csv('<TMPDIR>/3d4d15a4-2135-404c-ab2d-314ec6cdc3d3/scratchpad/putida_raw.csv')
raw=raw[['SMILES','ACTIVITY','Chemical Name']].dropna(subset=['SMILES'])
raw.columns=['SMILES','activity','name']
raw['activity']=raw['activity'].astype(int)
pu=featurise(raw)
pu[['scope','plates']]=pu['name'].apply(lambda n: pd.Series(scope(n)))
# GNN predictions (model trained on ALL data -> in-sample)
gp=pd.read_csv(os.path.join(ROOT,'pipeline/putida/biolog_data_V10_trained_on_all_data/chemprop/test_20_results_rdkit.csv'))
gp.columns=['SMILES','pred_insample']
act=pd.read_csv(os.path.join(ROOT,'pipeline/putida/biolog_data_V10_trained_on_all_data/activity.csv'),encoding='utf-8-sig')
act.columns=['SMILES','activity']
pu_gnn=act.merge(gp,on='SMILES',how='left')
store['putida']=dict(feat=pu, gnn_insample=pu_gnn,
    seed_auroc=[0.8626373626373626,0.8209876543209876,0.9285714285714286,0.8277777777777777,
                0.7912087912087912,0.7901234567901234,0.7664835164835164,0.8901098901098901,
                0.8117647058823529,0.8068181818181819])

# ================= E. coli =================
ec_names=pd.read_csv('<TMPDIR>/3d4d15a4-2135-404c-ab2d-314ec6cdc3d3/scratchpad/ecoli_names.csv')
ec_names.columns=[c.strip() for c in ec_names.columns]
ec_smi=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_ecoli_09242025/ecoli_activity_perplexity_smiles.csv'))
ec=ec_smi.rename(columns={'Compound':'name','Activity':'activity','Resolved_SMILES':'SMILES'})
ec=ec.dropna(subset=['SMILES'])
ec['activity']=ec['activity'].astype(int)
ecf=featurise(ec)
ecf[['scope','plates']]=ecf['name'].apply(lambda n: pd.Series(scope(n)))
ec_tr=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_ecoli_09242025/activity_80.csv'))
ec_te=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_ecoli_09242025/activity_20.csv'))
ec_pr=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_ecoli_09242025/test_20_results_rdkit.csv'))
ec_te=ec_te.rename(columns={'Activity':'y'}); ec_pr=ec_pr.rename(columns={'Activity':'p'})
ec_eval=pd.concat([ec_te.reset_index(drop=True), ec_pr[['p']].reset_index(drop=True)],axis=1)
store['ecoli']=dict(feat=ecf, train=ec_tr, evald=ec_eval)

# ================= S. cerevisiae =================
sa_lab=pd.read_csv(os.path.join(ROOT,'analysis/sacc/out/labels_sacc.csv'))
saf=featurise(sa_lab.rename(columns={'smiles':'SMILES'}), 'SMILES')
sa_tr=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_saccromyces_09242025 copy/activity_80.csv'))
sa_te=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_saccromyces_09242025 copy/activity_20.csv'))
sa_pr=pd.read_csv(os.path.join(ROOT,'pipeline/biolog_data_V9_saccromyces_09242025 copy/test_20_results_rdkit.csv'))
sa_te=sa_te.rename(columns={'Activity':'y'}); sa_pr=sa_pr.rename(columns={'Activity':'p'})
sa_eval=pd.concat([sa_te.reset_index(drop=True), sa_pr[['p']].reset_index(drop=True)],axis=1)
# carbon-only scaffold fold0 from the parallel rebuild
co=pd.read_csv(os.path.join(ROOT,'analysis/sacc/runs/carbon_only__scaffold__fold0/preds.csv'))
cot=pd.read_csv(os.path.join(ROOT,'analysis/sacc/runs/carbon_only__scaffold__fold0/test.csv'))
store['sacc']=dict(feat=saf, train=sa_tr, evald=sa_eval, carbon_preds=co, carbon_test=cot,
                   leak=pd.read_csv(os.path.join(ROOT,'analysis/sacc/out/leakage_report.csv')),
                   audit=json.load(open(os.path.join(ROOT,'analysis/sacc/out/audit_sacc.json'))),
                   attrition=pd.read_csv(os.path.join(ROOT,'analysis/sacc/out/attrition_sacc.csv')))

with open('<TMPDIR>/3d4d15a4-2135-404c-ab2d-314ec6cdc3d3/scratchpad/store.pkl','wb') as f:
    pickle.dump(store,f)

# ---------- summary ----------
for k in ['putida','ecoli','sacc']:
    d=store[k]['feat']
    print(f"\n===== {k}: {len(d)} rows | valid SMILES {d['valid'].sum()} | unique canon {d.loc[d.valid,'canon'].nunique()}")
    print("   activity mean:", round(d['activity'].mean(),4) if 'activity' in d else 'n/a')
    if 'scope' in d: print("   scope:", d['scope'].value_counts().to_dict())
    print("   classes:", d.loc[d.valid,'klass'].value_counts().to_dict())
print("\nputida GNN in-sample merged:", store['putida']['gnn_insample']['pred_insample'].notna().sum(), "of", len(store['putida']['gnn_insample']))
print("ecoli eval:", store['ecoli']['evald'].shape, "| sacc eval:", store['sacc']['evald'].shape)
print("sacc carbon preds:", store['sacc']['carbon_preds'].shape, list(store['sacc']['carbon_preds'].columns))
print("sacc carbon test:", store['sacc']['carbon_test'].shape, list(store['sacc']['carbon_test'].columns))
