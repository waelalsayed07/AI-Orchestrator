#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for script in *.sh tests/*.sh bridge/*.sh; do bash -n "$script"; done
python3 - <<'PY'
import json, pathlib, re
P=pathlib.Path
compile(P('bin/team-task').read_text(),'team-task','exec')
manifest=json.loads(P('plugin/plugin.json').read_text())
skills={p.parent.name:p.read_text() for p in P('plugin/skills').glob('*/SKILL.md')}
assert len(skills)==12 and manifest['name']=='ai-orchestrator'
for name,body in skills.items():
    assert body.startswith('---\nname: '+name+'\ndescription: ') and '/'+name in P('README.md').read_text()
for prompt in manifest['suggestedPrompts']:
    assert prompt.split()[0][1:] in skills
for schema in P('bridge').glob('*.json'): json.loads(schema.read_text())
print('PASS manifest and 12 skill descriptors')
PY
bash setup.sh --test
bash tests/install-test.sh
bash tests/runner.sh
bash tests/memory.sh

python3 -B extras/approve/test_approve.py
