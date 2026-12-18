# Sources, licenses and local modifications

The repository's custom scripts, custom extension adapters and GRUB command are distributed under GPL-3.0-or-later. Upstream packages retain their notices and license files.

| Component | Upstream | License / source notes |
| --- | --- | --- |
| Blur My Shell | https://github.com/aunetx/blur-my-shell | GPL-3.0; bundled version 47; custom panel/dock CSS retained |
| Hide Top Bar | https://gitlab.gnome.org/tuxor1337/hidetopbar | GPL-3.0; version 114; local compact layout adapter and styling |
| Dash Animator / Glass Dock Magnification | https://github.com/icedman/dash-animator | Upstream GPL license retained; version 5 metadata; local native-actor magnifier entry point replaces the original animator |
| Compiz windows effect | https://github.com/hermes83/compiz-windows-effect | Upstream GPL license retained; version 21 |
| Compiz alike magic lamp | https://github.com/hermes83/compiz-alike-magic-lamp-effect | Upstream GPL license retained; version 17 |
| GRUB | https://www.gnu.org/software/grub/ | GPL-3.0-or-later; the custom command's full source and build script are included; preparation fetches the pinned GRUB 2.06 source archive for headers |

Local modifications are present in the extension copies to preserve the final desktop, including `glassLayoutDensePacked.js`, `smoothMagnifier2.js`, their entry points, SVG reflection assets and stylesheet sections. They are not claimed to be unmodified upstream releases.

## Artwork and fonts

- **Tux:** original character/illustration by **Larry Ewing**, created with **The GIMP**. The boot appearance uses a user-supplied shaded rendition of Tux and generated material/preview states based on it. The [original attribution source](https://isc.tamu.edu/~lewing/linux/) and [Wikimedia's shaded Tux record](https://commons.wikimedia.org/wiki/File:Tux-shaded.svg) document the original credit/permission context. Artwork is not relicensed as original custom code here.
- **Windows mark:** identifies Microsoft Windows; Microsoft owns its marks. This is an independent personal theme, not an official Microsoft product.
- **Ubuntu font:** included only for the local preview. Its copyright and Ubuntu Font Licence are preserved in `preview/assets/ubuntu-font-copyright.txt`; the font is not covered by the repository's code license.
- **Blue wallpaper:** supplied by the repository owner during customization and included as the requested personal wallpaper asset. No independent authorship or separate third-party license is asserted by the installer. You may omit `--wallpaper` or provide your own replacement image.

The original image used for the Tux material is preserved unchanged under `preview/assets/tux-lighting-reference.png`. The preview renderer removes the connected white background at runtime and preserves the original lighting while applying fixed translucency and a subtle smoky floor to black areas.
