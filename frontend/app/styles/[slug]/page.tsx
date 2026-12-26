'use client';
import Link from 'next/link';
import { useParams } from 'next/navigation';
import { useEffect, useState } from 'react';
import { useApp } from '@/components/app-context';
import { BarberCardButton, Credit, Empty, GuardScale, Icon, Loading, SaveButton, StyleImage } from '@/components/ui';
import { api, message } from '@/lib/api';
import { cm, SHAPES, TEXTURES, upkeep, weeks } from '@/lib/format';
import type { Shape, Style, Texture } from '@/lib/types';

export default function StylePage() {
  const { slug } = useParams<{ slug: string }>(), { session } = useApp();
  const [s, setS] = useState<Style | null>(null), [error, setError] = useState('');
  useEffect(() => { api<Style>(`/styles/${encodeURIComponent(slug)}`, 'GET', undefined, null).then(x => { setS(x); document.title = `${x.name} | HAIRFIT AI`; }).catch(e => setError(message(e))); }, [slug]);
  if (error) return <Empty title="Style not found"><p>{error}</p><Link href="/styles" className="btn btn-main">All styles</Link></Empty>;
  if (!s) return <Loading />;
  const best = (o: Record<string, number>, names: Record<string, string>, min: number) => Object.entries(o).filter(([, v]) => v >= min).sort((a, b) => b[1] - a[1]).map(([k]) => names[k]).join(', ');
  const rows: [string, React.ReactNode][] = [['Fade', s.fade_text], ['Top length', cm(s.top_mm)], ['Sides', <div key="s" className="w-full max-w-xs"><p className="mb-2">{s.sides_text}</p><GuardScale mm={s.sides_mm} /></div>], ['Best hair textures', best(s.textures as Record<Texture, number>, TEXTURES, .7)], ['Often suits', best(s.face_shapes as Record<Shape, number>, SHAPES, .8) + ' faces'],
    ['Length needed now', s.min_length_mm < 5 ? 'Any length' : `About ${s.min_length_mm / 10} cm on top`], ['Hairline', s.hairline_note], ['Upkeep', `${upkeep[s.maintenance]}, trim ${weeks(s.visit_weeks)}`], ['Styling', s.routine], ['Products', s.products.join(', ')]];
  return (
    <div className="wrap grid items-start gap-8 py-8 md:grid-cols-[minmax(0,460px)_1fr] md:gap-14 md:py-14">
      <div className="md:sticky md:top-24"><div className="overflow-hidden rounded-[18px]"><StyleImage style={s} priority /></div><Credit style={s} /></div>
      <div><h1 className="text-6xl md:text-8xl">{s.name}</h1><p className="mt-4 max-w-prose text-xl text-muted">{s.description}</p>
        <div className="mt-7 flex flex-wrap gap-3"><Link href={session?.status === 'analysed' ? `/try-on?style=${s.slug}` : '/analysis'} className="btn btn-main"><Icon n="wand" />{session?.status === 'analysed' ? 'Try it on my photo' : 'Add a photo to try it'}</Link><BarberCardButton style={s} /><SaveButton style={s} /></div>
        <section className="card mt-9 p-6"><h2 className="text-3xl">Ask your barber for</h2><p className="mt-3 text-lg">{s.barber_instructions}</p><p className="mt-3 text-sm text-muted">Lengths are starting points. Adjust them together with your barber.</p></section>
        <dl className="mt-8 divide-y divide-line border-y border-line">{rows.map(([k, v]) => <div key={k} className="grid gap-1 py-3.5 sm:grid-cols-[11rem_1fr] sm:gap-4"><dt className="text-muted">{k}</dt><dd>{v}</dd></div>)}</dl>
      </div>
    </div>
  );
}
