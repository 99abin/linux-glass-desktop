# Linux Glass Desktop

A reproducible copy of my Linux desktop customization: dark transparent windows, shaded glass reflections, a compact top-right panel, a bottom dock, animated windows, and a matching four-choice boot menu.

**The current desktop profile has no blur.** Transparency, reflection edges, auto-hide, dock magnification, wobbly dragging and the genie minimize/restore animation remain enabled.

![Boot menu with Linux selected](boot/assets/state0.png)

## What is included

| Component | Behavior |
| --- | --- |
| Glass Terminal | One header row; ×, □, − controls; working search, menus and sessions; connected browser-style tabs; purple directory/time prompt |
| Files / Nautilus | Dark transparent GTK3 surfaces, pale text and shaded reflection edges |
| Context menus | Matching dark GTK menus, desktop menus and readable GNOME power submenus |
| Top panel | Compact layout at the top-right edge, hover reveal, battery percentage and packed controls |
| Bottom dock | Bottom-center, automatic hiding, hover reveal and smooth high-resolution icon magnification |
| Window animations | Wobble on dragging; genie minimize and restore |
| Keyboard | Ctrl+Alt+T opens Glass Terminal; Super+S opens GNOME's screenshot UI |
| Broken-arrow preset | Optional input-remapper profile for the original laptop's broken Up and Left keys |
| Boot menu | Linux, Windows, Advanced options, Firmware; **Right Arrow cycles through all four and wraps**; Enter selects; Esc returns to standard GRUB |
| Preview and artwork | Local interactive boot-menu preview and the supplied blue wallpaper |

## Tested system

The complete shell profile targets **Ubuntu 22.04, GNOME Shell 42.9, X11**. The optional boot module targets **x86_64 UEFI, GRUB 2.06, Secure Boot disabled**, with standard Linux/Windows/Advanced/Firmware entries.

This is not a universal theme installer for Windows, KDE, or every GNOME release. [Compatibility and migration](docs/compatibility.md) explains which pieces can be reused elsewhere. Unsupported GNOME releases are rejected before a full desktop installation changes files.

## Restore the desktop on another machine

```bash
git clone https://github.com/99abin/linux-glass-desktop.git
cd linux-glass-desktop

# Ubuntu 22.04 only; installs dependencies, not the theme.
sudo bash scripts/install-dependencies.sh

# Inspect compatibility without changing the desktop.
/usr/bin/python3 scripts/manage.py doctor
/usr/bin/python3 scripts/manage.py install --dry-run

# Run as your normal user. Omit --wallpaper to keep the existing wallpaper.
/usr/bin/python3 scripts/manage.py install --wallpaper
```

Log out and back in once to load the copied shell extensions. The installer prints its backup directory and a restore command. Existing custom shortcuts and unrelated extensions are retained. No GitHub credentials, browser profiles, Wi-Fi networks, personal shell configuration or machine-specific boot IDs are part of this repository.

For just the GTK3 terminal and its styling:

```bash
/usr/bin/python3 scripts/manage.py install --terminal-only
```

See [desktop setup](docs/desktop.md) for controls and the exact files/settings changed.

## Install the actual boot menu separately

Desktop setup never modifies GRUB. On a compatible UEFI/GRUB 2.06 system:

```bash
sudo bash scripts/install-dependencies.sh --boot  # Ubuntu 22.04 dependencies
/usr/bin/python3 scripts/prepare-boot.py
sudo bash "$HOME/.local/state/linux-glass-desktop/boot-package/install.sh"
```

The preparation step builds the module against the installed GRUB configuration, discovers that machine's current boot entry IDs, and records its module fingerprints. Those generated machine-specific files stay in local state, outside Git.

The privileged installer creates a backup and validates the resulting GRUB configuration. It does not replace EFI loaders or change firmware boot order. After success, restart manually.

**Right Arrow:** Linux → Windows → Advanced options → Firmware → Linux. **Enter:** select. **Esc:** original GRUB menu. Advanced options opens the existing kernel/recovery submenu and waits.

Read [boot setup and recovery](docs/boot-menu.md) before using it on a different OS or bootloader version.

## Backup and undo

Every desktop installation records a timestamped backup under `~/.local/state/linux-glass-desktop/backups/` (or `$XDG_STATE_HOME`). Use the exact command printed after installation:

```bash
/usr/bin/python3 scripts/manage.py restore '/path/to/backup'
```

If a managed file or setting changed afterward, restore stops before overwriting it. Inspect the change before using `--force`. [Recovery details](docs/recovery.md) also cover boot-menu rollback and extension updates.

## Optional keyboard and trackpad setup

The broken-arrow mapping is **not installed by default**. Choose the correct physical device in input-remapper and follow [keyboard setup](docs/input.md). Healthy keyboards do not need it.

For Figma desktop/web, hold **Ctrl** and scroll with **two fingers on the trackpad** to zoom. This profile does not install a universal pinch-to-zoom driver or modify browser profiles.

## Interactive preview

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory preview
```

Open [localhost:8765](http://127.0.0.1:8765/). Right Arrow cycles all four choices. `B` switches the background to inspect transparency; `H` hides the preview control. This website previews the boot menu; it does not launch operating systems.

## Development and checks

```bash
/usr/bin/python3 -m unittest discover -s tests -v
/usr/bin/python3 scripts/manage.py doctor
for file in scripts/*.sh boot/*.sh; do bash -n "$file"; done
```

The desktop tests use a temporary fake home and an in-memory settings backend. They cover reinstalling, restoring existing files/settings, preserved shortcuts, rollback after failure, and refusing to overwrite later edits. Boot configuration tests use synthetic machine IDs. [Validation notes](docs/validation.md) describe the original UEFI emulator tests and the limits of that evidence.

Custom code is GPL-3.0-or-later. Vendored extensions retain their upstream licenses; artwork and font credits are listed in [NOTICES.md](NOTICES.md).

### Optional: Add Music in Files

A folder-specific **Add music** context-menu action for `~/Music` and its subfolders downloads YouTube videos/playlists as MP3, using a monochrome transparent GTK dialog with progress, cancellation and retry. See [installation and usage](docs/music.md). This has a separate installer and requires the `python3-nautilus` system package.

### Right-edge music sidebar

Reveal the monochrome glass music button from the right edge, hover it for `~/Music` playlists, and **click** a playlist's triangle for Play / Shuffle play. Three-dot buttons open a song list with Add Music and song counts; choose any song to start there. The current-track card moves left as panels open. See [behavior, installation and playback controls](docs/sidebar.md).

### Optional: DOCX → PDF in Files

Right-click a DOCX file and choose **Convert → PDF** to create a PDF beside it. Original Word files and existing PDFs are preserved. See [installation and behavior](docs/docx-pdf.md).
