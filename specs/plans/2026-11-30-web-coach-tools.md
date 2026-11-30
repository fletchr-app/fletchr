# Coach tools in the browser

Status: planned
Design: [web-coach-tools.md](../design/web-coach-tools.md)
Issue: #196

Two stages, each its own PR on `develop`. Stage 1 is the frame (entry, sign-in, shell, hosting) and settles the open checks; stage 2 brings the checklists. Every stage ends with pytest, Vitest, type-check, a try in the browser on the dev stack (:8080) and a try of the phone app (it must not change).

## 1. Frame: entry, sign-in, shell, hosting

Checks first (a throwaway branch is fine; results go into the design doc, the [check] marks are removed):

- [ ] A second entry `web.html` with a minimal Vue app builds next to `index.html`; `npx cap sync android` still takes `index.html` only.
- [ ] Ionic overlays (`alertController`, toast) inside a shell without `IonApp` and without `@ionic/vue-router`; if not, `IonApp` as the outer frame.
- [ ] The production build runs under the CSP of the design doc: no `unsafe-eval` (vue-i18n), whether Ionic needs `style-src 'unsafe-inline'`.
- [ ] The web bundle imports no Capacitor plugin (check the build output for `@capacitor`, `@aparajita`).

Server:

- [ ] `X-Fletchr-Client: web` on `/api/token/`, `/api/token/refresh/` (`SafeTokenRefreshView`), `/api/token/blacklist/`: subclasses that set, read and clear the refresh cookie (`HttpOnly`, `Secure` outside DEBUG, `SameSite=Strict`, `Path=/api/token/`, max age from `SIMPLE_JWT`). Without the header unchanged.
- [ ] Tests: sign-in sets the cookie and leaves `refresh` out of the body; refresh rotates from the cookie and the old token is blacklisted; refresh without the header ignores the cookie; blacklist clears the cookie; wrong or missing cookie answers 401; the phone flow (body tokens) is unchanged.
- [ ] `npm run types:api` if the schema changes (it should not: same request and answer shapes).

App (`src/web/`):

- [ ] `web.html`, `src/web/main.ts`: Vue, `vue-router` with `createWebHistory('/web/')`, i18n, theme (light/dark from the system).
- [ ] `useWebAuth`: typed `openapi-fetch` client, access token in memory, refresh from the cookie on start and on 401 (one refresh at a time), sign-out. Vitest: refresh on start, refused refresh shows sign-in, two parallel 401 make one refresh.
- [ ] Sign-in page (email, password, link to the password reset flow), errors through `errorMessage`.
- [ ] Shell: sidebar with the teams you coach (`/api/me/` or the team list), area "Checklists", name and sign-out; content area. Who coaches no team: "Use the app" and sign-out.
- [ ] Narrow window (below about 1024 px): hint to use the app.
- [ ] Locales (en, de) for every new text.

Hosting:

Hosting (the web build in the server image, served by Django):

- [ ] `server/Dockerfile`: first stage `node` (version as in CI) with `npm ci` and `npm run build-only` from the build context `app` (repository root); the final stage copies `dist/` to e.g. `/app/web`. A `.dockerignore` for that context keeps out `node_modules`, `android`, `server`, `dist` **[check: BuildKit reads the `.dockerignore` of a named context]**.
- [ ] Build context `app=.` next to `shared=shared` in `.github/workflows/deploy.yml`, `deploy/docker-compose.yml` and `docker-compose.prod.yml`. Build time in CI with the gha cache noted.
- [ ] The web build needs no server address: `useWebAuth` talks to its own origin. No `VITE_` value from `.env` may end up in the web bundle **[check]**.
- [ ] Django: `/web/` files through WhiteNoise (`WHITENOISE_ROOT` or an extra static folder, whichever keeps `/web/` as prefix); a catch-all view for other paths under `/web/` answers `web.html` (no cache for it; hashed assets long cache); CSP, `X-Frame-Options: DENY` and `Referrer-Policy` on those answers; `/` redirects to `/web/`. Tests: a deep link answers `web.html` with the CSP, an asset answers with its type, `/api/` unchanged.
- [ ] `deploy/nginx/02-fletchr-https.conf`: remove the "Fletchr server" placeholder at `/` (Django answers it now). No other change.
- [ ] `deploy/Caddyfile`: `/web/*` to Django; the phone app in the browser at `/` stays.
- [ ] `update.sh` and its tests: nothing changes (the image carries the files); check that a local build without a pullable image still works.
- [ ] SELFHOSTING.md: one line that the web tools come with the image at `/web/`; README: the web tools on the dev stack.

Docs: design doc (checks resolved, status), CHANGELOG.

## 2. Checklists in the browser

Shared components (phone screens unchanged in look and behaviour):

- [ ] `ChecklistTemplateEditor.vue` out of `ChecklistTemplatesView.vue`: props (template in editor form), events (save, discard, delete); no API calls inside. The phone view uses it.
- [ ] `ChecklistGrid.vue` out of `ChecklistGridView.vue`: props (template, lists), no API calls. The phone view uses it.
- [ ] Vitest where logic moves (editor form to template and back stays in `src/lib/checklist.ts`).

Web pages:

- [ ] Checklists of a team: table (name, items, lists assigned, last change), "New".
- [ ] Editor page: two columns (sections left, items of the chosen section right), keyboard (Enter in an item title adds the next item, Tab through fields), save, discard, delete with confirmation. Leaving with unsaved changes asks.
- [ ] Assign: the team's archers with check boxes, those with an open list of this template marked; one `PUT /api/checklists/<uid>/` per archer with a new uid, one after the other, progress, summary of failures with "try again" for those.
- [ ] Grid: rows archers, columns items grouped by section, cells ticked / open / answer, progress per row, sticky first column and header; read only.
- [ ] Locales (en, de).

Checks:

- [ ] Browser: a template with 40 items typed by keyboard only; assigning to 10 archers; the grid of that template; the lists appear in the phone app after a pull.
- [ ] Phone (Dev app): templates editor and grid look and work as before.

Docs: design doc status, CHANGELOG, what's new (short).
