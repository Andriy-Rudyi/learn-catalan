# Working on LangWave (learn-catalan)

A Flask site for learning Catalan (and, on the test site, other languages)
through Ukrainian, English, Spanish and French. README.md describes every
part; read the section of the part you change. The people who work on it
speak Ukrainian: answer them in Ukrainian, plainly, without jargon.

## Lessons: one topic, one lesson

**Never join topics into one lesson** (the owner: «не треба уроки
об'єднувати»). Every grammar or phonetics topic gets a lesson of its own,
with its own explanation, examples and exercises, in every language section.
If a lesson would cover two topics, even close ones, write two lessons; a
comparison of the two (por / para) is one more lesson, not a replacement.

## Where things run

| Branch | Where | How it gets there |
| --- | --- | --- |
| `dev` | the test site (the owner's laptop, https://langsite.tail828a5c.ts.net), its own database | every commit on `dev`, within ~5 minutes |
| `prod` | the main site (Render, https://learn-catalan.onrender.com), the Neon database | only the workflow "Release to the main site", **run by the owner** |

- Work on a branch of your own and open a pull request into `dev`; do not
  push to `dev` directly, and never to `prod`. Never run the Release
  workflow, and never rewrite history (`push --force`, rebase) of `dev` or
  `prod`.
- The test site has `TEST_SITE=True`: the parts still in beta (translator,
  /text, the C1/C2 course, the sections of other languages) are on there and
  off on the main site (`BETA_DEFAULT` in flaskblog/config.py; the editor
  can switch any part at /admin/features/).

## Before a change is done

- Run the whole suite: `python -m unittest discover -s flaskblog/tests -t .`
  (about 12 minutes). Push only when it is green; add tests for what you
  change, especially for what a visitor sees.
- Tests run with CSRF off (`TestConfig`); a form or `fetch` POST that the
  real site must accept needs a test with `WTF_CSRF_ENABLED = True`.
- Every visible string is Ukrainian in the code, wrapped in `_()`, with its
  English, Spanish, French, Catalan and German entries in
  `flaskblog/i18n/{en,es,fr,ca,de}.py` (the tests check that the catalogues
  have the same keys and that English, French, Catalan and German pages have no
  Cyrillic).
- Database changes: a new Alembic migration in `migrations/versions/`.
  Never edit or delete a migration that may have run (the test site and
  Neon apply them on deploy); add another one after it. Check it with
  `flask db upgrade` on SQLite and, if you can, PostgreSQL.
- Write the change into the news (README, "News"): one line at the end of
  `flaskblog/updates/data/log.tsv` in Ukrainian (date, tab, tab, text), in
  the same commit; and when visitors will notice and like it, an entry in
  `flaskblog/updates/data/news.json` in all six languages too.

## Rules of the house

- Secrets (API keys, passwords, database addresses) never go into the code,
  commits, chat or logs: they live in GitHub secrets, Render's environment
  and `/etc/langsite/env` on the laptop. Show only variable names.
- Do not add a global `CSRFProtect`: the conjugator, the translator and
  other pages post without a form token. Forms use `ActionForm` (or their
  own FlaskForm) and `form.hidden_tag()`.
- Admin templates extend Flask-Admin's own base (`templates/admin/master.html`),
  never the site's `layout.html`.
- A part of the site that can be switched off is asked through
  `features.enabled(key)` (`feature(key)` in templates) everywhere it
  appears: its pages, the menu and the sitemap.
- German and French lessons (langsites/data/{de,fr}/content.json) are
  written in Catalan and Spanish first (`ca` and `es` blocks, the same
  examples and table words in both); other languages follow later.
- Every lesson in a content.json has its topic, `"section"`, beside its level:
  a Ukrainian name already in use (or a new one with its translations in
  i18n). The list of lessons groups by it, and a test checks it.
- The pages of every language are the same: a list of lessons comes from
  `flaskblog/lesson_list.py`, a home from `flaskblog/language_home.py`.
- Texts for /reading: public domain or written for the site. A work whose
  copyright runs out later gets `"available_from"` in its work.json (see
  Winnie-the-Pooh); published translations of protected books are not used.
- Keep changes small and in the style of the code around them: short
  docstrings that say why, no needless abstractions.
- The laptop server (Windows 7 + an Ubuntu VM) has its own guide,
  `deploy/laptop/OPERATOR.md`: look freely, change nothing there without
  the owner's "так".
