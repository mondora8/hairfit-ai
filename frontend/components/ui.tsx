'use client';
import Link from 'next/link';
import { useEffect, useRef, useState } from 'react';
import { message, raw, saveBlob, shareBlob } from '@/lib/api';
import type { Style } from '@/lib/types';
import { useApp } from './app-context';

const P: Record<string, string> = {
  camera: 'M4 8h3l2-3h6l2 3h3v11H4zM12 16.5a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z', upload: 'M12 16V4m0 0L7 9m5-5 5 5M4 16v4h16v-4', down: 'M12 4v12m0 0-5-5m5 5 5-5M4 20h16',
  heart: 'M12 20s-7.5-4.6-7.5-10A4.2 4.2 0 0 1 12 7.4 4.2 4.2 0 0 1 19.5 10c0 5.4-7.5 10-7.5 10z', share: 'M12 15V3m0 0L8 7m4-4 4 4M6 11H5v10h14V11h-1', home: 'M4 11 12 4l8 7v9h-5v-6H9v6H4z',
  face: 'M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4M9 10v1M15 10v1M9 15c1.8 1.4 4.2 1.4 6 0', grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z', wand: 'M5 19 15 9M13 5l.8-2 .8 2 2 .8-2 .8-.8 2-.8-2-2-.8zM19 11l.6-1.5.6 1.5 1.5.6-1.5.6-.6 1.5-.6-1.5-1.5-.6z',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c.6-4 3.8-6 8-6s7.4 2 8 6', list: 'M5 6h2M5 12h2M5 18h2M10 6h9M10 12h9M10 18h9', trash: 'M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13', card: 'M5 3h14v18H5zM8 7h8M8 11h8M8 15h5', close: 'M6 6l12 12M18 6 6 18',
};
export const Icon = ({ n, fill }: { n: keyof typeof P | string; fill?: boolean }) =>
  <svg viewBox="0 0 24 24" width="22" height="22" fill={fill ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="shrink-0"><path d={P[n]} /></svg>;

export const Notice = ({ tone = 'info', children, className = '' }: { tone?: 'info' | 'warn' | 'bad'; children: React.ReactNode; className?: string }) =>
  <div role={tone === 'bad' ? 'alert' : undefined} className={`rounded-xl border px-4 py-3 ${tone === 'bad' ? 'border-bad/50 text-bad' : tone === 'warn' ? 'border-warn/40 text-warn' : 'border-line text-muted'} ${className}`}>{children}</div>;

export const Loading = ({ label = 'Loading' }: { label?: string }) => <div className="wrap py-24 text-muted" role="status">{label}…</div>;

export function Empty({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="wrap py-20 md:py-28"><h1 className="text-5xl md:text-6xl">{title}</h1><div className="mt-5 max-w-xl space-y-6 text-lg text-muted">{children}</div></section>;
}

/** Clipper-guard ruler: skin to #8, with the style's side length marked. */
export function GuardScale({ mm }: { mm: [number, number] }) {
  const at = (v: number) => Math.min(100, Math.max(0, (v / 27) * 100));
  const over = mm[0] > 27;
  return (
    <div role="img" aria-label={`Side length ${mm[0] / 10} to ${mm[1] / 10} centimetres`}>
      <div className="relative h-3">
        <div className="absolute inset-x-0 top-1.5 h-px bg-[#565d70]" />
        {[0, 3, 6, 10, 13, 16, 19, 22, 25].map(v => <i key={v} className="absolute top-0 h-3 w-px bg-[#565d70]" style={{ left: `${at(v)}%` }} />)}
        <b className="absolute top-[3px] h-1.5 rounded-full bg-sky" style={{ left: `${over ? 94 : at(mm[0])}%`, width: over ? '6%' : `${Math.max(3, at(mm[1]) - at(mm[0]))}%` }} />
      </div>
      <div className="mt-1 flex justify-between text-xs text-muted" aria-hidden><span>skin</span><span>#4</span><span>{over ? 'scissors' : '#8'}</span></div>
    </div>
  );
}

export function StyleImage({ style, className = '', priority }: { style: Style; className?: string; priority?: boolean }) {
  return <img src={style.image} alt={`${style.name}, reference ${style.image_kind}`} width={800} height={900} loading={priority ? undefined : 'lazy'} className={`aspect-[8/9] w-full object-cover ${className}`} />;
}
export const Credit = ({ style }: { style: Style }) => style.image_kind === 'illustration'
  ? <p className="mt-2 text-sm text-muted">Reference illustration</p>
  : style.image_credit && <p className="mt-2 text-sm text-muted">Photo: <a className="underline" href={style.image_credit.url} rel="noopener" target="_blank">{style.image_credit.author}</a>, {style.image_credit.license}</p>;

export function Compare({ before, after, labels, alt, onError }: { before: string; after: string; labels: [string, string]; alt: string; onError?: () => void }) {
  const [v, setV] = useState(50);
  return (
    <figure className="relative select-none overflow-hidden rounded-[18px] bg-panel has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-offset-3 has-[:focus-visible]:outline-sky">
      <img src={after} alt={alt} className="block h-auto w-full" draggable={false} onError={onError} />
      <img src={before} alt="" className="absolute inset-0 h-full w-full object-cover" style={{ clipPath: `inset(0 ${100 - v}% 0 0)` }} draggable={false} />
      <span className="absolute bottom-3 left-3 rounded-lg bg-ink/80 px-2.5 py-1 text-sm" style={{ opacity: v > 18 ? 1 : 0 }}>{labels[0]}</span>
      <span className="absolute bottom-3 right-3 rounded-lg bg-ink/80 px-2.5 py-1 text-sm" style={{ opacity: v < 82 ? 1 : 0 }}>{labels[1]}</span>
      <div className="pointer-events-none absolute inset-y-0 w-0.5 bg-white" style={{ left: `calc(${v}% - 1px)` }}>
        <span className="absolute left-1/2 top-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white text-ink shadow-lg"><svg viewBox="0 0 24 24" width="22" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M9 7l-5 5 5 5M15 7l5 5-5 5" /></svg></span>
      </div>
      <input type="range" min={0} max={100} value={v} onChange={e => setV(+e.target.value)} aria-label={`Compare ${labels[0]} and ${labels[1]}`} className="absolute inset-0 h-full w-full cursor-ew-resize touch-pan-y opacity-0" />
    </figure>
  );
}

export function Dialog({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode }) {
  const r = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = r.current!; if (open && !d.open) d.showModal(); if (!open && d.open) d.close(); }, [open]);
  return (
    <dialog ref={r} onClose={onClose} onClick={e => e.target === r.current && onClose()} aria-label={title} className="card m-auto w-[min(92vw,520px)] p-0 text-paper">
      {open && <div className="p-6"><div className="flex items-start justify-between gap-4"><h2 className="text-3xl">{title}</h2><button onClick={onClose} aria-label="Close" className="-mr-2 -mt-1 flex h-11 w-11 items-center justify-center"><Icon n="close" /></button></div><div className="mt-4 space-y-4">{children}</div></div>}
    </dialog>
  );
}

/** Heart button. Guests get a prompt to sign in instead of a silent failure. */
export function SaveButton({ style, tryon, compact }: { style: Style; tryon?: string; compact?: boolean }) {
  const { me, saved, save, unsave, toast } = useApp();
  const [busy, setBusy] = useState(false), [ask, setAsk] = useState(false);
  const hit = saved.find(s => s.style.slug === style.slug && (tryon ? s.tryon_id === tryon : !s.preview_url));
  const go = async () => {
    if (!me || me.guest) return setAsk(true);
    setBusy(true);
    try { if (hit) { await unsave(hit.id); toast('Removed from saved styles'); } else { await save(style.slug, tryon); toast('Saved'); } } catch (e) { toast(message(e)); }
    setBusy(false);
  };
  return <>
    <button onClick={go} disabled={busy} aria-pressed={!!hit} aria-label={`${hit ? 'Remove' : 'Save'} ${style.name}`} className={compact ? 'flex h-11 w-11 items-center justify-center rounded-full bg-ink/75 text-white' : 'btn btn-soft'}><Icon n="heart" fill={!!hit} />{!compact && (hit ? 'Saved' : 'Save')}</button>
    <Dialog open={ask} onClose={() => setAsk(false)} title="Sign in to save">
      <p className="text-muted">Saved styles and previews are kept in your account so they’re there next time. Your current photo and previews come with you.</p>
      <Link href="/settings" className="btn btn-main w-full">Sign in or create an account</Link>
    </Dialog>
  </>;
}

export function BarberCardButton({ style, tryon, saved, edge, main }: { style: Style; tryon?: string; saved?: string; edge?: string; main?: boolean }) {
  const { ensureUser, toast } = useApp();
  const [open, setOpen] = useState(false), [blob, setBlob] = useState<Blob | null>(null), [url, setUrl] = useState(''), [error, setError] = useState(''), [line, setLine] = useState(edge ?? '');
  useEffect(() => {
    if (!open) return;
    let live = true, u = '';
    setBlob(null); setError('');
    (async () => {
      try {
        await ensureUser();
        const q = new URLSearchParams({ style: style.slug, ...(tryon ? { tryon } : {}), ...(saved ? { saved } : {}), ...(line ? { edge: line } : {}) });
        const b = await (await raw(`/barber-card?${q}`)).blob();
        if (live) { u = URL.createObjectURL(b); setBlob(b); setUrl(u); }
      } catch (e) { if (live) setError(message(e)); }
    })();
    return () => { live = false; if (u) URL.revokeObjectURL(u); };
  }, [open, line, style.slug, tryon, saved]); // eslint-disable-line
  const name = `hairfit-${style.slug}-barber-card.png`;
  return <>
    <button className={`btn ${main ? 'btn-main' : 'btn-soft'}`} onClick={() => setOpen(true)}><Icon n="card" />Show my barber</button>
    <Dialog open={open} onClose={() => setOpen(false)} title="Barber card">
      <label className="block"><span className="mb-1 block text-sm text-muted">Hairline preference</span>
        <select className="field" value={line} onChange={e => setLine(e.target.value)}><option value="">Let the barber ask me</option><option value="natural">Keep it natural</option><option value="crisp">Crisp edge-up</option></select></label>
      {error ? <Notice tone="bad">{error}</Notice> : blob ? <img src={url} alt={`Barber card for ${style.name}`} className="w-full rounded-xl" /> : <div className="sweep h-72 rounded-xl bg-raised" role="status"><span className="sr-only">Making your card</span></div>}
      <div className="flex flex-wrap gap-3">
        <button className="btn btn-main flex-1" disabled={!blob} onClick={() => saveBlob(blob!, name)}><Icon n="down" />Download</button>
        <button className="btn btn-soft flex-1" disabled={!blob} onClick={async () => { if (!await shareBlob(blob!, name, style.name)) { saveBlob(blob!, name); toast('This browser can’t share files, so the card was downloaded'); } }}><Icon n="share" />Share</button>
      </div>
    </Dialog>
  </>;
}
