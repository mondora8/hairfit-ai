// Draws one side-profile illustration per haircut, strand by strand, from the catalogue's own fade and length data.
// Usage: node tools/illustrate.mjs            (needs Playwright's Chromium)
import { createRequire } from 'module';
import fs from 'fs';
const require = createRequire(import.meta.url);
const { chromium } = require('playwright');
const styles = JSON.parse(fs.readFileSync('backend/data/hairstyles.json'));
const only = process.argv[2]?.split(',');

function draw(style) {
  const W = 800, H = 900, c = document.createElement('canvas'); c.width = W; c.height = H;
  const x = c.getContext('2d');
  let seed = 7; for (const ch of style.slug) seed = (seed * 31 + ch.charCodeAt(0)) >>> 0;
  const R = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
  const N = () => (R() + R() + R() - 1.5) / 1.5;
  const ss = (a, b, v) => { v = Math.min(1, Math.max(0, (v - a) / (b - a))); return v * v * (3 - 2 * v); };
  // backdrop
  let g = x.createLinearGradient(0, 0, W, H); g.addColorStop(0, '#3b57ff'); g.addColorStop(1, '#1a2fc4');
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  g = x.createRadialGradient(500, 330, 60, 480, 380, 560); g.addColorStop(0, 'rgba(160,178,255,.55)'); g.addColorStop(1, 'rgba(160,178,255,0)');
  x.fillStyle = g; x.fillRect(0, 0, W, H);
  // ---- head
  const head = new Path2D('M 545 262 C 560 300 566 330 566 356 C 566 372 572 380 580 398 C 592 424 606 442 606 455 C 606 466 592 470 584 472 C 582 482 590 492 589 501 C 588 508 580 511 577 513 C 583 518 586 526 582 535 C 577 545 572 548 573 560 C 575 582 560 602 530 606 C 490 610 460 598 428 584 C 424 640 432 690 452 730 C 520 760 600 775 640 900 L 90 900 C 110 790 190 760 232 722 C 246 680 244 620 226 560 C 190 510 172 440 174 372 C 178 240 262 168 372 166 C 456 166 520 204 545 262 Z');
  x.save(); x.shadowColor = 'rgba(8,14,70,.45)'; x.shadowBlur = 50; x.shadowOffsetX = -14; x.shadowOffsetY = 18;
  g = x.createLinearGradient(180, 200, 620, 560); g.addColorStop(0, '#8d93a8'); g.addColorStop(.55, '#c3c8d6'); g.addColorStop(1, '#eceef4');
  x.fillStyle = g; x.fill(head); x.restore();
  x.save(); x.clip(head);
  const shade = (px, py, r, col) => { const q = x.createRadialGradient(px, py, 0, px, py, r); q.addColorStop(0, col); q.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = q; x.fillRect(0, 0, W, H); };
  shade(390, 640, 230, 'rgba(52,58,92,.42)'); shade(300, 620, 180, 'rgba(52,58,92,.22)'); shade(520, 400, 46, 'rgba(60,66,100,.42)'); shade(505, 470, 80, 'rgba(255,255,255,.28)'); shade(440, 545, 90, 'rgba(60,66,100,.16)');
  x.restore();
  x.strokeStyle = 'rgba(52,58,88,.75)'; x.lineCap = 'round';
  x.lineWidth = 5; x.beginPath(); x.moveTo(522, 402); x.quadraticCurveTo(538, 410, 552, 404); x.stroke();
  x.lineWidth = 3; x.beginPath(); x.moveTo(556, 508); x.quadraticCurveTo(570, 512, 579, 511); x.stroke();
  x.beginPath(); x.moveTo(574, 464); x.quadraticCurveTo(562, 462, 564, 450); x.stroke();
  x.lineWidth = 9; x.strokeStyle = 'rgba(38,42,62,.8)'; x.beginPath(); x.moveTo(508, 366); x.quadraticCurveTo(535, 350, 560, 360); x.stroke();

  // ---- hair regions. Head outline top half as polar function around C
  const C = [368, 372], rx = 194, ry = 206;
  const scalp = new Path2D('M 543 258 C 520 262 500 276 492 300 C 488 322 484 338 470 350 L 452 356 L 446 440 L 424 440 L 420 380 C 380 366 352 392 350 430 C 350 470 340 520 330 560 L 236 590 C 190 520 172 440 174 372 C 178 240 262 166 372 164 C 456 164 522 206 543 258 Z');
  const inS = (px, py) => x.isPointInPath(scalp, px, py);
  const ear = [398, 428];
  const ridge = px => 292 - 34 * Math.cos((px - 360) / 190 * 1.3);   // where the top starts
  const ft = style.fade_type, fh = style.fade_height, s = style.slug;
  const mean = r => (r[0] + r[1]) / 2;
  // 0 = bare skin, 1 = full length, following the fade
  const cover = (px, py) => {
    const back = ss(420, 220, px);
    if (ft === 'none') return 1;
    if (ft === 'undercut') return py > ridge(px) + 6 ? .86 : 1;
    if (ft === 'burst') { const r = Math.hypot(px - ear[0], (py - ear[1]) * 1.02); const a = fh === 'high' ? [70, 176] : [64, 138]; const nape = px < 330 ? 1 : 1; return Math.max(ss(a[0], a[1], r) * nape, 0); }
    if (ft === 'temple') { const r = Math.hypot(px - 462, (py - 370) * .8); return Math.max(.0, ss(26, 84, r)); }
    let lo, hi;
    if (ft === 'bald') { lo = 330; hi = 262; }
    else if (ft === 'skin') { lo = 392; hi = 286; }
    else if (ft === 'drop') { const d = back * 150; lo = 372 + d; hi = 290 + d * .85; }
    else if (ft === 'taper') { lo = { low: 452, mid: 440 }[fh] ?? 440; hi = { low: 392, mid: 330 }[fh] ?? 340; lo += back * 125; hi += back * 90; if (px > 440) { lo = 446; hi = fh === 'low' ? 390 : 340; } }
    else { lo = { low: 440, mid: 385, high: 320 }[fh]; hi = { low: 360, mid: 292, high: 256 }[fh]; lo += back * (fh === 'low' ? 80 : 26); hi += back * (fh === 'low' ? 60 : 18); }
    return ss(lo, hi, py);
  };
  const dark = l => { const v = Math.round(l); return `rgb(${v},${v + 2},${v + 9})`; };
  const coily = ['afro'].includes(style.category);
  const light = (px, py) => { const nx = (px - C[0]) / rx, ny = (py - C[1]) / ry; return Math.max(0, .55 * nx - .75 * ny); };

  // ---- skull shadow under hair, then sides as short clipped hair
  const side = (from) => {
    for (let i = 0; i < 52000; i++) {
      const px = 170 + R() * 380, py = 160 + R() * 440;
      if (!inS(px, py)) continue;
      const k = cover(px, py) * (from ? 1 : 1); if (R() > k * 1.08) continue;
      const len = (3 + Math.min(16, mean(style.sides_mm) * .75) * k) * (ft === 'none' && !style._top.sideLong ? 1 : 1);
      const a = coily ? R() * 6.28 : 1.75 + (420 - px) / 420 * .9 + N() * .22;
      x.strokeStyle = dark(16 + 34 * light(px, py) * (R() > .5 ? 1 : .4)); x.globalAlpha = .28 + .62 * k; x.lineWidth = 1.5;
      x.beginPath(); x.moveTo(px, py); x.lineTo(px + Math.cos(a) * len, py + Math.sin(a) * len); x.stroke();
    }
    x.globalAlpha = 1;
  };
  const strand = (pts, w, l) => { x.strokeStyle = dark(l); x.lineWidth = w; x.beginPath(); x.moveTo(...pts[0]); for (let i = 1; i < pts.length - 1; i++) x.quadraticCurveTo(pts[i][0], pts[i][1], (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2); x.lineTo(...pts.at(-1)); x.stroke(); };
  // top outline of the skull at angle t (0 = forehead hairline, 1 = back of crown)
  const top = (t, inset = 0) => { const a = -0.55 - t * 2.05; return [C[0] + Math.cos(a) * (rx - inset), C[1] + Math.sin(a) * (ry - inset)]; };
  const T = style._top;

  const flow = () => { // brushed hair: angle(t) direction, len(t) px, bend toward `fall`
    const n = T.n ?? 5200;
    for (let i = 0; i < n; i++) {
      const q = i / n, t = Math.min(1, Math.max(0, T.order === 'front' ? (1 - q) + N() * .12 : q + N() * .12));
      const dep = (1 - Math.sqrt(R())) * (T.depth ?? 74), [px, py] = top(t, dep);
      if (!inS(px, py) && dep > 4) continue;
      const L = T.len(t) * (.72 + .4 * R()) * (1 - dep / 260) * (.2 + .8 * ss(1.04, .5, t)), a0 = T.ang(t) + N() * (T.mess ?? .16), a1 = (T.end ? T.end(t) : a0) - ss(.55, 1, t) * .55 + N() * (T.mess ?? .16);
      const pts = []; let cx = px, cy = py; const st = 9, ph = R() * 6.3;
      for (let k = 0; k <= st; k++) { pts.push([cx + (T.curl ?? 0) * Math.sin(ph + k * (T.freq ?? 1.4)) * (k / st), cy + (T.curl ?? 0) * Math.cos(ph + k * (T.freq ?? 1.4)) * (k / st) * .7]); const a = a0 + (a1 - a0) * ss(0, 1, k / st); cx += Math.cos(a) * L / st; cy += Math.sin(a) * L / st; }
      const shine = T.shine ? Math.max(0, Math.cos((t - .32) * 9)) * T.shine : 0;
      strand(pts, 1.3 + R() * 1.5, 13 + 30 * light(px, py) * R() + shine * R() * 62 + (R() > .965 ? 34 : 0));
    }
  };
  const coils = () => { // natural / curly: many small rings filling a rounded or flat silhouette
    const n = T.n ?? 5200, r0 = T.r ?? 6;
    if (T.flat) for (let i = 0; i < n; i++) { // sculpted flat top
      const px = 196 + R() * 356, sk = C[1] - Math.sqrt(Math.max(0, 1 - ((px - C[0]) / rx) ** 2)) * ry, lo = Math.min(sk + 50, 300), py = T.flat + (px - 196) * -.03 + Math.pow(R(), 1.2) * (lo - T.flat), r = r0 * (.6 + .7 * R());
      x.strokeStyle = dark(12 + (34 * (px - 196) / 356 + 26 * ss(180, 70, py)) * R()); x.lineWidth = 2.2; x.fillStyle = dark(13); x.beginPath(); x.arc(px, py, r, 0, 6.3); x.fill(); x.beginPath(); x.arc(px, py, r, R() * 6.3, R() * 6.3 + 4.4); x.stroke();
    }
    if (T.flat) return;
    for (let i = 0; i < n; i++) {
      const tm = T.tmax ?? 1.12, t = R() * (tm + .02) - .02, h = T.h(t) * (.55 + .45 * ss(-.02, .12, t)) * ss(tm + .02, tm * .62, t), u = 1 - Math.pow(R(), 1.7), inset = 80 * (1 - u) - h * u;
      let [px, py] = top(t, inset);
      if (inset > 6 && !inS(px, py)) continue; if (T.drop) py += T.drop(t) * u * R();
      const l = 12 + 46 * light(px, py) * u * R() + (R() > .97 ? 26 : 0), r = r0 * (.6 + .7 * R());
      x.strokeStyle = dark(l); x.lineWidth = T.w ?? 2.2; x.beginPath(); x.arc(px, py, r, R() * 6.3, R() * 6.3 + 4.4); x.stroke();
      if (T.solid) { x.fillStyle = dark(10 + 12 * u); x.globalAlpha = .5; x.beginPath(); x.arc(px, py, r, 0, 7); x.fill(); x.globalAlpha = 1; }
    }
  };
  const rope = (pts, w, braid) => { // twist, loc or braid along a path
    strand(pts, w + 3, 7); strand(pts, w, 24);
    let acc = 0; const seg = [];
    for (let i = 1; i < pts.length; i++) { const [a, b] = pts[i - 1], [c2, d] = pts[i], L = Math.hypot(c2 - a, d - b); for (let k = 0; k < L; k += 2) seg.push([a + (c2 - a) * k / L, b + (d - b) * k / L, Math.atan2(d - b, c2 - a)]); }
    const step = Math.max(3, Math.round(w * (braid ? .42 : .36)));
    seg.forEach(([px, py, a], i) => { if (i % step) return; const sgn = braid ? (Math.floor(i / step) % 2 ? 1 : -1) : 1; x.strokeStyle = dark(46 + 50 * light(px, py) + R() * 18); x.lineWidth = braid ? 2.6 : 2.2; const o = a + sgn * .85, q = w * .42; x.beginPath(); x.moveTo(px - Math.cos(o) * q, py - Math.sin(o) * q); x.lineTo(px + Math.cos(o) * q, py + Math.sin(o) * q); x.stroke(); });
  };
  const ropes = () => {
    const rows = [];
    for (let i = 0; i < T.count; i++) { const t = (i + R() * .5) / T.count * (T.tmax ?? 1); for (const dep of T.rows) rows.push([t, dep + N() * 8]); }
    rows.sort((a, b) => b[1] - a[1]); // lower rows first, crown last
    if (T.hangFirst) rows.reverse();
    for (const [t, dep] of rows) {
      const [px, py] = top(t, dep); if (!inS(px, py) && dep > 10) continue;
      const L = T.len(t, dep) * (.85 + .3 * R()) * (T.fall > .2 ? .42 + .58 * ss(.02, .3, t) : 1) * (T.tmax ? 1 - .5 * ss(.8, T.tmax, t) : 1); let a = T.ang(t, dep) + N() * .2, cx = px, cy = py; const pts = [[px, py]];
      for (let k = 0; k < 10; k++) { const goal = T.fall ? 1.57 + (t < .22 ? -.12 : .1) : a; a += (goal - a) * (T.fall ?? 0) + N() * (T.wob ?? .08); cx += Math.cos(a) * L / 10; cy += Math.sin(a) * L / 10; pts.push([cx, cy]); }
      rope(pts, T.w, T.braid);
    }
  };
  const base = (alpha = 1) => { // dark undercoat so skin never shows through full hair
    x.save(); x.clip(scalp); const im = 5; for (let py = 160; py < 600; py += im) for (let px = 165; px < 550; px += im) { const k = cover(px + 2, py + 2); if (k > .02) { x.globalAlpha = Math.pow(k, 1.5) * .93 * alpha; x.fillStyle = dark(17 + 16 * light(px, py)); x.fillRect(px, py, im + .5, im + .5); } } x.restore(); x.globalAlpha = 1; };

  if (T.kind === 'rows') {
    base(.34);
    for (let r = 0; r < 7; r++) { const pts = []; for (let k = 0; k <= 26; k++) { const t = k / 26, dep = 6 + r * 31 - r * 4 * t; const a = -0.62 + r * .13 - t * (2.75 - r * .1); let px = C[0] + Math.cos(a) * (rx - dep), py = C[1] + Math.sin(a) * (ry - dep); if (t > .8) { py += (t - .8) * 420; px -= (t - .8) * 40 - r * 5 * (t - .8) * 5; } if (inS(px, py) || t > .8) pts.push([px, py]); } if (pts.length > 4) rope(pts, 19, true); }
  } else {
    base(T.kind === 'buzz' ? .55 : 1); side();
    if (T.kind === 'flow') flow(); if (T.kind === 'coils') coils(); if (T.kind === 'ropes') ropes();
    if (T.kind === 'waves') { x.save(); x.clip(scalp); for (let r = 14; r < 420; r += 12.5) for (let k = 0; k < 170; k++) { const a = k / 170 * 6.283, w = r + Math.sin(a * 9 + r * .07) * 3.2, px = 270 + Math.cos(a) * w, py = 232 + Math.sin(a) * w * .92; if (cover(px, py) < .55 || py > 430) continue; x.strokeStyle = dark(70 + 70 * light(px, py)); x.globalAlpha = .75 * cover(px, py); x.lineWidth = 3.4; x.beginPath(); x.moveTo(px, py); const a2 = a + .034; const w2 = r + Math.sin(a2 * 9 + r * .07) * 3.2; x.lineTo(270 + Math.cos(a2) * w2, 232 + Math.sin(a2) * w2 * .92); x.stroke(); } x.restore(); }
  }
  if (T.part) { x.strokeStyle = 'rgba(200,205,220,.75)'; x.lineWidth = 4; x.beginPath(); x.moveTo(514, 262); x.quadraticCurveTo(430, 236, 330, 232); x.stroke(); }
  // ear sits over the hair
  if (!T.coverEar) {
    x.save(); x.shadowColor = 'rgba(20,24,50,.5)'; x.shadowBlur = 14; x.shadowOffsetX = -5; x.shadowOffsetY = 5;
    g = x.createLinearGradient(370, 380, 430, 480); g.addColorStop(0, '#dfe2ea'); g.addColorStop(1, '#a5abbe'); x.fillStyle = g;
    x.fill(new Path2D('M 424 404 C 420 376 378 372 370 404 C 364 430 382 446 386 466 C 390 486 412 486 416 466 C 420 450 430 440 424 404 Z')); x.restore();
    x.strokeStyle = 'rgba(70,76,108,.7)'; x.lineWidth = 4; x.stroke(new Path2D('M 412 402 C 402 386 384 392 384 412 C 386 430 398 436 398 456')); x.stroke(new Path2D('M 414 424 C 402 418 396 426 402 440'));
  }
  return c.toDataURL('image/png');
}

const P = Math.PI, back = -P + .25;
const lin = (a, b) => t => a + (b - a) * t;
const tan = off => t => -0.55 - t * 2.05 - P / 2 + off; // along the skull, front to back
const fwd = off => t => -0.55 - t * 2.05 + P / 2 + off; // along the skull, back to front
// `side` functions run in the page, so tops are passed as source text
const TOP = {
  'low-taper-fade': `{kind:'flow',len:t=>88-36*t,ang:t=>-1.0-t*1.9,end:t=>-2.5-t*1.4,curl:3,mess:.2}`,
  'mid-fade': `{kind:'flow',len:t=>62-26*t,ang:t=>-0.9-t*1.9,end:t=>-1.9-t*1.5,mess:.24}`,
  'high-fade': `{kind:'flow',len:t=>58-24*t,ang:t=>-0.9-t*1.8,end:t=>-1.5-t*1.4,mess:.26,depth:60}`,
  'skin-fade': `{kind:'flow',len:t=>54-22*t,ang:t=>-0.7-t*1.9,end:t=>-1.1-t*1.7,mess:.3}`,
  'burst-fade': `{kind:'coils',h:t=>46,r:7,solid:1,n:9000,tmax:1.4}`,
  'drop-fade': `{kind:'coils',h:t=>20,r:4.5,solid:1,n:6500}`,
  'temple-fade': `{kind:'coils',h:t=>40,r:5,solid:1,n:7000}`,
  'bald-fade': `{kind:'flow',len:t=>13,ang:t=>-0.6-t*2,mess:.4,depth:70,n:7000}`,
  'textured-crop': `{kind:'flow',order:'back',n:4600,len:t=>62,ang:t=>-0.55-t*2.05+.75,end:t=>-0.55-t*2.05+2.0-(t<.12?.1:0),mess:.42}`,
  'french-crop': `{kind:'flow',order:'front',len:t=>t<.14?66:44,ang:t=>-0.55-t*2.05+1.15,end:t=>t<.2?1.25:-0.55-t*2.05+1.75,mess:.13}`,
  'modern-quiff': `{kind:'flow',order:'front',len:t=>150-95*t,ang:t=>-0.85-t*1.9,end:t=>-2.75-t*.9,mess:.12,shine:.35}`,
  'slick-back': `{kind:'flow',order:'front',len:t=>150-20*t,ang:t=>-0.55-t*2.05-1.1,end:t=>-0.55-t*2.05-2.0,mess:.05,shine:.9,n:6500}`,
  'curly-fringe': `{kind:'coils',h:t=>t<.2?44:38-8*t,r:12,w:3,drop:t=>t<.2?74*(1-t/.2)+10:0,n:3000,solid:1}`,
  'caesar-cut': `{kind:'flow',order:'front',len:t=>t<.12?40:26,ang:t=>-0.55-t*2.05+1.2,end:t=>t<.16?1.2:-0.55-t*2.05+1.7,mess:.12,n:7000}`,
  'undercut': `{kind:'flow',order:'front',len:t=>170-50*t,ang:t=>-0.8-t*2,end:t=>-2.7-t*1.3,mess:.08,shine:.6,depth:60}`,
  'pompadour': `{kind:'flow',order:'front',len:t=>205-140*t,ang:t=>-0.5-t*2,end:t=>-3.3-t*.4,mess:.07,shine:.8,n:6500}`,
  'comb-over': `{kind:'flow',order:'front',len:t=>104-30*t,ang:t=>-0.8-t*1.9,end:t=>-2.5-t*1.4,mess:.09,shine:.6,part:1}`,
  'ivy-league': `{kind:'flow',len:t=>58-32*t,ang:t=>-0.75-t*1.9,end:t=>-1.9-t*1.6,mess:.13,shine:.25}`,
  'short-afro': `{kind:'coils',h:t=>46,r:4.4,solid:1,n:14000,tmax:1.55}`,
  'afro-taper': `{kind:'coils',h:t=>92-14*Math.abs(t-.4),r:5,solid:1,n:17000,tmax:1.4}`,
  'high-top-fade': `{kind:'coils',h:t=>t<.86?150:60,flat:74,r:5,solid:1,n:17000}`,
  'sponge-twists': `{kind:'ropes',count:19,rows:[70,50,30,12,0],len:t=>34-14*t,ang:t=>-0.55-t*2.05,w:9,wob:.22}`,
  '360-waves': `{kind:'waves'}`,
  'short-locs': `{kind:'ropes',tmax:1.45,count:24,rows:[96,66,36,8],len:(t,d)=>150-d*.3,ang:t=>-0.75-t*2,fall:.3,w:13,coverEar:1}`,
  'dreadlock-fade': `{kind:'ropes',count:15,rows:[52,26,2],len:t=>150,ang:t=>-0.7-t*2,fall:.25,w:14,coverEar:1}`,
  'cornrows': `{kind:'rows'}`,
  'box-braids': `{kind:'ropes',tmax:1.45,count:24,rows:[100,68,36,6],len:(t,d)=>330-d*.6,ang:t=>-0.75-t*2,fall:.42,w:13,braid:1,wob:.03,coverEar:1}`,
  'twists': `{kind:'ropes',count:17,rows:[72,46,20,0],len:()=>92,ang:t=>-0.6-t*2.05,fall:.13,w:11}`,
  'burst-fade-mohawk': `{kind:'coils',h:t=>74,r:6.5,solid:1,n:13000,tmax:1.6}`,
  'crew-cut': `{kind:'flow',len:t=>38-18*t,ang:t=>-0.65-t*2,mess:.2,n:7000}`,
  'buzz-cut': `{kind:'buzz'}`,
  'side-part': `{kind:'flow',order:'front',len:t=>112-24*t,ang:t=>-0.75-t*2,end:t=>-2.45-t*1.45,mess:.06,shine:.75,part:1}`,
  'classic-taper': `{kind:'flow',len:t=>88-28*t,ang:t=>-0.7-t*2,end:t=>-2.2-t*1.6,mess:.14,shine:.35}`,
  'short-back-and-sides': `{kind:'flow',len:t=>78-34*t,ang:t=>-0.6-t*2,end:t=>-1.5-t*1.8,mess:.18,shine:.2}`,
};
const b = await chromium.launch(), pg = await b.newPage();
fs.mkdirSync('backend/assets/styles', { recursive: true });
for (const s of styles) {
  if (only && !only.includes(s.slug)) continue;
  const url = await pg.evaluate(`(${draw})(Object.assign(${JSON.stringify(s)},{_top:${TOP[s.slug]}}))`);
  fs.writeFileSync(`/tmp/ill-${s.slug}.png`, Buffer.from(url.split(',')[1], 'base64'));
}
await b.close();
