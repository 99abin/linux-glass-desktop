# Desktop setup

## Default appearance

The surfaces use charcoal `#111827` with approximately 60% opacity, pale text, purple selection accents and SVG reflection rims. Blur effects are disabled for applications and both bars. The bar components are disabled entirely so zero-radius background layers do not remain active and trigger unnecessary repaints. The Blur My Shell extension remains installed because its panel/dock styling is still useful. Overview and lock-screen behavior are not replaced by the no-blur application setting.

The configuration is exported from the final working setup, including the nested power-menu background correction. Older blur-heavy iterations and backups were not exported as active defaults.

## Installed user files

- `~/.config/gtk-3.0/gtk.css`: a marked, replaceable theme block appended to existing CSS.
- `~/.config/gtk-3.0/glass-*.svg`: reflection assets.
- `~/.config/gtk-3.0/glass-terminal/`: terminal source, local Bash entry point and prompt.
- `~/.local/share/applications/`: Glass Terminal, the user-level terminal override and an Original GNOME Terminal launcher.
- `~/.local/share/gnome-shell/extensions/`: the five pinned extension copies in this repository.
- Optional wallpaper: `~/.local/share/linux-glass-desktop/wallpaper.jpg`.

The scripts honor XDG config/data/state directories and expand path templates for the target user. They do not overwrite `.bashrc`: the Glass shell entry point sources the user's existing `.bashrc`, then applies its own prompt in Glass sessions only.

A separate, deterministic native GNOME Terminal profile is also created when that application's schemas are installed. Other existing native profiles remain available.

## Settings

`config/settings.json` contains curated appearance settings, not a complete dconf dump. It covers the dock, panel hiding, battery percentage, desktop Home icon visibility, screenshot shortcut and window effects. Terminal shortcut registration preserves unrelated existing custom shortcuts. Existing dock favorites are retained, with the native terminal favorite redirected to Glass Terminal if present.

The installer enables the bundled extension UUIDs without disabling unrelated extensions. It does not restart GNOME Shell automatically. Log out and back in to activate the installed copies cleanly.

## Terminal controls

- New session: **Ctrl+Shift+T** or `+`.
- Switch session: click a tab or **Ctrl+PageUp / Ctrl+PageDown**.
- Search: **Ctrl+Shift+F**.
- Close session: **Ctrl+Shift+W** or its close button.
- Plain window controls: **×**, **□**, **−**.

The app asks before closing a session with a foreground process. It uses GTK3/VTE rather than a web terminal.

## Components and local modifications

| Extension | Pinned version | Local role |
| --- | --- | --- |
| Blur My Shell | 47 | Existing panel/dock style blocks; panel/dock/app blur effects disabled |
| Hide Top Bar | 114 | `glassLayoutDensePacked.js` entry point; compact top-right layout, hover sensor, reflection/menu CSS |
| Dash Animator | 5, locally replaced entry point | `smoothMagnifier2.js`; native dock icon scaling and high-resolution textures |
| Compiz windows effect | 21 | Dragging wobble; additional resize/maximize effects disabled |
| Compiz alike magic lamp | 17 | Minimize/restore animation |

Ubuntu Dock itself is supplied by the OS, not copied into this repository. A compatible Dash to Dock installation can provide its schema on another GNOME 42 system.

Updating an extension from its upstream distribution may replace local modifications. Keep this repository and reapply only on a compatible Shell version. A new installation creates another backup rather than deleting the previous one.

The local [music sidebar](sidebar.md) adds right-edge playlists and a separate GStreamer playback service. It preserves the existing bar styles, disabled blur effects, and auto-hide settings.

A monochrome lightning bolt appears beside the battery percentage while UPower reports active charging. It updates automatically when charging starts or stops and does not restore the hidden battery glyph.
