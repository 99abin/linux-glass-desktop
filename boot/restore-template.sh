#!/bin/bash
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then echo 'Run this restore command with sudo.' >&2; exit 1; fi
backup=$(cd -- "$(dirname -- "$0")" && pwd)
target=/boot/grub/glass-menu
if [ -d "$target" ]; then
  if [ -f "$target/.installation-backup" ] && [ "$(cat "$target/.installation-backup")" = "$backup" ]; then
    mv "$target" "$backup/disabled-menu-$(date +%s)"
  elif [ ! -d "$backup/theme.saved" ]; then
    echo 'A different menu is installed; refusing to replace it.' >&2; exit 1
  fi
fi
if [ -d "$backup/theme.saved" ] && [ ! -e "$target" ]; then cp -a "$backup/theme.saved" "$target"; fi
if [ -f "$backup/hook.saved" ]; then
  install -m 0755 "$backup/hook.saved" /etc/grub.d/42_glass_menu
else
  rm -f /etc/grub.d/42_glass_menu
fi
if [ -f "$backup/defaults.saved" ]; then
  install -m 0644 "$backup/defaults.saved" /etc/default/grub.d/99-glass-menu.cfg
else
  rm -f /etc/default/grub.d/99-glass-menu.cfg
fi
install -m 0644 "$backup/grub.cfg.saved" /boot/grub/grub.cfg
if update-grub && grub-script-check /boot/grub/grub.cfg; then
  echo 'Restored the previous menu settings and regenerated current kernel entries.'
else
  install -m 0644 "$backup/grub.cfg.saved" /boot/grub/grub.cfg
  echo 'Restored the saved working GRUB configuration; regeneration did not finish.' >&2
fi
