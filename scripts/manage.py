#!/usr/bin/python3
"""Install/restore the desktop profile without copying private user data."""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import uuid
from gi.repository import Gio, GLib

ROOT = Path(__file__).resolve().parents[1]
MARKER = 'LINUX GLASS DESKTOP'

@dataclass
class Paths:
    home: Path
    config: Path
    data: Path
    state: Path

    @classmethod
    def current(cls):
        home = Path.home()
        return cls(home, Path(os.environ.get('XDG_CONFIG_HOME', home/'.config')),
                   Path(os.environ.get('XDG_DATA_HOME', home/'.local/share')),
                   Path(os.environ.get('XDG_STATE_HOME', home/'.local/state'))/'linux-glass-desktop')

    @classmethod
    def isolated(cls, home):
        return cls(home, home/'.config', home/'.local/share', home/'.local/state/linux-glass-desktop')

def remove(path):
    if path.is_symlink() or path.is_file(): path.unlink()
    elif path.is_dir(): shutil.rmtree(path)

def fingerprint(path):
    if path.is_symlink(): return 'link:'+os.readlink(path)
    if path.is_file(): return hashlib.sha256(path.read_bytes()).hexdigest()
    if path.is_dir():
        rows = [str(p.relative_to(path))+':'+fingerprint(p) for p in sorted(path.rglob('*')) if p.is_file() or p.is_symlink()]
        return hashlib.sha256('\n'.join(rows).encode()).hexdigest()
    return None

def render(text, paths):
    return text.replace('@HOME@', str(paths.home)).replace('@CONFIG@', str(paths.config)).replace('@DATA@', str(paths.data))

def merge_css(previous, added):
    start, end = f'/* BEGIN {MARKER} */', f'/* END {MARKER} */'
    previous = re.sub(re.escape(start)+'.*?'+re.escape(end), '', previous, flags=re.S)
    return previous.rstrip()+'\n\n'+start+'\n'+added.rstrip()+'\n'+end+'\n'

class Settings:
    def __init__(self, paths): self.paths, self.objects = paths, {}

    def object(self, schema_id, path=None):
        identity = (schema_id, path)
        if identity in self.objects: return self.objects[identity]
        source = Gio.SettingsSchemaSource.get_default()
        for directory in sorted((self.paths.data/'gnome-shell/extensions').glob('*/schemas')):
            if (directory/'gschemas.compiled').exists():
                source = Gio.SettingsSchemaSource.new_from_directory(str(directory), source, False)
        schema = source.lookup(schema_id, True)
        if schema is None: return None
        obj = Gio.Settings.new_full(schema, None, path)
        self.objects[identity] = obj
        return obj

    def has(self, schema, key, path=None):
        obj = self.object(schema, path)
        return obj is not None and key in obj.props.settings_schema.list_keys()

    def user(self, schema, key, path=None):
        value = self.object(schema, path).get_user_value(key)
        return None if value is None else value.print_(False)

    def value(self, schema, key, path=None):
        return self.object(schema, path).get_value(key).unpack()

    def set(self, schema, key, value, path=None):
        obj = self.object(schema, path)
        if value is None: obj.reset(key)
        elif not obj.set_value(key, GLib.Variant.parse(obj.get_value(key).get_type(), value, None, None)):
            raise RuntimeError(f'Cannot set {schema}.{key}')

    def sync(self): Gio.Settings.sync()

class Transaction:
    def __init__(self, paths, settings):
        self.paths, self.settings = paths, settings
        self.folder = paths.state/'backups'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        self.folder.mkdir(parents=True, mode=0o700)
        self.manifest = {'version':1, 'files':[], 'settings':[]}
        self.seen_files, self.seen_settings = set(), set()
        self.save()

    def save(self):
        path = self.folder/'manifest.json'
        path.write_text(json.dumps(self.manifest, indent=2)+'\n')
        path.chmod(0o600)

    def file(self, path):
        path = Path(path)
        if str(path) in self.seen_files: return
        self.seen_files.add(str(path))
        stored = f'files/{len(self.manifest["files"])}'
        dest = self.folder/stored
        before = fingerprint(path)
        if before is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if path.is_symlink(): dest.symlink_to(os.readlink(path))
            elif path.is_dir(): shutil.copytree(path, dest, symlinks=True)
            else: shutil.copy2(path, dest)
        self.manifest['files'].append({'path':str(path), 'backup':stored, 'before':before, 'installed':None})
        self.save()

    def write(self, path, data, mode=0o644):
        path=Path(path); self.file(path); path.parent.mkdir(parents=True, exist_ok=True)
        # Replacing a managed symlink must not overwrite its target.
        if path.is_symlink(): path.unlink()
        path.write_bytes(data if isinstance(data, bytes) else data.encode()); path.chmod(mode)

    def directory(self, source, target):
        self.file(target); remove(target)
        shutil.copytree(source, target, ignore=shutil.ignore_patterns('__pycache__','*.pyc','gschemas.compiled'))
        for path in target.rglob('*'):
            if path.is_file() and path.suffix in {'.css','.js','.py','.sh','.bash','.desktop'}:
                path.write_text(render(path.read_text(), self.paths))
        schemas = target/'schemas'
        if schemas.exists(): subprocess.run(['glib-compile-schemas','--strict',str(schemas)], check=True)

    def setting(self, schema, key, value, path=None):
        if not self.settings.has(schema, key, path):
            print(f'Skipped unavailable setting: {schema}.{key}')
            return
        identity=(schema,key,path)
        if identity not in self.seen_settings:
            self.seen_settings.add(identity)
            self.manifest['settings'].append({'schema':schema,'key':key,'path':path,'before':self.settings.user(schema,key,path),'installed':value})
            self.save()
        else:
            row=next(r for r in self.manifest['settings'] if (r['schema'],r['key'],r['path'])==identity)
            row['installed']=value;self.save()
        self.settings.set(schema,key,value,path)

    def finish(self):
        self.settings.sync()
        for row in self.manifest['files']: row['installed']=fingerprint(Path(row['path']))
        self.manifest['complete']=True
        self.save()
        return self.folder


def restore(folder, settings, force=False):
    folder=Path(folder); manifest=json.loads((folder/'manifest.json').read_text())
    if not force:
        changed=[r['path'] for r in manifest['files'] if r['installed'] is not None and fingerprint(Path(r['path']))!=r['installed']]
        changed += [r['schema']+'.'+r['key'] for r in manifest['settings'] if settings.has(r['schema'],r['key'],r['path']) and settings.user(r['schema'],r['key'],r['path'])!=r['installed']]
        if changed: raise RuntimeError('Changed since installation; inspect before using --force: '+', '.join(changed))
    for row in reversed(manifest['settings']):
        if settings.has(row['schema'],row['key'],row['path']): settings.set(row['schema'],row['key'],row['before'],row['path'])
    settings.sync()
    for row in reversed(manifest['files']):
        target=Path(row['path']);remove(target)
        stored=folder/row['backup']
        if row['before'] is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            if stored.is_symlink(): target.symlink_to(os.readlink(stored))
            elif stored.is_dir(): shutil.copytree(stored,target,symlinks=True)
            else: shutil.copy2(stored,target)
    print('Restored:',folder)


def variant(value):
    if isinstance(value,list): return GLib.Variant('as',value).print_(False)
    return GLib.Variant('s',value).print_(False)


def desktop_entry(app, name='Glass Terminal'):
    quoted='"'+str(app).replace('\\','\\\\').replace('"','\\"')+'"'
    return f'''[Desktop Entry]
Type=Application
Name={name}
Comment=Transparent terminal with a compact session bar
Exec=/usr/bin/python3 {quoted}
Icon=utilities-terminal
Terminal=false
Categories=System;TerminalEmulator;
StartupWMClass=GlassTerminal
'''


def install(paths, settings, terminal_only=False, wallpaper=False):
    tx=Transaction(paths,settings)
    try:
        app=paths.config/'gtk-3.0/glass-terminal/app'
        for source in (ROOT/'terminal/app').iterdir():
            if source.is_file(): tx.write(app/source.name,render(source.read_text(),paths))
        for name in ['prompt.bash','bashrc']:
            tx.write(app.parent/name,render((ROOT/'terminal'/name).read_text(),paths))
        gtk=paths.config/'gtk-3.0'
        for source in (ROOT/'gtk').glob('*.svg'): tx.write(gtk/source.name,source.read_bytes())
        previous=(gtk/'gtk.css').read_text() if (gtk/'gtk.css').exists() else ''
        tx.write(gtk/'gtk.css',merge_css(previous,render((ROOT/'gtk/gtk.css').read_text(),paths)))
        applications=paths.data/'applications'
        tx.write(applications/'glass-terminal.desktop',desktop_entry(app/'glass-terminal.py'))
        tx.write(applications/'org.gnome.Terminal.desktop',desktop_entry(app/'glass-terminal.py','Terminal (Glass)'))
        tx.write(applications/'gnome-terminal-original.desktop','[Desktop Entry]\nType=Application\nName=GNOME Terminal (Original)\nExec=/usr/bin/gnome-terminal\nIcon=utilities-terminal\nTerminal=false\nCategories=System;TerminalEmulator;\n')
        schema='org.gnome.settings-daemon.plugins.media-keys'
        binding='/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/linux-glass-terminal/'
        if settings.has(schema,'custom-keybindings'):
            bindings=settings.value(schema,'custom-keybindings')
            if binding not in bindings: bindings.append(binding)
            tx.setting(schema,'custom-keybindings',variant(bindings))
            child=schema+'.custom-keybinding'
            for key,value in {'name':'Glass Terminal','command':shlex.join(['/usr/bin/python3',str(app/'glass-terminal.py')]),'binding':'<Primary><Alt>t'}.items():
                tx.setting(child,key,variant(value),binding)
            tx.setting(schema,'terminal','[]')
        # Configure a new portable native GNOME Terminal profile as a fallback.
        native='org.gnome.Terminal.ProfilesList'
        profile_id=str(uuid.uuid5(uuid.NAMESPACE_URL,'https://github.com/99abin/linux-glass-desktop/native-terminal'))
        profile_path='/org/gnome/terminal/legacy/profiles:/:'+profile_id+'/'
        if settings.has(native,'list'):
            profiles=settings.value(native,'list')
            if profile_id not in profiles:profiles.append(profile_id)
            tx.setting(native,'list',variant(profiles))
            tx.setting(native,'default',variant(profile_id))
            profile='org.gnome.Terminal.Legacy.Profile'
            appearance=json.loads((ROOT/'config/native-terminal.json').read_text())
            appearance.update({'visible-name':variant('Glass'),'use-custom-command':'true','custom-command':variant(shlex.join(['/usr/bin/env','GLASS_TERMINAL=1','/bin/bash','--rcfile',str(app.parent/'bashrc')]))})
            for key,value in appearance.items():tx.setting(profile,key,value,profile_path)
        if settings.has('org.gnome.shell','favorite-apps'):
            favorites=settings.value('org.gnome.shell','favorite-apps')
            favorites=list(dict.fromkeys('glass-terminal.desktop' if f in ['org.gnome.Terminal.desktop','gnome-terminal.desktop'] else f for f in favorites))
            tx.setting('org.gnome.shell','favorite-apps',variant(favorites))
        if not terminal_only:
            music_service=paths.data/'glass-music-sidebar'
            for name in ['library.py','service.py']:
                tx.write(music_service/name,(ROOT/'sidebar'/name).read_text())
            tx.write(paths.data/'dbus-1/services/org.abin.GlassMusic.service',
                     '[D-BUS Service]\nName=org.abin.GlassMusic\nExec=/usr/bin/python3 '+shlex.quote(str(music_service/'service.py'))+'\n')
            for source in sorted((ROOT/'extensions').iterdir()):
                if source.is_dir():tx.directory(source,paths.data/'gnome-shell/extensions'/source.name)
            for schema,values in json.loads((ROOT/'config/settings.json').read_text()).items():
                for key,value in values.items(): tx.setting(schema,key,value)
            enabled=settings.value('org.gnome.shell','enabled-extensions')
            enabled=list(dict.fromkeys(enabled+[p.name for p in (ROOT/'extensions').iterdir() if p.is_dir()]))
            tx.setting('org.gnome.shell','enabled-extensions',variant(enabled))
        if wallpaper:
            target=paths.data/'linux-glass-desktop/wallpaper.jpg'
            tx.write(target,(ROOT/'assets/wallpapers/blue-glass-4k.jpg').read_bytes())
            for key in ['picture-uri','picture-uri-dark']:tx.setting('org.gnome.desktop.background',key,variant(target.as_uri()))
        return tx.finish()
    except Exception:
        print('Installation failed; restoring this transaction.',file=sys.stderr)
        restore(tx.folder,settings,force=True)
        raise


def doctor(terminal_only=False):
    commands=['glib-compile-schemas']+([] if terminal_only else ['gnome-shell'])
    for command in commands:
        if not shutil.which(command): raise RuntimeError('Missing dependency: '+command)
    import gi
    gi.require_version('Gtk','3.0');gi.require_version('Vte','2.91')
    from gi.repository import Gtk, Vte  # noqa: F401
    if not terminal_only:
        gi.require_version('Gst','1.0')
        from gi.repository import Gst
        Gst.init(None)
        for factory in ['playbin','autoaudiosink']:
            if not Gst.ElementFactory.find(factory):
                raise RuntimeError('Missing GStreamer playback plugin: '+factory)
    version=subprocess.check_output(['gnome-shell','--version'],text=True).strip() if shutil.which('gnome-shell') else 'GTK3/VTE terminal-only mode'
    if not terminal_only and os.environ.get('XDG_SESSION_TYPE')=='wayland':
        raise RuntimeError('The full animation/transparency profile targets X11. Use --terminal-only on Wayland until ported/tested.')
    if not terminal_only and not re.search(r'\b42(?:\.|\b)',version):
        raise RuntimeError(version+' is not the tested GNOME 42 target. Use --terminal-only or port the shell extensions first.')
    if not terminal_only and not Gio.SettingsSchemaSource.get_default().lookup('org.gnome.shell.extensions.dash-to-dock',True):
        raise RuntimeError('Install a GNOME-42-compatible Ubuntu Dock or Dash to Dock first.')
    print('Dependencies checked:',version)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    for name in ['doctor','install']:
        p=sub.add_parser(name);p.add_argument('--terminal-only',action='store_true');p.add_argument('--dry-run',action='store_true')
        if name=='install':p.add_argument('--wallpaper',action='store_true')
    p=sub.add_parser('restore');p.add_argument('backup',type=Path);p.add_argument('--force',action='store_true')
    args=parser.parse_args();paths=Paths.current();settings=Settings(paths)
    if args.action=='restore': restore(args.backup,settings,args.force);return
    doctor(args.terminal_only)
    if args.action=='doctor' or args.dry_run:
        print('No settings or files changed.');return
    if os.geteuid()==0: raise RuntimeError('Run desktop installation as your normal user, without sudo. Boot setup is a separate command.')
    Gio.bus_get_sync(Gio.BusType.SESSION,None)
    backup=install(paths,settings,args.terminal_only,args.wallpaper)
    print('Installed. Log out and log back in to load the shell extension copies.')
    print('Backup:',backup)
    print('Restore: /usr/bin/python3 scripts/manage.py restore '+shlex.quote(str(backup)))

if __name__=='__main__':
    try:main()
    except Exception as error:raise SystemExit(str(error))
