import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import csv, re, json, time, urllib.request, urllib.parse
from ns import rows, ident
VALID = re.compile(r'[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}')
def norm(i):
    return re.split(r'[-.\s]', i.strip())[0].upper()
acc = set(); invalid = set()
for r in rows:
    for q, ns, i in ident(r):
        if ns == 'uniprot':
            a = norm(i)
            (acc if VALID.fullmatch(a) else invalid).add(a)
acc = sorted(acc)
print('distinct valid accessions:', len(acc), ' invalid:', sorted(invalid))
fields = 'accession,organism_id,organism_name,reviewed,gene_primary,gene_synonym,protein_name'
def get(params):
    url = 'https://rest.uniprot.org/uniprotkb/' + params
    req = urllib.request.Request(url, headers={'User-Agent': 'annotation-analysis-script'})
    for attempt in range(3):
        try: return urllib.request.urlopen(req, timeout=60).read().decode('utf-8')
        except Exception as e: err = e; time.sleep(3)
    raise err
def parse(txt):
    lines = txt.splitlines()
    if not lines: return []
    hdr = lines[0].split('\t')
    return [dict(zip(hdr, ln.split('\t'))) for ln in lines[1:]]
out = {}
for k in range(0, len(acc), 100):
    for d in parse(get('accessions?' + urllib.parse.urlencode({'accessions': ','.join(acc[k:k+100]), 'fields': fields, 'format': 'tsv'}))):
        out[d['Entry']] = d
    time.sleep(0.3)
missing = [a for a in acc if a not in out]
merged = {}
for a in missing:
    ds = parse(get('search?' + urllib.parse.urlencode({'query': f'sec_acc:{a}', 'fields': fields, 'format': 'tsv', 'size': 1})))
    if ds: out[a] = ds[0]; merged[a] = ds[0]['Entry']
    time.sleep(0.2)
json.dump({'entries': out, 'invalid': sorted(invalid), 'merged': merged}, open('uniprot.json', 'w'))
print('found directly', len(acc) - len(missing), '; via secondary accession', len(merged), '; not found (obsolete)', len(missing) - len(merged))
