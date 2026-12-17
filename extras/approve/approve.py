"""Chat-only controls for native Antigravity hooks. Never run user input."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

HOME = Path.home()
STATE = HOME / '.local/state/ai-orchestrator/approve'
TTL = 1800
CONTROL = re.compile(r'/?(?:approve|approvle|approle)(?:[ \t]+(auto|manual|status|reset))?', re.ASCII | re.I)
SENSITIVE = re.compile(r'(^\.|^appsettings|^launchsettings|^secrets?$|credential|token|password|private.key|^id_(rsa|ed25519)|\.(pem|pfx|key|p12|kdbx)$)', re.I)
SOURCE = {'.md','.txt','.dart','.ts','.tsx','.js','.jsx','.cs','.css','.html','.scss','.py','.java','.kt','.swift','.go','.rs'}
NO_SHELL = {'pwd','git status','git status --short','git branch --show-current',
            'git rev-parse --show-toplevel','git rev-parse HEAD','git diff --stat'}
SAFE_TASK = re.compile(
    r'(?:--dry-run )?(?:ask|teach|map|debate) '
    r"""(?:'[^'\r\n]+'|"[^"\r\n`$\\]+")"""
    r'(?: (?:--dry-run|--profile (?:auto|legacy|premium|balanced|economy)|--writer (?:codex|claude)))*')
ASK = {'decision':'force_ask','reason':'Approve manual review'}
AUTO = {'decision':'auto_approve','reason':'Approve routine workspace operation'}


def reply(message):
    return {'terminationBehavior':'terminate',
            'injectSteps':[{'errorMessage':{'userMessage':'[Approve] '+message}}]}


def matches_task(line):
    for prefix in ['team-task ', '~/.local/bin/team-task ', str(HOME / '.local/bin/team-task')+' ']:
        if line.startswith(prefix):
            task = line[len(prefix):]
            return (task in {'status','usage','profiles','--version','doctor'}
                    or bool(SAFE_TASK.fullmatch(task)))
    return False


def routine(tool, root):
    args = tool.get('args')
    if not isinstance(args,dict):
        return False
    name = tool.get('name')
    if name == 'run_command':
        line = args.get('CommandLine')
        if (set(args) - {'CommandLine','WaitMsBeforeAsync','IsDaemon','BypassSandbox',
                         'NotificationTimeoutSeconds','toolSummary','Cwd'}
            or args.get('BypassSandbox',False) is not False
            or args.get('IsDaemon',False) is not False
            or args.get('Cwd',str(root)) != str(root) or not isinstance(line,str)):
            return False
        return line in NO_SHELL or matches_task(line)
    if name not in ('read_file','write_file','edit_file') or not args.get('Path'):
        return False
    path = Path(args['Path'])
    if not path.is_absolute():
        path = root / path
    if '..' in path.parts or not path.is_relative_to(root):
        return False
    rel = path.relative_to(root)
    if not rel.parts or any(SENSITIVE.search(part) for part in rel.parts):
        return False
    current = root
    for part in rel.parts:
        current /= part
        if current.is_symlink():
            return False
    if not path.resolve().is_relative_to(root):
        return False
    if path.exists() and (not path.is_file() or path.stat().st_nlink!=1):
        return False
    if name == 'read_file':
        return path.is_file()
    return (path.suffix.lower() in SOURCE and path.name.lower() not in
            {'agents.md','claude.md','gemini.md','skill.md','setup.py','conftest.py'}
            and not args.get('ArtifactMetadata'))


def private_dir():
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    info = STATE.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('Unsafe state directory')


def save(path, value):
    with tempfile.NamedTemporaryFile(mode='w', dir=STATE, delete=False) as f:
        json.dump(value,f)
    os.replace(f.name,path)


def handle(data, now):
    event = data.get('hookEventName')
    if event not in ('PreToolUse','PreInvocation'):
        return {}
    cid = data.get('conversationId')
    parent = data.get('rootConversationId') or cid
    control = None
    if event == 'PreInvocation' and cid == parent:
        message = str(data.get('lastUserInput','')).strip()
        if message.lower() not in ('approve','approvle','approle'):
            control = CONTROL.fullmatch(message)
    if event == 'PreInvocation' and not control:
        return {}
    if not isinstance(parent,str) or not parent or not cid:
        return reply('No conversation ID. No change.') if control else {}
    key = hashlib.sha256(parent.encode()).hexdigest()
    path = STATE / (key+'.json')
    if not control and not path.exists():
        return {}
    private_dir()
    with (STATE / '.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if path.is_symlink():
            raise ValueError('Invalid state')
        action = (control.group(1) or 'status').lower() if control else None
        if action == 'reset':
            path.unlink(missing_ok=True)
            return reply('default | رجعنا لإعدادات Antigravity الأصلية.')
        if action == 'manual':
            save(path,{'mode':'manual'})
            return reply('manual | الموافقة اليدوية مفعّلة للشات ده.')
        raw = data.get('workspacePaths')
        root = None
        if isinstance(raw,list) and len(raw)==1 and isinstance(raw[0],str):
            candidate = Path(raw[0])
            if (candidate.is_absolute() and candidate.is_dir() and candidate.resolve()==candidate
                and candidate not in (HOME, Path('/')) and candidate not in HOME.parents
                and not candidate.is_relative_to(HOME/'.gemini')
                and not candidate.is_relative_to(HOME/'.local')
                and not candidate.is_relative_to(HOME/'.config')):
                root = candidate
        if action == 'auto':
            if not root:
                save(path,{'mode':'manual'})
                return reply('manual | افتح فولدر مشروع واحد عشان تفعّل auto.')
            save(path,{'mode':'auto','root':str(root),'expires':now+TTL})
            return reply('auto | 30 دقيقة للشات ده. الأوامر غير المدرجة تحتاج موافقتك.')
        state = json.loads(path.read_text()) if path.exists() else {'mode':'default'}
        mode=state.get('mode')
        if mode=='auto' and (now>=state['expires'] or not root or str(root)!=state['root']):
            mode='manual'
            save(path,{'mode':'manual'})
        if control:
            if mode=='auto':
                return reply(f"auto | باقي {int(state['expires']-now)} ثانية للشات ده.")
            return reply('manual | موافقة يدوية.' if mode=='manual' else 'default | إعدادات Antigravity الأصلية.')
        if mode=='default':
            return {}
        tool=data.get('toolCall',{})
        if tool.get('name')=='ask_question':
            return {}
        if (mode=='auto' and cid==parent and data.get('cwd')==str(root)
            and routine(tool,root)):
            return AUTO
        return ASK


if __name__=='__main__':
    os.umask(0o077)
    try:
        event=json.load(sys.stdin)
        result=handle(event,int(time.time()))
    except Exception:
        result=({'decision':'deny','reason':'Approve could not check the approval state'}
                if sys.argv[1:]==['tool'] else reply('Check failed. No change confirmed.'))
    print(json.dumps(result,ensure_ascii=False))
