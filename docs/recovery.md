# Restore and troubleshooting

## Desktop rollback

Each installation creates a private backup directory under `$XDG_STATE_HOME/linux-glass-desktop/backups/`, defaulting to `~/.local/state/linux-glass-desktop/backups/`. It contains prior managed files, prior user settings and a manifest. This directory is local and is not committed to GitHub.

```bash
/usr/bin/python3 scripts/manage.py restore '/exact/path/printed/by/install'
```

Restore checks for later file/setting edits before changing anything. If it reports a conflict, inspect that file or setting. `--force` explicitly replaces those later edits with the recorded backup. Log out and back in after restoring shell extension copies.

The installer also rolls its own transaction back if it fails during installation. Backups are retained for inspection.

## GNOME updated

Do not force a GNOME 42 profile into a different Shell release. Keep the terminal-only pieces, restore the shell-specific profile if needed, then port/test the custom extensions. The old, pinned source remains available in this repository even if the system package updates.

## Power menu has a pale submenu

The parent menu and `.popup-sub-menu` have separate backgrounds. The final Hide Top Bar stylesheet includes a dark nested-menu rule and readable foreground colors. Confirm the customized extension version is loaded, then log out and back in. An upstream reinstall may have replaced that stylesheet.

## Transparency looks solid

Confirm the intended app is GTK3 and the session is the supported X11 baseline. New GTK4/libadwaita applications do not use the GTK3 stylesheet. The profile intentionally has no blur; a sharp background visible through a window is expected.

## Terminal startup prints errors

The Glass shell sources your existing `.bashrc`. Errors from missing ROS/SDK/environment files belong to that existing shell setup; no copy of the original laptop's `.bashrc` is included here. Fix those source paths in your own environment.

## Boot selector fails to load

Use the normal GRUB menu if it appears. A changed entry ID, missing artwork, module mismatch or enabled Secure Boot should prevent the custom chooser from loading. Restore with the command printed by the privileged installer, or prepare a new package against the new GRUB version only after that version is supported and tested. Do not copy another machine's generated boot package.
