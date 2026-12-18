/* Continuous native-actor dock magnification, GNOME 42 / Ubuntu Dock.
 * High-resolution textures, a pointer-centered cosine wave, and frame-clock motion.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
'use strict';
const {GLib, Clutter} = imports.gi;
const Main = imports.ui.main;
const PEAK = 1.75;
const RADIUS = 2.4;
const OMEGA = 28;
var Magnifier = class {
    enable() {
        this.items = new Map();
        this.lastTime = 0;
        this.timeline = new Clutter.Timeline({actor: global.stage, duration: 1000, repeat_count: -1});
        this.frameId = this.timeline.connect('new-frame', () => this.frame());
        this.motionId = global.stage.connect('captured-event', (_stage, event) => {
            if (event.type() === Clutter.EventType.MOTION) this.wake();
            return Clutter.EVENT_PROPAGATE;
        });
        this.childId = Main.uiGroup.connect('actor-added', () => this.wake());
        this.focusId = global.display.connect('notify::focus-window', () => this.wake());
        this.startupId = Main.layoutManager.connect('startup-complete', () => this.wake());
        // X11 client windows do not route every pointer motion through Shell's
        // captured-event signal. A cheap position watcher wakes the frame clock;
        // all visible animation still runs at the display's frame rate.
        this.watchId = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 40, () => {
            const [x, y] = global.get_pointer();
            if (x !== this.pointerX || y !== this.pointerY) {
                this.pointerX = x; this.pointerY = y; this.wake();
            }
            return GLib.SOURCE_CONTINUE;
        });
        this.wake();
    }
    wake() {
        if (!this.timeline) return;
        this.lastMotion = GLib.get_monotonic_time();
        if (!this.timeline.is_playing()) {
            this.lastTime = 0;
            this.timeline.start();
        }
    }
    entryFor(button, base) {
        const baseIcon = button._delegate.icon;
        const icon = baseIcon.icon;
        const bin = baseIcon._iconBin;
        if (!icon || !bin) return null;
        let entry = this.items.get(icon);
        if (entry) { entry.base = base; return entry; }
        const texture = Math.min(512, Math.pow(2, Math.ceil(Math.log2(base * PEAK * 2))));
        entry = {icon, bin, base, texture, value: 1, velocity: 0,
            xAlign: icon.x_align, yAlign: icon.y_align,
            pivot: icon.get_pivot_point(), iconSize: icon.icon_size};
        this.items.set(icon, entry);
        entry.destroyId = icon.connect('destroy', () => {
            if (this.items) this.items.delete(icon);
        });
        // Render a large source texture once. Scale it down even at peak magnification.
        bin.set_size(base, base);
        icon.x_align = Clutter.ActorAlign.CENTER;
        icon.y_align = Clutter.ActorAlign.CENTER;
        icon.set_pivot_point(0.5, 0.5);
        icon.set_icon_size(texture);
        icon.set_size(base, base);
        icon.set_scale(1, 1);
        return entry;
    }
    frame() {
        const now = GLib.get_monotonic_time();
        const dt = this.lastTime ? Math.min(1 / 30, (now - this.lastTime) / 1000000) : 1 / 60;
        this.lastTime = now;
        const dock = Main.uiGroup.find_child_by_name('dashtodockContainer');
        const dash = dock && dock.dash;
        if (!dash || !dash._box) {
            if (now - this.lastMotion > 500000) this.timeline.stop();
            return;
        }
        const entries = dash._box.get_children().map(item => item.child)
            .filter(button => button && button._delegate && button._delegate.icon)
            .map(button => ({button, entry: this.entryFor(button, dash.iconSize)}))
            .filter(item => item.entry);
        const [px, py] = global.get_pointer();
        const [dx, dy] = dash._background.get_transformed_position();
        const [dw, dh] = dash._background.get_transformed_size();
        const inside = dock.visible && !Main.overview.visible &&
            px >= dx && px <= dx + dw && py >= dy && py <= dy + dh &&
            dy < global.stage.height - 3;
        // Interpolate the pointer between real click-target centers instead of
        // snapping the wave from one selected icon to the next.
        const centers = entries.map(({button}) => {
            const [x] = button.get_transformed_position();
            const [width] = button.get_transformed_size();
            return x + width / 2;
        });
        let position = 0;
        if (centers.length > 1) {
            let left = 0;
            while (left < centers.length - 2 && px > centers[left + 1]) left++;
            const stride = Math.max(1, centers[left + 1] - centers[left]);
            position = left + (px - centers[left]) / stride;
        }
        const vertical = inside ? Math.min(1, Math.max(0, (dy + dh - py) / Math.max(1, dh * 0.30))) : 0;
        let moving = false;
        entries.forEach(({entry}, i) => {
            const distance = Math.abs(i - position);
            const wave = distance < RADIUS ? (1 + Math.cos(Math.PI * distance / RADIUS)) / 2 : 0;
            const target = 1 + (PEAK - 1) * wave * vertical;
            // Exact critically damped step: continuous velocity, independent of frame rate.
            const offset = entry.value - target;
            const j = entry.velocity + OMEGA * offset;
            const decay = Math.exp(-OMEGA * dt);
            entry.value = target + (offset + j * dt) * decay;
            entry.velocity = (entry.velocity - OMEGA * j * dt) * decay;
            if (Math.abs(entry.value - target) < 0.0005 && Math.abs(entry.velocity) < 0.002) {
                entry.value = target;
                entry.velocity = 0;
            } else moving = true;
            const size = entry.base * entry.value;
            const scale = entry.value;
            entry.bin.set_size(size, size);
            entry.icon.set_scale(scale, scale);
        });
        if (!moving && now - this.lastMotion > 350000) this.timeline.stop();
    }
    disable() {
        if (this.watchId) GLib.source_remove(this.watchId);
        this.watchId = 0;
        if (this.motionId) global.stage.disconnect(this.motionId);
        if (this.childId) Main.uiGroup.disconnect(this.childId);
        if (this.focusId) global.display.disconnect(this.focusId);
        if (this.startupId) Main.layoutManager.disconnect(this.startupId);
        if (this.timeline) {
            this.timeline.stop();
            this.timeline.disconnect(this.frameId);
            this.timeline = null;
        }
        if (this.items) this.items.forEach(entry => {
            entry.icon.disconnect(entry.destroyId);
            entry.bin.remove_all_transitions();
            entry.icon.remove_all_transitions();
            entry.icon.set_icon_size(entry.iconSize);
            entry.icon.set_size(-1, -1);
            entry.bin.set_size(-1, -1);
            entry.icon.set_scale(1, 1);
            entry.icon.x_align = entry.xAlign;
            entry.icon.y_align = entry.yAlign;
            entry.icon.set_pivot_point(...entry.pivot);
        });
        this.items = null;
    }
};
