# ADR-0001: JWT transport (Bearer + HttpOnly cookie) and immediate-signin registration

- **Status:** Accepted
- **Date:** 2027-01-01
- **Phase:** 01
- **Implements:** D-03, D-05

## Context

The API must serve three clients with one auth design:

1. Automated tests and Swagger UI, which are simplest with an `Authorization: Bearer <token>` header.
2. The Next.js frontend, which should avoid storing tokens in `localStorage` (XSS exposure).
3. A future same-origin reverse-proxy deployment where cookies work seamlessly.

Registration is part of the first-run/demo flow; forcing a second login call adds friction for a reviewer.

## Decisions

1. **Passwords:** Argon2id via `argon2-cffi` directly (no `passlib`). Verification never raises for a mismatch; it returns `False`. Unknown-email logins still run one Argon2 verification against a fixed dummy hash to reduce timing-based user enumeration.
2. **Tokens:** JWT HS256 via PyJWT with required `sub`, `iat`, `exp` and validated `iss`/`aud`. `sub` is the user UUID string.
3. **Dual transport:** `get_current_user` reads `Authorization: Bearer` first (via `OAuth2PasswordBearer(auto_error=False)`), then falls back to the `access_token` HttpOnly cookie.
4. **Cookie attributes:** `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=expires_in`; `Secure` is controlled by `COOKIE_SECURE` and forced on in `APP_ENV=production`.
5. **Registration returns `201`** with `{user, access_token, token_type:"bearer", expires_in}` and sets the cookie — the user is signed in immediately. Login returns `200` with the same body. Logout is `204` and clears the cookie (auth optional).
6. **Failures:** Missing credentials → `401 UNAUTHORIZED`; bad/expired token or bad password → `401 INVALID_TOKEN` / `INVALID_CREDENTIALS`; duplicate email → `409 EMAIL_ALREADY_EXISTS`. All use the uniform envelope.
7. **Email identity:** emails are stripped and lowercased before storage and lookup; the column has a unique index `ix_users_email`.

## Consequences

- Tests can use Bearer headers, while the browser UI relies on the cookie jar; both exercise the same dependency.
- Cross-subdomain PaaS deployments may need `SameSite=None; Secure` (documented in deployment docs); the recommended VPS path serves `/api/*` same-origin via Caddy so `Lax` works unchanged.
- Logout only clears the cookie; stateless JWTs remain valid until expiry if captured as a Bearer token (acceptable for v1; no token blocklist).
