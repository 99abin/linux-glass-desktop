/* Compact top-right layout for GNOME Shell 42 / Hide Top Bar 114. */
'use strict';
const {GLib, St, Clutter, Shell} = imports.gi;
const Main = imports.ui.main;
const ExtensionUtils = imports.misc.extensionUtils;
const Me = ExtensionUtils.getCurrentExtension();
const Visibility = Me.imports.panelVisibilityManager;
let manager = null;
let settings = null;
let edgeSensor = null;
let monitorSignal = 0;
let layoutIdle = 0;
let saved = null;
let lastOnEdge = false;
let resizeSignals = [];

function geometry() {
    const monitor = Main.layoutManager.primaryMonitor;
    const box = Main.layoutManager.panelBox;
    const panel = Main.panel;
    const left = panel._leftBox.get_preferred_width(-1)[1];
    const center = panel._centerBox.get_preferred_width(-1)[1];
    const right = panel._rightBox.get_preferred_width(-1)[1];
    // GNOME centers the clock between two equally sized side regions.
    // Use the smallest width that fits both sides without clipping controls.
    const width = Math.min(monitor.width - 16,
        Math.max(380, Math.ceil(center + 2 * Math.max(left, right) + 16)));
    box.set_width(width);
    box.set_x(monitor.x + monitor.width - width - 8);
    if (edgeSensor) {
        edgeSensor.set_position(box.x, monitor.y);
        edgeSensor.set_size(width, 2);
    }
    // The original visibility manager owns y and its slide animation.
    if (manager) {
        manager._updateStaticBox();
        manager._updateSettingsMouseSensitive();
    }
}

function queueGeometry() {
    if (!layoutIdle) layoutIdle = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
        layoutIdle = 0;
        geometry();
        return GLib.SOURCE_REMOVE;
    });
}

function onPointer(x, y) {
    if (!manager || Main.sessionMode.isLocked || Main.overview.visible)
        return;
    const monitor = Main.layoutManager.primaryMonitor;
    const box = Main.layoutManager.panelBox;
    const atEdge = x >= box.x && x < box.x + box.width &&
        y >= monitor.y && y <= monitor.y + 2;
    if (atEdge && (!lastOnEdge || !box.visible))
        manager.show(settings.get_double('animation-time-autohide'), 'mouse-enter');
    lastOnEdge = atEdge;
    // The native manager watches pointer leave and holds open active menus.
}

function enable() {
    if (manager)
        return;
    const box = Main.layoutManager.panelBox;
    saved = {x: box.x, width: box.width};
    settings = ExtensionUtils.getSettings('org.gnome.shell.extensions.hidetopbar');
    geometry();
    manager = new Visibility.PanelVisibilityManager(settings, Main.layoutManager.primaryIndex);
    monitorSignal = Main.layoutManager.connect('monitors-changed', () => {
        if (layoutIdle)
            GLib.source_remove(layoutIdle);
        layoutIdle = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
            layoutIdle = 0;
            geometry();
            return GLib.SOURCE_REMOVE;
        });
    });
    for (const actor of [Main.panel._leftBox, Main.panel._centerBox, Main.panel._rightBox])
        resizeSignals.push([actor, actor.connect('notify::width', queueGeometry)]);
    resizeSignals.push([Main.panel, Main.panel.connect('style-changed', queueGeometry)]);
    const tracker = Shell.WindowTracker.get_default();
    resizeSignals.push([tracker, tracker.connect('notify::focus-app', queueGeometry)]);
    edgeSensor = new St.Widget({
        name: 'glass-top-right-hover-zone',
        reactive: true,
        track_hover: true,
        x: box.x,
        y: Main.layoutManager.primaryMonitor.y,
        width: box.width,
        height: 2,
    });
    Main.layoutManager.addChrome(edgeSensor, {affectsStruts: false, trackFullscreen: false});
    edgeSensor.connect('enter-event', () => {
        const [x, y] = global.get_pointer();
        lastOnEdge = false;
        onPointer(x, y);
        return Clutter.EVENT_PROPAGATE;
    });
    // Recompute the pointer barrier after the compact panel has its allocation.
    layoutIdle = GLib.idle_add(GLib.PRIORITY_DEFAULT_IDLE, () => {
        layoutIdle = 0;
        geometry();
        return GLib.SOURCE_REMOVE;
    });
}

function disable() {
    for (const [actor, id] of resizeSignals) {
        try { actor.disconnect(id); } catch (_) { }
    }
    resizeSignals = [];
    if (edgeSensor) {
        Main.layoutManager.removeChrome(edgeSensor);
        edgeSensor.destroy();
        edgeSensor = null;
    }
    if (monitorSignal) {
        Main.layoutManager.disconnect(monitorSignal);
        monitorSignal = 0;
    }
    if (layoutIdle) {
        GLib.source_remove(layoutIdle);
        layoutIdle = 0;
    }
    if (manager) {
        manager.destroy();
        manager = null;
    }
    if (settings) {
        settings.run_dispose();
        settings = null;
    }
    if (saved) {
        const monitor = Main.layoutManager.primaryMonitor;
        Main.layoutManager.panelBox.set_x(monitor.x);
        Main.layoutManager.panelBox.set_width(monitor.width);
        saved = null;
    }
    lastOnEdge = false;
}
