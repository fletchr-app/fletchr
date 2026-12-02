# Ready-made checklists and evaluation forms

Status: implemented
Design: [checklists-and-badges.md](../design/checklists-and-badges.md), [evaluations.md](../design/evaluations.md)
Issue: #202

Decided 2026-12-01: "New checklist" and "New form" start empty or from one that ships with Fletchr, in the app and in the browser. Checklist: a beginners' course after the lessons of a club's beginners' booklet, own wording, no health data and no privacy page. Form: the shooting technique form (DSB squad technique structure) that every team used to get on its own; new teams now start without a form. Kept in the repository, texts through gettext (English, German). One PR on `develop`.

## Server

- [x] `checklists/starters.py`: the beginners' course (8 sections, 47 items; dominant eye and bow hand as profile fields, arrow length and finger protection as choices, glove size, draw length and arrow length as values, brace heights as section text). `GET /api/checklist-starters/` (any account), sections and items without keys.
- [x] `evaluations/defaults.py` `starters()`: the shooting technique form with its keys. `GET /api/evaluation-starters/`.
- [x] Teams no longer get the form when the forms are read (`ensure_default` removed). Teams that have it keep it.
- [x] Tests: the offers, German texts for every text of the course, the course saved as a team's checklist, a form saved from the German offer reads in English for another member, a new team has no form. Tests that need a form get it from the `technique_form` fixture.
- [x] Catalog (`translate_de.py`), `npm run types:api`.

## App and browser

- [x] `StarterPicker.vue` (no Capacitor import): "Empty" plus the offers with name, description and size.
- [x] Browser: `ChecklistEditorPage` and `EvaluationFormPage` show it first for a new one; a picked offer counts as unsaved.
- [x] App: Team, Checklists and Team, Evaluation forms show it on "New"; "New checklist" from the team page too.
- [x] App: "New evaluation" in a team without a form says so (coach: link to the forms; archer: the coaches have not set one up), instead of the offline hint.
- [x] `src/lib`: `draftOfStarter`, `formDraftOfStarter` (Vitest). Locales (en, de).

## Checks

- [x] pytest, Vitest, type-check.
- [x] Browser on the dev stack (server files copied into the container): new checklist from the course (German, 8 sections, saved with 50 items; lesson 6 later cut to two items, 47), new form from the technique form (5 groups), leave guard after picking.
- [x] Phone (Dev app, 2026-12-01): "New checklist" and "New form" show the choice (course with 47 items, technique form with 20 criteria), picking the course fills the editor with the profile fields; without the server the choice offers "Empty" and says the offers could not be loaded.
- [ ] Phone: the hint on "New evaluation" in a team without a form (needs a new team; not checked).

Docs: design docs, CHANGELOG.
