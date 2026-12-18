#!/usr/bin/python3
"""Optional broken-arrow preset. Never enable it on a healthy keyboard by default."""
from pathlib import Path
import argparse,json
from manage import Paths,Settings,Transaction
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--device',required=True,help='Exact device name shown by input-remapper')
parser.add_argument('--autoload',action='store_true',help='Enable this preset on future input-remapper autoloads')
args=parser.parse_args()
if args.device in {'.','..'} or '/' in args.device or '\\' in args.device:raise SystemExit('Expected an input-remapper device name, not a path.')
paths=Paths.current();tx=Transaction(paths,Settings(paths));base=Path(__file__).resolve().parents[1]
try:
    target=paths.config/'input-remapper/presets'/args.device/'broken-arrows.json'
    tx.write(target,(base/'config/broken-arrows.json').read_bytes())
    if args.autoload:
        config=paths.config/'input-remapper/config.json'
        data=json.loads(config.read_text()) if config.exists() else {'version':'1.4.0','autoload':{}}
        data.setdefault('autoload',{})[args.device]='broken-arrows'
        tx.write(config,json.dumps(data,indent=2)+'\n')
    print('Preset installed. Select/test it in input-remapper for this device.')
    print('Backup:',tx.finish())
except Exception:
    from manage import restore
    restore(tx.folder,tx.settings,force=True)
    raise
