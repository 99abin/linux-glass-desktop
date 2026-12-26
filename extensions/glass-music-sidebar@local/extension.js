'use strict';
const {St, Clutter, Gio, GLib, Pango} = imports.gi;
const Main = imports.ui.main;
const Slider = imports.ui.slider;
const ExtensionUtils = imports.misc.extensionUtils;
const Me = ExtensionUtils.getCurrentExtension();
const NAME = 'org.abin.GlassMusic';
const PATH = '/org/abin/GlassMusic';

function clock(seconds) {
    seconds = Math.max(0, Math.floor(seconds || 0));
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

class Sidebar {
    enable() {
        this._dead = false;
        this._state = {playlists: [], active: false, duration: 0, position: 0};
        this._actors = [];
        this._signature = '';
        this._revealed = false;
        this._hiding = false;
        this._hideSerial = 0;
        this._listOpen = false;
        this._detailsOpen = false;
        this._detailPath = null;
        this._detailRequest = 0;
        this._menuPath = null;
        this._lastInside = 0;
        this._seekTimer = 0;
        this._dragging = false;
        this._updating = false;
        this._icon = this._chrome(new St.Button({style_class: 'glass-music-icon glass-music-surface',
            reactive: true, can_focus: true, track_hover: true, accessible_name: 'Music playlists',
            child: new St.Icon({gicon: new Gio.FileIcon({file: Gio.File.new_for_path(`${Me.path}/icons/music-note.svg`)}), icon_size: 30})}));
        this._icon.connect('notify::hover', () => {
            if (this._icon.hover && !this._hiding) this._openPlaylists();
        });
        this._icon.connect('clicked', () => this._openPlaylists());
        this._list = this._chrome(new St.BoxLayout({vertical: true,
            style_class: 'glass-music-surface glass-music-list', reactive: true, track_hover: true}));
        this._rows = new St.BoxLayout({vertical: true});
        const scroll = new St.ScrollView({style_class: 'glass-music-scroll',
            hscrollbar_policy: St.PolicyType.NEVER, vscrollbar_policy: St.PolicyType.AUTOMATIC});
        scroll.add_actor(this._rows);
        this._list.add_child(scroll);
        this._error = new St.Label({style_class: 'glass-music-note'});
        this._error.clutter_text.line_wrap = true;
        this._error.clutter_text.line_wrap_mode = Pango.WrapMode.WORD_CHAR;
        this._list.add_child(this._error);
        this._error.hide();
        this._details = this._chrome(new St.BoxLayout({vertical: true,
            style_class: 'glass-music-surface glass-music-details', reactive: true, track_hover: true}));
        const detailHeader = new St.BoxLayout({style_class: 'glass-music-detail-header'});
        this._addMusic = this._button('list-add-symbolic', 'Add music to this playlist', () => {
            if (this._detailFolder) {
                this._call('AddMusic', new GLib.Variant('(s)', [this._detailFolder]));
                this._hide();
            }
        });
        this._addMusic.child.gicon = new Gio.FileIcon({file: Gio.File.new_for_path(`${Me.path}/icons/music-add.svg`)});
        detailHeader.add_child(this._addMusic);
        this._detailTitle = new St.Label({text: '', x_expand: true,
            y_align: Clutter.ActorAlign.CENTER, style_class: 'glass-music-detail-title'});
        this._detailTitle.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        detailHeader.add_child(this._detailTitle);
        const count = new St.BoxLayout({style_class: 'glass-music-count', y_align: Clutter.ActorAlign.CENTER});
        this._detailCount = new St.Label({text: '0', y_align: Clutter.ActorAlign.CENTER});
        count.add_child(this._detailCount);
        count.add_child(new St.Icon({icon_name: 'audio-x-generic-symbolic', icon_size: 14,
            y_align: Clutter.ActorAlign.CENTER}));
        detailHeader.add_child(count);
        this._details.add_child(detailHeader);
        this._detailRows = new St.BoxLayout({vertical: true});
        const detailScroll = new St.ScrollView({style_class: 'glass-music-scroll',
            hscrollbar_policy: St.PolicyType.NEVER, vscrollbar_policy: St.PolicyType.AUTOMATIC});
        detailScroll.add_actor(this._detailRows);
        this._details.add_child(detailScroll);
        this._card = this._chrome(new St.BoxLayout({vertical: true,
            style_class: 'glass-music-surface glass-music-card', reactive: true, track_hover: true}));
        this._title = new St.Label({text: '', style_class: 'glass-music-title'});
        this._title.clutter_text.ellipsize = Pango.EllipsizeMode.END;
        this._card.add_child(this._title);
        const seek = new St.BoxLayout({style_class: 'glass-music-seek', y_align: Clutter.ActorAlign.CENTER});
        this._elapsed = new St.Label({text: '0:00', style_class: 'glass-music-time', y_align: Clutter.ActorAlign.CENTER});
        this._duration = new St.Label({text: '0:00', style_class: 'glass-music-time', y_align: Clutter.ActorAlign.CENTER});
        this._slider = new Slider.Slider(0);
        this._slider.x_expand = true;
        this._slider.y_align = Clutter.ActorAlign.CENTER;
        this._slider.accessible_name = 'Playback position';
        seek.add_child(this._elapsed); seek.add_child(this._slider); seek.add_child(this._duration);
        this._card.add_child(seek);
        this._slider.connect('drag-begin', () => { this._dragging = true; });
        this._slider.connect('drag-end', () => {
            this._dragging = false;
            this._seek();
        });
        this._slider.connect('notify::value', () => {
            if (this._updating || this._dragging) return;
            if (this._seekTimer) GLib.source_remove(this._seekTimer);
            this._seekTimer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 180, () => {
                this._seekTimer = 0;
                this._seek();
                return GLib.SOURCE_REMOVE;
            });
        });
        const controls = new St.BoxLayout({style_class: 'glass-music-controls', x_expand: true});
        this._shuffle = this._button('media-playlist-shuffle-symbolic', 'Shuffle', () =>
            this._call('SetShuffle', new GLib.Variant('(b)', [!this._state.shuffle])));
        this._previous = this._button('media-skip-backward-symbolic', 'Previous track', () => this._call('Previous'));
        this._toggle = this._button('media-playback-start-symbolic', 'Play or pause', () => this._call('Toggle'));
        this._toggle.add_style_class_name('glass-music-toggle');
        this._next = this._button('media-skip-forward-symbolic', 'Next track', () => this._call('Next'));
        this._repeat = this._button('media-playlist-repeat-symbolic', 'Repeat off', () => this._call('CycleRepeat'));
        for (const button of [this._shuffle, this._previous, this._toggle, this._next, this._repeat]) {
            button.x_expand = true;
            controls.add_child(button);
        }
        this._card.add_child(controls);
        this._menu = this._chrome(new St.BoxLayout({vertical: true,
            style_class: 'glass-music-surface glass-music-actions', reactive: true, track_hover: true}));
        for (const [label, icon, shuffle] of [['Play', 'media-playback-start-symbolic', false],
            ['Shuffle play', 'media-playlist-shuffle-symbolic', true]]) {
            const row = new St.BoxLayout({style_class: 'glass-music-action-row'});
            row.add_child(new St.Icon({icon_name: icon, icon_size: 18}));
            row.add_child(new St.Label({text: label}));
            const button = new St.Button({child: row, style_class: 'glass-music-action',
                reactive: true, can_focus: true, track_hover: true, accessible_name: label});
            button.connect('clicked', () => {
                const path = this._menuPath;
                this._closeMenu();
                if (path) this._call('Play', new GLib.Variant('(sb)', [path, shuffle]));
            });
            this._menu.add_child(button);
        }
        this._edge = this._chrome(new St.Widget({reactive: true, opacity: 0, track_hover: true}));
        this._edge.connect('enter-event', () => { this._show(); return Clutter.EVENT_PROPAGATE; });
        this._monitorSignal = Main.layoutManager.connect('monitors-changed', () => {
            this._hide(true);
            this._layout();
        });
        this._lockSignal = Main.sessionMode.connect('updated', () => {
            if (Main.sessionMode.isLocked) this._hide(true);
        });
        this._subscription = Gio.DBus.session.signal_subscribe(NAME, NAME, 'Changed', PATH, null,
            Gio.DBusSignalFlags.NONE, (connection, sender, path, iface, signal, values) => {
                if (!this._dead) this._receive(values.deep_unpack()[0]);
            });
        this._call('GetState');
        this._layout();
        this._hide(true);
        this._poll = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 80, () => this._pointer());
    }

    _chrome(actor) {
        Main.layoutManager.addChrome(actor, {affectsStruts: false, trackFullscreen: false});
        // X11 chrome regions track allocation, but not opacity/translation animations.
        actor.connect('notify::translation-x', () => Main.layoutManager._queueUpdateRegions());
        actor.connect('notify::opacity', () => Main.layoutManager._queueUpdateRegions());
        this._actors.push(actor);
        return actor;
    }

    _button(icon, name, callback) {
        const button = new St.Button({style_class: 'glass-music-control',
            child: new St.Icon({icon_name: icon, icon_size: 20}),
            reactive: true, can_focus: true, track_hover: true, accessible_name: name});
        button.connect('clicked', callback);
        return button;
    }

    _call(method, parameters = null, done = null) {
        Gio.DBus.session.call(NAME, PATH, NAME, method, parameters, null,
            Gio.DBusCallFlags.NONE, method === 'GetPlaylist' ? 60000 : 10000, null, (connection, result) => {
                try {
                    const response = connection.call_finish(result);
                    if (this._dead) return;
                    if (method === 'GetState') this._receive(response.deep_unpack()[0]);
                    else if (done) done(response.deep_unpack(), null);
                } catch (error) {
                    if (!this._dead) {
                        if (done) done(null, error);
                        else this._notice(error.message.replace(/^GDBus.Error:[^:]+:\s*/, ''));
                    }
                }
            });
    }

    _receive(raw) {
        try { this._state = JSON.parse(raw); } catch (_) { return; }
        if (this._hiding) return;
        const signature = JSON.stringify(this._state.playlists || []);
        if (signature !== this._signature) {
            this._signature = signature;
            this._buildRows();
        }
        this._title.text = this._state.title || 'Music';
        this._elapsed.text = clock(this._state.position);
        this._duration.text = clock(this._state.duration);
        if (!this._dragging && !this._seekTimer) {
            this._updating = true;
            this._slider.value = this._state.duration ? this._state.position / this._state.duration : 0;
            this._updating = false;
        }
        this._toggle.child.icon_name = this._state.status === 'playing' ? 'media-playback-pause-symbolic' : 'media-playback-start-symbolic';
        this._shuffle[this._state.shuffle ? 'add_style_class_name' : 'remove_style_class_name']('glass-music-active');
        this._repeat[this._state.repeat !== 'off' ? 'add_style_class_name' : 'remove_style_class_name']('glass-music-active');
        this._repeat.child.icon_name = this._state.repeat === 'one' ? 'media-playlist-repeat-song-symbolic' : 'media-playlist-repeat-symbolic';
        this._repeat.accessible_name = `Repeat ${this._state.repeat}`;
        if (this._state.error) this._notice(this._state.error);
        else this._error.hide();
        if (this._hiding) return;
        if (this._revealed && this._state.active) this._card.show();
        else this._card.hide();
        this._layout();
    }

    _buildRows() {
        this._rows.destroy_all_children();
        this._closeMenu();
        this._playlistButtons = [];
        const rows = this._state.playlists || [];
        if (!rows.length) {
            const empty = new St.Label({text: 'Add songs or playlist folders to ~/Music', style_class: 'glass-music-empty'});
            empty.clutter_text.line_wrap = true;
            this._rows.add_child(empty);
        }
        rows.forEach((playlist, index) => {
            const row = new St.BoxLayout({style_class: 'glass-music-playlist-row'});
            const single = playlist.kind === 'track';
            row.add_child(new St.Icon({icon_name: single ? 'audio-x-generic-symbolic' : 'folder-symbolic',
                icon_size: 16, y_align: Clutter.ActorAlign.CENTER,
                accessible_name: single ? 'Song' : 'Playlist folder'}));
            const name = new St.Label({text: playlist.name, x_expand: true, y_align: Clutter.ActorAlign.CENTER});
            name.clutter_text.ellipsize = Pango.EllipsizeMode.END;
            row.add_child(name);
            row.add_child(this._button('view-more-symbolic', `Show songs in ${playlist.name}`, () => {
                this._openDetails(playlist);
            }));
            const play = this._button('media-playback-start-symbolic', `${single ? 'Play' : 'Play options for'} ${playlist.name}`, () => {
                if (single) {
                    this._closeMenu();
                    this._call('Play', new GLib.Variant('(sb)', [playlist.path, false]));
                    return;
                }
                // Only clicked opens this menu. No hover or pointer callback invokes it.
                if (this._menu.visible && this._menuPath === playlist.path) this._closeMenu();
                else {
                    this._menuPath = playlist.path;
                    this._anchor = play;
                    this._menu.show();
                    this._layout();
                }
            });
            this._playlistButtons.push(play);
            row.add_child(play);
            this._rows.add_child(row);
        });
    }

    _openDetails(playlist) {
        if (this._detailsOpen && this._detailPath === playlist.path) {
            this._closeDetails();
            return;
        }
        this._detailsOpen = true;
        this._detailPath = playlist.path;
        this._detailFolder = playlist.folder || playlist.path;
        this._detailTitle.text = playlist.name;
        this._detailCount.text = String(playlist.count || 0);
        this._detailRows.destroy_all_children();
        this._detailRows.add_child(new St.Label({text: 'Loading songs…', style_class: 'glass-music-empty'}));
        this._details.opacity = 0;
        this._details.show();
        this._layout(true);
        this._details.ease({opacity: 255, duration: 160});
        const request = ++this._detailRequest;
        this._call('GetPlaylist', new GLib.Variant('(s)', [playlist.path]), (values, error) => {
            if (this._dead || request !== this._detailRequest || !this._detailsOpen) return;
            this._detailRows.destroy_all_children();
            let data;
            try {
                if (error) throw error;
                data = JSON.parse(values[0]);
            } catch (failure) {
                const label = new St.Label({text: failure.message.slice(0, 160), style_class: 'glass-music-empty'});
                label.clutter_text.line_wrap = true;
                this._detailRows.add_child(label);
                return;
            }
            this._detailFolder = data.folder;
            this._detailTitle.text = data.name;
            this._detailCount.text = String(data.count);
            if (!data.tracks.length) this._detailRows.add_child(new St.Label({
                text: 'No songs yet. Use Add music above.', style_class: 'glass-music-empty'}));
            for (const track of data.tracks) {
                const row = new St.BoxLayout({style_class: 'glass-music-playlist-row'});
                const title = new St.Label({text: track.title, x_expand: true, y_align: Clutter.ActorAlign.CENTER});
                title.clutter_text.ellipsize = Pango.EllipsizeMode.END;
                row.add_child(title);
                row.add_child(this._button('media-playback-start-symbolic', `Play ${track.title}`, () => {
                    this._closeMenu();
                    if (data.kind === 'playlist') this._call('PlayFrom', new GLib.Variant('(ss)', [data.folder, track.path]));
                    else this._call('Play', new GLib.Variant('(sb)', [track.path, false]));
                }));
                this._detailRows.add_child(row);
            }
        });
    }

    _closeDetails() {
        this._detailRequest++;
        this._detailsOpen = false;
        this._detailPath = null;
        this._detailFolder = null;
        this._details.hide();
        this._details.translation_x = 0;
        this._details.opacity = 255;
        if (this._revealed) this._layout(true);
    }

    _seek() {
        if (this._state.duration) this._call('Seek', new GLib.Variant('(d)', [this._slider.value * this._state.duration]));
    }

    _notice(message) {
        this._error.text = message.slice(0, 240);
        this._error.show();
        if (this._revealed) { this._listOpen = true; this._list.show(); this._layout(); }
    }

    _openPlaylists() {
        if (!this._revealed) this._show();
        this._listOpen = true;
        if (!this._list.visible) {
            this._list.opacity = 0;
            this._list.show();
            this._list.ease({opacity: 255, duration: 160});
        }
        this._layout(true);
        this._call('Refresh');
    }

    _closeMenu() {
        this._menuPath = null;
        if (this._menu) this._menu.hide();
    }

    _layout(animate = false) {
        if (this._hiding) return;
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor) return;
        const size = 56;
        const iconX = monitor.x + monitor.width - size - 16;
        const top = monitor.y + 76;
        this._icon.set_size(size, size);
        this._icon.set_position(iconX, top);
        this._list.set_width(280);
        this._list.set_position(iconX - 294, top);
        const detailWidth = Math.min(320, Math.max(220, monitor.width - 730));
        const detailX = iconX - 294 - 14 - detailWidth;
        this._details.set_width(detailWidth);
        this._details.set_position(detailX, top);
        this._card.set_width(300);
        const x = this._detailsOpen ? detailX - 314 : (this._listOpen ? iconX - 608 : iconX - 314);
        if (this._cardTargetX !== x) {
            this._cardTargetX = x;
            // Repositioning must not cancel the independent fade-in. Paused
            // playback has no periodic tick to mask a card stuck at opacity 0.
            this._card.remove_transition('x');
            if (animate && this._card.visible) this._card.ease({x, duration: 220, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            else this._card.set_x(x);
        }
        this._card.set_y(top);
        this._edge.set_position(monitor.x + monitor.width - 2, monitor.y + 6);
        this._edge.set_size(2, monitor.height - 12);
        if (this._menu.visible && this._anchor) {
            const [ax, ay] = this._anchor.get_transformed_position();
            this._menu.set_width(176);
            this._menu.set_position(Math.min(iconX - 10, ax + 24) - 176,
                Math.min(monitor.y + monitor.height - 116, Math.max(top + 42, ay + 34)));
        }
    }

    _show() {
        if (this._dead || Main.sessionMode.isLocked || Main.overview.visible) return;
        this._lastInside = GLib.get_monotonic_time();
        if (this._revealed) return;
        if (this._hiding) {
            // Reverse an unfinished exit without letting its old completion
            // callback hide panels that have just been reopened.
            this._hideSerial++;
            this._hiding = false;
            this._revealed = true;
            this._cardTargetX = null;
            for (const actor of [this._icon, this._list, this._details, this._card, this._menu]) actor.remove_all_transitions();
            this._layout();
            for (const actor of [this._icon, this._list, this._details, this._card, this._menu]) {
                if (actor.visible) actor.ease({translation_x: 0, opacity: 255, duration: 200, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            }
            this._call('GetState');
            return;
        }
        this._revealed = true;
        // Establish the geometry before starting visibility animations.
        this._layout();
        this._icon.show();
        this._icon.translation_x = 72;
        this._icon.ease({translation_x: 0, duration: 200, mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        if (this._state.active) {
            this._card.show();
            this._card.opacity = 0;
            this._card.ease({opacity: 255, duration: 200});
        }
        this._call('GetState');
    }

    _hide(immediate = false) {
        if (!immediate && (!this._revealed || this._hiding)) return;
        const serial = ++this._hideSerial;
        const actors = [this._icon, this._list, this._details, this._card, this._menu];
        const finish = () => {
            if (this._dead || serial !== this._hideSerial) return;
            for (const actor of actors) {
                actor.remove_all_transitions();
                actor.hide();
                actor.translation_x = 0;
                actor.opacity = 255;
            }
            this._hiding = false;
            this._listOpen = false;
            this._closeDetails();
            this._closeMenu();
            this._cardTargetX = null;
        };
        this._revealed = false;
        const visible = actors.filter(actor => actor.visible);
        const monitor = Main.layoutManager.primaryMonitor;
        if (immediate || !monitor || !visible.length) {
            finish();
            return;
        }
        this._hiding = true;
        this._hidePointer = global.get_pointer().slice(0, 2);
        const left = Math.min(...visible.map(actor => actor.get_transformed_position()[0]));
        const distance = monitor.x + monitor.width - left + 16;
        let remaining = visible.length;
        for (const actor of visible) {
            actor.remove_all_transitions();
            actor.ease({translation_x: actor.translation_x + distance,
                duration: 260, mode: Clutter.AnimationMode.EASE_IN_QUAD,
                onComplete: () => { if (--remaining === 0) finish(); }});
        }
    }

    _inside(actor, x, y, padding = 10) {
        if (!actor.visible) return false;
        const [ax, ay] = actor.get_transformed_position();
        const [width, height] = actor.get_transformed_size();
        return x >= ax - padding && x <= ax + width + padding && y >= ay - padding && y <= ay + height + padding;
    }

    _pointer() {
        if (this._dead) return GLib.SOURCE_REMOVE;
        if (Main.sessionMode.isLocked || Main.overview.visible) { this._hide(true); return GLib.SOURCE_CONTINUE; }
        const [x, y] = global.get_pointer();
        const monitor = Main.layoutManager.primaryMonitor;
        if (!monitor) return GLib.SOURCE_CONTINUE;
        const edge = x >= monitor.x + monitor.width - 2 && x < monitor.x + monitor.width &&
            y >= monitor.y + 6 && y < monitor.y + monitor.height - 6;
        if (edge) this._show();
        if (this._hiding && (x !== this._hidePointer[0] || y !== this._hidePointer[1]) &&
            [this._icon, this._list, this._details, this._card, this._menu].some(actor => this._inside(actor, x, y, 0))) this._show();
        if (this._revealed) {
            if (!this._listOpen && this._inside(this._icon, x, y, 0)) this._openPlaylists();
            const inside = edge || [this._icon, this._list, this._details, this._card, this._menu].some(actor => this._inside(actor, x, y));
            if (inside) this._lastInside = GLib.get_monotonic_time();
            else if (GLib.get_monotonic_time() - this._lastInside > 650000) this._hide();
        }
        return GLib.SOURCE_CONTINUE;
    }

    disable() {
        this._dead = true;
        this._detailRequest++;
        this._hideSerial++;
        if (this._poll) GLib.source_remove(this._poll);
        if (this._seekTimer) GLib.source_remove(this._seekTimer);
        if (this._subscription) Gio.DBus.session.signal_unsubscribe(this._subscription);
        if (this._monitorSignal) Main.layoutManager.disconnect(this._monitorSignal);
        if (this._lockSignal) Main.sessionMode.disconnect(this._lockSignal);
        for (const actor of this._actors || []) {
            Main.layoutManager.removeChrome(actor);
            actor.destroy();
        }
        this._actors = [];
    }
}

function init() { return new Sidebar(); }
