#!/usr/bin/env python3
from pathlib import Path
import json, re, shlex, sys
base=Path(__file__).resolve().parent
cfg=Path(sys.argv[1] if len(sys.argv)>1 else '/boot/grub/grub.cfg').read_text()
entries={}
for line in cfg.splitlines():
 if not line.startswith(('menuentry ','submenu ')):continue
 tokens=shlex.split(line,comments=True)
 if len(tokens)<3:continue
 title=tokens[1]
 entry_id=tokens[-2] if tokens[-1]=='{' else ''
 if entry_id.startswith('gnulinux-simple-'):entries['linux']=entry_id
 elif entry_id.startswith('gnulinux-advanced-'):entries['advanced']=entry_id
 elif entry_id.startswith('osprober-efi-') and 'windows' in line:entries['windows']=entry_id
 elif entry_id=='uefi-firmware':entries['firmware']=entry_id
if set(entries)!= {'linux','windows','advanced','firmware'}:
 raise SystemExit(f'Expected Ubuntu, Windows, Advanced, Firmware; found {entries}')
for value in entries.values():
 if not re.fullmatch(r'[A-Za-z0-9_.-]+',value):raise SystemExit('Unexpected entry identifier')
(base/'entry-ids.json').write_text(json.dumps(entries,indent=2)+'\n')
body='''# This runs after Ubuntu's standard generators have populated all entries.
# It selects existing entry IDs; it does not duplicate kernels or Windows loaders.
if [ "${grub_platform}" = "efi" ]; then
'''
for name in ['linux','windows','advanced','firmware']:
 body+=f"  set glass_{name}_id='{entries[name]}'\n"
body+='''  if insmod $prefix/glass-menu/glass_menu.mod; then
    if glass_menu $prefix/glass-menu; then
      if [ "${glass_choice}" = "linux" ]; then
        set default="${glass_linux_id}"
        set timeout=0
      elif [ "${glass_choice}" = "windows" ]; then
        set default="${glass_windows_id}"
        set timeout=0
      elif [ "${glass_choice}" = "advanced" ]; then
        set default="${glass_advanced_id}"
        set timeout=0
      elif [ "${glass_choice}" = "firmware" ]; then
        set default="${glass_firmware_id}"
        set timeout=0
      else
        set timeout=-1
      fi
    else
      set timeout=-1
    fi
  else
    set timeout=-1
  fi
fi
'''
(base/'menu.cfg').write_text(body)
(base/'42_glass_menu').write_text('''#!/bin/sh
# Rebuild this custom module if a future GRUB update changes the tested ABI.
if sha256sum --quiet -c /boot/grub/glass-menu/host-modules.sha256 >/dev/null 2>&1; then
  cat /boot/grub/glass-menu/menu.cfg
else
  echo '# Glass menu disabled: tested GRUB modules changed or assets are absent.'
  echo 'Glass menu disabled after a GRUB change; the standard menu remains available.' >&2
fi
''')
(base/'99-glass-menu.cfg').write_text('''# Glass boot chooser. Existing OS menu generators remain enabled.
GRUB_TIMEOUT_STYLE=menu
GRUB_TIMEOUT=-1
GRUB_TERMINAL_OUTPUT=gfxterm
GRUB_GFXMODE=1920x1080,1600x900,1366x768,1280x720,1024x768,auto
''')
print('Prepared bindings:',entries)
