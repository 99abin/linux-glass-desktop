// Run the real sidebar lifecycle against deterministic Clutter actor doubles.
// No desktop input, audio playback or GNOME Shell session is needed.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

class Actor {
    constructor(visible = false) {
        Object.assign(this, {visible, opacity: 255, translation_x: 0, x: 0, y: 0,
            width: 56, height: 56, transitions: new Map()});
    }
    show() { this.visible = true; }
    hide() { this.visible = false; }
    set_size(width, height) { Object.assign(this, {width, height}); }
    set_width(width) { this.width = width; }
    set_position(x, y) { Object.assign(this, {x, y}); }
    set_x(x) { this.x = x; }
    set_y(y) { this.y = y; }
    get_transformed_position() { return [this.x + this.translation_x, this.y]; }
    get_transformed_size() { return [this.width, this.height]; }
    remove_transition(property) { this.transitions.delete(property); }
    remove_all_transitions() { this.transitions.clear(); }
    ease(options) {
        for (const property of ['x', 'opacity', 'translation_x']) {
            if (property in options) this.transitions.set(property, options);
        }
    }
    complete() {
        const pending = [...new Set(this.transitions.values())];
        this.transitions.clear();
        for (const options of pending) {
            for (const property of ['x', 'opacity', 'translation_x']) {
                if (property in options) this[property] = options[property];
            }
            if (options.onComplete) options.onComplete();
        }
    }
}

const main = {layoutManager: {primaryMonitor: {x: 0, y: 0, width: 1920, height: 1080}},
    sessionMode: {isLocked: false}, overview: {visible: false}};
const context = {imports: {gi: {St: {}, Gio: {}, Pango: {},
    Clutter: {AnimationMode: {EASE_OUT_QUAD: 1, EASE_IN_QUAD: 2}},
    GLib: {get_monotonic_time: () => 123456}},
    ui: {main, slider: {}}, misc: {extensionUtils: {getCurrentExtension: () => ({})}}},
    global: {get_pointer: () => [500, 500]}};
vm.createContext(context);
const source = process.argv[2] || path.join(__dirname, '../../extensions/glass-music-sidebar@local/extension.js');
vm.runInContext(fs.readFileSync(source, 'utf8') + '\nglobalThis.TestSidebar = Sidebar;', context);

function fixture() {
    const sidebar = new context.TestSidebar();
    Object.assign(sidebar, {_dead: false, _revealed: false, _hiding: false,
        _hideSerial: 0, _listOpen: false, _detailsOpen: false, _detailRequest: 0, _cardTargetX: null,
        _icon: new Actor(), _card: new Actor(), _list: new Actor(),
        _menu: new Actor(), _details: new Actor(), _edge: new Actor(), calls: [],
        _state: {active: true, status: 'paused', position: 100.06, title: 'Test song',
            folder: '/example/playlist', shuffle: true, repeat: 'all'},
        _call(method) { this.calls.push(method); }});
    return sidebar;
}

// Reopen a paused session without any subsequent service tick to rescue it.
{
    const sidebar = fixture();
    const before = JSON.stringify(sidebar._state);
    sidebar._show();
    sidebar._icon.complete(); sidebar._card.complete();
    sidebar._hide();
    sidebar._icon.complete(); sidebar._card.complete();
    assert.equal(sidebar._card.visible, false);
    sidebar._show();
    sidebar._icon.complete(); sidebar._card.complete();
    assert.equal(sidebar._card.visible, true);
    assert.equal(sidebar._card.opacity, 255, 'Reopened paused controls must be visible');
    assert.equal(JSON.stringify(sidebar._state), before, 'Playlist and paused position must survive hiding');
    assert.deepEqual(sidebar.calls, ['GetState', 'GetState']);
}

// Opening playlists during fade-in must not cancel the playback card's opacity.
{
    const sidebar = fixture();
    sidebar._show();
    sidebar._listOpen = true;
    sidebar._list.show();
    sidebar._layout(true);
    sidebar._card.complete();
    assert.equal(sidebar._card.opacity, 255, 'Moving the card left must preserve its fade-in');
    assert.equal(sidebar._card.x, 1240);
}
// The song panel pushes playback farther left and participates in slide-out.
{
    const sidebar = fixture();
    sidebar._show(); sidebar._icon.complete(); sidebar._card.complete();
    sidebar._listOpen = true; sidebar._list.show();
    sidebar._detailsOpen = true; sidebar._details.show();
    sidebar._layout(true); sidebar._card.complete();
    assert(sidebar._card.x + sidebar._card.width < sidebar._details.x);
    assert(sidebar._details.x + sidebar._details.width < sidebar._list.x);
    sidebar._hide();
    for (const actor of [sidebar._icon, sidebar._list, sidebar._details, sidebar._card]) actor.complete();
    assert.equal(sidebar._details.visible, false);
    assert.equal(sidebar._detailsOpen, false);
}
console.log('Paused-session, overlapping animations, and playlist-detail layout checks passed.');
