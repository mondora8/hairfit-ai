export interface Area { x: number; y: number; width: number; height: number }

export async function readImage(file: Blob): Promise<HTMLImageElement> {
  const im = new Image();
  im.src = URL.createObjectURL(file);
  try { await im.decode(); } catch { URL.revokeObjectURL(im.src); throw new Error('unreadable'); }
  return im;
}

/** Applies the crop and shrinks to 2048 px, so uploads stay small on mobile data. Browsers apply EXIF rotation for us. */
export async function render(file: Blob, area: Area | null): Promise<Blob> {
  const im = await readImage(file);
  const a = area ?? { x: 0, y: 0, width: im.naturalWidth, height: im.naturalHeight };
  const k = Math.min(1, 2048 / Math.max(a.width, a.height));
  const c = document.createElement('canvas');
  c.width = Math.round(a.width * k); c.height = Math.round(a.height * k);
  const g = c.getContext('2d')!;
  g.fillStyle = '#fff'; g.fillRect(0, 0, c.width, c.height);
  g.drawImage(im, a.x, a.y, a.width, a.height, 0, 0, c.width, c.height);
  URL.revokeObjectURL(im.src);
  return new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(new Error('encode')), 'image/jpeg', .93));
}
