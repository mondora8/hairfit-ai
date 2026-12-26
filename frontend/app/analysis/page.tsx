'use client';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useRef, useState } from 'react';
import Cropper from 'react-easy-crop';
import 'react-easy-crop/react-easy-crop.css';
import { useApp } from '@/components/app-context';
import { PhotoActions } from '@/components/photo-actions';
import { Icon, Loading, Notice } from '@/components/ui';
import { api, ApiError, message, upload } from '@/lib/api';
import { LENGTHS, RETENTION, SHAPES, TEXTURES } from '@/lib/format';
import { type Area, readImage, render } from '@/lib/image';
import type { Analysis, Confirmed, Session, Shape } from '@/lib/types';

type Step = 'choose' | 'camera' | 'preview' | 'crop' | 'uploading' | 'analysing' | 'results';
const TIPS = ['Face the camera with your whole face in view', 'Use even light, such as facing a window', 'Take off sunglasses and hats', 'Show your forehead and hairline if you can', 'Skip filters and steep angles'];

export default function AnalysisPage() {
  const app = useApp(), { ready, config, session, setSession, pending, setPending, ensureUser } = app;
  const [step, setStep] = useState<Step>('choose'), [file, setFile] = useState<Blob | null>(null), [source, setSource] = useState<'camera' | 'upload'>('upload');
  const [area, setArea] = useState<Area | null>(null), [consent, setConsent] = useState(false), [progress, setProgress] = useState(0), [error, setError] = useState('');
  const abort = useRef<AbortController>(undefined), started = useRef(false);

  const take = useCallback(async (f: Blob, from: 'camera' | 'upload') => {
    setError('');
    if (f.size > 40 * 1024 * 1024) return setError('That file is over 40 MB. Choose a smaller photo.');
    try { const im = await readImage(f); const small = Math.min(im.naturalWidth, im.naturalHeight) < 400; URL.revokeObjectURL(im.src); if (small) return setError('That photo is too small. It needs to be at least 400 pixels on each side.'); }
    catch { return setError('We couldn’t open that file. Use a JPEG, PNG or WebP photo.'); }
    setFile(f); setArea(null); setSource(from); setStep('preview');
  }, []);

  useEffect(() => {
    if (!ready || started.current) return;
    started.current = true;
    if (pending) { take(pending, 'upload'); setPending(null); }
    else if (new URLSearchParams(location.search).get('start') === 'camera') { history.replaceState(null, '', '/analysis'); setStep('camera'); }
    else if (session?.status === 'analysed') setStep('results');
  }, [ready, pending, session, take, setPending]);

  const analyse = async (s: Session) => {
    setStep('analysing'); setError('');
    try { setSession(await api<Session>(`/sessions/${s.id}/analyse`, 'POST')); setStep('results'); window.scrollTo(0, 0); }
    catch (e) {
      setError(message(e)); setStep('preview');
      if (e instanceof ApiError && e.status === 422) { setSession(null); api(`/sessions/${s.id}`, 'DELETE').catch(() => {}); } // an unusable photo isn't kept
    }
  };
  const go = async () => {
    setError(''); setProgress(0); setStep('uploading'); abort.current = new AbortController();
    try {
      await ensureUser();
      const form = new FormData();
      form.set('consent', config!.consent_version);
      form.set('photo', await render(file!, area), 'photo.jpg');
      const old = session;
      const s = await upload<Session>('/sessions', form, setProgress, abort.current.signal);
      if (old) api(`/sessions/${old.id}`, 'DELETE').catch(() => {}); // replacing a photo removes the previous one
      setSession(s);
      await analyse(s);
    } catch (e) { setStep('preview'); if (!(e instanceof ApiError && e.code === 'aborted')) setError(message(e)); }
  };
  const again = () => { setFile(null); setError(''); setStep(source === 'camera' ? 'camera' : 'choose'); };

  if (!ready) return <Loading />;
  if (step === 'results' && session?.analysis) return <Results session={session} analysis={session.analysis} onReplace={() => { setFile(null); setStep('choose'); }} />;
  return (
    <div className="wrap py-10 md:py-14">
      <h1 className="text-5xl md:text-7xl">{step === 'preview' || step === 'crop' ? 'Check your photo' : step === 'uploading' || step === 'analysing' ? 'Reading your photo' : 'Add your photo'}</h1>
      {error && <Notice tone="bad" className="mt-6 max-w-2xl">{error}</Notice>}
      {(step === 'choose' || (step === 'preview' && !file)) && <div className="mt-8 grid gap-10 md:grid-cols-2">
        <div><PhotoActions onFile={f => take(f, 'upload')} onCamera={() => { setError(''); setStep('camera'); }} />
          <p className="mt-4 text-muted">JPEG, PNG or WebP. Nothing is uploaded until you agree on the next screen.</p>
          {session?.status === 'analysed' && <button className="btn btn-text mt-4 px-0" onClick={() => setStep('results')}>Back to my current results</button>}</div>
        <div><h2 className="text-3xl">For the best reading</h2><ul className="mt-4 space-y-3">{TIPS.map(t => <li key={t} className="border-l-2 border-blue pl-4">{t}</li>)}</ul></div>
      </div>}
      {step === 'camera' && <Camera onShot={b => take(b, 'camera')} onFile={f => take(f, 'upload')} onCancel={() => setStep('choose')} />}
      {step === 'crop' && file && <Crop file={file} onDone={a => { setArea(a); setStep('preview'); }} onCancel={() => setStep('preview')} />}
      {(step === 'preview' || step === 'uploading' || step === 'analysing') && file && <div className="mt-8 grid items-start gap-8 md:grid-cols-[minmax(0,440px)_1fr]">
        <Preview file={file} area={area} busy={step !== 'preview'} />
        {step === 'preview' ? <div className="space-y-6">
          <div className="flex flex-wrap gap-3"><button className="btn btn-soft" onClick={again}>{source === 'camera' ? 'Retake' : 'Choose another'}</button><button className="btn btn-soft" onClick={() => setStep('crop')}>Crop</button></div>
          <div className="card p-5"><h2 className="text-2xl">Before you continue</h2><p className="mt-2 text-muted">We need your photo to measure visible facial proportions and hair. It’s stored privately and deleted after {RETENTION[app.me?.retention_hours ?? config?.retention_hours ?? 24] ?? 'a short time'}. It isn’t used to train models.</p>
            <label className="mt-4 flex items-start gap-3 py-1"><input type="checkbox" className="mt-0.5 h-6 w-6 shrink-0 accent-blue" checked={consent} onChange={e => setConsent(e.target.checked)} /><span>I’m the person in this photo, I’m 18 or older, and I agree to it being processed as described in the <Link href="/privacy" target="_blank" className="text-sky underline">privacy notice</Link>.</span></label></div>
          <button className="btn btn-main min-h-14 w-full text-lg sm:w-auto sm:px-12" disabled={!consent || !config} onClick={go}>Continue</button>
          {!consent && <p className="text-sm text-muted">Tick the box to continue.</p>}
        </div> : <div role="status" className="space-y-5 pt-2">
          <p className="text-2xl font-semibold">{step === 'uploading' ? progress < 1 ? `Uploading, ${Math.round(progress * 100)}%` : 'Checking the file…' : 'Measuring your face and hair…'}</p>
          {step === 'uploading' ? <><progress value={progress} max={1} className="h-2 w-full max-w-md accent-blue" /><button className="btn btn-soft" onClick={() => abort.current?.abort()}>Cancel</button></> : <p className="max-w-md text-muted">Finding facial landmarks, separating hair from skin, and comparing proportions. This usually takes a few seconds.</p>}
        </div>}
      </div>}
    </div>
  );
}

function useUrl(b: Blob) { const [u, setU] = useState(''); useEffect(() => { const x = URL.createObjectURL(b); setU(x); return () => URL.revokeObjectURL(x); }, [b]); return u; }

function Preview({ file, area, busy }: { file: Blob; area: Area | null; busy: boolean }) {
  const [shown, setShown] = useState<Blob | null>(null);
  useEffect(() => { let live = true; if (area) render(file, area).then(b => live && setShown(b)); else setShown(file); return () => { live = false; }; }, [file, area]);
  return <div className={`overflow-hidden rounded-[18px] bg-panel ${busy ? 'sweep' : ''}`}>{shown && <Blobbed b={shown} />}</div>;
}
const Blobbed = ({ b }: { b: Blob }) => { const u = useUrl(b); return u ? <img src={u} alt="Your photo" className="max-h-[70vh] w-full object-contain" /> : null; };

function Crop({ file, onDone, onCancel }: { file: Blob; onDone: (a: Area) => void; onCancel: () => void }) {
  const url = useUrl(file), [pos, setPos] = useState({ x: 0, y: 0 }), [zoom, setZoom] = useState(1), [px, setPx] = useState<Area | null>(null);
  const tooSmall = px && Math.min(px.width, px.height) < 400;
  return <div className="mt-8 max-w-xl"><div className="relative h-[min(62vh,560px)] overflow-hidden rounded-[18px] bg-panel">{url && <Cropper image={url} crop={pos} zoom={zoom} maxZoom={5} aspect={4 / 5} onCropChange={setPos} onZoomChange={setZoom} onCropComplete={(_, a) => setPx(a)} />}</div>
    <label className="mt-4 block"><span className="text-sm text-muted">Zoom</span><input type="range" className="range" min={1} max={5} step={.05} value={zoom} onChange={e => setZoom(+e.target.value)} /></label>
    <p className="mb-4 text-sm text-muted">{tooSmall ? 'Zoom out a little. This crop is too small to measure.' : 'Drag to position. Keep all of your hair and chin inside the frame.'}</p>
    <div className="flex gap-3"><button className="btn btn-main" disabled={!px || !!tooSmall} onClick={() => onDone(px!)}>Use this crop</button><button className="btn btn-soft" onClick={onCancel}>Cancel</button></div></div>;
}

function Camera({ onShot, onFile, onCancel }: { onShot: (b: Blob) => void; onFile: (f: File) => void; onCancel: () => void }) {
  const video = useRef<HTMLVideoElement>(null), stream = useRef<MediaStream>(undefined), [state, setState] = useState<'asking' | 'live' | 'failed'>('asking'), [why, setWhy] = useState(''), [facing, setFacing] = useState<'user' | 'environment'>('user'), [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    setState('asking');
    (async () => {
      try {
        if (!navigator.mediaDevices?.getUserMedia) throw new DOMException('', 'NotSupportedError');
        const s = await navigator.mediaDevices.getUserMedia({ video: { facingMode: facing, width: { ideal: 1920 }, height: { ideal: 1440 } }, audio: false });
        if (!live) return s.getTracks().forEach(t => t.stop());
        stream.current = s; video.current!.srcObject = s; await video.current!.play(); setState('live');
      } catch (e) {
        if (!live) return;
        const n = (e as Error).name;
        setWhy(n === 'NotAllowedError' ? 'Camera access is off for this site. Allow it in your browser’s site settings, or upload a photo instead.' : n === 'NotFoundError' || n === 'OverconstrainedError' ? 'We couldn’t find a camera on this device. Upload a photo instead.' : n === 'NotReadableError' ? 'Another app is using your camera. Close it and try again.' : 'This browser can’t open the camera here. Upload a photo instead.');
        setState('failed');
      }
    })();
    return () => { live = false; stream.current?.getTracks().forEach(t => t.stop()); };
  }, [facing, attempt]);
  const shoot = () => {
    const v = video.current!, c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight;
    const g = c.getContext('2d')!; if (facing === 'user') { g.translate(c.width, 0); g.scale(-1, 1); } // keep the mirrored view people expect of a selfie
    g.drawImage(v, 0, 0); c.toBlob(b => b && onShot(b), 'image/jpeg', .95);
  };
  if (state === 'failed') return <div className="mt-8 max-w-2xl space-y-6"><Notice tone="bad">{why}</Notice><PhotoActions onFile={onFile} onCamera={() => setAttempt(a => a + 1)} /></div>;
  return <div className="mt-8 max-w-2xl"><div className="relative overflow-hidden rounded-[18px] bg-panel"><video ref={video} playsInline muted className={`aspect-[3/4] max-h-[66vh] w-full object-cover sm:aspect-[4/3] ${facing === 'user' ? '-scale-x-100' : ''}`} />
    {state === 'live' ? <svg viewBox="0 0 100 100" className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden><ellipse cx="50" cy="52" rx="19" ry="27" fill="none" stroke="white" strokeOpacity=".75" strokeWidth=".5" strokeDasharray="2 1.5" className="sm:hidden" /></svg> : <p className="absolute inset-0 grid place-items-center p-8 text-center" role="status">Allow camera access when your browser asks.</p>}</div>
    <div className="mt-4 flex flex-wrap gap-3"><button className="btn btn-main min-h-14 basis-full text-lg sm:flex-1" disabled={state !== 'live'} onClick={shoot}><Icon n="camera" />Take photo</button><button className="btn btn-soft min-h-14 flex-1 sm:flex-none" disabled={state !== 'live'} onClick={() => setFacing(f => f === 'user' ? 'environment' : 'user')}>Flip camera</button><button className="btn btn-soft min-h-14 flex-1 sm:flex-none" onClick={onCancel}>Cancel</button></div></div>;
}

const REL: [keyof Analysis['measurements']['relative'], string, string, string][] = [['length', 'Face length', 'shorter', 'longer'], ['forehead', 'Forehead', 'narrower', 'wider'], ['jaw', 'Jaw', 'narrower', 'wider'], ['chin', 'Chin', 'narrower', 'broader']];

function Results({ session, analysis: a, onReplace }: { session: Session; analysis: Analysis; onReplace: () => void }) {
  const { setSession } = useApp(), router = useRouter();
  const [c, setC] = useState<Confirmed>({ texture: a.confirmed.texture ?? a.hair.texture ?? undefined, length: a.confirmed.length ?? a.hair.length ?? undefined, hairline: a.confirmed.hairline, face_shape: a.confirmed.face_shape });
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const ranked = (Object.entries(a.shape_probabilities) as [Shape, number][]).sort((x, y) => y[1] - x[1]);
  const mm = a.measurements.approx_mm, shape = c.face_shape ?? a.face_shape;
  const go = async () => {
    setBusy(true); setError('');
    try { const s = await api<Session>(`/sessions/${session.id}/details`, 'PATCH', c); setSession({ ...s, outline: session.outline }); router.push('/recommendations'); }
    catch (e) { setError(message(e)); setBusy(false); }
  };
  const pick = <K extends keyof Confirmed>(k: K, label: string, opts: Record<string, string>, empty: string, note?: string) => (
    <label className="block"><span className="mb-1.5 block font-semibold">{label}</span><select className="field" value={c[k] ?? ''} onChange={e => setC({ ...c, [k]: (e.target.value || undefined) as Confirmed[K] })}><option value="">{empty}</option>{Object.entries(opts).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>{note && <span className="mt-1.5 block text-sm text-muted">{note}</span>}</label>);
  return (
    <div className="wrap grid items-start gap-10 py-10 md:grid-cols-[minmax(0,420px)_1fr] md:py-14">
      <div className="md:sticky md:top-24">
        <div className="relative overflow-hidden rounded-[18px]"><img src={session.photo_url} alt="Your photo" className="w-full" onError={() => setError('We couldn’t load your photo. Reload the page, or add it again if it has expired.')} />
          {session.outline && <svg viewBox="0 0 1 1" preserveAspectRatio="none" className="absolute inset-0 h-full w-full" aria-hidden><polygon points={session.outline.map(p => p.join()).join(' ')} fill="none" stroke="#fff" strokeWidth="2" vectorEffect="non-scaling-stroke" /></svg>}</div>
        <button className="btn btn-soft mt-4 w-full" onClick={onReplace}>Replace photo</button>
      </div>
      <div className="space-y-10">
        <section>
          <p className="text-muted">{c.face_shape ? 'Face shape you chose' : a.uncertain ? 'Our best guess, but it’s a close call' : 'Estimated face shape'}</p>
          <h1 className="mt-1 text-6xl md:text-8xl">{SHAPES[shape]}</h1>
          {!c.face_shape && <p className="mt-3 text-lg"><b>{Math.round(a.confidence * 100)}% confidence.</b> {a.uncertain ? 'Your proportions sit between shapes. Retake the photo, or pick the shape you recognise below.' : 'One photo can only give an estimate.'}</p>}
          <dl className="mt-6 max-w-lg space-y-2.5">{ranked.slice(0, 3).map(([s, p]) => <div key={s} className="grid grid-cols-[9.5rem_1fr_3rem] items-center gap-3"><dt>{SHAPES[s]}</dt><dd className="h-2 overflow-hidden rounded-full bg-raised"><i className="block h-full rounded-full bg-blue" style={{ width: `${p * 100}%` }} /></dd><dd className="text-right tabular-nums text-muted">{Math.round(p * 100)}%</dd></div>)}</dl>
          <p className="mt-3 text-sm text-muted">How closely your proportions match each shape. Confidence is lower because it also counts photo quality.</p>
        </section>
        {a.warnings.length > 0 && <Notice tone="warn"><ul className="space-y-1">{a.warnings.map(w => <li key={w.code}>{w.message}</li>)}</ul></Notice>}
        <section className="card p-5 md:p-7"><h2 className="text-3xl">Confirm your hair</h2><p className="mt-2 text-muted">Photos often mislead on texture and length. Your answers change the results.</p>
          <div className="mt-5 grid gap-5 sm:grid-cols-2">
            {pick('texture', 'Natural texture', TEXTURES, 'Not sure', a.hair.texture ? `Photo suggests ${a.hair.texture}${a.hair.texture_confidence < .4 ? ', with low confidence' : ''}` : 'We couldn’t tell from this photo')}
            {pick('length', 'Length on top', LENGTHS, 'Not sure', a.hair.length ? 'Estimated from your photo' : 'We couldn’t tell from this photo')}
            {pick('hairline', 'Hairline', { full: 'Full', receding: 'Receding or thinning' }, 'Use the photo')}
            {pick('face_shape', 'Face shape', SHAPES, 'Use the estimate')}
          </div>
          {error && <Notice tone="bad" className="mt-5">{error}</Notice>}
          <button className="btn btn-main mt-6 min-h-14 w-full text-lg sm:w-auto sm:px-10" disabled={busy} onClick={go}>{busy ? 'Ranking haircuts…' : 'See my haircuts'}</button></section>
        <section><h2 className="text-3xl">What we measured</h2>
          <dl className="mt-4 divide-y divide-line border-y border-line">{REL.map(([k, t, lo, hi]) => { const v = a.measurements.relative[k]; const val = { length: mm.face_length, forehead: mm.forehead, jaw: mm.jaw, chin: 0, jaw_angle: 0 }[k]; return <div key={k} className="flex justify-between gap-4 py-3"><dt>{t}</dt><dd className="text-right text-muted">{val ? `about ${val / 10} cm, ` : ''}{Math.abs(v) < .5 ? 'about average' : `${Math.abs(v) > 1.3 ? '' : 'slightly '}${v < 0 ? lo : hi} than average`}</dd></div>; })}
            <div className="flex justify-between gap-4 py-3"><dt>Jawline</dt><dd className="text-muted">{a.measurements.jawline}</dd></div>
            <div className="flex justify-between gap-8 py-3"><dt>Hairline</dt><dd className="text-right text-muted">{a.hair.hairline.note}</dd></div>
            {a.hair.density_note && <div className="flex justify-between gap-8 py-3"><dt>Hair coverage</dt><dd className="text-right text-muted">{a.hair.density_note}</dd></div>}</dl>
          <p className="mt-4 text-sm text-muted">Centimetres assume average cheekbones of 14 cm, because a photo has no scale. A front photo shows your face, not your whole skull: we can’t see the back, crown or sides of your head, and this isn’t a hair or scalp diagnosis.</p></section>
      </div>
    </div>
  );
}
