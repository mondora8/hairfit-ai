import type { NextConfig } from 'next';

const backend = (process.env.BACKEND_URL ?? 'http://localhost:8000').replace(/\/$/, '');

const config: NextConfig = {
  // The browser only ever talks to this origin; /api is passed on to the FastAPI service.
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${backend}/api/:path*` }];
  },
  async headers() {
    return [{
      source: '/:path*',
      headers: [
        { key: 'X-Frame-Options', value: 'DENY' },
        { key: 'X-Content-Type-Options', value: 'nosniff' },
        { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
        { key: 'Permissions-Policy', value: 'camera=(self), microphone=(), geolocation=()' },
        { key: 'Strict-Transport-Security', value: 'max-age=31536000' },
      ],
    }];
  },
  poweredByHeader: false,
};
export default config;
