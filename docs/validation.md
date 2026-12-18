# Validation

## Portable desktop installer

Run:

```bash
/usr/bin/python3 -m unittest discover -s tests -v
```

The tests use a private temporary home directory, including a path with spaces, and an in-memory settings backend. They verify:

- Full installation and restoration without touching the real desktop.
- Preservation of existing GTK CSS, unrelated shortcuts, dock favorites and extensions.
- The no-blur defaults for applications and both bars.
- Strict compilation of the bundled GSettings schemas.
- Reinstallation without duplicate CSS blocks, plus restoring both backup levels.
- Refusal to overwrite edits made after installation.
- Rollback of files and settings after an injected settings failure.
- Discovery of two different synthetic machines' boot IDs and GRUB syntax validation.

`doctor` separately checks the actual environment without applying the profile. The portable boot-preparation command was tested on the original device with the pinned source archive: it rebuilt a byte-identical module to the previously UEFI-tested module.

## Native boot implementation

Before the original installation, the compiled EFI module was exercised under QEMU/OVMF, without attaching host OS disks. The checks covered:

- Pixel-exact rendered states at 1920×1080 and scaled output at 1280×720.
- Two complete Right Arrow cycles with wraparound.
- Enter dispatch to dummy Linux, Windows and Firmware entries.
- Advanced opening a kernel/recovery submenu and waiting, then dispatching on Enter.
- Esc returning to the original menu without starting an entry.

The privileged installer was also tested against a private mock filesystem for successful installation/restore and a forced `update-grub` failure. The failure restored the prior theme, generator, defaults and GRUB configuration.

These tests do not claim that another device's firmware, GPU, physical keyboard or installed Windows/Linux boot paths have been verified. Those need a target-device restart after installation. The boot chooser uses existing GRUB entries for that reason.

## Appearance evidence

The appearance assets are the clean approved preview states in `boot/assets/`. Personal desktop screenshots, terminal logs and chat images are not part of this repository.
