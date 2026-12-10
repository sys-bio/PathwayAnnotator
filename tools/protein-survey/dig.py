import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re, json, collections
from ns import rows, ident, haspart
from analyse import prot, accs, E, test
# taxon mismatches
mm = collections.Counter()
for r in prot:
    a = [x for x in accs(r) if x in E]
    if r['taxon'] and a and not any(E[x]['Organism (ID)'] == r['taxon'] for x in a):
        mm[(r['taxon'], E[a[0]]['Organism (ID)'], E[a[0]]['Organism'][:30])] += 1
print('model taxon vs accession organism, mismatches (top):')
for k, v in mm.most_common(10): print('  ', k, v)
# concentration by model
bym = collections.Counter(r['model'] for r in prot)
c = 0; tot = len(prot)
print('\nUniProt species per model, largest first:')
for i, (m, v) in enumerate(bym.most_common(10)):
    c += v; print(f'  {m} {v:4d}  cumulative {100*c/tot:5.1f}%')
print('models with at least one:', len(bym), '; median per model:', sorted(bym.values())[len(bym)//2])
# hasPart-only complexes
hp = [r for r in test if r['resolution'] == 'unannotated' and any(ns == 'uniprot' for ns, _ in haspart(r))]
byh = collections.Counter(r['model'] for r in hp)
print('\nhasPart-only UniProt complexes:', len(hp), 'in', len(byh), 'models; largest:', byh.most_common(5))
parts = collections.Counter(min(len({i for ns, i in haspart(r) if ns == 'uniprot'}), 5) for r in hp)
print('UniProt parts per complex (5 = 5+):', dict(sorted(parts.items())))
print('examples:', [(r['name'] or r['id']) for r in hp[:12]])
# is-annotated with GO complex / other complex namespaces among outside
cx = collections.Counter()
for r in test:
    for q, ns, i in ident(r):
        if ns in ('complexportal', 'go') : cx[ns] += 1
print('\nis/isVersionOf to GO or Complex Portal among test species:', dict(cx))
