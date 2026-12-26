'use client';
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { useApp } from '@/components/app-context';
import { Notice, SaveButton, StyleImage } from '@/components/ui';
import { api, message } from '@/lib/api';
import { CATEGORIES, SHAPES, TEXTURES, upkeep } from '@/lib/format';
import type { Recs, Shape, Style, Texture } from '@/lib/types';

export default function Styles() {
  const { ready, session, me } = useApp(), sid = session?.status === 'analysed' ? session.id : null;
  const [all, setAll] = useState<Style[] | null>(null), [error, setError] = useState(''), [q, setQ] = useState(''), [cat, setCat] = useState(''), [tex, setTex] = useState(''), [shape, setShape] = useState(''), [care, setCare] = useState(''), [scores, setScores] = useState<Record<string, number> | null>(null);
  useEffect(() => { api<Style[]>('/styles', 'GET', undefined, null).then(setAll).catch(e => setError(message(e))); }, []);
  useEffect(() => { if (ready && sid) api<Recs>(`/sessions/${sid}/recommendations`, 'POST', { preferences: me?.preferences ?? [] }).then(r => setScores(r.scores)).catch(() => {}); }, [ready, sid]); // eslint-disable-line
  const list = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const out = (all ?? []).filter(s => (!cat || s.category === cat) && (!tex || s.textures[tex as Texture] >= .7) && (!shape || s.face_shapes[shape as Shape] >= .8) && (!care || s.maintenance === care)
      && words.every(w => `${s.name} ${s.description} ${s.fade_text} ${s.tags.join(' ').replaceAll('-', ' ')} ${CATEGORIES[s.category]}`.toLowerCase().includes(w)));
    return scores ? [...out].sort((a, b) => scores[b.slug] - scores[a.slug]) : out;
  }, [all, q, cat, tex, shape, care, scores]);
  const sel = (label: string, v: string, set: (x: string) => void, opts: Record<string, string>) => <label><span className="mb-1 block text-sm text-muted">{label}</span><select className="field" value={v} onChange={e => set(e.target.value)}><option value="">Any</option>{Object.entries(opts).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>;
  const clear = () => { setQ(''); setCat(''); setTex(''); setShape(''); setCare(''); };
  return (
    <div className="wrap py-10 md:py-14">
      <h1 className="text-5xl md:text-7xl">Explore styles</h1>
      <p className="mt-4 text-lg text-muted">{scores ? 'Sorted by how well each one matches you.' : 'Every men’s cut we cover, with lengths and barber notes.'}</p>
      <div className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-[2fr_1fr_1fr_1fr]"><label className="col-span-2 md:col-span-1"><span className="mb-1 block text-sm text-muted">Search</span><input type="search" className="field" placeholder="Try “taper” or “low maintenance”" value={q} onChange={e => setQ(e.target.value.replace('-', ' '))} /></label>{sel('Hair texture', tex, setTex, TEXTURES)}{sel('Face shape', shape, setShape, SHAPES)}{sel('Upkeep', care, setCare, { low: 'Low', medium: 'Medium', high: 'High' })}</div>
      <div className="-mx-5 mt-4 flex gap-2 overflow-x-auto px-5 pb-1" role="group" aria-label="Category">{[['', 'All'], ...Object.entries(CATEGORIES)].map(([k, t]) => <button key={k} className="chip" aria-pressed={cat === k} onClick={() => setCat(k)}>{t}</button>)}</div>
      {error && <Notice tone="bad" className="mt-8">{error}</Notice>}
      <p className="mt-6 text-muted" aria-live="polite">{all ? `${list.length} ${list.length === 1 ? 'style' : 'styles'}` : error ? '' : 'Loading styles…'}</p>
      {all && !list.length && <div className="mt-4"><p>No style matches all of those. Remove a filter to see more.</p><button className="btn btn-soft mt-4" onClick={clear}>Clear filters</button></div>}
      <ul className="mt-4 grid grid-cols-2 gap-x-4 gap-y-8 md:grid-cols-3 lg:grid-cols-4">{list.map((s, i) => <li key={s.slug} className="relative"><Link href={`/styles/${s.slug}`} className="group block"><div className="overflow-hidden rounded-[18px]"><StyleImage style={s} priority={i < 4} /></div><h2 className="mt-3 font-sans text-lg font-semibold leading-tight tracking-normal group-hover:underline">{s.name}</h2><p className="mt-1 text-sm text-muted">{scores ? `${Math.round(scores[s.slug])} estimated match` : upkeep[s.maintenance]}</p></Link><div className="absolute right-2 top-2"><SaveButton style={s} compact /></div></li>)}</ul>
    </div>
  );
}
