import Link from 'next/link';
export default function NotFound() { return <section className="wrap py-24"><h1 className="text-6xl">Page not found</h1><p className="mt-4 text-muted">That link doesn’t lead anywhere.</p><Link href="/" className="btn btn-main mt-6">Go home</Link></section>; }
