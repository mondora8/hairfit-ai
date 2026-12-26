'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useApp } from './app-context';
import { Icon } from './ui';

const NAV = [['/', 'Home', 'home'], ['/analysis', 'Analysis', 'face'], ['/recommendations', 'For you', 'list'], ['/try-on', 'Try-on', 'wand'], ['/styles', 'Styles', 'grid'], ['/saved', 'Saved', 'heart']] as const;

export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname(), { notice, bootError, me } = useApp();
  const on = (h: string) => h === '/' ? path === '/' : path.startsWith(h);
  return <>
    <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:bg-white focus:p-3 focus:text-ink">Skip to content</a>
    <header className="sticky top-0 z-30 border-b border-line bg-ink/95">
      <div className="wrap flex h-16 items-center justify-between gap-6">
        <Link href="/" className="font-display text-[1.7rem] font-extrabold leading-none tracking-tight">HAIRFIT <span className="text-sky">AI</span></Link>
        <nav aria-label="Main" className="hidden gap-1 md:flex">{NAV.slice(1).map(([h, t]) => <Link key={h} href={h} aria-current={on(h) ? 'page' : undefined} className="rounded-lg px-3.5 py-2.5 text-muted hover:text-paper aria-[current]:font-semibold aria-[current]:text-paper">{t}</Link>)}</nav>
        <Link href="/settings" aria-current={on('/settings') ? 'page' : undefined} className="flex min-h-11 items-center gap-2 text-muted hover:text-paper aria-[current]:text-paper"><Icon n="user" /><span className="hidden sm:inline">{me && !me.guest ? 'Profile' : 'Sign in'}</span><span className="sr-only sm:hidden">Profile and settings</span></Link>
      </div>
    </header>
    {bootError && <div className="wrap pt-4"><div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-bad/50 px-4 py-3 text-bad">{bootError}<button className="btn btn-soft" onClick={() => location.reload()}>Try again</button></div></div>}
    <main id="main" className="pb-28 md:pb-0">{children}</main>
    <footer className="mt-20 border-t border-line pb-28 md:pb-0"><div className="wrap flex flex-wrap items-center justify-between gap-x-8 gap-y-2 py-8 text-sm text-muted"><p>Styling guidance and visual estimates. Not a guarantee of a real haircut.</p><p className="flex gap-6"><Link href="/privacy" className="py-2 hover:text-paper">Privacy</Link><Link href="/terms" className="py-2 hover:text-paper">Terms</Link></p></div></footer>
    <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-6 border-t border-line bg-panel pb-[env(safe-area-inset-bottom)] md:hidden">{NAV.map(([h, t, i]) => <Link key={h} href={h} aria-current={on(h) ? 'page' : undefined} className="flex min-h-16 flex-col items-center justify-center gap-1 text-[.72rem] text-muted aria-[current]:font-semibold aria-[current]:text-sky"><Icon n={i} />{t}</Link>)}</nav>
    <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-24 z-50 flex justify-center px-4 md:bottom-8">{notice && <p className="rounded-xl bg-paper px-5 py-3 font-medium text-ink shadow-xl">{notice}</p>}</div>
  </>;
}
