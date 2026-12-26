'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useApp } from '@/components/app-context';
import { BarberCardButton, Empty, GuardScale, Loading, Notice, SaveButton, StyleImage } from '@/components/ui';
import { api, message } from '@/lib/api';
import { cm, PREFS, SHAPES, upkeep, weeks } from '@/lib/format';
import type { Pref, Rec, Recs } from '@/lib/types';

const PART: Record<string, string> = { face: 'Face shape', proportions: 'Your proportions', texture: 'Hair texture', feasible: 'Length you have now', hairline: 'Hairline', preferences: 'Your preferences' };

export default function Recommendations() {
  const { ready, session, me, bootError } = useApp();
  const [prefs, setPrefs] = useState<Pref[] | null>(null), [data, setData] = useState<Recs | null>(null), [error, setError] = useState(''), [n, retry] = useState(0);
  const chosen = prefs ?? me?.preferences ?? [], sid = session?.status === 'analysed' ? session.id : null, key = chosen.join();
  useEffect(() => {
    if (!sid) return;
    let live = true; setError('');
    api<Recs>(`/sessions/${sid}/recommendations`, 'POST', { preferences: key ? key.split(',') : [] }).then(d => live && setData(d)).catch(e => live && setError(message(e)));
    return () => { live = false; };
  }, [sid, key, n]);
  if (!ready) return <Loading />;
  if (!sid || !session?.analysis) return <Empty title="No haircuts yet"><p>Add a photo first. We rank haircuts from your own face and hair, so there’s nothing general to show here.</p>{!bootError && <div className="flex flex-wrap gap-3"><Link href="/analysis" className="btn btn-main">Add a photo</Link><Link href="/styles" className="btn btn-soft">Browse all styles</Link></div>}</Empty>;
  const a = session.analysis, shape = a.confirmed.face_shape ?? a.face_shape, tex = a.confirmed.texture ?? a.hair.texture;
  return (
    <div className="wrap py-10 md:py-14">
      <h1 className="text-5xl md:text-7xl">Your five haircuts</h1>
      <p className="mt-4 max-w-2xl text-lg text-muted">Ranked for {/^[aeiou]/i.test(shape) ? 'an' : 'a'} {SHAPES[shape].toLowerCase()} face{tex ? ` and ${tex} hair` : ''}. <Link href="/analysis" className="text-sky underline">Change details</Link></p>
      <fieldset className="mt-6"><legend className="mb-2 font-semibold">What matters to you?</legend><div className="flex flex-wrap gap-2">{(Object.keys(PREFS) as Pref[]).map(p => <button key={p} className="chip" aria-pressed={chosen.includes(p)} onClick={() => setPrefs(chosen.includes(p) ? chosen.filter(x => x !== p) : [...chosen, p])}>{PREFS[p]}</button>)}</div></fieldset>
      {error && <Notice tone="bad" className="mt-6 flex flex-wrap items-center justify-between gap-3">{error}<button className="btn btn-soft" onClick={() => retry(x => x + 1)}>Try again</button></Notice>}
      {!data && !error && <div className="mt-8 space-y-6" role="status"><span className="sr-only">Ranking haircuts</span>{[0, 1, 2].map(i => <div key={i} className="sweep h-72 rounded-[18px] bg-panel" />)}</div>}
      {data && <ol className="mt-8 space-y-6">{data.top.map(r => <RecCard key={r.slug} r={r} />)}</ol>}
      <p className="mt-8 max-w-2xl text-sm text-muted">Match scores are estimates of how well a cut suits your proportions and hair. They’re styling guidance, not a rating of you or your looks.</p>
      <Link href="/styles" className="btn btn-soft mt-6">See how all 34 styles score</Link>
    </div>
  );
}

function RecCard({ r }: { r: Rec }) {
  const s = r.style;
  return (
    <li className="card grid overflow-hidden md:grid-cols-[300px_1fr]">
      <div className="relative"><Link href={`/styles/${s.slug}`}><StyleImage style={s} className="max-md:aspect-[4/3] max-md:object-[50%_20%] md:h-full" priority={r.rank < 3} /></Link><div className="absolute right-3 top-3"><SaveButton style={s} compact /></div></div>
      <div className="p-5 md:p-7">
        <div className="flex items-start justify-between gap-4"><h2 className="text-4xl md:text-5xl">{r.rank}. {s.name}</h2><p className="shrink-0 text-right"><b className="font-display text-4xl font-extrabold leading-none md:text-5xl">{Math.round(r.score)}</b><span className="block text-sm text-muted">estimated match</span></p></div>
        <p className="mt-2 max-w-prose text-muted">{s.description}</p>
        <p className="mt-3 max-w-prose text-lg">{r.explanation}</p>
        <div className="mt-5 grid gap-x-8 gap-y-4 sm:grid-cols-3">
          <div><p className="text-sm text-muted">With {r.texture} hair</p><p className="font-semibold">{r.texture_fit}</p></div>
          <div><p className="text-sm text-muted">Upkeep</p><p className="font-semibold">{upkeep[s.maintenance]}, {weeks(s.visit_weeks)}</p></div>
          <div><p className="mb-1 text-sm text-muted">Sides, clipper guard</p><GuardScale mm={s.sides_mm} /></div>
        </div>
        <p className="mt-5 border-l-2 border-blue pl-4"><span className="text-sm text-muted">Ask your barber for</span><br />{s.barber_instructions}</p>
        <details className="mt-4"><summary className="cursor-pointer py-2 font-semibold text-sky">How this score was made</summary><dl className="mt-2 max-w-md space-y-2">{Object.entries(r.breakdown).map(([k, v]) => <div key={k} className="grid grid-cols-[10rem_1fr_2.5rem] items-center gap-3 text-sm"><dt>{PART[k]}</dt><dd className="h-1.5 rounded-full bg-raised"><i className="block h-full rounded-full bg-sky" style={{ width: `${v}%` }} /></dd><dd className="text-right tabular-nums">{v}</dd></div>)}</dl><p className="mt-2 max-w-md text-sm text-muted">A weighted average of these, reduced when your texture or current length makes the cut hard to do. Top length: {cm(s.top_mm)}.</p></details>
        <div className="mt-5 flex flex-wrap gap-3"><Link href={`/try-on?style=${s.slug}`} className="btn btn-main">Try it on my photo</Link><BarberCardButton style={s} /></div>
      </div>
    </li>
  );
}
