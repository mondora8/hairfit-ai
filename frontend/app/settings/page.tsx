'use client';
import Link from 'next/link';
import { useState } from 'react';
import { useApp } from '@/components/app-context';
import { Dialog, Loading, Notice } from '@/components/ui';
import { api, message } from '@/lib/api';
import { PREFS, RETENTION } from '@/lib/format';
import type { Me, Pref } from '@/lib/types';

export default function Settings() {
  const app = useApp(), { ready, me, session, setSession, setMe, toast } = app;
  const [ask, setAsk] = useState<'' | 'photo' | 'images' | 'account'>(''), [busy, setBusy] = useState(false), [error, setError] = useState('');
  if (!ready) return <Loading />;
  const patch = async (b: Partial<Me>) => { setError(''); try { setMe(await api<Me>('/me', 'PATCH', b)); if (b.retention_hours) await app.refresh(); toast('Settings saved'); } catch (e) { setError(message(e)); } };
  const DEL = {
    photo: { t: 'Delete this photo?', d: 'Your photo, its analysis and any unsaved previews will be removed. Saved styles stay.', b: 'Delete photo', run: async () => { await api(`/sessions/${session!.id}`, 'DELETE'); setSession(null); } },
    images: { t: 'Delete all images?', d: 'Every photo, analysis and preview will be removed, including saved previews. The names of haircuts you saved stay.', b: 'Delete all images', run: async () => { await api('/me/images', 'DELETE'); await app.refresh(); } },
    account: { t: me?.guest ? 'Delete everything?' : 'Delete your account?', d: 'Your photos, previews, saved styles and account details will be removed. This can’t be undone.', b: me?.guest ? 'Delete everything' : 'Delete account', run: async () => { await api('/me', 'DELETE'); await app.forget(); } },
  };
  return (
    <div className="wrap max-w-3xl py-10 md:py-14">
      <h1 className="text-5xl md:text-7xl">Profile and settings</h1>
      {error && <Notice tone="bad" className="mt-6">{error}</Notice>}
      <section className="mt-9">{app.recovering ? <NewPassword /> : me && !me.guest ? <div className="card flex flex-wrap items-center justify-between gap-4 p-6"><p><span className="text-muted">Signed in as</span><br /><b>{me.email}</b></p><button className="btn btn-soft" onClick={async () => { await app.signOut(); toast('Signed out'); }}>Sign out</button></div> : <SignIn />}</section>
      {me && <>
        <section className="mt-12"><h2 className="text-3xl">Style preferences</h2><p className="mt-2 text-muted">Used when we rank haircuts for you.</p><div className="mt-4 flex flex-wrap gap-2">{(Object.keys(PREFS) as Pref[]).map(p => <button key={p} className="chip" aria-pressed={me.preferences.includes(p)} onClick={() => patch({ preferences: me.preferences.includes(p) ? me.preferences.filter(x => x !== p) : [...me.preferences, p] })}>{PREFS[p]}</button>)}</div></section>
        <section className="mt-12"><h2 className="text-3xl">Photo storage</h2><label className="mt-3 block max-w-sm"><span className="mb-1.5 block text-muted">Delete my photos and previews after</span><select className="field" value={me.retention_hours} onChange={e => patch({ retention_hours: +e.target.value })}>{Object.entries(RETENTION).map(([v, t]) => <option key={v} value={v}>{t}</option>)}{!RETENTION[me.retention_hours] && <option value={me.retention_hours}>{me.retention_hours} hours</option>}</select></label>
          <p className="mt-3 text-muted">{session ? `Your current photo will be deleted on ${new Date(session.expires_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}.` : 'You have no photo stored right now.'} Previews you save are kept until you remove them.</p></section>
        <section className="mt-12"><h2 className="text-3xl">Delete my data</h2><div className="mt-4 flex flex-wrap gap-3">{session && <button className="btn btn-soft" onClick={() => setAsk('photo')}>Delete current photo</button>}<button className="btn btn-soft" onClick={() => setAsk('images')}>Delete all images</button><button className="btn btn-soft text-bad" onClick={() => setAsk('account')}>{me.guest ? 'Delete everything' : 'Delete account'}</button></div></section></>}
      <p className="mt-12 text-muted">Read the <Link href="/privacy" className="text-sky underline">privacy notice</Link> and <Link href="/terms" className="text-sky underline">terms</Link>.</p>
      {ask && <Dialog open onClose={() => setAsk('')} title={DEL[ask].t}><p className="text-muted">{DEL[ask].d}</p><div className="flex gap-3"><button className="btn flex-1 bg-bad text-ink" disabled={busy} onClick={async () => { setBusy(true); setError(''); try { await DEL[ask].run(); toast('Deleted'); } catch (e) { setError(message(e)); } setBusy(false); setAsk(''); }}>{busy ? 'Deleting…' : DEL[ask].b}</button><button className="btn btn-soft flex-1" onClick={() => setAsk('')}>Keep</button></div></Dialog>}
    </div>
  );
}

function SignIn() {
  const { signIn, register, resetPassword, config, session, toast } = useApp();
  const [mode, setMode] = useState<'in' | 'new' | 'reset'>('in'), [email, setEmail] = useState(''), [pw, setPw] = useState(''), [busy, setBusy] = useState(false), [error, setError] = useState(''), [sent, setSent] = useState('');
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError(''); setSent('');
    try {
      if (mode === 'reset') { await resetPassword(email); setSent(`If there’s an account for ${email}, a reset link is on its way.`); }
      else if (mode === 'new') { if (await register(email, pw) === 'confirm') setSent(`Check ${email} for a link to finish creating your account.`); else toast('Account created'); }
      else { await signIn(email, pw); toast('Signed in'); }
    } catch (x) { setError(message(x)); }
    setBusy(false);
  };
  const title = { in: 'Sign in', new: 'Create account', reset: 'Reset password' }[mode];
  return <form onSubmit={submit} className="card p-6"><h2 className="text-3xl">{title}</h2><p className="mt-2 text-muted">{session ? 'Your current photo and previews move into your account.' : 'Keep favourite haircuts and previews, and get more previews a day.'}</p>
    <div className="mt-5 grid gap-4 sm:grid-cols-2"><label><span className="mb-1.5 block">Email</span><input className="field" type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} /></label>{mode !== 'reset' && <label><span className="mb-1.5 block">Password{mode === 'new' && ', 8 characters or more'}</span><input className="field" type="password" autoComplete={mode === 'new' ? 'new-password' : 'current-password'} minLength={8} required value={pw} onChange={e => setPw(e.target.value)} /></label>}</div>
    {error && <Notice tone="bad" className="mt-4">{error}</Notice>}{sent && <Notice className="mt-4">{sent}</Notice>}
    <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2"><button className="btn btn-main" disabled={busy || !config}>{busy ? 'One moment…' : title}</button><button type="button" className="btn-text min-h-11" onClick={() => { setMode(mode === 'in' ? 'new' : 'in'); setError(''); }}>{mode === 'in' ? 'Create an account' : 'I have an account'}</button>{mode === 'in' && config?.auth_mode === 'supabase' && <button type="button" className="btn-text min-h-11" onClick={() => setMode('reset')}>Forgot password</button>}</div></form>;
}
function NewPassword() {
  const { newPassword, toast } = useApp(), [pw, setPw] = useState(''), [error, setError] = useState('');
  return <form className="card p-6" onSubmit={async e => { e.preventDefault(); try { await newPassword(pw); toast('Password changed'); } catch (x) { setError(message(x)); } }}><h2 className="text-3xl">Choose a new password</h2><label className="mt-4 block max-w-sm"><span className="mb-1.5 block">New password, 8 characters or more</span><input className="field" type="password" minLength={8} required autoComplete="new-password" value={pw} onChange={e => setPw(e.target.value)} /></label>{error && <Notice tone="bad" className="mt-4">{error}</Notice>}<button className="btn btn-main mt-5">Save password</button></form>;
}
