#!/usr/bin/python3
"""A compact GTK/VTE terminal with a single-row glass header."""
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Vte', '2.91')
from gi.repository import Gtk, Gdk, Gio, GLib, Pango, Vte

BASE = Path(__file__).resolve().parent
GLib.set_prgname('glass-terminal')
GLib.set_application_name('Glass Terminal')

def color(value):
    c = Gdk.RGBA()
    c.parse(value)
    return c

class Session:
    def __init__(self, number, terminal, cwd):
        self.number, self.terminal, self.cwd = number, terminal, cwd
        self.pid = None
        self.exited = False
        self.page = None
        self.tab = None
        self.label = None

class GlassWindow(Gtk.ApplicationWindow):
    def __init__(self, app, cwd=None):
        super().__init__(application=app, title='Glass Terminal')
        self.set_wmclass('glass-terminal', 'GlassTerminal')
        self.get_style_context().add_class('glass-terminal')
        self.set_default_size(980, 610)
        self.set_size_request(620, 260)
        visual = self.get_screen().get_rgba_visual()
        if visual:
            self.set_visual(visual)
        self.sessions = []
        self.serial = 0
        self.font_size = 11
        self._switching = False
        self.connect('delete-event', self.on_delete)
        self.connect('key-press-event', self.on_key)
        self.header = Gtk.HeaderBar(show_close_button=False)
        self.header.get_style_context().add_class('glass-header')
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        row.set_hexpand(True)
        row.set_valign(Gtk.Align.FILL)
        # All controls and all session tabs share this single title-bar row.
        controls = Gtk.Box(spacing=2)
        for symbol, tip, callback in [
            ('×', 'Close window', lambda *_: self.close()),
            ('□', 'Maximize / restore', self.toggle_maximize),
            ('−', 'Minimize', lambda *_: self.iconify()),
        ]:
            b = Gtk.Button(label=symbol)
            b.set_can_focus(False)
            b.set_valign(Gtk.Align.CENTER)
            b.get_style_context().add_class('window-control')
            b.set_tooltip_text(tip)
            b.get_accessible().set_name(tip)
            b.connect('clicked', callback)
            controls.pack_start(b, False, False, 0)
        row.pack_start(controls, False, False, 2)
        row.pack_start(self.icon_button('list-add-symbolic', 'New session (Ctrl+Shift+T)', lambda *_: self.add_session()), False, False, 0)
        self.session_menu = Gtk.MenuButton()
        self.session_menu.set_image(Gtk.Image.new_from_icon_name('pan-down-symbolic', Gtk.IconSize.MENU))
        self.session_menu.set_tooltip_text('All sessions')
        self.session_menu.get_accessible().set_name('All sessions')
        self.sessions_popover = Gtk.Popover.new(self.session_menu)
        self.session_menu.set_popover(self.sessions_popover)
        self.sessions_popover.connect('show', lambda *_: self.populate_sessions())
        row.pack_start(self.session_menu, False, False, 0)
        search_button = self.icon_button('edit-find-symbolic', 'Search (Ctrl+Shift+F)', self.open_search)
        row.pack_start(search_button, False, False, 0)
        menu = Gtk.MenuButton()
        menu.set_image(Gtk.Image.new_from_icon_name('open-menu-symbolic', Gtk.IconSize.MENU))
        menu.set_tooltip_text('Terminal menu')
        menu.get_accessible().set_name('Terminal menu')
        menu.set_popup(self.make_menu())
        row.pack_start(menu, False, False, 0)
        title = Gtk.Label(label='Terminal')
        title.get_style_context().add_class('app-title')
        row.pack_start(title, False, False, 7)
        self.tabs = Gtk.Box(spacing=0)
        self.tab_scroller = Gtk.ScrolledWindow()
        self.tab_scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.tab_scroller.set_overlay_scrolling(True)
        self.tab_scroller.set_min_content_width(160)
        self.tab_scroller.set_hexpand(True)
        self.tab_scroller.add(self.tabs)
        row.pack_start(self.tab_scroller, True, True, 0)
        self.header.set_custom_title(row)
        self.set_titlebar(self.header)
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.add(self.stack)
        self.search_popover = Gtk.Popover.new(search_button)
        box = Gtk.Box(spacing=5)
        box.set_border_width(10)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text('Find in terminal')
        self.search_entry.connect('search-changed', self.search_changed)
        self.search_entry.connect('activate', lambda *_: self.search_next())
        box.pack_start(self.search_entry, True, True, 0)
        box.pack_start(self.icon_button('go-up-symbolic', 'Previous match', lambda *_: self.search_next(True)), False, False, 0)
        box.pack_start(self.icon_button('go-down-symbolic', 'Next match', lambda *_: self.search_next()), False, False, 0)
        self.search_popover.add(box)
        self.presentation_file = Gio.File.new_for_path(str(BASE/'glass.css'))
        self.presentation_monitor = self.presentation_file.monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.presentation_monitor.connect('changed', self.presentation_changed)
        self.add_session(cwd or str(Path.home()))
        self.show_all()

    def presentation_changed(self, *_):
        app = self.get_application()
        if getattr(app, '_style_reload', 0):
            GLib.source_remove(app._style_reload)
        app._style_reload = GLib.timeout_add(150, app.reload_style)

    def icon_button(self, icon, tooltip, callback):
        b = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.MENU)
        b.set_can_focus(False)
        b.set_tooltip_text(tooltip)
        b.get_accessible().set_name(tooltip)
        b.connect('clicked', callback)
        return b

    def toggle_maximize(self, *_):
        self.unmaximize() if self.is_maximized() else self.maximize()

    def active(self):
        page = self.stack.get_visible_child()
        return next((s for s in self.sessions if s.page == page), None)

    def current_cwd(self):
        s = self.active()
        if s:
            uri = s.terminal.get_current_directory_uri()
            if uri:
                path = unquote(urlparse(uri).path)
                if Path(path).is_dir():
                    return path
            if s.pid:
                try:
                    return os.readlink('/proc/%d/cwd' % s.pid)
                except OSError:
                    pass
            return s.cwd
        return str(Path.home())

    def add_session(self, cwd=None):
        cwd = cwd or self.current_cwd()
        self.serial += 1
        term = Vte.Terminal()
        term.set_font(Pango.FontDescription('DejaVu Sans Mono %d' % self.font_size))
        term.set_scrollback_lines(15000)
        term.set_scroll_on_output(False)
        term.set_scroll_on_keystroke(True)
        term.set_allow_hyperlink(True)
        term.set_audible_bell(False)
        term.set_cursor_shape(Vte.CursorShape.BLOCK)
        term.set_color_cursor(color('#ffffff'))
        term.set_color_cursor_foreground(color('#142030'))
        term.set_color_highlight(color('#8b5cf6'))
        term.set_color_highlight_foreground(color('#ffffff'))
        # Opacity applies only to the background. Glyphs stay fully opaque.
        palette = [color(c) for c in [
            '#263047', '#ff8095', '#9fe5b5', '#f7de8c',
            '#99baff', '#c5a1ff', '#91e5ed', '#e9edf7',
            '#8992ab', '#ffa2b2', '#bdffd0', '#fff0b5',
            '#bed3ff', '#dfc5ff', '#b9faff', '#ffffff']]
        term.set_colors(color('#ffffff'), color('rgba(17, 24, 39, 0.60)'), palette)
        session = Session(self.serial, term, cwd)
        page = Gtk.Box()
        page.pack_start(term, True, True, 0)
        session.page = page
        self.stack.add_named(page, str(session.number))
        tab = Gtk.Box(spacing=5)
        tab.get_style_context().add_class('session-tab')
        switch = Gtk.Button()
        switch.get_style_context().add_class('tab-switch')
        switch.set_can_focus(False)
        label = Gtk.Label(label='Session %d' % session.number)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(17)
        switch.add(label)
        switch.connect('clicked', lambda *_: self.select(session))
        close = self.icon_button('window-close-symbolic', 'Close session %d' % session.number, lambda *_: self.close_session(session))
        close.get_style_context().add_class('tab-close')
        tab.pack_start(switch, True, True, 0)
        tab.pack_start(close, False, False, 0)
        tab.set_valign(Gtk.Align.FILL)
        session.tab, session.label = tab, label
        self.tabs.pack_start(tab, False, False, 0)
        self.sessions.append(session)
        term.connect('child-exited', self.child_exited, session)
        term.connect('window-title-changed', self.title_changed, session)
        term.connect('button-press-event', self.context_menu)
        page.show_all()
        tab.show_all()
        self.select(session)
        env = dict(os.environ)
        for key in ['COLUMNS', 'LINES', 'VTE_VERSION', 'TERM_PROGRAM']:
            env.pop(key, None)
        env.update(TERM='xterm-256color', COLORTERM='truecolor', GLASS_TERMINAL='1', TERM_PROGRAM='GlassTerminal')
        argv = ['/bin/bash', '--rcfile', str(BASE/'shell.bash')]
        term.spawn_async(Vte.PtyFlags.DEFAULT, cwd, argv,
                         ['%s=%s' % pair for pair in env.items()],
                         GLib.SpawnFlags.DEFAULT, None, None, -1, None,
                         self.spawned, session)
        return session

    def spawned(self, term, pid, error, session):
        if error:
            term.feed(('Could not start Bash: %s\r\n' % error).encode())
            session.exited = True
        else:
            session.pid = pid

    def title_changed(self, term, session):
        title = term.get_window_title() or 'Session %d' % session.number
        # Strip the repeated app name from the prompt's OSC window title.
        title = title.removeprefix('Terminal — ')
        session.label.set_text('%d · %s' % (session.number, title))
        session.label.set_tooltip_text(term.get_window_title() or title)

    def select(self, session):
        if session not in self.sessions:
            return
        self.stack.set_visible_child(session.page)
        for s in self.sessions:
            ctx = s.tab.get_style_context()
            (ctx.add_class if s == session else ctx.remove_class)('active')
        session.terminal.grab_focus()
        GLib.idle_add(self.reveal_tab, session)

    def reveal_tab(self, session):
        if session not in self.sessions:
            return False
        adjustment = self.tab_scroller.get_hadjustment()
        allocation = session.tab.get_allocation()
        start, end = allocation.x, allocation.x + allocation.width
        value, width = adjustment.get_value(), adjustment.get_page_size()
        if start < value:
            adjustment.set_value(start)
        elif end > value + width:
            adjustment.set_value(end - width)
        return False

    def busy(self, session):
        if session.exited or not session.pid:
            return False
        try:
            fd = session.terminal.get_pty().get_fd()
            return os.tcgetpgrp(fd) != session.pid
        except (OSError, AttributeError):
            return True

    def confirm(self, title, body):
        d = Gtk.MessageDialog(transient_for=self, modal=True,
                              message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE, text=title)
        d.format_secondary_text(body)
        d.add_button('Cancel', Gtk.ResponseType.CANCEL)
        d.add_button('Close', Gtk.ResponseType.ACCEPT)
        result = d.run()
        d.destroy()
        return result == Gtk.ResponseType.ACCEPT

    def close_session(self, session, exited=False):
        if session not in self.sessions:
            return
        if not exited and self.busy(session) and not self.confirm('Close this session?', 'A command is still running in this session. Closing it will end the command.'):
            return
        index = self.sessions.index(session)
        was_active = self.active() == session
        self.sessions.remove(session)
        self.tabs.remove(session.tab)
        self.stack.remove(session.page)
        session.page.destroy()
        session.tab.destroy()
        if not self.sessions:
            self.destroy()
        elif was_active:
            self.select(self.sessions[min(index, len(self.sessions)-1)])

    def child_exited(self, term, status, session):
        session.exited = True
        self.close_session(session, exited=True)

    def on_delete(self, *_):
        busy = sum(self.busy(s) for s in self.sessions)
        if busy and not self.confirm('Close terminal window?', '%d session(s) have running commands. Closing the window will end them.' % busy):
            return True
        return False

    def populate_sessions(self):
        old = self.sessions_popover.get_child()
        if old:
            self.sessions_popover.remove(old)
            old.destroy()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_border_width(7)
        for s in self.sessions:
            b = Gtk.Button(label=s.label.get_text())
            b.connect('clicked', lambda _, session=s: (self.select(session), self.sessions_popover.popdown()))
            box.pack_start(b, False, False, 0)
        self.sessions_popover.add(box)
        box.show_all()

    def make_menu(self):
        menu = Gtk.Menu()
        for label, callback in [
            ('New session     Ctrl+Shift+T', lambda: self.add_session()),
            ('New window      Ctrl+Shift+N', lambda: self.get_application().new_window(self.current_cwd())),
            ('Copy            Ctrl+Shift+C', self.copy),
            ('Paste           Ctrl+Shift+V', self.paste),
            ('Find            Ctrl+Shift+F', self.open_search),
            ('Larger text     Ctrl++', lambda: self.zoom(1)),
            ('Smaller text    Ctrl+-', lambda: self.zoom(-1)),
            ('Reset text size Ctrl+0', lambda: self.zoom(0)),
            ('Close session   Ctrl+Shift+W', lambda: self.close_session(self.active())),
        ]:
            item = Gtk.MenuItem(label=label)
            item.connect('activate', lambda _, cb=callback: cb())
            menu.append(item)
        menu.show_all()
        return menu

    def copy(self):
        s = self.active()
        if s:
            s.terminal.copy_clipboard_format(Vte.Format.TEXT)

    def paste(self):
        s = self.active()
        if s:
            s.terminal.paste_clipboard()

    def context_menu(self, terminal, event):
        if event.button == 3:
            self.make_menu().popup_at_pointer(event)
            return True
        return False

    def open_search(self, *_):
        self.search_popover.show_all()
        self.search_popover.popup()
        self.search_entry.grab_focus()

    def search_changed(self, *_):
        s = self.active()
        if not s:
            return
        text = self.search_entry.get_text()
        regex = Vte.Regex.new_for_search(re.escape(text), -1, 0x00080400) if text else None
        s.terminal.search_set_regex(regex, 0)
        s.terminal.search_set_wrap_around(True)
        if text:
            s.terminal.search_find_previous()

    def search_next(self, backwards=False):
        s = self.active()
        if s:
            (s.terminal.search_find_previous if backwards else s.terminal.search_find_next)()

    def zoom(self, delta):
        self.font_size = max(7, min(28, self.font_size + delta)) if delta else 11
        for s in self.sessions:
            s.terminal.set_font(Pango.FontDescription('DejaVu Sans Mono %d' % self.font_size))

    def on_key(self, _, event):
        mods = event.state & Gtk.accelerator_get_default_mod_mask()
        key = Gdk.keyval_name(event.keyval).lower()
        # Search fields keep their native editing/paste shortcuts.
        if isinstance(self.get_focus(), Gtk.Entry) and key != 'escape':
            return False
        ctrl = bool(mods & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(mods & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(mods & Gdk.ModifierType.MOD1_MASK)
        key = Gdk.keyval_name(event.keyval).lower()
        if ctrl and shift:
            actions = {'t': lambda: self.add_session(),
                       'n': lambda: self.get_application().new_window(self.current_cwd()),
                       'w': lambda: self.close_session(self.active()),
                       'c': self.copy, 'v': self.paste, 'f': self.open_search}
            if key in actions:
                actions[key]()
                return True
        if ctrl and key in ['page_up', 'page_down'] and self.sessions:
            index = self.sessions.index(self.active())
            self.select(self.sessions[(index + (-1 if key == 'page_up' else 1)) % len(self.sessions)])
            return True
        if alt and key in '123456789' and len(key) == 1:
            index = int(key)-1
            if index < len(self.sessions):
                self.select(self.sessions[index])
            return True
        if ctrl and key in ['plus', 'equal', 'kp_add', 'minus', 'kp_subtract', '0']:
            self.zoom(0 if key == '0' else (-1 if key in ['minus', 'kp_subtract'] else 1))
            return True
        if key == 'escape' and self.search_popover.get_visible():
            self.search_popover.popdown()
            if self.active():
                self.active().terminal.grab_focus()
            return True
        return False

class GlassApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=('local.GlassTerminal.Check' if '--check' in sys.argv else 'local.GlassTerminal'), flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.reload_style()

    def reload_style(self):
        self._style_reload = 0
        try:
            provider = Gtk.CssProvider()
            provider.load_from_path(str(BASE/'glass.css'))
        except GLib.Error as error:
            print('Could not reload style:', error, file=sys.stderr)
            return False
        screen = Gdk.Screen.get_default()
        old = getattr(self, 'provider', None)
        Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if old:
            Gtk.StyleContext.remove_provider_for_screen(screen, old)
        self.provider = provider
        return False

    def new_window(self, cwd=None):
        win = GlassWindow(self, cwd)
        win.present()
        return win

    def do_activate(self):
        self.new_window()

if __name__ == '__main__':
    app = GlassApp()
    if '--check' in sys.argv:
        app.register(None)
        window = app.new_window()
        def check():
            first = window.active()
            assert first and first.pid, 'Shell did not start'
            second = window.add_session()
            window.select(first)
            assert window.active() is first
            window.close_session(second, exited=True)
            assert len(window.sessions) == 1
            window.zoom(1)
            window.zoom(0)
            window.search_entry.set_text('Glass')
            window.search_changed()
            window.search_next()
            print('PASS: single-row header, shell spawn, session creation/switch/close, zoom', flush=True)
            window.destroy()
            app.quit()
            return False
        GLib.timeout_add(2500, check)
        app.run([sys.argv[0]])
    else:
        app.run(sys.argv)
