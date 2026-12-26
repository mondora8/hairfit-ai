'use client';
import { useRouter } from 'next/navigation';
import { useRef } from 'react';
import { useApp } from './app-context';
import { Icon } from './ui';

export function PhotoActions({ onFile, onCamera }: { onFile?: (f: File) => void; onCamera?: () => void }) {
  const router = useRouter(), { setPending } = useApp(), input = useRef<HTMLInputElement>(null);
  return (
    <div className="flex flex-col gap-3 sm:flex-row">
      <button className="btn btn-main min-h-14 px-7 text-lg" onClick={onCamera ?? (() => router.push('/analysis?start=camera'))}><Icon n="camera" />Take a photo</button>
      <button className="btn btn-soft min-h-14 px-7 text-lg" onClick={() => input.current?.click()}><Icon n="upload" />Upload photo</button>
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="hidden" aria-label="Choose a photo" onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (!f) return; if (onFile) onFile(f); else { setPending(f); router.push('/analysis'); } }} />
    </div>
  );
}
