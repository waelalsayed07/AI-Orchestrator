"""Install or remove a standalone user hook. Does not change the running service."""
import argparse
import json
import os
from pathlib import Path
import shlex
import sys
import tempfile
import uuid

BASE = Path.home()
CFG = BASE/'.gemini/config'
HOOKS = CFG/'hooks.json'
TARGET = BASE/'.local/share/ai-orchestrator/approve-v1/approve.py'
SKILL = CFG/'skills/approve/SKILL.md'
SRC = Path(__file__).resolve().parent
KEY = 'ai-orchestrator-approve-v1'


def atomic(path, payload):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(payload)
    os.replace(f.name,path)


def definition():
    def handler(role):
        cmd = '/usr/bin/python3 -I -B '+shlex.quote(str(TARGET))+' '+role
        if role=='tool':
            cmd += """ || printf '%s\\n' '{"decision":"deny","reason":"Approve hook unavailable"}'"""
        return {'type':'command','command':cmd,'timeout':8}
    return {'PreInvocation':[handler('chat')],
            'PreToolUse':[{'matcher':'.*','hooks':[handler('tool')]}]}


def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:
            raise ValueError('Duplicate configuration keys')
        d[k]=v
    return d


def install(action):
    if os.geteuid()==0 or not Path('/usr/bin/python3').is_file():
        raise ValueError('Use a regular Linux user with /usr/bin/python3.')
    files = {TARGET:(SRC/'approve.py').read_bytes(), SKILL:(SRC/'SKILL.md').read_bytes()}
    for path in (HOOKS,*files):
        if path.is_symlink() or any(p.is_symlink() for p in path.parents if p!=BASE and BASE in p.parents):
            raise ValueError('Refusing a symlinked install path')
        if path.exists() and (not path.is_file() or path.stat().st_uid!=os.getuid()):
            raise ValueError('Unexpected install target')
    original=HOOKS.read_bytes() if HOOKS.exists() else None
    doc=json.loads(original,object_pairs_hook=unique) if original is not None else {}
    if not isinstance(doc,dict):
        raise ValueError('Expected native hooks.json object')
    present=KEY in doc
    owned=doc.get(KEY)==definition()
    matched=all(p.is_file() and p.read_bytes()==v for p,v in files.items())
    if action=='status':
        print(json.dumps({'configured':owned,'file_match':matched,'live_session_verified':False}))
        return 0 if owned and matched else 1
    if present and not owned:
        raise ValueError('An unrelated hook uses this name')
    if any(p.exists() and (not owned or p.read_bytes()!=v) for p,v in files.items()):
        raise ValueError('Existing files conflict. No changes made.')
    if action=='remove':
        if not owned:
            print('Already absent')
            return 0
        del doc[KEY]
    elif owned and matched:
        print('Already installed. Check approve status in a new chat.')
        return 0
    else:
        doc[KEY]=definition()
    if original is not None:
        backup=CFG/('hooks.before-approve-'+uuid.uuid4().hex+'.json')
        atomic(backup,original)
        print('Private backup:',backup)
    if (HOOKS.read_bytes() if HOOKS.exists() else None)!=original:
        raise ValueError('Hooks changed during installation. Retry when idle.')
    created=[]
    try:
        if action=='install':
            for path,body in files.items():
                if not path.exists():
                    atomic(path,body)
                    created.append(path)
        atomic(HOOKS,(json.dumps(doc,indent=2,ensure_ascii=False)+'\n').encode())
    except Exception:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    if action=='remove':
        for path in files:
            path.unlink(missing_ok=True)
        print('Removed. Reload Antigravity before reusing open sessions.')
    else:
        print('Configured. Start a new conversation and send approve status.')
    return 0


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['install','status','remove'])
    try:
        sys.exit(install(parser.parse_args().action))
    except (OSError,ValueError) as e:
        sys.exit(str(e))
