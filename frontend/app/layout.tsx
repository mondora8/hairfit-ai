import '@fontsource-variable/figtree';
import '@fontsource-variable/big-shoulders';
import './globals.css';
import type { Metadata, Viewport } from 'next';
import { AppProvider } from '@/components/app-context';
import { Shell } from '@/components/shell';

export const metadata: Metadata = {
  title: { default: 'HAIRFIT AI: find your haircut', template: '%s | HAIRFIT AI' },
  description: 'Take a selfie, see which men’s haircuts suit your face and hair, and preview them on your own photo.',
};
export const viewport: Viewport = { themeColor: '#0c0d11', viewportFit: 'cover' };

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><AppProvider><Shell>{children}</Shell></AppProvider></body></html>;
}
