# PDF on a checklist template (#178 stage 3, #209)

Design: [checklists-and-badges.md](../design/checklists-and-badges.md#pdf). Date: 2026-12-01.

The club's own PDF (a beginners' booklet, a handout) on a template. A coach uploads it in the template editor (browser and app, the editor is shared), the archer opens it from their list on the phone in the phone's PDF viewer, also offline after the first time. Fletchr does not make a PDF from a list.

## Decisions (2026-12-01)

- Upload in the browser and in the app (the shared `ChecklistTemplateEditor`); a file field (`<input type="file" accept="application/pdf">`), which the Android WebView of Capacitor answers with the system file picker, so no plugin for picking.
- On the phone the file is saved in the app's folder and opened in the system's PDF viewer with a plugin: `@capawesome-team/capacitor-file-opener` (8.1.1, MIT, peer `@capacitor/core >=8`) **[check when building: whether it brings its own FileProvider or uses the one in the manifest, and that Android needs no new permission]**.
- In the browser the PDF opens in a new tab (the browser's viewer).
- One PDF per template. Upload or replace only on a saved template (a new one is saved first).

## Server

- [x] Model `ChecklistDocument` in `checklists`: team, `file` (stored like media: `checklists/<team>/<id>.pdf`, local disk or S3), `name` (the file name as uploaded, shortened), `size`, uploaded_by, created_at. `ChecklistTemplate.pdf` and `Checklist.pdf`: FK to it, `SET_NULL`. A list copies the template's `pdf` on assignment.
- [x] A document goes (row and file) when no template and no list points to it any more: after a replace or remove, after a template or list is deleted (`post_delete`, also for cascades such as an account deletion), the file on `transaction.on_commit` as for avatars.
- [x] `POST /api/checklist-templates/<id>/pdf/` (multipart, field `file`): coaches of the team; PDF only (starts with `%PDF`), at most 10 MB **[proposed]**; replaces the template's file; answers the template. `DELETE` the same route: the template has no PDF any more.
- [x] `GET /api/checklist-documents/<id>/file/?token=`: a signed link (as photos: one user, one file, `MEDIA_LINK_SECONDS`), checked again at the request: a coach of the document's team, or someone who may read a list with this document (`readable`). `Content-Type: application/pdf`, `Content-Disposition: inline` with the name, through `media.files.serve` (S3 redirect included).
- [x] Serializers: `pdf` on template and list: `{id, name, size, url}` or null; `url` signed per request.
- [x] The routes in the visibility matrix (no session data, as the other checklist routes); German texts for the new errors.
- [x] Tests: upload by a coach, refused for an archer and another team (403 / 404), not a PDF and too large refused (400), replace keeps the old file while a list uses it and deletes it after that list goes, template delete with and without lists, reading: coach, archer with the list, archer without it, a stranger, a token of another user, an old token.

## App and browser

- [x] `npm run types:api`.
- [x] `ChecklistPdfRow` (shared, no Capacitor) in the default slot of `ChecklistTemplateEditor`, on both editor pages: the name and size, "Upload PDF" / "Replace" / "Remove"; on a new template a hint to save first. Upload with `FormData` through the typed client (`bodySerializer`, as the avatar). Errors from the server shown as in the editor.
- [x] Browser: the name is a plain link to `url` with `target="_blank"` (a `window.open` after the click was blocked); the page fetches the template again every 45 minutes for a fresh link.
- [x] Phone: `src/lib/checklist-pdf.ts` (storage file, may import Capacitor as the others): `openChecklistPdf(doc)` saves `checklist-pdf/<id>/<name>.pdf` in `Directory.Data` if it is not there (downloaded with the sign-in header, a stored link would have expired), then opens it with the plugin; offline with the file there it opens without the server; offline without it an error text. The id of a document never gets another file, so there is nothing to refresh. `file_paths.xml`: `files-path` for `checklist-pdf/`.
- [x] Cleanup: after a checklist pull, folders of documents no list or template on the phone points to are deleted; all at sign-out.
- [x] The list on the phone (archer read only, coach): a row "PDF" with the name, tapping opens it. The browser has no list page, so there only the editor.
- [x] Texts en/de.
- [x] `npm install @capawesome-team/capacitor-file-opener`, `CAP_ANDROID_SCHEME=http npx cap sync android`.

## Finish

- [x] pytest, Vitest, type-check, `build-web`.
- [x] Dev stack on :8080 (2026-12-01): upload, a non-PDF refused, replace, the save-first hint, light and dark, no console errors; the link answers the PDF `inline` with its name. The new tab itself not seen (the app's browser pane opens no tabs). A list assigned before a replace keeps the old PDF: pytest.
- [x] Phone (Dev app, 2026-12-02, as a coach on an archer's list): the PDF row, opens in the Google PDF viewer with its name as the title, opens again with the server stopped (from the phone's copy); dark theme.
- [ ] Phone: upload from the app's editor (needs a PDF on the phone and the system file picker) and the light theme, not checked.
- [x] Docs: design doc (PDF section, status line), plan index, `web-coach-tools.md` (#209), CHANGELOG.
- [ ] PR.

## Open

- A limit per team for the documents (now only 10 MB per file; replaced files go once unused).
- Whether the archer's data export should list which PDF a list had (the file itself stays out, it is the club's).
