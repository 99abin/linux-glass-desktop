/* Rounded static wallpaper blur for GNOME Shell 42. */
'use strict';
const {Clutter, GObject, GLib, Shell, St, Meta} = imports.gi;
const Main = imports.ui.main;
const MASK_SOURCE = `
uniform sampler2D tex;
uniform float uWidth;
uniform float uHeight;
uniform float uRadius;
void main() {
    vec2 size = vec2(uWidth, uHeight);
    vec2 p = cogl_tex_coord_in[0].st * size;
    float r = min(uRadius, min(size.x, size.y) * 0.5);
    vec2 q = abs(p - size * 0.5) - (size * 0.5 - vec2(r));
    float d = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - r;
    float coverage = 1.0 - smoothstep(-0.7, 0.7, d);
    cogl_color_out = texture2D(tex, cogl_tex_coord_in[0].st) * coverage;
}`;
const RoundedMask = GObject.registerClass({
    GTypeName: 'CodexGlassTopbarRoundedMask42V2'
}, class RoundedMask extends Clutter.ShaderEffect {
    _init() {
        super._init({shader_type: Clutter.ShaderType.FRAGMENT_SHADER});
        this.set_shader_source(MASK_SOURCE);
    }
    vfunc_paint_target(node = null, context = null) {
        const actor = this.get_actor();
        if (actor) {
            this.set_uniform_value('tex', 0);
            this.set_uniform_value('uWidth', Math.max(1, actor.width) - 0.000001);
            this.set_uniform_value('uHeight', Math.max(1, actor.height) - 0.000001);
            const radius = Main.panel.get_theme_node().get_border_radius(St.Corner.TOPLEFT);
            this.set_uniform_value('uRadius', Math.max(1, radius) - 0.000001);
        }
        if (node && context) super.vfunc_paint_target(node, context);
        else if (node) super.vfunc_paint_target(node);
        else super.vfunc_paint_target();
    }
});
let holder = null;
let container = null;
let wallpaper = null;
let blur = null;
let sourceActor = null;
let sourceSignal = 0;
let signals = [];
let idle = 0;

function connect(actor, name, callback) {
    signals.push([actor, actor.connect(name, callback)]);
}
function queueUpdate() {
    if (!idle) idle = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
        idle = 0;
        update();
        return GLib.SOURCE_REMOVE;
    });
}
function update() {
    if (!container) return;
    const panel = Main.panel;
    const monitor = Main.layoutManager.primaryMonitor;
    if (!monitor || panel.width < 1 || panel.height < 1) return;
    container.set_position(panel.x, panel.y);
    container.set_size(panel.width, panel.height);
    const [px, py] = panel.get_transformed_position();
    wallpaper.set_position(monitor.x - px, monitor.y - py);
    wallpaper.set_size(monitor.width, monitor.height);
    const children = Main.layoutManager._backgroundGroup.get_children();
    const bg = children[children.length - monitor.index - 1];
    if (bg && bg !== sourceActor) {
        if (sourceActor && sourceSignal) {
            try { sourceActor.disconnect(sourceSignal); } catch (_) { }
        }
        sourceActor = bg;
        sourceSignal = bg.connect('notify::content', queueUpdate);
    }
    if (sourceActor) wallpaper.set_content(sourceActor.get_content());
    container.queue_redraw();
}
function enable() {
    if (container) return;
    container = new St.Widget({
        name: 'rounded-glass-topbar-backdrop',
        reactive: false,
        clip_to_allocation: true,
    });
    wallpaper = new Meta.BackgroundActor();
    blur = new Shell.BlurEffect({mode: Shell.BlurMode.ACTOR, sigma: 65, brightness: 1.0});
    wallpaper.add_effect(blur);
    container.add_child(wallpaper);
    container.add_effect(new RoundedMask());
    // Zero-size holder keeps the backdrop out of the panel's vertical layout.
    holder = new St.Widget({width: 0, height: 0, reactive: false});
    holder.add_child(container);
    Main.layoutManager.panelBox.insert_child_at_index(holder, 0);
    connect(Main.panel, 'notify::allocation', queueUpdate);
    connect(Main.panel, 'style-changed', queueUpdate);
    connect(Main.layoutManager.panelBox, 'notify::position', queueUpdate);
    connect(Main.layoutManager, 'monitors-changed', queueUpdate);
    connect(Main.layoutManager._backgroundGroup, 'actor-added', queueUpdate);
    connect(Main.layoutManager._backgroundGroup, 'actor-removed', queueUpdate);
    update();
    queueUpdate();
}
function disable() {
    if (idle) { GLib.source_remove(idle); idle = 0; }
    for (const [actor, id] of signals) {
        try { actor.disconnect(id); } catch (_) { }
    }
    signals = [];
    if (sourceActor && sourceSignal) {
        try { sourceActor.disconnect(sourceSignal); } catch (_) { }
    }
    sourceActor = null;
    sourceSignal = 0;
    if (holder) holder.destroy();
    else if (container) container.destroy();
    holder = null;
    container = null;
    wallpaper = null;
    blur = null;
}
