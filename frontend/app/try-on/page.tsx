'use client';
import Link from 'next/link';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useApp } from '@/components/app-context';
import { BarberCardButton, Compare, Dialog, Empty, Icon, Loading, Notice, SaveButton } from '@/components/ui';
import { api, message, saveBlob, shareBlob } from '@/lib/api';
import type { Job, Recs, Style } from '@/lib/types';

const STAGE: Record<string, string> = { queued: 'Waiting to start', preparing: 'Preparing your photo', generating: 'Cutting your hair', retrying: 'The first result wasn’t good enough, so we’re trying again', checking: 'Checking that your face hasn’t changed' };
const COLOURS = ['black', 'dark brown', 'light brown', 'blond', 'platinum blond', 'red', 'grey'];

export default function TryOn() {
  const { ready, session, config, me, setSession, toast, bootError } = useApp();
  const sid = session?.status === 'analysed' ? session.id : null;
  const [styles, setStyles] = useState<Style[]>([]), [top, setTop] = useState<string[]>([]), [slug, setSlug] = useState(''), [jobs, setJobs] = useState<Job[]>([]), [jobId, setJobId] = useState('');
  const [edge, setEdge] = useState(''), [colour, setColour] = useState(''), [side, setSide] = useState(false), [error, setError] = useState(''), [ask, setAsk] = useState<'' | 'consent' | 'share'>(''), [starting, setStarting] = useState(false), [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (!sid) return;
    (async () => {
      try {
        const want = new URLSearchParams(location.search).get('style');
        const [all, list, recs] = await Promise.all([api<Style[]>('/styles'), api<Job[]>(`/sessions/${sid}/tryons`), api<Recs>(`/sessions/${sid}/recommendations`, 'POST', { preferences: me?.preferences ?? [] })]);
        setStyles(all); setJobs(list); setTop(recs.top.map(r => r.slug)); setSlug(all.find(s => s.slug === want)?.slug ?? list[0]?.style ?? recs.top[0].slug);
      } catch (e) { setError(message(e)); }
      setLoaded(true);
    })();
  }, [sid]); // eslint-disable-line

  const live = jobs.filter(j => j.status === 'queued' || j.status === 'running').map(j => j.id).join();
  useEffect(() => {
    if (!live) return;
    let misses = 0;
    const t = setInterval(async () => {
      try { const got = await Promise.all(live.split(',').map(id => api<Job>(`/tryons/${id}`))); misses = 0; setJobs(js => js.map(j => got.find(g => g.id === j.id) ?? j)); }
      catch (e) { if (++misses === 4) setError(message(e)); }
    }, 1500);
    return () => clearInterval(t);
  }, [live]);

  // On serverless hosting nothing works in the background, so this page holds a request open for each queued preview.
  const running = useRef(new Set<string>()), queued = jobs.filter(j => j.status === 'queued').map(j => j.id).join();
  useEffect(() => {
    if (!config?.tryon.run_in_request || !queued) return;
    const start = () => queued.split(',').forEach(id => {
      if (running.current.has(id)) return;
      running.current.add(id);
      api<Job>(`/tryons/${id}/run`, 'POST').then(j => setJobs(js => js.map(x => x.id === id ? j : x)), () => {}).finally(() => running.current.delete(id));
    });
    start();
    const t = setInterval(start, 5000); // tries again if the request never got through
    return () => clearInterval(t);
  }, [queued, config]);

  const style = styles.find(s => s.slug === slug), mine = useMemo(() => jobs.filter(j => j.style === slug), [jobs, slug]);
  const job = mine.find(j => j.id === jobId) ?? mine[0], working = job && (job.status === 'queued' || job.status === 'running');
  const strip = [...new Set([...(slug && !top.includes(slug) ? [slug] : []), ...top, ...jobs.map(j => j.style)])].map(s => styles.find(x => x.slug === s)).filter(Boolean) as Style[];
  const choose = (s: string) => { setSlug(s); setJobId(''); setError(''); history.replaceState(null, '', `/try-on?style=${s}`); };
  const generate = useCallback(async (consent: boolean) => {
    if (!consent && !session?.tryon_consent) return setAsk('consent');
    setAsk(''); setStarting(true); setError('');
    try { const j = await api<Job>(`/sessions/${sid}/tryons`, 'POST', { style: slug, consent, edge: edge || null, colour: colour || null }); setJobs(js => [j, ...js]); setJobId(j.id); if (consent && session) setSession({ ...session, tryon_consent: true }); }
    catch (e) { setError(message(e)); }
    setStarting(false);
  }, [sid, slug, edge, colour, session, setSession]);
  const blob = async () => (await fetch(job!.url!)).blob();
  const remove = async () => { try { await api(`/tryons/${job!.id}`, 'DELETE'); setJobs(js => js.filter(j => j.id !== job!.id)); setJobId(''); toast('Preview deleted'); } catch (e) { setError(message(e)); } };

  if (!ready) return <Loading />;
  if (!sid || !session) return <Empty title="Try on a haircut"><p>Previews are made from your own photo, so add one first.</p>{!bootError && <Link href="/analysis" className="btn btn-main">Add a photo</Link>}</Empty>;
  if (!style) return error ? <div className="wrap py-14"><Notice tone="bad">{error}</Notice><button className="btn btn-soft mt-4" onClick={() => location.reload()}>Try again</button></div> : loaded ? null : <Loading label="Loading styles" />;
  const done = job?.status === 'succeeded' && job.url, off = config && !config.tryon.ready;
  return (
    <div className="wrap grid items-start gap-8 py-8 md:grid-cols-[minmax(0,1fr)_380px] md:gap-12 md:py-14">
      <div>
        {done ? side ? <div className="grid grid-cols-2 gap-2">{[[session.photo_url, 'Before'], [job.url!, 'After']].map(([u, t]) => <figure key={t}><img src={u} alt={t === 'Before' ? 'Your photo' : `Preview of ${style.name}`} className="w-full rounded-[14px]" /><figcaption className="mt-1.5 text-muted">{t}</figcaption></figure>)}</div>
          : <Compare before={session.photo_url} after={job.url!} labels={['Before', 'AI preview']} alt={`AI preview of ${style.name} on your photo`} onError={() => setError('We couldn’t load this preview. Reload the page to try again.')} />
          : <div className={`relative overflow-hidden rounded-[18px] ${working ? 'sweep' : ''}`}><img src={session.photo_url} alt="Your photo" className={`w-full ${working ? 'opacity-60' : ''}`} /></div>}
        {done && <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Comparison view"><button className="chip" aria-pressed={!side} onClick={() => setSide(false)}>Slider</button><button className="chip" aria-pressed={side} onClick={() => setSide(true)}>Side by side</button>
          {mine.filter(j => j.status === 'succeeded').length > 1 && mine.filter(j => j.status === 'succeeded').reverse().map((j, i) => <button key={j.id} className="chip" aria-pressed={j.id === job.id} onClick={() => setJobId(j.id)}>Version {i + 1}</button>)}</div>}
      </div>
      <div className="space-y-6">
        <div><h1 className="text-5xl md:text-6xl">{style.name}</h1><p className="mt-3 text-muted">{style.description}</p></div>
        {working && <div role="status" className="card p-5"><p className="text-lg font-semibold">{STAGE[job.stage] ?? 'Working'}…</p><p className="mt-1 text-muted">{job.ahead ? `${job.ahead} ahead of you. ` : ''}This can take up to a minute. You can look at other styles while you wait.</p></div>}
        {job?.status === 'failed' && !starting && <Notice tone="bad">{job.error} This one didn’t count towards your daily previews.</Notice>}
        {error && <Notice tone="bad">{error}</Notice>}
        {done && <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3"><SaveButton style={style} tryon={job.id} /><button className="btn btn-soft" onClick={async () => { try { saveBlob(await blob(), `hairfit-${slug}.jpg`); } catch { setError('The download didn’t work. Check your connection and try again.'); } }}><Icon n="down" />Download</button><button className="btn btn-soft" onClick={() => setAsk('share')}><Icon n="share" />Share</button><button className="btn btn-soft" onClick={remove}><Icon n="trash" />Delete</button></div>
          <div className="grid"><BarberCardButton style={style} tryon={job.id} edge={job.options.edge} main /></div>
          <p className="text-sm text-muted">An AI estimate. Your real result depends on your hair and your barber.</p></div>}
        {off ? <Notice tone="warn">Previews aren’t switched on for this site yet. You can still use your rankings and barber cards.</Notice> : !working && <div className="card space-y-4 p-5">
          <label className="block"><span className="mb-1.5 block font-semibold">Hairline</span><select className="field" value={edge} onChange={e => setEdge(e.target.value)}><option value="">Keep mine as it is</option><option value="natural">Soft and natural</option><option value="crisp">Crisp edge-up</option></select></label>
          <label className="block"><span className="mb-1.5 block font-semibold">Colour</span><select className="field" value={colour} onChange={e => setColour(e.target.value)}><option value="">Keep my colour</option>{COLOURS.map(c => <option key={c} value={c}>{c[0].toUpperCase() + c.slice(1)}</option>)}</select></label>
          <button className={`btn w-full min-h-14 text-lg ${done ? 'btn-soft' : 'btn-main'}`} disabled={starting} onClick={() => generate(false)}><Icon n="wand" />{starting ? 'Starting…' : done || job ? 'Generate again' : 'Generate preview'}</button>
          {config && <p className="text-sm text-muted">{me?.guest ? `${config.tryon.guest_limit} previews a day, or ${config.tryon.user_limit} when signed in.` : `${config.tryon.user_limit} previews a day.`}</p>}</div>}
        {!done && <div className="grid"><BarberCardButton style={style} /></div>}
      </div>
      <section className="min-w-0 md:col-span-2"><h2 className="text-3xl">Try another style</h2><div className="-mx-5 mt-4 flex gap-3 overflow-x-auto px-5 pb-3 pt-1">{strip.map(s => { const j = jobs.find(x => x.style === s.slug && x.url); return <button key={s.slug} onClick={() => choose(s.slug)} aria-pressed={s.slug === slug} className="group w-36 shrink-0 text-left"><img src={j?.url ?? s.image} alt="" className="aspect-[8/9] w-full rounded-[14px] border-3 border-transparent object-cover object-[50%_20%] group-aria-pressed:border-sky" /><span className="mt-1.5 block text-sm font-semibold leading-tight">{s.name}</span>{j && <span className="text-sm text-muted">Preview ready</span>}</button>; })}<Link href="/styles" className="grid w-36 shrink-0 place-items-center self-stretch rounded-[14px] border border-line p-4 text-center font-semibold text-sky">All styles</Link></div></section>
      <Dialog open={ask === 'consent'} onClose={() => setAsk('')} title="Send your photo?"><p className="text-muted">To make previews, a crop of your head and shoulders goes to an outside image service: <b className="text-paper">{config?.tryon.provider}</b>. It’s sent only to create the previews you ask for, and we don’t give permission to train on it.</p><p className="text-muted">You’ll only be asked once for this photo.</p><button className="btn btn-main w-full" onClick={() => generate(true)}>Agree and generate</button></Dialog>
      <Dialog open={ask === 'share'} onClose={() => setAsk('')} title="Share this preview?"><p className="text-muted">This picture shows your face. Anyone you send it to can keep it, and deleting it here won’t remove their copy.</p><button className="btn btn-main w-full" onClick={async () => { try { const b = await blob(), n = `hairfit-${slug}.jpg`; if (!await shareBlob(b, n, `${style.name}, AI preview`)) { saveBlob(b, n); toast('This browser can’t share files, so the preview was downloaded'); } setAsk(''); } catch { setAsk(''); setError('Sharing didn’t work. Check your connection and try again.'); } }}>Share</button></Dialog>
    </div>
  );
}
