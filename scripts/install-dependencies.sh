#!/bin/bash
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then echo 'Run this dependency command with sudo.' >&2; exit 1; fi
. /etc/os-release
if [ "${ID:-}" != ubuntu ] || [ "${VERSION_ID:-}" != 22.04 ]; then
  echo 'This package list is tested on Ubuntu 22.04. See docs/compatibility.md for other systems.' >&2
  exit 1
fi
apt-get update
apt-get install git python3 python3-gi gir1.2-gtk-3.0 gir1.2-vte-2.91 libglib2.0-bin gnome-shell-extension-ubuntu-dock
if [ "${1:-}" = --boot ]; then apt-get install gcc binutils grub-efi-amd64-bin mokutil; fi
