export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) { super(message); }
}
const OFFLINE = 'We can’t reach HAIRFIT right now. Check your connection and try again.';

let getToken: () => Promise<string | null> = async () => null;
let onSignedOut: () => void = () => {};
export const connect = (g: typeof getToken, out: typeof onSignedOut) => { getToken = g; onSignedOut = out; };

async function fail(r: { status: number; text: () => Promise<string> }): Promise<never> {
  let b: { code?: string; message?: string } = {};
  try { b = JSON.parse(await r.text()); } catch { /* a proxy error page, not our JSON */ }
  if (b.code === 'signed_out') onSignedOut();
  throw new ApiError(r.status, b.code ?? 'network', b.message ?? (r.status >= 500 ? OFFLINE : 'That didn’t work. Please try again.'));
}

export async function raw(path: string, init: RequestInit = {}, token?: string | null) {
  const t = token === undefined ? await getToken() : token;
  let r: Response;
  try { r = await fetch('/api' + path, { ...init, headers: { ...(t ? { Authorization: `Bearer ${t}` } : {}), ...init.headers } }); }
  catch { throw new ApiError(0, 'network', OFFLINE); }
  if (!r.ok) return fail(r);
  return r;
}
export async function api<T>(path: string, method = 'GET', body?: unknown, token?: string | null): Promise<T> {
  return (await raw(path, { method, ...(method === 'GET' ? {} : { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body ?? {}) }) }, token)).json();
}

/** Multipart upload with real progress, which fetch can't report. */
export async function upload<T>(path: string, form: FormData, onProgress: (f: number) => void, signal: AbortSignal): Promise<T> {
  const token = await getToken();
  return new Promise((ok, no) => {
    const x = new XMLHttpRequest();
    x.open('POST', '/api' + path);
    if (token) x.setRequestHeader('Authorization', `Bearer ${token}`);
    x.upload.onprogress = e => e.lengthComputable && onProgress(e.loaded / e.total);
    x.onload = () => x.status < 300 ? ok(JSON.parse(x.responseText)) : fail({ status: x.status, text: async () => x.responseText }).catch(no);
    x.onerror = () => no(new ApiError(0, 'network', OFFLINE));
    x.onabort = () => no(new ApiError(0, 'aborted', 'Upload cancelled.'));
    signal.addEventListener('abort', () => x.abort());
    x.send(form);
  });
}
export const message = (e: unknown) => e instanceof ApiError ? e.message : 'Something went wrong. Please try again.';

export function saveBlob(blob: Blob, name: string) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
}
/** Share sheet where the device has one. Returns false when sharing files isn't supported. */
export async function shareBlob(blob: Blob, name: string, title: string): Promise<boolean> {
  const file = new File([blob], name, { type: blob.type });
  if (!navigator.canShare?.({ files: [file] })) return false;
  try { await navigator.share({ files: [file], title }); } catch (e) { if ((e as Error).name !== 'AbortError') return false; }
  return true;
}
