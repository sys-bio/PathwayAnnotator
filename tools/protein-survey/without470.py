"""Figures without BIOMD0000000470 (one E. coli model with 27% of the
UniProt species), and the share of names matched by UniProt names, by
training-model names, by either or by neither. Run after analyse.py's inputs
exist (species.tsv, uniprot.json)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import io, contextlib, collections
with contextlib.redirect_stdout(io.StringIO()):
    import analyse as A
E = A.E
big = 'BIOMD0000000470'

bym = collections.Counter(r['model'] for r in A.prot)
c = 0
print('UniProt species per model, largest first:')
for m, v in bym.most_common(8):
    c += v; print(f'  {m} {v:4d}  cumulative {100*c/len(A.prot):5.1f}%')

prot = [r for r in A.prot if r['model'] != big]
print(f'\nwithout {big}:', len(prot), 'species in', len({r["model"] for r in prot}), 'models')
org = collections.Counter(E[A.accs(r)[0]]['Organism'].split(' (')[0] for r in prot)
c = 0
for o, v in org.most_common(7):
    c += v; print(f'  {o:28s} {v:4d} {100*v/len(prot):5.1f}%  cumulative {100*c/len(prot):5.1f}%')
bymo = collections.defaultdict(collections.Counter)
for r in A.prot: bymo[r['model']][E[A.accs(r)[0]]['Organism'].split(' (')[0]] += 1
print('models (all) by their main protein organism:', collections.Counter(c.most_common(1)[0][0] for c in bymo.values()).most_common(8))
top6 = ['Homo sapiens', 'Escherichia coli', 'Mus musculus', 'Drosophila melanogaster', 'Saccharomyces cerevisiae', 'Arabidopsis thaliana']
cov = sum(1 for r in prot if any(x in E and E[x]['Organism'].split(' (')[0] in top6 and E[x]['Reviewed'] == 'reviewed' for x in A.accs(r)))
print('Swiss-Prot of those six organisms contains the accession for', f'{100*cov/len(prot):.1f}%')
allacc = collections.Counter()
for r in A.rows:
    for a in A.accs(r):
        if a in E: allacc[E[a]['Organism'].split(' (')[0]] += 1
print('all models, UniProt annotations by organism:', allacc.most_common(8))

train_acc = collections.defaultdict(set)
for r in A.train:
    for a in A.accs(r): train_acc[a].add(A.norm(r['name']) or A.norm(r['id']))
def classify(r):
    ents = [E[x] for x in A.accs(r) if x in E]
    nm = set().union(*(A.names_of(e) for e in ents)) if ents else set()
    cands = {A.norm(r['name']), A.norm(r['id'])} - {''}
    stripped = {A.strip_decor(r['name']), A.strip_decor(r['id'])} - {''}
    exact = bool(cands & nm)
    uni = exact or bool(stripped & nm)
    trn = any((A.norm(r['name']) or A.norm(r['id'])) in train_acc.get(a, ()) or (stripped & train_acc.get(a, set())) for a in A.accs(r))
    return exact, uni, trn
print()
for label, P in [('all', A.prot), (f'without {big}', prot)]:
    k = [classify(r) for r in P]; n = len(P)
    ex = sum(x[0] for x in k); u = sum(x[1] for x in k); t = sum(x[2] for x in k); e = sum(x[1] or x[2] for x in k)
    print(f'{label} ({n}): UniProt names exact {100*ex/n:.1f}%, after state words {100*(u-ex)/n:.1f}%, none {100*(n-u)/n:.1f}%;'
          f' training names {100*t/n:.1f}%; either {100*e/n:.1f}%; neither {100*(n-e)/n:.1f}%')
