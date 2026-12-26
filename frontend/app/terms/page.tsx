import type { Metadata } from 'next';
import { Prose } from '@/components/prose';
export const metadata: Metadata = { title: 'Terms' };
export default function Terms() {
  return <Prose title="Terms" sections={[
    ['What HAIRFIT is', <p key="1">A styling tool. Face shape, match scores and suggestions are estimates from one photo. They aren’t measurements of attractiveness, or medical advice about hair or scalp.</p>],
    ['Previews', <p key="2">Previews are made with AI and are visual estimates. Your real haircut depends on your hair, your head shape and your barber. If you share a preview, say that it’s AI-made.</p>],
    ['Your photos', <p key="3">Upload only photos of yourself, and only if you’re 18 or older. You keep all rights to your photos. You let us process them only to provide the features you use.</p>],
    ['Fair use', <p key="4">Don’t use HAIRFIT to alter pictures of other people, to mislead anyone, or to get around daily limits. We may block accounts that do.</p>],
    ['Availability', <p key="5">Some features rely on outside services and may be limited or unavailable at times.</p>],
  ]} />;
}
