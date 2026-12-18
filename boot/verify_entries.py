#!/usr/bin/env python3
from pathlib import Path
import json, shlex, sys
base=Path(__file__).resolve().parent
expected=json.loads((base/'entry-ids.json').read_text())
seen={}
for line in Path(sys.argv[1] if len(sys.argv)>1 else '/boot/grub/grub.cfg').read_text().splitlines():
 if not line.startswith(('menuentry ','submenu ')):continue
 tokens=shlex.split(line,comments=True)
 if tokens and tokens[-1]=='{':seen[tokens[-2]]=tokens[0]
for name,entry_id in expected.items():
 if entry_id not in seen:raise SystemExit(f'Missing existing boot entry: {name} ({entry_id})')
 if name=='advanced' and seen[entry_id]!='submenu':raise SystemExit('Advanced options is not a submenu')
print('Verified all four existing entry IDs.')
