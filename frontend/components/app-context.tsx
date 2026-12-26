'use client';
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { SupabaseClient } from '@supabase/supabase-js';
import { api, ApiError, connect, message } from '@/lib/api';
import type { Config, Me, Saved, Session } from '@/lib/types';

const GUEST = 'hairfit.guest', ACCOUNT = 'hairfit.account';
const read = (k: string) => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k: string, v: string | null) => { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch { /* private mode: the session lasts until reload */ } };

interface Ctx {
  ready: boolean; config: Config | null; me: Me | null; session: Session | null; saved: Saved[]; bootError: string | null; recovering: boolean;
  pending: File | null; setPending: (f: File | null) => void;
  setSession: (s: Session | null) => void; setMe: (m: Me) => void; ensureUser: () => Promise<void>; refresh: () => Promise<void>;
  signIn: (email: string, pw: string) => Promise<void>; register: (email: string, pw: string) => Promise<'in' | 'confirm'>;
  resetPassword: (email: string) => Promise<void>; newPassword: (pw: string) => Promise<void>;
  signOut: () => Promise<void>; forget: () => Promise<void>;
  save: (style: string, tryon?: string) => Promise<void>; unsave: (id: string) => Promise<void>;
  toast: (t: string) => void; notice: string | null;
}
const C = createContext<Ctx>(null!);
export const useApp = () => useContext(C);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false), [config, setConfig] = useState<Config | null>(null), [me, setMe] = useState<Me | null>(null);
  const [session, setSession] = useState<Session | null>(null), [saved, setSaved] = useState<Saved[]>([]), [bootError, setBootError] = useState<string | null>(null);
  const [pending, setPending] = useState<File | null>(null), [notice, setNotice] = useState<string | null>(null), [recovering, setRecovering] = useState(false);
  const sb = useRef<SupabaseClient | null>(null), mem = useRef<Record<string, string | null>>({}), timer = useRef<ReturnType<typeof setTimeout>>(undefined);

  const toast = useCallback((t: string) => { setNotice(t); clearTimeout(timer.current); timer.current = setTimeout(() => setNotice(null), 5000); }, []);
  const get = (k: string) => mem.current[k] ?? read(k);
  const put = (k: string, v: string | null) => { mem.current[k] = v; write(k, v); };
  const token = useCallback(async () => {
    if (sb.current) { const t = (await sb.current.auth.getSession()).data.session?.access_token; if (t) return t; }
    return get(ACCOUNT) ?? get(GUEST);
  }, []);

  const load = useCallback(async () => {
    if (!await token()) { setMe(null); setSession(null); setSaved([]); return; }
    try {
      const m = await api<Me>('/me');
      const [s, v] = await Promise.all([api<Session | null>('/sessions/current'), m.guest ? Promise.resolve([]) : api<Saved[]>('/saved')]);
      setMe(m); setSession(s); setSaved(v);
    } catch (e) { if (!(e instanceof ApiError && e.code === 'signed_out')) throw e; }
  }, [token]);

  useEffect(() => {
    connect(token, () => { put(ACCOUNT, null); put(GUEST, null); setMe(null); setSession(null); setSaved([]); });
    (async () => {
      try {
        const c = await api<Config>('/config', 'GET', undefined, null);
        if (c.auth_mode === 'supabase') {
          const { createClient } = await import('@supabase/supabase-js');
          sb.current = createClient(c.supabase_url, c.supabase_anon_key);
          sb.current.auth.onAuthStateChange(ev => { if (ev === 'PASSWORD_RECOVERY') setRecovering(true); });
        }
        setConfig(c);
        await load();
        if (sb.current && get(GUEST) && (await sb.current.auth.getSession()).data.session) await adopt(); // came back from an email link
      } catch (e) { setBootError(message(e)); }
      setReady(true);
    })();
  }, [token, load]); // eslint-disable-line

  const ensureUser = useCallback(async () => {
    if (await token()) return;
    put(GUEST, (await api<{ token: string }>('/auth/guest', 'POST', {}, null)).token);
    setMe(await api<Me>('/me'));
  }, [token]);

  /** Bring the guest's photo and previews into the account that just signed in. */
  const adopt = async () => {
    const g = get(GUEST);
    if (g) { try { await api('/auth/claim', 'POST', { guest_token: g }); } catch { /* the guest session had already expired */ } put(GUEST, null); }
    await load();
  };
  const signIn = async (email: string, password: string) => {
    if (sb.current) { const { error } = await sb.current.auth.signInWithPassword({ email, password }); if (error) throw new ApiError(401, 'bad_login', error.message); }
    else put(ACCOUNT, (await api<{ token: string }>('/auth/login', 'POST', { email, password }, null)).token);
    await adopt();
  };
  const register = async (email: string, password: string) => {
    if (sb.current) {
      const { data, error } = await sb.current.auth.signUp({ email, password, options: { emailRedirectTo: location.origin + '/settings' } });
      if (error) throw new ApiError(400, 'signup', error.message);
      if (!data.session) return 'confirm' as const;
    } else put(ACCOUNT, (await api<{ token: string }>('/auth/register', 'POST', { email, password }, null)).token);
    await adopt();
    return 'in' as const;
  };
  const resetPassword = async (email: string) => { const r = await sb.current?.auth.resetPasswordForEmail(email, { redirectTo: location.origin + '/settings' }); if (r?.error) throw new ApiError(400, 'reset', r.error.message); };
  const newPassword = async (password: string) => { const r = await sb.current?.auth.updateUser({ password }); if (r?.error) throw new ApiError(400, 'reset', r.error.message); setRecovering(false); };
  const forget = async () => { await sb.current?.auth.signOut({ scope: 'local' }); put(ACCOUNT, null); put(GUEST, null); setMe(null); setSession(null); setSaved([]); };
  const save = async (style: string, tryon?: string) => { const v = await api<Saved>('/saved', 'POST', { style, tryon }); setSaved(s => [v, ...s.filter(x => x.id !== v.id)]); };
  const unsave = async (id: string) => { await api(`/saved/${id}`, 'DELETE'); setSaved(s => s.filter(x => x.id !== id)); };

  const value = useMemo(() => ({ ready, config, me, session, saved, bootError, recovering, pending, setPending, setSession, setMe, ensureUser, refresh: load, signIn, register,
    resetPassword, newPassword, signOut: forget, forget, save, unsave, toast, notice }), [ready, config, me, session, saved, bootError, recovering, pending, notice]); // eslint-disable-line
  return <C.Provider value={value}>{children}</C.Provider>;
}
