# Compatibility and changing OS

| Target | Support |
| --- | --- |
| Ubuntu 22.04 / GNOME 42 / X11 | Full profile's tested baseline |
| Another GNOME 42 Linux distribution | Potentially reusable after installing GTK3/VTE, compatible Ubuntu Dock/Dash to Dock and dependencies; not hardware-verified here |
| GNOME 43–44 | Some upstream packages list support, but the combined custom profile is not validated; full installer stops |
| GNOME 45+ | Shell extension module/API changes require porting; use the GTK3 terminal independently where dependencies are available |
| GTK4/libadwaita Nautilus | The GTK3 file-manager CSS does not style this application |
| Wayland | Do not assume the X11 window effects or per-window transparency behave identically; full baseline is X11 |
| KDE, Xfce, Windows, macOS | GNOME panel/dock settings and extensions do not transfer; source/artwork can be adapted, but this installer does not configure those desktops |
| x86_64 UEFI / GRUB 2.06 / Secure Boot disabled | Optional boot chooser's tested target |
| GRUB 2.12+, BIOS, ARM, rEFInd, systemd-boot or Secure Boot enabled | Boot installer is not supported; it must be ported and tested instead of forcing this module into those systems |

## Migration checklist

1. Identify the new desktop, session type, GRUB version and boot mode.
2. Clone the repository and run `scripts/manage.py doctor`.
3. Use `--terminal-only` if the shell profile is incompatible. GTK3 window styling cannot change a GTK4 app.
4. Install the full profile only after its prerequisites match; log out and back in.
5. Import the optional keyboard preset only if the new keyboard needs it, using the new device name.
6. Rebuild and prepare the boot package on the new machine. Do not copy the old machine's `grub.cfg`, root UUIDs or fingerprint manifest.
7. Verify the appearance and keyboard physically after the first restart. Emulator results are not a substitute for this firmware test.

The repository preserves the final customization and its implementation, not an image of the entire operating system. Browser sessions, installed application binaries, credentials, existing shell environment, personal favorites and network profiles are intentionally not exported.
