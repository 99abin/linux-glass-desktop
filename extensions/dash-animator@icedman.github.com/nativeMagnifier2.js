/* Native-actor dock magnification for GNOME 42 / Ubuntu Dock.
 * No cloned buttons or changes to visibility, styles, or dock settings.
 * SPDX-License-Identifier: GPL-2.0-or-later
 */
'use strict';
const {GLib, Clutter} = imports.gi;
const Main = imports.ui.main;
var Magnifier = class {
    enable() {
        this.items = new Map();
        const dock = Main.uiGroup.find_child_by_name('dashtodockContainer');
        // Remove focus callbacks left by the superseded upstream animator.
        const old = dock && dock.delegate;
        if (old && old._displayEvents) {
            old._displayEvents.forEach(id => global.display.disconnect(id));
            old._displayEvents = [];
            delete dock.delegate;
        }

        this.timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 32, () => {
            this.update();
            return GLib.SOURCE_CONTINUE;
        });
    }
    update() {
        const dock = Main.uiGroup.find_child_by_name('dashtodockContainer');
        const dash = dock && dock.dash;
        if (!dash || !dash._box) return;
        const buttons = dash._box.get_children().map(item => item.child)
            .filter(button => button && button._delegate && button._delegate.icon);
        const entries = [];
        for (const button of buttons) {
            const baseIcon = button._delegate.icon;
            const icon = baseIcon.icon;
            const bin = baseIcon._iconBin;
            if (!icon || !bin) continue;
            let entry = this.items.get(icon);
            if (!entry) {
                entry = {icon, bin, base: dash.iconSize, target: 1,
                    xAlign: icon.x_align, yAlign: icon.y_align,
                    pivot: icon.get_pivot_point(), configured: false};
                this.items.set(icon, entry);
                entry.destroyId = icon.connect('destroy', () => { if (this.items) this.items.delete(icon); });
            }
            entries.push({button, entry});
        }
        const [px, py] = global.get_pointer();
        const [dx, dy] = dash._background.get_transformed_position();
        const [dw, dh] = dash._background.get_transformed_size();
        const inside = dock.visible && !Main.overview.visible &&
            px >= dx && px <= dx + dw && py >= dy && py <= dy + dh &&
            dy < global.stage.height - 3;
        let nearest = -1;
        let distance = Infinity;
        if (inside) entries.forEach(({button}, i) => {
            const [x] = button.get_transformed_position();
            const [width] = button.get_transformed_size();
            const d = Math.abs(px - x - width / 2);
            if (d < distance) { distance = d; nearest = i; }
        });
        entries.forEach(({entry}, i) => {
            const scale = nearest < 0 ? 1 : 1 + 0.65 * Math.exp(-Math.pow(i - nearest, 2) / 1.25);
            if (Math.abs(entry.target - scale) < 0.005) return;
            if (!entry.configured) {
                entry.icon.x_align = Clutter.ActorAlign.CENTER;
                entry.icon.y_align = Clutter.ActorAlign.CENTER;
                entry.icon.set_pivot_point(0.5, 0.5);
                entry.configured = true;
            }
            entry.target = scale;
            const size = Math.round(entry.base * scale);
            entry.bin.ease({width: size, height: size, duration: 150,
                mode: Clutter.AnimationMode.EASE_OUT_QUAD});
            entry.icon.ease({scale_x: scale, scale_y: scale, duration: 150,
                mode: Clutter.AnimationMode.EASE_OUT_QUAD});
        });
    }
    disable() {
        if (this.timer) GLib.source_remove(this.timer);
        this.timer = 0;
        if (this.items) this.items.forEach(entry => {
            entry.icon.disconnect(entry.destroyId);
            if (!entry.configured) return;
            entry.bin.remove_all_transitions();
            entry.icon.remove_all_transitions();
            entry.bin.set_size(-1, -1);
            entry.icon.set_scale(1, 1);
            entry.icon.x_align = entry.xAlign;
            entry.icon.y_align = entry.yAlign;
            entry.icon.set_pivot_point(...entry.pivot);
        });
        this.items = null;
    }
};
