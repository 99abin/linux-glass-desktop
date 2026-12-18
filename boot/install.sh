#!/bin/bash
set -euo pipefail
base=$(cd -- "$(dirname -- "$0")" && pwd)
if [ "$(id -u)" -ne 0 ]; then
  echo "Administrator access is required. Run: sudo bash '$base/install.sh'" >&2
  exit 1
fi
exec 9>/run/lock/glass-menu-install.lock
flock -n 9 || { echo 'Another glass-menu installation is running.' >&2; exit 1; }
[ -d /sys/firmware/efi ] || { echo 'This package is for UEFI boot.' >&2; exit 1; }
[ "$(uname -m)" = x86_64 ] || { echo 'This module requires x86_64.' >&2; exit 1; }
if ! mokutil --sb-state | grep -q '^SecureBoot disabled'; then
  echo 'Secure Boot must remain disabled for this custom GRUB module. Nothing was installed.' >&2
  exit 1
fi
# Verify both the payload and the precise installed GRUB modules tested in QEMU.
(cd "$base" && sha256sum --quiet -c SHA256SUMS)
sha256sum --quiet -c "$base/host-modules.sha256"
python3 "$base/verify_entries.py" /boot/grub/grub.cfg
grub-script-check "$base/menu.cfg"
[ "$(df -Pk /boot/grub | awk 'NR==2 {print $4}')" -gt 20480 ] || { echo 'Insufficient free space in /boot.' >&2; exit 1; }
[ ! -L /boot/grub/glass-menu ] || { echo 'Unexpected symbolic link at theme destination.' >&2; exit 1; }
stamp=$(date +%Y%m%d-%H%M%S)
backup="/boot/grub/glass-menu-backups/$stamp"
install -d -m 0755 "$backup"
cp -a /boot/grub/grub.cfg "$backup/grub.cfg.saved"
if [ -e /etc/grub.d/42_glass_menu ]; then cp -a /etc/grub.d/42_glass_menu "$backup/hook.saved"; fi
if [ -e /etc/default/grub.d/99-glass-menu.cfg ]; then cp -a /etc/default/grub.d/99-glass-menu.cfg "$backup/defaults.saved"; fi
install -m 0700 "$base/restore-template.sh" "$backup/restore.sh"
# Prepare a complete asset directory before changing the active configuration.
stage="/boot/grub/.glass-menu-stage-$stamp-$$"
install -d -m 0755 "$stage"
printf '%s\n' "$backup" > "$stage/.installation-backup"
install -m 0644 "$base/build/glass_menu.mod" "$stage/glass_menu.mod"
install -m 0644 "$base/menu.cfg" "$stage/menu.cfg"
install -m 0644 "$base/host-modules.sha256" "$stage/host-modules.sha256"
for index in 0 1 2 3; do install -m 0644 "$base/assets/state$index.png" "$stage/state$index.png"; done
rollback() {
  code=$?
  trap - ERR
  echo 'Installation did not finish; restoring the saved boot configuration.' >&2
  bash "$backup/restore.sh" || echo "Restore needs attention: sudo bash '$backup/restore.sh'" >&2
  exit "$code"
}
trap rollback ERR
if [ -d /boot/grub/glass-menu ]; then mv /boot/grub/glass-menu "$backup/theme.saved"; fi
mv "$stage" /boot/grub/glass-menu
install -d -m 0755 /etc/default/grub.d
install -m 0755 "$base/42_glass_menu" /etc/grub.d/42_glass_menu
install -m 0644 "$base/99-glass-menu.cfg" /etc/default/grub.d/99-glass-menu.cfg
update-grub 2>&1 | tee "$backup/update-grub.log"
grub-script-check /boot/grub/grub.cfg
python3 "$base/verify_entries.py" /boot/grub/grub.cfg
grep -q 'glass_menu \$prefix/glass-menu' /boot/grub/grub.cfg
sync
trap - ERR
echo
echo 'Installed the glass boot menu. It will appear on the next restart.'
echo 'Right Arrow: Linux -> Windows -> Advanced options -> Firmware -> Linux.'
echo 'Enter selects. Esc opens the original GRUB menu. Down also cycles forward.'
echo "Restore command: sudo bash '$backup/restore.sh'"
echo 'No EFI loader, firmware boot order, Windows files, or OS partitions were changed.'
