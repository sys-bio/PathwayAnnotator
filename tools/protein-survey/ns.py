import csv, re, collections, sys
rows = list(csv.DictReader(open('species.tsv', encoding='utf-8'), delimiter='\t'))

def parse(uri):
    u = uri.strip()
    m = re.match(r'urn:miriam:([^:]+(?:\.[^:]+)*):(.+)$', u)
    if m: return m.group(1).lower(), m.group(2)
    m = re.match(r'https?://identifiers\.org/([^/]+)/(.+)$', u)
    if m: return m.group(1).lower(), m.group(2)
    m = re.match(r'https?://identifiers\.org/([^:/]+):(.+)$', u)
    if m:
        ns = m.group(1).lower()
        return ns, m.group(2)
    m = re.match(r'https?://(?:www\.)?([^/]+)/', u)
    return ('host:' + m.group(1).lower() if m else 'other'), u

def ident(r):
    out = []
    for t in r['terms'].split():
        q, _, uri = t.partition('|')
        if q in ('is', 'isVersionOf'):
            out.append((q,) + parse(uri))
    return out

def haspart(r):
    return [parse(t.partition('|')[2]) for t in r['terms'].split() if t.partition('|')[0] == 'hasPart']

if __name__ == '__main__':
    t = [r for r in rows if r['test'] == 'true']
    out = [r for r in t if r['resolution'] == 'outside']
    multi = collections.Counter()
    for r in out:
        for ns in {n for _, n, _ in ident(r)}:
            multi[ns] += 1
    print('elements outside the pack:', len(out))
    print('namespace among is/isVersionOf (an element can count under several):')
    for ns, n in multi.most_common(25):
        print(f'  {ns:28s} {n:5d}  {100*n/len(out):5.1f}%')
