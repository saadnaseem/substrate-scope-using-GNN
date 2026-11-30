import json, csv, re, collections

recs=[]
for f in ('t0.json','t1000.json'):
    d=json.load(open(f))
    for k in sorted((k for k in d if k.isdigit()), key=int):
        recs.append(d[k])

MISSING={'', '-1', '0', 'none', 'null', 'n/a'}
def ident(s):
    v=clean(s)
    return '' if v.lower() in MISSING else v

def clean(s):
    s = '' if s is None else str(s)
    return re.sub(r'\s+',' ', s.replace(' ',' ')).strip()

def semi(s):
    """'A;B;;' -> 'A; B'"""
    parts=[clean(p) for p in str(s or '').split(';')]
    return '; '.join(p for p in parts if p)

def plus(s):
    parts=[clean(p) for p in str(s or '').split('++')]
    return '; '.join(dict.fromkeys(p for p in parts if p))

def authors(s):
    out=[]
    for a in str(s or '').split('++'):
        f=[clean(x) for x in a.split('||')]
        last=f[0] if f else ''
        first=f[1] if len(f)>1 else ''
        if not last and not first: continue
        out.append(f"{last}, {first}".strip().rstrip(','))
    return '; '.join(out)

def firstauthor(s):
    a=authors(s)
    return a.split(';')[0].strip() if a else ''

cols=['title','first_author','all_authors','journal','journal_abbrev','year',
      'publication_date','volume','issue','pages','doi','doi_url','pubmed_id',
      'pubmed_url','pmc_id','pmc_url','article_link','pdf_url','times_cited',
      'impact_factor','biolog_products','mesh_keywords','application_tags',
      'matched_search_terms','affiliations','abstract','biolog_record_id']

rows=[]
seen={}
dupes=[]
for r in recs:
    doi=ident(r.get('doi')); pmid=ident(r.get('pubmedID')); pmc=ident(r.get('pubmedCentralID'))
    # -1 / 0 are the API's "missing" sentinels, so fall back to title for identity
    key = ('doi:'+doi.lower()) if doi else ('pmid:'+pmid) if pmid else ('t:'+re.sub(r'[^a-z0-9]','',clean(r.get('title')).lower()))
    if key in seen:
        dupes.append((key, clean(r.get('title'))[:70])); continue
    seen[key]=1
    rows.append({
        'title': clean(r.get('title')),
        'first_author': firstauthor(r.get('authors')),
        'all_authors': authors(r.get('authors')),
        'journal': clean(r.get('journal')),
        'journal_abbrev': clean(r.get('journalAbb')),
        'year': clean(r.get('year')),
        'publication_date': clean(r.get('publicationDate')),
        'volume': clean(r.get('volume')),
        'issue': clean(r.get('issue')),
        'pages': clean(r.get('page')),
        'doi': doi,
        'doi_url': 'https://doi.org/'+doi if doi else '',
        'pubmed_id': pmid,
        'pubmed_url': 'https://pubmed.ncbi.nlm.nih.gov/'+pmid+'/' if pmid else '',
        'pmc_id': pmc,
        'pmc_url': 'https://pmc.ncbi.nlm.nih.gov/articles/PMC'+pmc+'/' if pmc else '',
        'article_link': clean(r.get('link')),
        'pdf_url': clean(r.get('pdfURL')),
        'times_cited': clean(r.get('cited')),
        'impact_factor': clean(r.get('impactFactor')),
        'biolog_products': semi(r.get('product')),
        'mesh_keywords': semi(r.get('mesh')),
        'application_tags': semi(r.get('tag')),
        'matched_search_terms': semi(r.get('keyword')),
        'affiliations': plus(r.get('affiliation')),
        'abstract': clean(r.get('abstract')),
        'biolog_record_id': clean(r.get('id')),
    })

rows.sort(key=lambda x: (x['publication_date'] or x['year'] or ''), reverse=True)

out='biolog_phenotype_microarray_publications.csv'
with open(out,'w',newline='',encoding='utf-8-sig') as fh:
    w=csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(rows)

# slim version without abstract/affiliations
slim=[c for c in cols if c not in ('abstract','affiliations','matched_search_terms')]
with open('biolog_phenotype_microarray_publications_slim.csv','w',newline='',encoding='utf-8-sig') as fh:
    w=csv.DictWriter(fh, fieldnames=slim, extrasaction='ignore'); w.writeheader(); w.writerows(rows)

print('fetched      :', len(recs))
print('duplicates   :', len(dupes))
print('rows written :', len(rows))
print('no DOI       :', sum(1 for r in rows if not r['doi']))
print('no PMID      :', sum(1 for r in rows if not r['pubmed_id']))
print('no any link  :', sum(1 for r in rows if not (r['doi'] or r['article_link'] or r['pubmed_id'])))
print('no mesh      :', sum(1 for r in rows if not r['mesh_keywords']))
print('no tags      :', sum(1 for r in rows if not r['application_tags']))
print('year range   :', min(r['year'] for r in rows if r['year']), '-', max(r['year'] for r in rows if r['year']))
c=collections.Counter(r['year'] for r in rows)
print('by year (top):', sorted(c.items(), reverse=True)[:8])
tc=collections.Counter(t for r in rows for t in r['application_tags'].split('; ') if t)
print('top tags     :', tc.most_common(8))
mc=collections.Counter(m for r in rows for m in r['mesh_keywords'].split('; ') if m)
print('top mesh     :', mc.most_common(10))
for d in dupes[:10]: print('  dup:',d)
