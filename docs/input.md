# Keyboard, screenshots and trackpad

## Normal shortcuts

- **Ctrl+Alt+T:** Glass Terminal.
- **Super+S:** GNOME screenshot UI. Print remains listed too, even if the physical Print key on the original laptop does not work.
- **Right Arrow in the custom boot menu:** cycle all four choices and wrap.

The desktop installer retains unrelated existing custom shortcut paths instead of replacing the entire list. If another custom binding already uses Ctrl+Alt+T, resolve that duplicate in GNOME Settings.

## Optional broken-arrow preset

The original laptop's physical Up and Left arrows are broken. The included input-remapper 1.4 preset records the Shift+Down / Shift+Right replacement macros, for both Shift keys. It is not enabled by normal desktop installation because another laptop may have a healthy keyboard.

1. Install the input-remapper version appropriate for your OS.
2. Open it and identify the exact physical keyboard device name.
3. Copy the preset using the optional helper:

```bash
/usr/bin/python3 scripts/install-keyboard.py --device 'AT Translated Set 2 keyboard'
```

Use the new machine's actual name, which may differ. Select the preset in input-remapper and test text editing, Shift combinations and arrow behavior before enabling autoload. To register it for a later autoload, rerun with `--autoload`. The helper prints a transaction backup that `scripts/manage.py restore` can undo.

The old XKB autostart remapper was disabled on the original laptop and is not activated here. Do not stack two remappers for the same keys. New input-remapper formats may require importing the mapping through that version's UI rather than copying the 1.4 JSON unchanged.

## Figma without a mouse

Hold **Ctrl** and perform a **two-finger scroll on the trackpad** to zoom in Figma desktop/web. Release Ctrl to return to normal scrolling. This uses the accepted keyboard-plus-trackpad workflow; the profile does not inject a global pinch gesture, modify CAD applications or copy browser profiles.

Touchpad tap, scroll and natural-scroll preferences are stored in the profile where the GNOME schema supports them. Browser/app behavior can differ on another OS.
