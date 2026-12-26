# API

All paths start with `/api`. Send `Authorization: Bearer <token>`: a guest token from `/auth/guest`, a local token, or a Supabase access
token. Errors are `{"code", "message"}`, and the message is safe to show. Interactive docs are at `/api/docs` outside production.

| Method and path | Purpose |
|---|---|
| `GET /health`, `GET /config` | Health check; public settings |
| `POST /auth/guest` | Guest session |
| `POST /auth/register`, `/auth/login` | Local accounts (`AUTH_MODE=local`) |
| `POST /auth/claim` | Move a guest's photo and previews into the signed-in account |
| `GET`, `PATCH`, `DELETE /me` | Profile, preferences, retention; delete account |
| `DELETE /me/images` | Delete every image and analysis |
| `POST /sessions` | Upload a photo (multipart `photo`, `consent`) |
| `GET /sessions/current`, `GET`, `DELETE /sessions/{id}` | Read or delete a photo |
| `POST /sessions/{id}/analyse` | Measure face and hair |
| `PATCH /sessions/{id}/details` | Confirm texture, length, hairline, face shape |
| `POST /sessions/{id}/recommendations` | Rank haircuts |
| `POST`, `GET /sessions/{id}/tryons` | Start or list previews |
| `GET`, `DELETE /tryons/{id}` | Job status and signed image link |
| `GET /styles`, `/styles/{slug}` | Catalogue |
| `GET /barber-card` | PNG card (`style`, optional `tryon` or `saved`, `edge`) |
| `GET`, `POST /saved`, `DELETE /saved/{id}` | Favourites (accounts only) |
| `GET /files/{token}` | Private image through an expiring signed link |
