#!/usr/bin/python3
"""Monochrome GTK3 Add Music dialog. No shell commands or browser cookies."""
import argparse
from pathlib import Path
import threading
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Pango
from backend import Download, music_folder, youtube_url

ROOT = Path(__file__).resolve().parent

class MusicWindow(Gtk.Window):
    def __init__(self, folder):
        super().__init__(title='Add Music')
        self.folder = music_folder(folder)
        self.job = None
        self.running = False
        self.set_wmclass('glass-add-music', 'GlassAddMusic')
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(450, 230)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_app_paintable(True)
        visual = self.get_screen().get_rgba_visual()
        if visual: self.set_visual(visual)
        self.get_style_context().add_class('glass-add-music')
        provider = Gtk.CssProvider()
        provider.load_from_path(str(ROOT / 'style.css'))
        Gtk.StyleContext.add_provider_for_screen(self.get_screen(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.connect('draw', self.clear_background)
        self.connect('delete-event', self.close_request)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.connect('key-press-event', self.key_press)
        self.connect('button-press-event', self.drag)
        self.surface = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self.surface.get_style_context().add_class('glass-surface')
        self.add(self.surface)
        self.entry_page()

    def clear_background(self, widget, cr):
        import cairo
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        return False

    def drag(self, widget, event):
        if event.button == 1 and event.y < 48:
            self.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)

    def key_press(self, widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close_request()
            return True
        return False

    def close_request(self, *args):
        if self.running:
            self.cancel()
        else:
            self.destroy()
        return True

    def reset(self):
        for child in self.surface.get_children(): child.destroy()

    def label(self, text, cls=None, align=0):
        label = Gtk.Label(label=text)
        label.set_xalign(align)
        label.set_line_wrap(True)
        label.set_max_width_chars(55)
        if cls: label.get_style_context().add_class(cls)
        return label

    def button(self, text, callback):
        button = Gtk.Button(label=text)
        button.connect('clicked', lambda *_: callback())
        return button

    def show_page(self):
        self.show_all()
        self.resize(450, 230)

    def entry_page(self):
        self.last_url = None
        self.reset()
        head = Gtk.Box(spacing=12)
        head.pack_start(self.button('Cancel', self.close_request), False, False, 0)
        head.pack_start(self.label('Add Music', 'title', .5), True, True, 0)
        self.add_button = self.button('Add', self.start)
        head.pack_end(self.add_button, False, False, 0)
        self.surface.pack_start(head, False, False, 0)
        self.surface.pack_start(self.label('YouTube video or playlist link'), False, False, 0)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text('https://www.youtube.com/watch?v=…')
        self.entry.connect('activate', lambda *_: self.start())
        self.entry.connect('changed', self.validate)
        self.surface.pack_start(self.entry, False, False, 0)
        relative = '~/' + str(self.folder.relative_to(Path.home()))
        self.surface.pack_start(self.label('Save to ' + relative, 'muted'), False, False, 0)
        self.add_button.set_sensitive(False)
        self.show_page()
        self.entry.grab_focus()

    def validate(self, *_):
        try: youtube_url(self.entry.get_text()); valid = True
        except ValueError: valid = False
        self.add_button.set_sensitive(valid)

    def start(self):
        if self.running: return
        try:
            if hasattr(self, 'entry') and not getattr(self, 'last_url', None):
                self.last_url = self.entry.get_text()
            self.job = Download(self.folder, self.last_url)
        except (ValueError, OSError) as exc:
            self.result('Cannot add music', str(exc), retry=False)
            return
        self.running = True
        self.reset()
        self.heading = self.label('Preparing download', 'title', .5)
        self.song = self.label('Reading your link…', align=.5)
        self.song.set_ellipsize(Pango.EllipsizeMode.END)
        self.track = self.label('', 'muted', .5)
        self.progress = Gtk.ProgressBar()
        self.detail = self.label('Connecting to YouTube…', 'muted', .5)
        self.cancel_button = self.button('Cancel', self.cancel)
        for child in [self.heading, self.song, self.track, self.progress, self.detail, self.cancel_button]:
            self.surface.pack_start(child, False, False, 0)
        self.show_page()
        self.pulse_id = GLib.timeout_add(120, self.pulse)
        self.determinate = False
        def worker():
            try: self.job.run(lambda event, data: GLib.idle_add(self.update, event, data))
            except Exception as exc: GLib.idle_add(self.update, 'error', {'message': str(exc), 'count': 0})
        threading.Thread(target=worker, daemon=True).start()

    def pulse(self):
        if not self.running: return False
        if not self.determinate: self.progress.pulse()
        return True

    def cancel(self):
        if self.job: self.job.cancel()
        self.cancel_button.set_sensitive(False)
        self.detail.set_text('Cancelling…')

    def update(self, event, data):
        if event == 'GLASS_START':
            self.heading.set_text('Downloading')
            self.song.set_text(str(data.get('title', '')))
            index, count = data.get('index'), data.get('count')
            self.track.set_text(f'Track {index} of {count}' if isinstance(count, int) and count > 0 else '')
            self.determinate = False
        elif event == 'GLASS_PROGRESS':
            total = data.get('total_bytes') or data.get('total_bytes_estimate') or 0
            done = data.get('downloaded_bytes') or 0
            self.determinate = bool(total)
            if total:
                self.progress.set_fraction(min(1, done / total))
                self.detail.set_text(f'{done / total:.0%} · {done / 1048576:.1f} MB of {total / 1048576:.1f} MB')
            if data.get('status') == 'finished':
                self.heading.set_text('Converting to MP3')
                self.detail.set_text('Preparing audio…')
                self.determinate = False
        elif event == 'GLASS_POST':
            self.heading.set_text('Converting to MP3')
            self.detail.set_text('Preparing audio and metadata…')
            self.determinate = False
        elif event in ('complete', 'error', 'cancelled'):
            self.running = False
            if getattr(self, 'pulse_id', None):
                GLib.source_remove(self.pulse_id)
                self.pulse_id = None
            count = data.get('count', 0)
            if event == 'complete':
                self.result('Music successfully added', f'{count} track(s) saved to {self.folder.name}', success=True)
            elif event == 'cancelled':
                self.result('Download cancelled', f'{count} completed track(s) kept. You can retry to resume.')
            else:
                self.result('Could not finish adding music', f'{count} track(s) saved.\n' + data.get('message', 'Unknown error.'))
        return False

    def result(self, title, message, success=False, retry=True):
        self.reset()
        if success: self.surface.pack_start(self.label('✓', 'check', .5), False, False, 0)
        self.surface.pack_start(self.label(title, 'title', .5), False, False, 0)
        self.surface.pack_start(self.label(message, 'muted', .5), False, False, 0)
        buttons = Gtk.Box(spacing=12)
        buttons.set_halign(Gtk.Align.CENTER)
        if not success and retry: buttons.pack_start(self.button('Retry', self.start), False, False, 0)
        if not success: buttons.pack_start(self.button('Change link', self.entry_page), False, False, 0)
        buttons.pack_start(self.button('Close', self.close_request), False, False, 0)
        self.surface.pack_start(buttons, False, False, 0)
        self.show_page()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--folder', required=True)
    args = parser.parse_args()
    window = MusicWindow(args.folder)
    Gtk.main()
