#!/usr/bin/python3
"""Install the sidebar service and GNOME 42 extension for the current user."""
from pathlib import Path
import json
import shlex
import shutil
from gi.repository import Gio
ROOT=Path(__file__).resolve().parents[1]
UUID='glass-music-sidebar@local'

def service_file(path):
    return '[D-BUS Service]\nName=org.abin.GlassMusic\nExec=/usr/bin/python3 '+shlex.quote(str(path/'service.py'))+'\n'

def install():
    home=Path.home();data=home/'.local/share';target=data/'glass-music-sidebar'
    target.mkdir(parents=True,exist_ok=True)
    for name in ['library.py','service.py']:
        shutil.copy2(ROOT/'sidebar'/name,target/name)
    service=data/'dbus-1/services/org.abin.GlassMusic.service'
    service.parent.mkdir(parents=True,exist_ok=True)
    service.write_text(service_file(target))
    extension=data/'gnome-shell/extensions'/UUID
    shutil.copytree(ROOT/'extensions'/UUID,extension,dirs_exist_ok=True)
    settings=Gio.Settings.new('org.gnome.shell')
    before=settings.get_strv('enabled-extensions')
    if UUID not in before:settings.set_strv('enabled-extensions',before+[UUID])
    Gio.Settings.sync()
    print('Installed sidebar extension and on-demand local playback service.')
    print('If GNOME has not discovered the new extension yet, restart GNOME Shell on X11 (Alt+F2, r, Enter), or log out and back in.')

if __name__=='__main__':install()
