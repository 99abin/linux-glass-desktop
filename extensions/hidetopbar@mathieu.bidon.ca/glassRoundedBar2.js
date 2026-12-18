'use strict';
const ExtensionUtils = imports.misc.extensionUtils;
const Me = ExtensionUtils.getCurrentExtension();
const Layout = Me.imports.glassLayoutSensor;
const Backdrop = Me.imports.roundedBackdrop2;
function enable() {
    Layout.enable();
    try { Backdrop.enable(); } catch (error) {
        Backdrop.disable();
        logError(error, 'Rounded glass backdrop');
    }
}
function disable() {
    Backdrop.disable();
    Layout.disable();
}
