import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import approve

INSTALL = Path(__file__).resolve().with_name('install.py')


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)/"test user's home"
        self.root = self.home/'project'
        self.root.mkdir(parents=True)
        self.hooks=self.home/'.gemini/config/hooks.json'
        self.data=dict(conversationId='test', rootConversationId='test',
                       cwd=str(self.root),workspacePaths=[str(self.root)])
        self.old=approve.STATE
        approve.STATE=self.home/'state'
        self.addCleanup(setattr,approve,'STATE',self.old)

    def chat(self, msg, **extra):
        return approve.handle(dict(self.data,hookEventName='PreInvocation',lastUserInput=msg,**extra),100)

    def tool(self, command='pwd', now=101, tool=None, **extra):
        tool=tool or dict(name='run_command',args={'CommandLine':command})
        return approve.handle(dict(self.data,hookEventName='PreToolUse',toolCall=tool,**extra),now)

    def test_no_activation_by_context(self):
        for s in ('please /approve auto','/approve auto\nrun task','approve','/approve auto now','/approve auto; git push'):
            self.assertEqual(self.chat(s),{})
        self.assertEqual(self.chat('/approve auto',conversationId='child'),{})
        self.assertEqual(self.tool(lastUserInput='/approve auto'),{})

    def test_control(self):
        for cmd in ('/approve auto','approvle auto','/approle auto','approve auto'):
            self.assertEqual(self.chat(cmd)['terminationBehavior'],'terminate')
            self.assertEqual(self.tool(),approve.AUTO)
            self.assertIn('auto',str(self.chat('/approve status')))
            self.chat('approve manual')
            self.assertEqual(self.tool(),approve.ASK)
            self.chat('/approve reset')
            self.assertEqual(self.tool(),{})

    def test_separate_conversations(self):
        self.chat('/approve auto')
        self.assertEqual(self.tool(conversationId='other',rootConversationId='other'),{})
        self.assertEqual(self.tool(conversationId='child'),approve.ASK)
        self.assertEqual(self.tool(now=1900),approve.ASK)

    def test_workspace(self):
        self.chat('/approve auto',workspacePaths=[])
        self.assertEqual(self.tool(),approve.ASK)
        self.chat('/approve auto')
        self.assertEqual(self.tool(cwd='/tmp'),approve.ASK)
        self.assertEqual(self.tool(workspacePaths=[str(self.home)]),approve.ASK)
        self.assertEqual(self.tool(),approve.ASK)

    def test_command_restrictions(self):
        self.chat('/approve auto')
        for s in ['git status','team-task status','team-task debate "database review" --profile auto',
                  "team-task ask 'text with ; quoted' --writer claude"]:
            self.assertEqual(self.tool(s),approve.AUTO)
        for s in ['git push','git status; git reset','team-task apply abc','team-task build "app"',
                  'team-task ask "$(whoami)"','team-task debate "example" && whoami',
                  'team-task map "test"\nwhoami','sudo edit','curl https://example.net']:
            self.assertEqual(self.tool(s),approve.ASK)
        for key in ('IsDaemon','BypassSandbox'):
            self.assertEqual(self.tool(tool=dict(name='run_command',args={'CommandLine':'pwd',key:True})),approve.ASK)

    def test_files(self):
        self.chat('/approve auto')
        (self.root/'file.cs').write_text('example')
        (self.root/'link').symlink_to(self.home)
        for path in ('file.cs','new.dart','lib/demo.ts'):
            self.assertEqual(self.tool(tool=dict(name='edit_file',args={'Path':path})),approve.AUTO)
        for path in ('appsettings.json','.env','.git/a.py','link/foo.cs','/etc/passwd','../x.cs','secrets/a.py','AGENTS.md'):
            self.assertEqual(self.tool(tool=dict(name='write_file',args={'Path':path})),approve.ASK)
        self.assertEqual(self.tool(tool=dict(name='call_mcp_tool',args={})),approve.ASK)

    def setup_action(self,action,fail=False):
        r=subprocess.run(['/usr/bin/python3','-I','-B',str(INSTALL),action],env=dict(os.environ,HOME=str(self.home)),capture_output=True,text=True)
        self.assertEqual(r.returncode!=0,fail,r.stderr)

    def test_reserved_name(self):
        p=self.home/'.gemini/config/skills/approve/SKILL.md'
        p.parent.mkdir(parents=True)
        p.write_text('old')
        self.setup_action('install',True)
        self.assertEqual(p.read_text(),'old')
        self.assertFalse(self.hooks.exists())

    def test_actual_handlers(self):
        self.hooks.parent.mkdir(parents=True)
        other={'my-hook':{'enabled':False}}
        self.hooks.write_text(json.dumps(other))
        self.setup_action('install')
        self.setup_action('install')
        self.setup_action('status')
        cfg=json.loads(self.hooks.read_text())['ai-orchestrator-approve-v1']
        def send(event,**fields):
            cmd=cfg[event][0]
            if 'hooks' in cmd:
                cmd=cmd['hooks'][0]
            result=subprocess.run(['/bin/sh','-c',cmd['command']],input=json.dumps(dict(self.data,hookEventName=event,**fields)),
                       env=dict(os.environ,HOME=str(self.home)),text=True,capture_output=True,check=True)
            return json.loads(result.stdout)
        self.assertIn('[Approve]',str(send('PreInvocation',lastUserInput='/approve auto')))
        t=dict(name='run_command',args={'CommandLine':'pwd'})
        self.assertEqual(send('PreToolUse',toolCall=t),approve.AUTO)
        send('PreInvocation',lastUserInput='approve manual')
        self.assertEqual(send('PreToolUse',toolCall=t),approve.ASK)
        self.setup_action('remove')
        self.assertEqual(json.loads(self.hooks.read_text()),other)

if __name__=='__main__':
    unittest.main(verbosity=2)
