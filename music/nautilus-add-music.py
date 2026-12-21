"""Nautilus 3/4 menu provider: local Music folders only."""
from pathlib import Path
import subprocess
from gi.repository import GObject, Gio, Nautilus

class GlassAddMusic(GObject.GObject, Nautilus.MenuProvider):
    def item(self, info):
        folder = Gio.File.new_for_uri(info.get_uri()).get_path()
        if not folder or not info.is_directory():
            return []
        try:
            path = Path(folder).resolve(strict=True)
            if not path.is_relative_to((Path.home() / 'Music').resolve()):
                return []
        except (OSError, ValueError):
            return []
        item = Nautilus.MenuItem(name='GlassAddMusic::add', label='Add music',
                                 tip='Add a YouTube video or playlist as MP3 audio here',
                                 icon='audio-x-generic-symbolic')
        item.connect('activate', self.activate, str(path))
        return [item]

    def get_background_items(self, *args):
        return self.item(args[-1])

    def get_file_items(self, *args):
        files = args[-1]
        return self.item(files[0]) if len(files) == 1 else []

    def activate(self, item, folder):
        app = Path.home() / '.local/share/glass-add-music/app.py'
        subprocess.Popen(['/usr/bin/python3', str(app), '--folder', folder],
                         start_new_session=True, close_fds=True)
