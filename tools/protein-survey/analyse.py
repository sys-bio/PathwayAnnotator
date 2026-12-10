import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re, json, collections
from ns import rows, ident, haspart, parse
U = json.load(open('uniprot.json'))
E = U['entries']
VALID = re.compile(r'[OPQ][0-9][A-Z0-9]{3}[0-9]|[A-NR-Z][0-9]([A-Z][A-Z0-9]{2}[0-9]){1,2}')
def accs(r, quals=('is', 'isVersionOf')):
    out = []
    for q, ns, i in ident(r):
        if ns == 'uniprot' and q in quals:
            a = re.split(r'[-.\s]', i.strip())[0].upper()
            if VALID.fullmatch(a): out.append(a)
    return out
def pct(a, b): return f'{a} of {b} ({100*a/b:.1f}%)' if b else f'{a} of 0'

test = [r for r in rows if r['test'] == 'true']
train = [r for r in rows if r['test'] != 'true']
prot = [r for r in test if r['resolution'] == 'outside' and any(ns == 'uniprot' for _, ns, _ in ident(r))]
print('== Test-set species annotated with UniProt (is/isVersionOf):', len(prot), 'in', len({r['model'] for r in prot}), 'models')
q = collections.Counter()
for r in prot:
    qs = {qq for qq, ns, _ in ident(r) if ns == 'uniprot'}
    q['is only' if qs == {'is'} else 'isVersionOf only' if qs == {'isVersionOf'} else 'both'] += 1
print('qualifier:', dict(q))
n = collections.Counter(min(len(set(accs(r))), 3) for r in prot)
print('accessions per species (3 = 3 or more):', dict(sorted(n.items())))

# organisms
org = collections.Counter(); rev = collections.Counter(); unresolved = 0
for r in prot:
    a = accs(r)
    ents = [E[x] for x in a if x in E]
    if not ents: unresolved += 1; continue
    org[ents[0]['Organism']] += 1
    rev[ents[0]['Reviewed']] += 1
tot = sum(org.values())
print('\norganism of the (first) accession:', tot, 'resolved;', unresolved, 'with no resolvable accession')
cum = 0
for o, c in org.most_common(12):
    cum += c
    print(f'  {o:45s} {c:4d} {100*c/tot:5.1f}%  cumulative {100*cum/tot:5.1f}%')
print('  other organisms:', len(org) - 12, 'more, ', tot - cum, 'species')
print('reviewed (Swiss-Prot):', dict(rev))

# model taxon
has_tax = sum(1 for r in prot if r['taxon'])
agree = sum(1 for r in prot if r['taxon'] and any(x in E and E[x]['Organism (ID)'] == r['taxon'] for x in accs(r)))
print('\nmodel declares a taxon (hasTaxon):', pct(has_tax, len(prot)), '; of these, accession organism matches it:', pct(agree, has_tax))

# names
def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower())
def names_of(e):
    out = set()
    if e.get('Gene Names (primary)'): out.add(e['Gene Names (primary)'])
    out |= set(e.get('Gene Names (synonym)', '').split())
    pn = e.get('Protein names', '')
    depth = 0; cur = ''
    for ch in pn:
        if ch == '(':
            if depth == 0: out.add(cur.strip()); cur = ''
            else: cur += ch
            depth += 1
        elif ch == ')':
            depth -= 1
            if depth == 0: out.add(cur.strip()); cur = ''
            else: cur += ch
        else: cur += ch
    out.add(cur.strip())
    return {norm(x) for x in out if x and not x.startswith('EC ')} - {''}
DECOR = re.compile(r'(^(p|pp|ppp|phospho|active|inactive|total|tot|free|bound|act|inact)(?=[a-z0-9]))|((p|pp|ppp|phos|phospho|star|active|inactive|act|inact|tot|total|a|i|c|n|cyt|nuc|mem|m|e|pm|cyto|nucl|free)$)')
def strip_decor(s):
    s = s.lower()
    parts = [x for x in re.split(r'[_\s\-\.\*]+', s) if x]
    keep = [x for x in parts if not re.fullmatch(r'(p|pp|ppp|phospho|p\d*|active|inactive|act|inact|a|i|tot|total|free|star|c|n|m|e|cyt|nuc|mem|pm|cyto|nucl|\d+)', x)]
    return norm(''.join(keep))
exact = decor = none = 0; examples_none = []
for r in prot:
    ents = [E[x] for x in accs(r) if x in E]
    if not ents: continue
    nm = set().union(*(names_of(e) for e in ents))
    cands = {norm(r['name']), norm(r['id'])} - {''}
    if cands & nm: exact += 1
    elif {strip_decor(r['name']), strip_decor(r['id'])} - {''} & nm: decor += 1
    else:
        none += 1
        if len(examples_none) < 40: examples_none.append((r['name'] or r['id'], ents[0].get('Gene Names (primary)', '')))
res = exact + decor + none
print('\nname match against the entry\'s gene names, synonyms and protein names (case and punctuation ignored):')
print('  name or id matches exactly:', pct(exact, res))
print('  matches after removing state/compartment words (p, pp, active, _c, ...):', pct(decor, res))
print('  no match:', pct(none, res))
print('  examples with no match (model name -> gene):', examples_none[:40])

# training coverage (approach 1)
train_acc = collections.defaultdict(set)
for r in train:
    for a in accs(r):
        train_acc[a].add(norm(r['name']) or norm(r['id']))
seen = sum(1 for r in prot if any(a in train_acc for a in accs(r)))
same_name = sum(1 for r in prot if any((norm(r['name']) or norm(r['id'])) in train_acc.get(a, ()) for a in accs(r)))
print('\ncovered by training models (860): accession used in a training model:', pct(seen, len(prot)),
      '; and under the same name:', pct(same_name, len(prot)))

# organism-pack coverage (approach 2)
top = [o for o, _ in org.most_common(6)]
cov = sum(1 for r in prot if any(x in E and E[x]['Organism'] in top and E[x]['Reviewed'] == 'reviewed' for x in accs(r)))
print('Swiss-Prot entries of the 6 most frequent organisms would contain the accession for', pct(cov, len(prot)))
both = sum(1 for r in prot if any(a in train_acc for a in accs(r)) or any(x in E and E[x]['Organism'] in top and E[x]['Reviewed'] == 'reviewed' for x in accs(r)))
print('either source:', pct(both, len(prot)))

# complexes
hp = [r for r in test if haspart(r)]
hp_u = [r for r in hp if any(ns == 'uniprot' for ns, _ in haspart(r))]
print('\ntest species with hasPart terms:', len(hp), '; with UniProt parts:', len(hp_u), '; of these graded-outside (also have is/isVersionOf):', sum(r['resolution'] == 'outside' for r in hp_u), '; unannotated by is/isVersionOf:', sum(r['resolution'] == 'unannotated' for r in hp_u))
cx = sum(1 for r in prot if re.search(r'[:/]|_[A-Za-z]+_|complex', r['name'] or r['id']) and len(set(accs(r))) > 1)
print('UniProt species whose is/isVersionOf lists several accessions and whose name looks like a complex:', cx)
