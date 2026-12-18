# Interactive boot preview

From the repository root:

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory preview
```

Open http://127.0.0.1:8765/. Use Right Arrow to cycle Linux, Windows, Advanced options and Firmware, wrapping back to Linux. Hover/click also selects; `B` switches the backdrop, and `H` hides the preview control. `?clean=1&selected=windows` starts with Windows selected and no preview tools.

Serve over localhost instead of opening the HTML as a file: the canvas renderer needs same-origin access to the reference image's pixels. This is a visual preview and does not execute boot actions. The actual GRUB implementation uses the four rendered states in `boot/assets/`.
