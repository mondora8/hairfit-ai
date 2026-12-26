import type { Metadata } from 'next';
import { Prose } from '@/components/prose';
export const metadata: Metadata = { title: 'Privacy notice' };
export default function Privacy() {
  return <Prose title="Privacy notice" sections={[
    ['Why we need a photo', <p key="1">To estimate visible facial proportions and hair details, recommend haircuts, and make the previews you ask for. We don’t use it to identify you or for anything else.</p>],
    ['What happens to it', <><p>Your photo is uploaded over an encrypted connection after you agree. We remove its metadata, such as location, and keep it in private storage. Images open only through links that expire within minutes.</p><p>Facial landmarks are used while the photo is being measured and then discarded. We store only the results: a few ratios, the estimated shape, and hair details.</p></>],
    ['Image previews', <p key="3">Previews are made by an outside image service. The first time you ask for one, we name that service and ask for your agreement. Only a crop of your head and shoulders is sent, with instructions for the haircut. Analysis and recommendations don’t use an outside service.</p>],
    ['Training', <p key="4">We don’t use your photos or previews to train models.</p>],
    ['How long we keep things', <><p>Photos, analyses and previews are deleted automatically, after one day unless you choose otherwise in settings. Previews you save stay until you remove them.</p><p>Guest profiles are removed after a week without use. Counters that limit how often costly features run are kept for up to two days, using a scrambled form of your network address.</p></>],
    ['On your device', <p key="6">We store a sign-in token in your browser so the site can recognise you. There are no advertising or tracking cookies.</p>],
    ['Your choices', <p key="7">In settings you can delete your current photo, all images, or your whole account, and choose how long photos are kept. Deletion starts straight away.</p>],
    ['Who can use HAIRFIT', <p key="8">HAIRFIT is for adults aged 18 and over. Upload only photos of yourself.</p>],
  ]} />;
}
