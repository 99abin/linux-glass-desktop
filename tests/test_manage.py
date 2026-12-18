import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from gi.repository import GLib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import manage

class MemorySettings:
    def __init__(self):
        self.defaults={
            ('org.gnome.settings-daemon.plugins.media-keys','custom-keybindings',None):['/custom/existing/'],
            ('org.gnome.shell','favorite-apps',None):['firefox.desktop','org.gnome.Terminal.desktop'],
            ('org.gnome.shell','enabled-extensions',None):['existing@example.test'],
            ('org.gnome.Terminal.ProfilesList','list',None):['previous-profile'],
            ('org.gnome.Terminal.ProfilesList','default',None):'previous-profile'}
        self.store={};self.fail_once=False
    def has(self,*args):return True
    def user(self,schema,key,path=None):return self.store.get((schema,key,path))
    def value(self,schema,key,path=None):
        value=self.user(schema,key,path)
        if value is None:return copy.deepcopy(self.defaults[(schema,key,path)])
        return GLib.Variant.parse(GLib.VariantType.new('as') if value=='[]' else None,value,None,None).unpack()
    def set(self,schema,key,value,path=None):
        if self.fail_once and schema=='org.gnome.desktop.interface':
            self.fail_once=False;raise RuntimeError('simulated settings write failure')
        identity=(schema,key,path)
        if value is None:self.store.pop(identity,None)
        else:
            parsed=GLib.Variant.parse(GLib.VariantType.new('as') if value=='[]' else None,value,None,None)
            self.store[identity]=parsed.print_(False)
    def sync(self):pass

class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='glass profile test ')
        self.paths=manage.Paths.isolated(Path(self.temp.name)/'new home')
        self.settings=MemorySettings()
        self.gtk=self.paths.config/'gtk-3.0/gtk.css';self.gtk.parent.mkdir(parents=True)
        self.gtk.write_text('/* existing user style */\nlabel { color: blue; }\n')
        self.before=self.gtk.read_text()
    def tearDown(self):self.temp.cleanup()
    def test_full_install_and_restore(self):
        backup=manage.install(self.paths,self.settings,wallpaper=True)
        self.assertIn('existing user style',self.gtk.read_text())
        self.assertNotIn('@CONFIG@',self.gtk.read_text())
        self.assertIn(str(self.paths.config),self.gtk.read_text())
        import gi
        gi.require_version('Gtk','3.0')
        from gi.repository import Gtk
        Gtk.CssProvider().load_from_path(str(self.gtk))
        Gtk.CssProvider().load_from_path(str(self.paths.config/'gtk-3.0/glass-terminal/app/glass.css'))
        self.assertIn('/custom/existing/',self.settings.value('org.gnome.settings-daemon.plugins.media-keys','custom-keybindings'))
        self.assertEqual(self.settings.value('org.gnome.shell','favorite-apps'),['firefox.desktop','glass-terminal.desktop'])
        self.assertEqual(self.settings.value('org.gnome.shell.extensions.blur-my-shell.applications','blur'),False)
        self.assertEqual(self.settings.value('org.gnome.shell.extensions.blur-my-shell.panel','blur'),False)
        self.assertEqual(self.settings.value('org.gnome.shell.extensions.blur-my-shell.dash-to-dock','blur'),False)
        self.assertEqual(self.settings.value('org.gnome.shell.extensions.blur-my-shell.panel','sigma'),0)
        self.assertEqual(self.settings.value('org.gnome.shell.extensions.blur-my-shell.dash-to-dock','sigma'),0)
        self.assertIn('existing@example.test',self.settings.value('org.gnome.shell','enabled-extensions'))
        for directory in (self.paths.data/'gnome-shell/extensions').glob('*/schemas'):
            self.assertTrue((directory/'gschemas.compiled').is_file())
        manage.restore(backup,self.settings)
        self.assertEqual(self.gtk.read_text(),self.before)
        self.assertEqual(self.settings.store,{})
        self.assertFalse((self.paths.data/'applications/glass-terminal.desktop').exists())
    def test_reinstall_is_idempotent_and_both_backups_restore(self):
        first=manage.install(self.paths,self.settings,terminal_only=True)
        once=self.gtk.read_text()
        second=manage.install(self.paths,self.settings,terminal_only=True)
        self.assertEqual(self.gtk.read_text(),once)
        manage.restore(second,self.settings)
        self.assertEqual(self.gtk.read_text(),once)
        manage.restore(first,self.settings)
        self.assertEqual(self.gtk.read_text(),self.before)
    def test_refuses_to_overwrite_later_edits(self):
        backup=manage.install(self.paths,self.settings,terminal_only=True)
        self.gtk.write_text(self.gtk.read_text()+'\n/* later work */\n')
        with self.assertRaisesRegex(RuntimeError,'Changed since installation'):manage.restore(backup,self.settings)
        self.assertIn('later work',self.gtk.read_text())
        manage.restore(backup,self.settings,force=True)
        self.assertEqual(self.gtk.read_text(),self.before)
    def test_failed_install_rolls_back_files_and_settings(self):
        self.settings.fail_once=True
        with self.assertRaisesRegex(RuntimeError,'simulated settings'):manage.install(self.paths,self.settings)
        self.assertEqual(self.gtk.read_text(),self.before)
        self.assertEqual(self.settings.store,{})
        self.assertFalse((self.paths.data/'applications/glass-terminal.desktop').exists())

@unittest.skipUnless(shutil.which('grub-script-check'),'GRUB syntax checker is not installed')
class BootBindingTests(unittest.TestCase):
    def test_identifiers_are_discovered_instead_of_hardcoded(self):
        for suffix in ['machine-A','machine-B']:
            with tempfile.TemporaryDirectory() as directory:
                directory=Path(directory)
                shutil.copy2(ROOT/'boot/prepare_payload.py',directory/'prepare_payload.py')
                source=directory/'input.cfg'
                source.write_text("menuentry 'Linux' --class ubuntu $menuentry_id_option 'gnulinux-simple-"+suffix+"' {\n}\nsubmenu 'Advanced' $menuentry_id_option 'gnulinux-advanced-"+suffix+"' {\n}\nmenuentry 'Windows' --class windows $menuentry_id_option 'osprober-efi-"+suffix+"' {\n}\nmenuentry 'Firmware' $menuentry_id_option 'uefi-firmware' {\n}\n")
                subprocess.run([sys.executable,str(directory/'prepare_payload.py'),str(source)],check=True,capture_output=True)
                ids=json.loads((directory/'entry-ids.json').read_text())
                self.assertEqual(ids['linux'],'gnulinux-simple-'+suffix)
                subprocess.run(['grub-script-check',str(directory/'menu.cfg')],check=True)

if __name__=='__main__':unittest.main()
