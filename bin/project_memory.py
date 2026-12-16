"""Per-checkout source hints and explicit decisions. No model calls or source execution."""
import json
import os
import re
import uuid
from pathlib import Path

ACTIONS = ('index', 'context', 'remember', 'memory', 'retire', 'bind')
MAX_FILE = 512 * 1024
EXTENSIONS = {'.cs', '.csproj', '.sln', '.slnx', '.py', '.ts', '.tsx', '.js', '.jsx',
              '.go', '.java', '.rs', '.fs', '.vb', '.md', '.sql'}
SYMBOL = re.compile(r'\b(?:class|struct|record|interface|enum|def|func|function|namespace)\s+([\w.]+)|'
                    r'^\s*(?:public|internal|protected|private)\s+[^();{}=\n]{1,140}?\s+(\w+)\s*\(')
REF = re.compile(r'<(?:PackageReference|ProjectReference)\s+Include="([\w./\\-]+)"')
SKIP = {'obj','bin','dist','build','vendor','packages','__pycache__','testresults','.vs','.idea'}
# Keep the command line and Claude bridge spec small. This is a byte budget, not a token estimate.
BUDGET = 1500


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))


def load(path, default):
    if path.is_symlink():
        raise ValueError('Unexpected symlink in project memory')
    return json.loads(path.read_text()) if path.exists() else default


def hints(path):
    result = []
    with path.open('rb') as f:
        data = f.read(MAX_FILE + 1)
    if len(data) > MAX_FILE or b'\0' in data or path.suffix.lower() == '.md':
        return result
    regex = REF if path.suffix.lower() == '.csproj' else SYMBOL
    for line_no, line in enumerate(data.decode('utf-8', 'replace').splitlines(), 1):
        for m in regex.finditer(line[:2048]):
            result.append([m[m.lastindex][:100], line_no])
            if len(result) >= 128:
                return result
    return result


def refresh(root, db, head, git, blocked, write):
    target = db/'index.json'
    cache = load(target, {})
    old = cache.get('files', {}) if cache.get('schema') == 1 else {}
    files = {}
    scanned = 0
    for record in git(root,'ls-tree','-rz',head).split(b'\0'):
        if not record:
            continue
        meta, raw = record.split(b'\t', 1)
        mode, kind, blob = meta.decode().split()
        name = os.fsdecode(raw)
        p = Path(name)
        if (mode not in ('100644','100755') or blocked(name) or not name.isprintable()
                or p.suffix.lower() not in EXTENSIONS or SKIP.intersection(x.lower() for x in p.parts)
                or re.search(r'(?i)(?:secret|credential|password|token|private[_.-]?key)',p.name)):
            continue
        src = root/p
        if not src.is_file() or src.is_symlink() or src.resolve() != src:
            continue
        if old.get(name,{}).get('blob') == blob:
            files[name] = old[name]
        else:
            files[name] = {'blob':blob, 'symbols':hints(src)}
            scanned += 1
    stats = dict(head=head, indexed=len(files), refreshed=scanned, reused=len(files)-scanned,
                 removed=len(old.keys()-files.keys()))
    if git(root,'rev-parse','HEAD').decode().strip()!=head or git(root,'status','--porcelain','-uall'):
        raise ValueError('Checkout changed during indexing. Retry from a clean tree.')
    if cache.get('head') != head or old != files:
        write(target, dict(schema=1, head=head, files=files))
    return files, stats


def classify(row, files):
    if row.get('retired'):
        return 'RETIRED'
    if any(files.get(name,{}).get('blob') != blob for name,blob in row['sources'].items()):
        return 'STALE'
    return 'ACTIVE'


def terms(text):
    return {w for w in re.findall(r'[^\W_]+',text.casefold()) if len(w)>1} - {'cs','py','md','ts','js','use','and','the','for','in','this','with','في','من','على'}


def identifiers(text):
    return set(re.findall(r'\w+', text.casefold()))


def validate_symbol(symbol,sources,files):
    if len(sources)!=1 or not any(x[0]==symbol for x in files[next(iter(sources))]['symbols']):
        raise ValueError('Use one indexed file and an exact symbol from that file.')


def choose(files, rows, query, scope, limit):
    words = terms(query)
    ids = identifiers(query)
    selected = set(scope)
    decisions = []
    # Keep file-wide policies. A method-specific rule needs a match when
    # another symbol from that file is explicitly requested.
    for row in reversed(rows):
        if classify(row, files) != 'ACTIVE':
            continue
        sources = set(row['sources'])
        bound = row.get('symbol')
        named = {x[0].casefold() for s in sources for x in files[s]['symbols']
                 if x[0].casefold() in ids and x[0].casefold()!=Path(s).stem.casefold()}
        hit = bool(bound and bound.casefold() in ids)
        if bound and named and not hit:
            continue
        score = 100*bool(selected & sources) + len(words & terms(row['text']+' '+' '.join(sources)))
        score += 5*bool(named) + 200*hit
        if score:
            entry=dict(id=row['id'],text=row['text'],files=sorted(sources))
            if bound:
                entry['symbol']=bound
            decisions.append((score,entry))
    context = {'decisions':[], 'files':[]}
    for _, decision in sorted(decisions, key=lambda x:-x[0]):
        context['decisions'].append(decision)
        if len(dump(context).encode()) > limit:
            context['decisions'].pop()
    # Reserve room for paths before filling symbol lists. A matched decision
    # is evidence for its own source path even if the query omits the filename.
    relevant = {name for d in context['decisions'] for name in d['files']}
    candidates = []
    for name,info in files.items():
        matches = sorted(info['symbols'], key=lambda x: (x[0].casefold() not in ids,-len(terms(x[0]) & words)))
        score = 100*(name in selected) + 30*(name in relevant) + 5*len(terms(name)&words)
        score += 15*any(x[0].casefold() in ids for x in matches)
        score += min(10,sum(1 for x in matches if terms(x[0]) & words))
        if name == 'AGENTS.md' or name.endswith('.csproj'):
            score += 1
        if score:
            candidates.append((-score,name,matches))
    slots=[]
    for _,name,matches in sorted(candidates)[:10]:
        entry={'path':name,'symbols':[]}
        context['files'].append(entry)
        if len(dump(context).encode()) > limit:
            context['files'].pop()
            continue
        slots.append((entry,matches))
    for entry,matches in slots:
        for symbol in matches[:6]:
            entry['symbols'].append(symbol)
            if len(dump(context).encode()) > limit:
                entry['symbols'].pop()
                break
    included = {d['id'] for d in context['decisions']}
    return context, [d['id'] for _,d in decisions if d['id'] not in included]


def prepare(a,root,db,head,git,blocked,write,query,scope,limit=BUDGET):
    files,stats=refresh(root,db,head,git,blocked,write)
    path=db/'decisions.json'
    rows=load(path,[])
    if a.action=='index':
        print(dump(stats))
    elif a.action=='remember':
        text=' '.join(a.task.split())
        if not (text and len(text.encode())<=800 and scope and all(x in files for x in scope)):
            raise ValueError('Give a decision up to 800 UTF-8 bytes and --scope with indexed file paths.')
        sources={name:files[name]['blob'] for name in scope}
        if a.symbol is not None:
            validate_symbol(a.symbol,sources,files)
        if any(row.get('symbol')==a.symbol and row['text']==text and row['sources']==sources and not row.get('retired') for row in rows):
            raise ValueError('Decision already recorded')
        row=dict(id=uuid.uuid4().hex[:12],text=text,sources=sources,base=head)
        if a.symbol:
            row['symbol']=a.symbol
        if len(dump(dict(id=row['id'],text=text,files=sorted(sources))).encode())>1100:
            raise ValueError('Decision scope too large. Use fewer files.')
        write(path,rows+[row])
        print('ACTIVE',row['id'],text)
    elif a.action=='bind':
        row=next((r for r in rows if r['id']==a.task),None)
        if not row or classify(row,files)!='ACTIVE':
            raise ValueError('An ACTIVE decision ID is required')
        if a.symbol is None or scope:
            raise ValueError('Use bind ID --symbol NAME. Original scope is retained.')
        validate_symbol(a.symbol,row['sources'],files)
        row['symbol']=a.symbol
        write(path,rows)
        print('BOUND',row['id'],a.symbol)
    elif a.action=='retire':
        row=next((r for r in rows if r['id']==a.task),None)
        if not row:
            raise ValueError('Unknown decision ID')
        row['retired']=True
        write(path,rows)
        print('RETIRED',a.task)
    elif a.action=='memory':
        print(dump([dict(r,status=classify(r,files)) for r in rows]))
    else:
        selected,omitted=choose(files,rows,query,scope,limit)
        result=dict(index=stats,context=selected,bytes=len(dump(selected).encode()),
                    budget=limit,omitted=omitted,stale=[r['id'] for r in rows if classify(r,files)=='STALE'])
        if a.action=='context':
            print(dump(result))
        return result
