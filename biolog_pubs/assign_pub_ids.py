#!/usr/bin/env python3
"""Assign stable BPM#### ids to the Biolog publication corpus.

Deterministic: ids are handed out in ascending publication order
(publication_date, then year, then normalised title). Oldest = BPM0001.
New publications sort to the end and take fresh numbers, so existing ids
never shift. `biolog_record_id` (unique, 1078/1078) is the identity anchor;
the crosswalk records it so the mapping can always be re-derived.
"""
import csv, re, sys, os

FULL = 'biolog_phenotype_microarray_publications.csv'
SLIM = 'biolog_phenotype_microarray_publications_slim.csv'
XWALK = 'pub_ids.csv'

def norm(t):
    return re.sub(r'[^a-z0-9]', '', (t or '').lower())

BAD_DATE = {'', '0000-00-00', '-1', '0'}

def sort_key(r):
    """year first (it is populated and trustworthy), then the full date where
    the record has a real one, then title. 49 records carry a '0000-00-00'
    sentinel instead of a date and must not sort ahead of 2001."""
    y = (r.get('year') or '').strip() or '9999'
    d = (r.get('publication_date') or '').strip()
    if d in BAD_DATE or not d.startswith(y):
        d = ''
    return (y, d or 'zzzz', norm(r.get('title')))

rows = list(csv.DictReader(open(FULL, encoding='utf-8-sig')))
rows.sort(key=sort_key)

ids = {}
for i, r in enumerate(rows, 1):
    ids[r['biolog_record_id']] = 'BPM%04d' % i

assert len(ids) == len(rows), 'biolog_record_id is not unique -- cannot key on it'

# crosswalk: the durable record of the mapping
with open(XWALK, 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.writer(fh)
    w.writerow(['pub_id', 'biolog_record_id', 'doi', 'pubmed_id', 'pmc_id',
                'year', 'first_author', 'title'])
    for r in rows:
        w.writerow([ids[r['biolog_record_id']], r['biolog_record_id'], r['doi'],
                    r['pubmed_id'], r['pmc_id'], r['year'], r['first_author'],
                    r['title']])

# stamp pub_id as the leading column of both corpus files, keeping their
# existing newest-first row order untouched
for path in (FULL, SLIM):
    src = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    cols = ['pub_id'] + [c for c in src[0].keys() if c != 'pub_id']
    for r in src:
        r['pub_id'] = ids[r['biolog_record_id']]
    with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader(); w.writerows(src)
    print('stamped %-58s %d rows' % (path, len(src)))

print('crosswalk   %-58s %d rows' % (XWALK, len(rows)))
print('id range    %s .. %s' % (ids[rows[0]['biolog_record_id']],
                                ids[rows[-1]['biolog_record_id']]))
