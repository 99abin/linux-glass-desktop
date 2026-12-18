# Native boot chooser

The boot interface uses a small custom GRUB command and four rendered states from the approved browser preview. It has no browser dependency at boot. Glass shading is pre-rendered over black; there is no live CSS backdrop blur before the OS starts.

## Prepare without root

Install `gcc`, `binutils`, `grub-mkimage`, `grub-script-check`, the x86_64 EFI GRUB modules/configuration header and `mokutil`. On Ubuntu 22.04 the dependency helper's `--boot` mode supplies them.

```bash
/usr/bin/python3 scripts/prepare-boot.py
```

This downloads GRUB 2.06 source headers, verifies the pinned SHA-256, builds the module, discovers current boot entry identifiers and records current module fingerprints. It writes only a new local package, normally in `~/.local/state/linux-glass-desktop/boot-package/`.

For offline preparation, pass `--source-archive /path/to/grub-2.06.tar.xz`. For another state location, use `--output /an/empty/directory`. Existing package directories are not overwritten.

Expected GRUB source SHA-256:

```text
b79ea44af91b93d17cd3fe80bdae6ed43770678a9a5ae192ccea803ebb657ee1
```

The detector requires four existing standard entries: a `gnulinux-simple-*` Linux entry, its `gnulinux-advanced-*` submenu, an `osprober-efi-*` Windows entry and `uefi-firmware`. It stops if these do not exist. Fedora BLS-only configurations, systems without Windows and other boot layouts need adaptation; no missing OS entry is fabricated.

## Apply with root

Run the command printed by preparation, for example:

```bash
sudo bash "$HOME/.local/state/linux-glass-desktop/boot-package/install.sh"
```

It checks that Secure Boot is disabled, verifies files and GRUB compatibility, saves the current boot configuration, installs its own asset directory and generator, runs `update-grub`, and validates the result. No reboot is performed automatically.

Files added:

- `/boot/grub/glass-menu/`
- `/etc/grub.d/42_glass_menu`
- `/etc/default/grub.d/99-glass-menu.cfg`

It does not run `grub-install`, replace an EFI executable, alter Windows, change firmware boot order or remount the EFI partition. The existing OS generators and entry source are retained. The selected entry is dispatched through normal GRUB handling, rather than duplicated kernel or Windows loader commands.

## Keyboard

**Right Arrow:** Linux → Windows → Advanced options → Firmware → Linux. Repeated presses keep wrapping. **Enter** selects. **Down** and **Tab** also cycle forward. **Esc** returns to the original GRUB menu.

The custom command resets the nested Advanced submenu timeout so selecting it opens recovery/kernel choices and waits. In that standard submenu use Down and Enter. The original menu's own key behavior is retained after Esc.

## Updates and recovery

The installed generator compares the current GRUB modules with the tested fingerprints. If a GRUB update changes them, it leaves the original menu available and omits the custom selector until rebuilt. Preparation must be rerun and the new package reviewed before reinstallation.

The installer prints a restore command under:

```text
/boot/grub/glass-menu-backups/<timestamp>/restore.sh
```

That script restores prior menu files/settings and regenerates current kernel entries; the saved original `grub.cfg` is retained as a fallback if generation fails. Keep the printed command. Esc in the custom menu is the immediate route to the normal menu without uninstalling.

A physical boot with each installed OS has to be checked on the target device. The repository's recorded tests validate module behavior and dispatch in a UEFI VM with dummy boot entries.
