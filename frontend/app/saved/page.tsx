'use client';
import Link from 'next/link';
import { useState } from 'react';
import { useApp } from '@/components/app-context';
import { BarberCardButton, Empty, Icon, Loading, StyleImage } from '@/components/ui';
import { message, saveBlob } from '@/lib/api';
import type { Saved } from '@/lib/types';

export default function SavedPage() {
  const { ready, me, saved } = useApp();
  if (!ready) return <Loading />;
  if (!me || me.guest) return <Empty title="Saved styles"><p>Sign in to keep haircuts and previews. Your current photo and previews move into your account.</p><Link href="/settings" className="btn btn-main">Sign in or create an account</Link></Empty>;
  if (!saved.length) return <Empty title="Nothing saved yet"><p>Tap the heart on any haircut or preview to keep it here.</p><Link href="/styles" className="btn btn-main">Explore styles</Link></Empty>;
  return <div className="wrap py-10 md:py-14"><h1 className="text-5xl md:text-7xl">Saved styles</h1><ul className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{saved.map(s => <Item key={s.id} v={s} />)}</ul></div>;
}
function Item({ v }: { v: Saved }) {
  const { unsave, toast } = useApp(), [busy, setBusy] = useState(false);
  return <li className="card overflow-hidden"><Link href={`/styles/${v.style.slug}`} className="block">{v.preview_url ? <img src={v.preview_url} alt={`Your preview of ${v.style.name}`} className="aspect-[8/9] w-full object-cover object-[50%_20%]" /> : <StyleImage style={v.style} />}</Link>
    <div className="p-5"><h2 className="text-3xl">{v.style.name}</h2><p className="mt-1 text-muted">{v.preview_url ? 'AI preview' : 'Haircut'}, saved {new Date(v.created_at).toLocaleDateString(undefined, { day: 'numeric', month: 'long' })}</p>
      <div className="mt-4 flex flex-wrap gap-3"><BarberCardButton style={v.style} saved={v.id} edge={v.options.edge} />{v.preview_url && <button className="btn btn-soft" onClick={async () => { try { const r = await fetch(v.preview_url!); if (!r.ok) throw 0; saveBlob(await r.blob(), `hairfit-${v.style.slug}.jpg`); } catch { toast('The download didn’t work. Reload and try again.'); } }}><Icon n="down" />Download</button>}
        <button className="btn btn-soft" disabled={busy} onClick={async () => { setBusy(true); try { await unsave(v.id); toast('Removed'); } catch (e) { toast(message(e)); setBusy(false); } }}><Icon n="trash" />Remove</button></div></div></li>;
}
