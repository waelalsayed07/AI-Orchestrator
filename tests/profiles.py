"""Exercise real CLI parsing and the shell bridge without live providers."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

TEAM = Path(__file__).resolve().parents[1]/'bin/team-task'
FAKE = r'''#!/usr/bin/env python3
import os, sys, json, pathlib
tool=pathlib.Path(sys.argv[0]).name
args=sys.argv[1:]
def arg(key):
    return args[args.index(key)+1] if key in args else None
with open(os.environ['TRACE'],'a') as log:
    print(json.dumps([tool,args]),file=log)
if tool=='codex':
    sys.stdin.read()
    if os.getenv('MODEL_EVENT'):
        print(json.dumps(dict(type='turn.started', model='actual-model',reasoning_effort='high')))
    if 'workspace-write' in args:
        pathlib.Path('value.py').write_text('answer=42\n')
    print(json.dumps(dict(type='item.completed',item=dict(type='agent_message',text='APPROVE'))))
    print(json.dumps(dict(type='turn.completed',usage=dict(input_tokens=11))))
else:
    if args[1].startswith('TASK:'):
        pathlib.Path('value.py').write_text('answer=42\n')
        result=dict(status='done',summary='ok',files_changed=['value.py'],verify=[],test_plan=[],blockers=[])
    elif args[1].startswith('REVIEW'):
        result=dict(verdict='approve',summary='ok',findings=[])
    else:
        result=dict(answer='Design. '*15, references=[], confidence='medium')
    print(json.dumps(dict(type='system',subtype='init',model='init-model')))
    print(json.dumps(dict(type='result',structured_output=result,session_id='mock',total_cost_usd=0.12,
        num_turns=1, usage=dict(output_tokens=12), modelUsage={'actual-claude':{}},is_error=False)))
'''


class Profiles(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base=Path(temp.name)
        self.repo=base/'project'
        self.repo.mkdir()
        self.log=base/'log'
        for name in ('claude','codex'):
            p=base/name
            p.write_text(FAKE)
            p.chmod(0o700)
        self.env=dict(PATH=str(base)+':'+os.environ['PATH'],HOME=str(base),TRACE=str(self.log),
                      CLAUDE_BIN=str(base/'claude'),LANG='C.UTF-8')
        self.db=self.repo/'.git/alsayed'
        self.local=self.db/'profiles.json'
        self.user=base/'.config/ai-orchestrator/profiles.json'
        (self.repo/'value.py').write_text('answer=0\n')
        (self.repo/'test_value.py').write_text('import unittest, value\nclass T(unittest.TestCase):\n def test_value(self): self.assertEqual(value.answer,42)\n')
        for args in [['init','-q'],['add','.'],['-c','user.name=test','-c','user.email=t@localhost','commit','-qm','seed']]:
            subprocess.run(['git',*args],cwd=self.repo,env=self.env,check=True)

    def cli(self,*args,fail=False):
        out=subprocess.run([TEAM,*args],cwd=self.repo,env=self.env,capture_output=True,text=True)
        self.assertEqual(out.returncode!=0,fail,out.stdout+out.stderr)
        return out.stdout

    def preview(self,*args):
        return json.loads(self.cli(*args,'--dry-run'))

    def calls(self):
        return [json.loads(line)[1] for line in self.log.read_text().splitlines()]

    def test_auto_no_writes(self):
        for command,text,expected in [('debate','question','premium'),('map','features','balanced'),
            ('ask','اشرح قاعدة البيانات','premium'),('ask','typo','economy'),('teach','Auth flow','premium')]:
            self.assertEqual(self.preview(command,'--profile','auto',text)['profile'],expected)
        self.assertFalse(self.db.exists())
        self.assertFalse(self.log.exists())

    def test_legacy_and_init(self):
        self.assertEqual(self.preview('debate','x')['profile'],'legacy')
        self.cli('profiles','--init')
        self.cli('profiles','--init',fail=True)
        self.assertEqual(self.preview('debate','x')['profile'],'premium')
        self.assertEqual(self.preview('debate','x','--profile','legacy')['profile'],'legacy')

    def test_precedence(self):
        self.user.parent.mkdir(parents=True)
        self.user.write_text(json.dumps(dict(default='balanced',profiles={'premium':{'timeout':901}})))
        self.db.mkdir()
        self.local.write_text(json.dumps(dict(commands={'debate':{'profile':'premium','claude':{'effort':'medium'}}})))
        r=self.preview('debate','x')
        self.assertEqual((r['timeout'],r['requests'][1]['effort']),(901,'medium'))
        r=self.preview('debate','x','--profile','economy','--codex-model','my-model','--timeout','42')
        self.assertEqual((r['requests'][0]['model'],r['requests'][1]['effort'],r['timeout']),('my-model','low',42))

    def test_invalid(self):
        self.db.mkdir()
        for bad in ['{','{"default":"typo"}','{"commands":{"ask":{"run":"sh"}}}','{"profiles":{"balanced":{"timeout":false}}}']:
            self.local.write_text(bad)
            self.cli('ask','x',fail=True)
        self.local.unlink()
        self.local.symlink_to(self.user)
        self.cli('debate','x',fail=True)
        self.local.unlink()
        self.cli('ask','x','--profile','auto','--codex-model','x;echo',fail=True)
        self.cli('apply','abc','--dry-run',fail=True)
        self.cli('ask','x','--timeout','0',fail=True)
        self.assertFalse(self.log.exists())

    def test_actual_and_missing(self):
        self.cli('debate','design ERD','--profile','auto')
        codex,claude=self.calls()
        self.assertIn('gpt-6.3-astra',codex)
        self.assertIn('model_reasoning_effort="xhigh"',codex)
        self.assertIn('read-only',codex)
        self.assertIn('claude-opus-5-5',claude)
        self.assertIn('high',claude)
        self.assertIn('Read,Glob,Grep,Bash',claude)
        self.assertIn('1.50',claude)
        self.assertTrue(any(s.endswith('/debate.md') for s in claude))
        self.assertNotIn('8 sentences',' '.join(claude))
        run=next(self.db.glob('*/state.json'))
        data=json.loads(run.read_text())['calls']
        self.assertEqual(data[0]['observed_models'],[])
        self.assertIsNone(data[0]['observed_effort'])
        self.assertEqual(data[1]['observed_models'],['actual-claude'])
        self.assertEqual(data[1]['init_model'],'init-model')
        self.assertEqual(data[1]['usage']['output_tokens'],12)
        self.assertEqual(data[1]['reported_usd'],0.12)
        self.assertEqual((run.parent/'claude-ask.md').read_text().count('Design.'),15)

    def test_explicit_and_caps(self):
        self.env.update(MODEL_EVENT='1',CLAUDE_MAX_BUDGET_USD='0.15')
        self.cli('debate','x','--profile','premium','--claude-model','sonnet','--claude-effort','medium')
        _,cl=self.calls()
        self.assertIn('sonnet',cl)
        self.assertIn('medium',cl)
        self.assertIn('0.15',cl)
        data=json.loads(next(self.db.glob('*/state.json')).read_text())['calls']
        self.assertEqual(data[0]['observed_models'],['actual-model'])
        self.assertEqual(data[0]['observed_effort'],'high')

    def test_build_approvals(self):
        for writer in ('claude','codex'):
            self.cli('build','add test','--scope','value.py','--test','python',
                     '--profile','economy','--writer',writer)
            first,second=self.calls()[-2:]
            self.assertIn('low',first if writer=='claude' else second)
            self.assertNotIn('--fallback-model',first)
            self.assertEqual((self.repo/'value.py').read_text(),'answer=0\n')
        for run in self.db.glob('*/state.json'):
            self.assertEqual(json.loads(run.read_text())['status'],'REVIEWED')

    def test_task_size_and_budget(self):
        self.cli('ask','a'*2600,fail=True)
        self.cli('debate','a'*16001,'--profile','premium',fail=True)
        self.cli('ask','a'*3000,'--profile','balanced','--dry-run')
        self.env['CLAUDE_AUTO_MAX']='general'
        self.cli('build','sensitive','--writer','claude','--profile','premium',
                 '--scope','value.py','--test','python',fail=True)
        self.assertFalse(self.log.exists())

    def test_mode_independent(self):
        plan=self.preview('build','x','--scope','value.py','--test','python','--profile','premium','--mode','economy')
        self.assertEqual(len(plan['requests']),1)
        self.assertEqual(plan['requests'][0]['effort'],'xhigh')

if __name__=='__main__':
    unittest.main(verbosity=2)
