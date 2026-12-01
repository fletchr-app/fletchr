# Evaluation forms and evaluations in the browser

Status: implemented
Design: [web-coach-tools.md](../design/web-coach-tools.md) (section "Evaluations"), [evaluations.md](../design/evaluations.md)
Issue: #203

Decided 2026-12-01: the form editor and a read-only team table; writing an evaluation stays in the app. The table shows coach evaluations only (no self-assessments yet). Ready-made forms are #202, not here. One PR on `develop`.

## Server

- [x] `template` filter on `GET /api/evaluations/` (`template_version__template`), so a table loads only the evaluations of one form. Test: the filter returns the evaluations of every version of that form and no others.
- [x] `npm run types:api`.

## Logic (`src/lib/evaluation.ts`, Vitest)

- [x] `FormDraft` (id, name, groups with title and criteria), `formDraftOf(template?)`, `formSignature`, `formBody` (groups flattened, each criterion gets its group's title, empty labels dropped, keys kept).
- [x] `latestByArcher(evaluations)`: per archer the newest coach evaluation (date, then `updated_at`); `byDate` for the history.
- [x] `ratingOf(evaluation, key)`: the rating of a criterion or null; `historyCriteria` keeps criteria only older versions had.

## Browser

- [x] `EvaluationFormEditor.vue` (no Capacitor import): groups on the left (name, count, add group, Save/Discard, Delete), the chosen group on the right (title, up/down/remove group, criteria with label, description, low, high). Enter in a label adds the next criterion with the cursor in it.
- [x] Sidebar: "Evaluations" under each team.
- [x] `EvaluationsPage`: the team's forms (name, criteria, version, last change), "New form", links to edit and the table. (No count of evaluations: it would load every evaluation of the team.)
- [x] `EvaluationFormPage` (new and edit): the editor, version hint, unsaved-changes guard as for checklists; a refused delete (409, evaluations exist) shows the server's message.
- [x] `EvaluationTablePage`: rows the team's archers, columns the criteria of the newest version grouped, cells the rating of each archer's latest coach evaluation, plus date and average; an archer without one says so. Head and names stay in view.
- [x] `EvaluationArcherPage`: one archer and one form, rows the criteria, columns the coach evaluations by date (oldest left), with author, average, comment and goals.
- [x] Locales (en, de).

The phone's forms screen stays as it is: its editor is one flat list with a group field per criterion, and turning it into the grouped editor would change the phone screen.

## Checks

- [x] pytest, Vitest, type-check, `npm run build-web` without Capacitor plugins.
- [x] Browser on the dev stack (`dev:web`; the dev server's image does not have the new filter yet, the pages' own check by `template_id` covered it): a form typed by keyboard (two groups, five criteria), unsaved-changes prompt, save makes version 2, saving the built-in form unchanged keeps version 1, delete of a used form refused with the server's message; table and archer history with 8 evaluations of 6 archers.
- [x] Phone (Dev app): the form from the browser shows in the forms screen (5 criteria, version 2), the phone editor shows the renamed group on every criterion, and a new evaluation offers it with both groups (checked 2026-12-01 after the merge).

Docs: design doc, CHANGELOG.
