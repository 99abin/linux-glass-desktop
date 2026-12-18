'use strict';

// Use the supplied Tux's actual light/shadow field. Do not approximate its
// forehead, belly, feet, or beak lighting with generic radial gradients.
(async function renderTuxMaterial() {
  const canvas = document.querySelector('.tux-material');
  const context = canvas.getContext('2d');
  const source = new Image();
  source.src = 'assets/tux-lighting-reference.png';
  try {
    await source.decode();
    const width = source.naturalWidth;
    const height = source.naturalHeight;
    const scratch = document.createElement('canvas');
    scratch.width = width;
    scratch.height = height;
    const pixelsContext = scratch.getContext('2d', {willReadFrequently: true});
    pixelsContext.drawImage(source, 0, 0);
    const pixels = pixelsContext.getImageData(0, 0, width, height);
    const rgba = pixels.data;
    const count = width * height;
    const outside = new Uint8Array(count);
    const queue = new Int32Array(count);
    let read = 0;
    let write = 0;
    const enqueue = index => {
      if (outside[index]) return;
      const at = index * 4;
      // Flood only the connected white backdrop. White eyes and belly remain.
      if (rgba[at] < 238 || rgba[at + 1] < 238 || rgba[at + 2] < 238) return;
      outside[index] = 1;
      queue[write++] = index;
    };
    for (let x = 0; x < width; x++) {
      enqueue(x);
      enqueue((height - 1) * width + x);
    }
    for (let y = 0; y < height; y++) {
      enqueue(y * width);
      enqueue(y * width + width - 1);
    }
    while (read < write) {
      const at = queue[read++];
      const x = at % width;
      if (x > 0) enqueue(at - 1);
      if (x + 1 < width) enqueue(at + 1);
      if (at >= width) enqueue(at - width);
      if (at + width < count) enqueue(at + width);
    }
    for (let i = 0; i < count; i++) {
      const at = i * 4;
      if (outside[i]) {
        rgba[at + 3] = 0;
        continue;
      }
      // Keep the reference's colored regions, but give neutral black areas a
      // subtle smoky glass floor so the head, body and flippers remain visible
      // on a black backdrop. The monotonic lift retains the source highlights.
      const darkest = Math.min(rgba[at], rgba[at + 1], rgba[at + 2]);
      const brightest = Math.max(rgba[at], rgba[at + 1], rgba[at + 2]);
      if (brightest < 112 && brightest - darkest < 30) {
        const lift = Math.max(0, 1 - brightest / 112);
        rgba[at] += 27 * lift;
        rgba[at + 1] += 31 * lift;
        rgba[at + 2] += 39 * lift;
      }
      const x = i % width;
      const y = Math.floor(i / width);
      let edgeDistance = 4;
      for (let dy = -3; dy <= 3; dy++) {
        for (let dx = -3; dx <= 3; dx++) {
          const nx = x + dx;
          const ny = y + dy;
          if (nx < 0 || nx >= width || ny < 0 || ny >= height || outside[ny * width + nx]) {
            edgeDistance = Math.min(edgeDistance, Math.max(Math.abs(dx), Math.abs(dy)));
          }
        }
      }
      // Discard the source's white-matted antialias pixels. Leaving those
      // pixels would create a false outline, most visibly on the left foot.
      // Fade the new subpixel edge without painting any contour around it.
      rgba[at + 3] = edgeDistance <= 2 ? 0 : edgeDistance === 3 ? 125 : 199;
    }
    pixelsContext.putImageData(pixels, 0, 0);
    // Preserve the approved placement, including its surrounding SVG padding.
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.drawImage(scratch, 60, 30, width * 2, height * 2);
    canvas.dataset.ready = 'true';
  } catch (error) {
    canvas.dataset.ready = 'false';
    console.error('Tux material could not be rendered', error);
  }
})();
