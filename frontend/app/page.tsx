'use client';
import Link from 'next/link';
import { useState } from 'react';
import { PhotoActions } from '@/components/photo-actions';
import { Compare } from '@/components/ui';

const SAMPLES = [['textured-crop', 'Textured crop'], ['modern-quiff', 'Modern quiff'], ['afro-taper', 'Afro taper'], ['burst-fade', 'Burst fade'], ['side-part', 'Side part'], ['high-top-fade', 'High top']] as const;
const STEPS = [
  ['Add a photo', 'Front-facing, good light, no hat or sunglasses. Your camera only opens when you ask it to.'],
  ['Check what we see', 'We measure your visible proportions and hairline, then you confirm your hair texture and length.'],
  ['Try the cuts', 'Get five ranked haircuts with reasons, preview them on your photo, and take a card to your barber.'],
];

export default function Home() {
  const [s, setS] = useState(0);
  return <>
    <section className="wrap grid items-center gap-10 py-10 md:grid-cols-[1.1fr_.9fr] md:py-16">
      <div className="min-w-0">
        <h1 className="text-[clamp(3.6rem,9.5vw,7.5rem)] leading-[.88]">Your face.<br />Your shape.<br /><span className="text-sky">Your perfect haircut.</span></h1>
        <p className="mb-8 mt-6 max-w-lg text-lg text-muted">Take a selfie to see which men’s haircuts suit your face and hair, then preview them on your own photo before you sit in the chair.</p>
        <PhotoActions />
      </div>
      <div className="min-w-0">
        <Compare key={s} before="/styles/buzz-cut.webp" after={`/styles/${SAMPLES[s][0]}.webp`} labels={['Buzz cut', SAMPLES[s][1]]} alt={`Illustration of a ${SAMPLES[s][1].toLowerCase()}`} />
        <div className="-mx-5 mt-4 flex gap-2 overflow-x-auto px-5 pb-1 md:mx-0 md:flex-wrap md:px-0" role="group" aria-label="Sample haircut">{SAMPLES.map(([k, t], i) => <button key={k} className="chip" aria-pressed={s === i} onClick={() => setS(i)}>{t}</button>)}</div>
        <p className="mt-3 text-sm text-muted">Sample illustration. Your previews are made from your own photo.</p>
      </div>
    </section>
    <section className="wrap py-14">
      <h2 className="text-5xl">From selfie to barber’s chair</h2>
      <ol className="mt-8 grid gap-x-10 gap-y-8 md:grid-cols-3">{STEPS.map(([t, d], i) => <li key={t} className="border-t-2 border-blue pt-5"><h3 className="text-xl font-semibold">{i + 1}. {t}</h3><p className="mt-2 text-muted">{d}</p></li>)}</ol>
    </section>
    <section className="wrap py-14">
      <div className="flex flex-wrap items-end justify-between gap-4"><h2 className="text-5xl">34 men’s haircuts, explained</h2><Link href="/styles" className="btn btn-soft">Explore styles</Link></div>
      <div className="-mx-5 mt-8 flex snap-x gap-4 overflow-x-auto px-5 pb-3">{[['skin-fade', 'Skin fade'], ['french-crop', 'French crop'], ['short-locs', 'Short locs'], ['pompadour', 'Pompadour'], ['cornrows', 'Cornrows'], ['360-waves', '360 waves'], ['curly-fringe', 'Curly fringe']].map(([k, t]) =>
        <Link key={k} href={`/styles/${k}`} className="group w-52 shrink-0 snap-start"><img src={`/styles/${k}.webp`} alt="" width={800} height={900} loading="lazy" className="rounded-[18px]" /><span className="mt-2 block font-semibold group-hover:underline">{t}</span></Link>)}</div>
    </section>
    <section className="wrap py-14"><div className="card grid gap-6 p-7 md:grid-cols-[1fr_1.4fr] md:p-10"><h2 className="text-5xl">Your photo stays yours</h2><div className="space-y-4 text-muted"><p>Photos are kept in private storage, deleted automatically, and never used to train models. You can delete everything at any time in settings.</p><p>We estimate visible proportions from one photo. We can’t see the back of your head, and we won’t score your looks.</p><Link href="/privacy" className="btn-text inline-block py-2 font-semibold">How photos are handled</Link></div></div></section>
  </>;
}
