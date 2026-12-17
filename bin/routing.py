"""Local operator policy for team-task. No settings from the working tree."""
import json
import os
import re
from pathlib import Path

ACTIONS = ('debate', 'ask', 'teach', 'map', 'build', 'review')
PRESETS = ('economy', 'balanced', 'premium')
PROVIDERS = ('codex', 'claude')
LEVELS = {'codex': ('low', 'medium', 'high', 'xhigh', 'max', 'ultra', 'persistent'),
          'claude': ('low', 'medium', 'high', 'max')}
LIMITS = {'timeout': (10, 7200), 'context_bytes': (1500, 24000),
          'task_chars': (1, 16000)}
MODEL = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,119}')
RISK = re.compile(r'\b(erd|database|schema|architecture|architectural|security|auth\w*|'
                  r'payments?|billing|migration\w*|concurrency|encryption|clinical|'
                  r'permissions?|idempoten\w*|medical|refactor\w*|vaccin\w*)\b|'
                  r'معمار|هيكل[ةه]|قواعد البيانات|قاعدة البيانات|صلاحيات|أمان|الأمن|تشفير|تطعيم|ترحيل', re.I)


def preset(index):
    return dict(codex=dict(model='gpt-6.3-astra', effort=('low', 'high', 'xhigh')[index]),
                claude=dict(model=('claude-haiku-5-5', 'claude-sonnet-5-5', 'claude-opus-5-5')[index],
                            effort=('low', 'medium', 'high')[index]),
                timeout=(600, 900, 1800)[index], context_bytes=(2000, 4000, 8000)[index],
                task_chars=(4000, 8000, 16000)[index])


def template():
    return dict(default='auto', profiles={}, commands={})


def arguments(parser):
    parser.add_argument('--profile', choices=('auto', 'legacy', *PRESETS))
    parser.add_argument('--dry-run', action='store_true', help='show request policy without calling providers')
    parser.add_argument('--init', action='store_true', help='profiles only: create private checkout defaults')
    parser.add_argument('--timeout', type=int, help='seconds per provider call')
    for p in PROVIDERS:
        parser.add_argument('--'+p+'-model')
        parser.add_argument('--'+p+'-effort', choices=LEVELS[p])


def check_keys(obj, allowed):
    if not isinstance(obj, dict) or set(obj).difference(allowed):
        raise ValueError('Invalid settings object or unknown key. See PROFILES.md.')


def check_agent(agent, settings):
    check_keys(settings, ('model','effort'))
    value = settings.get('model', 'default')
    if not isinstance(value, str) or not MODEL.fullmatch(value):
        raise ValueError('Invalid model ID for '+agent)
    if 'effort' in settings and settings['effort'] not in LEVELS[agent]:
        raise ValueError('Invalid effort for '+agent)


def check_settings(obj, command=False):
    check_keys(obj, (*PROVIDERS, *LIMITS, *(['profile'] if command else [])))
    if 'profile' in obj and obj['profile'] not in ('auto', 'legacy', *PRESETS):
        raise ValueError('Invalid command profile')
    for p in PROVIDERS:
        check_agent(p, obj.get(p, {}))
    for key, (lo,hi) in LIMITS.items():
        if key in obj and (type(obj[key]) is not int or not lo <= obj[key] <= hi):
            raise ValueError(f'{key} must be an integer in {lo}..{hi}')


def merge(dst, src):
    for key, value in src.items():
        if isinstance(value, dict):
            merge(dst.setdefault(key, {}), value)
        else:
            dst[key] = value
    return dst


def config(db, init=False):
    local = db/'profiles.json'
    if init:
        if local.is_symlink() or local.exists():
            raise ValueError('Checkout profile already exists. No overwrite.')
        with local.open('x', encoding='utf-8') as f:
            json.dump(template(), f, indent=2)
            f.write('\n')
    result = dict(default='legacy', profiles={}, commands={})
    paths = []
    for path in (Path.home()/'.config/ai-orchestrator/profiles.json', local):
        if path.is_symlink():
            raise ValueError('Refusing a symlinked profile')
        if not path.exists():
            continue
        if not path.is_file() or path.stat().st_size > 65536:
            raise ValueError('Expected a small regular JSON settings file')
        doc = json.loads(path.read_text(encoding='utf-8'))
        check_keys(doc, ('default','profiles','commands'))
        if doc.get('default','auto') not in ('auto','legacy',*PRESETS):
            raise ValueError('Invalid default profile')
        for group, allowed in [('profiles', PRESETS), ('commands', ACTIONS)]:
            entries = doc.get(group,{})
            check_keys(entries, allowed)
            for row in entries.values():
                check_settings(row, command=group=='commands')
        merge(result, doc)
        paths.append(str(path))
    return result, paths


def select(action, task, scope):
    if action=='debate' or RISK.search(task+' '+' '.join(scope)):
        return 'premium', 'design or sensitive subject'
    if action in ('build','review','map') or len(task)>500:
        return 'balanced', 'implementation, review, mapping or long request'
    return 'economy', 'short question or teaching'


def plan(a, db, task, scope):
    cfg, paths = config(db)
    command = cfg['commands'].get(a.action,{})
    choice = a.profile or command.get('profile',cfg['default'])
    name, reason = select(a.action, task, scope) if choice=='auto' else (choice, 'explicit or configured')
    if name=='legacy':
        settings=dict(codex={}, claude={}, timeout=600, context_bytes=1500, task_chars=2599)
        if any(getattr(a, p+'_'+k) for p in PROVIDERS for k in ('model','effort')):
            raise ValueError('Choose --profile auto or a named profile for agent overrides')
    else:
        settings=merge(preset(PRESETS.index(name)),cfg['profiles'].get(name,{}))
        # Explicit CLI profiles replace command defaults including model overrides.
        if not a.profile:
            merge(settings,{k:v for k,v in command.items() if k!='profile'})
        for agent in PROVIDERS:
            for key in ('model','effort'):
                value=getattr(a,agent+'_'+key)
                if value is not None:
                    settings[agent][key]=value
    if a.timeout is not None:
        settings['timeout']=a.timeout
    check_settings(settings)
    if not task or (len(task)>settings['task_chars'] and a.action!='review'):
        raise ValueError(f"Provide a task of 1 to {settings['task_chars']} characters")
    calls=[(a.writer,'ask')]
    if a.action=='debate':
        calls=[('codex','ask'),('claude','ask')]
    elif a.action=='review':
        calls=[(a.writer,'review')]
        if a.mode=='learning':
            calls.append((a.writer,'teach'))
    elif a.action=='build':
        other='claude' if a.writer=='codex' else 'codex'
        calls=[(a.writer,'build')]
        if a.mode!='economy':
            calls.append((other,'review'))
        if a.mode=='learning':
            calls.append((other,'teach'))
    limits={k:settings[k] for k in LIMITS}
    requests=[]
    for provider,role in calls:
        req=dict(provider=provider,role=role,**settings[provider])
        if name!='legacy' and provider=='claude':
            tier=('quick','general','build')[PRESETS.index(name)]
            req['tier']=tier
            caps=[('0.30','0.50','1.50')[PRESETS.index(name)]]
            for key in ('CLAUDE_'+tier.upper()+'_BUDGET','CLAUDE_MAX_BUDGET_USD'):
                if os.getenv(key):
                    caps.append(os.environ[key])
            if any(not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',c) or not 0<float(c)<=100000 for c in caps):
                raise ValueError('Invalid Claude budget')
            req['cap_usd']=min(caps,key=float)
        requests.append(req)
    return dict(selection=choice,profile=name,reason=reason,action=a.action,
                sources=paths,requests=requests,**limits)
