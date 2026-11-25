#!/usr/bin/env python3
"""Single fixture check across executable Python, TypeScript, and JS handlers."""
from __future__ import annotations
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
fixture = json.loads((ROOT / 'contracts/fixtures/hello_world.json').read_text())
name = fixture['request']['data']['name']
expected = fixture['result']

# Pure command module intentionally does not require NodeJobs to be installed.
sys.path.insert(0, str(ROOT / 'python/src'))
from fragmint.server.commands import hello_world
assert hello_world(name) == expected, 'Python command behavior drift'
print('Python: conformance PASS')

for label, path in [('TypeScript', './typescript/dist/server/commands.js'),
                    ('vanilla JavaScript', './javascript/src/server/commands.js')]:
    program = f"import {{helloWorld}} from {json.dumps(path)}; console.log(JSON.stringify(helloWorld({{name: {json.dumps(name)}}})));"
    result = subprocess.run(['node', '--input-type=module', '-e', program],
                            cwd=ROOT, check=True, capture_output=True, text=True)
    actual = json.loads(result.stdout.strip())
    assert actual == expected, f'{label}: result drift {actual!r}'
    print(f'{label}: conformance PASS')
