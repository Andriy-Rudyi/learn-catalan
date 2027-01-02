# learn-catalan

A Flask-based blog platform for learning and teaching the Catalan language.

## Overview

**learn-catalan** is a blog-style language learning platform built with Flask and SQLAlchemy. It provides a clean, database-backed environment where Catalan language learners can access blog posts, lessons, vocabulary articles, and cultural content organized chronologically and by topic.

## Features

- Blog posts and articles for Catalan language learning
- Structured lessons organized by topic
- **Verb conjugator** with validated input and corrected conjugation data
  (see [Conjugator](#conjugator))
- **Catalan-Ukrainian dictionary** with search, filters, CSV import/export and
  a personal word list for every user (see [Dictionary](#dictionary))
- **Grammar course** of numbered units, each with an explanation, examples and
  exercises with answers (see [Grammar course](#grammar-course))
- **Phonetics** lessons (`/phonetics`): sounds with IPA, Ukrainian
  approximations, practice words and exercises; 🔊 buttons play recorded words
  (also on dictionary, conjugator and grammar pages; see "Voice clips"). Lessons live in `flaskblog/phonetics/data/lessons.json`,
  so no database step is needed.
- **C1/C2 course** at `/c1`: the Superior course programme mapped to the
  site, frases fetes, opinion article and monologue trainers. See
  [C1/C2 course](#c1c2-course)
- **Pronunciation trainer** at `/phonetics/trainer`: self-checking rounds for
  every lesson, with an on-screen IPA keyboard. See
  [Pronunciation trainer](#pronunciation-trainer)
- **Tongue twisters** at `/tongue-twisters`: one sound each, read aloud slowly
  and at normal speed. See [Tongue twisters](#tongue-twisters)
- Database-driven content management
- Chronological and category-based post navigation
- **Six interface languages: English (the default), Ukrainian, Spanish, French,
  Catalan and German**
  (language menu in the header; first visit follows the browser language).
  English learners get an adapted course, not a word-for-word translation:
  grammar units and pronunciation lessons are rewritten around English (false
  friends, “do”, aspirated p/t/k…), and every dictionary entry has an English
  translation. French has its own interface and dictionary translations; the
  courses are shown in English until they get a French version.
  See [Languages](#languages)
- **Meanings**: a dictionary translation is attached to a meaning of the word,
  not to the word (“tocar”: 1. touch, 2. play an instrument), with English
  as the pivot. `SENSES=False` goes back to one line per language. See
  [Meanings](#meanings)
- **Translator** at `/translator`: Catalan ↔ Ukrainian, English, French with
  the site's own engine; translation memory first, word by word otherwise,
  and every approved correction makes it better. See [Translator](#translator)
- **Reading**: Shakespeare's *Othello* in full in Catalan, every word
  clickable. See [Reading](#reading)
- **Transcription**: every dictionary word shows how it sounds, in IPA and (on
  the Ukrainian site) in Ukrainian letters with the stress marked:
  casa [ˈkazə] ка́зə. See [Transcription](#transcription)
- **Translation platform** at `/translate`: anyone logged in suggests
  translations of the dictionary and of the interface, translators of a
  language accept them and check machine translations, every change can be
  undone. See [Translation platform](#translation-platform)
- **Suggesting material** at `/suggest`: anyone logged in proposes a book, a
  video, a lesson or anything else. See
  [Suggesting material](#suggesting-material)
- **Text page** at `/text`: paste a Catalan text and click any word for its
  base form (convingueren → convenir, simple past, 3rd person plural), its
  translation and synonyms already put into the same form; a synonym can
  replace the word, with a history to go back through. See
  [Text page](#text-page)
- **AI assistant** at `/assistant` (and `/<section>/assistant`): a tutor to
  talk to, on the visitor's own AI key and model. See [AI assistant](#ai-assistant)
- Responsive interface that works on phones, with a light/dark theme switch
- Two looks: a modern design (default; the menu is pinned to
  the left edge) and the earlier classic one. There is no button for it:
  opening any page with `?design=classic` switches that browser back
  (`?design=modern` returns), and `DESIGN=classic` rolls everyone back. The
  modern look lives entirely in `flaskblog/static/modern.css`, so deleting
  that file (and its `<link>` in `layout.html`) removes it for good
- FAQ (`/faq`) with contents, links to every question and a search box,
  including step-by-step instructions for turning on audio in the
  pronunciation lessons on Android, iPhone, Mac and Windows. The questions
  live in `flaskblog/main/faq.py`
- Search engine optimisation (`flaskblog/seo.py`): page descriptions,
  canonical links, Ukrainian/English versions (hreflang), link previews
  (Open Graph image `static/og-image.png`), structured data (site search,
  FAQ), `noindex` on private pages and search results, `/robots.txt` and
  `/sitemap.xml` (every unit, lesson, word and verb in both languages).
  `SEO=False` switches all of it off and brings back the earlier page heads
  (follows the system setting until the user picks one)
- Production-ready deployment configuration
- Database migrations for schema management

## Tech Stack

- **Backend**: Python 3, Flask, Flask-SQLAlchemy
- **Frontend**: HTML5, CSS3
- **Database**: SQLAlchemy ORM with Alembic migrations
- **Deployment**: WSGI-compatible (Procfile included for Heroku)

## Prerequisites

- Python 3.7+
- pip

## Installation

1. Clone the repository:
```bash
git clone https://github.com/Andriy-Rudyi/learn-catalan.git
cd learn-catalan
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Initialize the database:
```bash
flask db upgrade
```

5. Run the application:
```bash
python run.py
```

The application will be available at `http://localhost:5000`

## Project Structure

```
learn-catalan/
├── flaskblog/              # Main Flask application package
│   ├── __init__.py        # Application factory
│   ├── config.py          # Config and TestConfig
│   ├── models.py          # User, Post, Comment, Word, UserWord, admin views
│   ├── permissions.py     # Who may edit content
│   ├── main/              # Home, lessons, FAQ, conjugator routes
│   ├── posts/             # Lesson CRUD and comments
│   ├── users/             # Registration, login, account
│   ├── admin/             # Flask-Admin panel
│   ├── errors/            # 403/404/500 handlers
│   ├── conjugation/       # Verb conjugator (see below)
│   │   ├── service.py     # Validation and conjugation
│   │   ├── corrections.py # Patches for verbecc's Catalan data
│   │   ├── compound.py    # Compound tenses (he parlat, vaig parlar)
│   │   ├── reference_ca.py# Reference forms used as the test oracle
│   │   ├── audit.py       # Compares what we serve against the reference
│   │   └── data/ca-corrections.xml
│   ├── grammar/           # Grammar course (see below)
│   │   ├── routes.py      # Unit index and unit pages
│   │   ├── service.py     # Loading and seeding units
│   │   ├── cli.py         # flask grammar ...
│   │   └── data/*.json    # The units themselves
│   ├── vocabulary/        # Dictionary (see below)
│   │   ├── routes.py      # Dictionary and personal word list
│   │   ├── service.py     # Search, CSV import/export
│   │   ├── senses.py      # Meanings of words, kept in step with the translations
│   │   ├── cli.py         # flask vocabulary ...
│   │   └── data/words.csv, data/translations/<lang>.csv
│   ├── translate/         # Translation platform /translate, flask translations ...
│   ├── suggestions/       # /suggest and the editors' list /suggestions
│   ├── teachers/          # Teachers' pages, their review, lesson requests
│   ├── reader/            # Text page /text: word forms and synonyms (data/ has its own licences)
│   ├── ai_keys/           # People's own AI keys and calling the models with them
│   ├── assistant/         # AI assistant /assistant, on those keys
│   ├── api/               # Open API /api/v1 and the /developers page
│   ├── languages.py       # Languages the dictionary is translated into
│   ├── tests/             # Test suite
│   ├── templates/         # Jinja templates
│   └── static/            # CSS and assets
├── languages_game/         # The bot @languages_game, on Telegram Serverless (see below)
├── migrations/             # Database migrations
├── run.py                 # Application entry point
├── requirements.txt       # Python dependencies
├── Procfile              # Deployment configuration
├── .gitignore            # Git ignore rules
├── LICENSE               # MIT License
└── README.md             # This file
```

## Conjugator

`/conjugator` conjugates Catalan verbs. The conjugation engine is
[verbecc](https://github.com/bretttolbert/verbecc), wrapped in two layers that
`flaskblog/conjugation/` adds.

**Validation.** verbecc guesses a conjugation template with a machine learning
model whenever a word is not in its verb list, so invented words
(*qwertyuir*) and words from other languages (*hablar*) came back looking like
real Catalan verbs. The model is switched off (`verbecc.config.ml = False`) and
a word must be in the verb list to be conjugated; otherwise the page shows
close matches. Input is normalised first: case, accents, surrounding
punctuation and attached weak pronouns (*rentar-se*) are handled, and phrases
such as *jo parlo* are refused.

**Corrections.** verbecc's Catalan data contains wrong endings, which affected
about 1,700 of its 8,616 verbs. Examples: *saber* conjugated as *sabo, sabs,
sab*; the participles of *moure*, *beure*, *conèixer* and *créixer* came out as
*mouut*, *beuut*, *coneixut*, *creixut*; the future of the whole `perd:re`
group read *perdé* instead of *perdré*; *estar* had the Spanish gerund
*estando*. These are fixed in `flaskblog/conjugation/data/ca-corrections.xml`,
which patches the templates in memory (a template fix repairs every verb using
it) and re-points verbs filed under the wrong template. Compound tenses
(*he parlat*, *vaig parlar*), which verbecc does not generate for Catalan, are
built from the corrected participle.

Every correction is covered by reference forms in
`flaskblog/conjugation/reference_ca.py`, written from grammar references rather
than from verbecc's output. The audit compares the two:

```bash
flask conjugation audit          # must report no differences
flask conjugation check saber    # print one verb's conjugation
```

The audit also runs as part of the test suite, so a regression in the data
fails the build. Verbs covered by the reference are marked «перевірено» on the
page; the rest are served as verbecc has them and marked accordingly.

## Dictionary

`/dictionary` is a Catalan-Ukrainian dictionary with search, filters by
topic, level and part of speech, and CSV export. Verb entries link to their
conjugation.

The search takes a word in any language: it looks in the Catalan terms, in
the translations of every language (Ukrainian, English, Spanish, French…)
and in the examples. A form of a Catalan word names its dictionary form
above the results (*anava*: a form of *anar*). When nothing is found, the
dictionary form of the word is searched for, then the word without its last
letters (*deflection* finds what *deflect* finds), and the page says what it
looked for instead. The search box suggests Catalan words that start with
what is typed, then words translated by a word that starts with it.

Accents do not matter for the Catalan words: *cafe* finds *cafè*, *collegi*
or *col.legi* finds *col·legi*, *facana* finds *façana*, and so do the search
box's suggestions. Each word keeps its term without accents in `term_plain`
(`flaskblog/vocabulary/plain.py`, set whenever the word is saved; a trigram
index on PostgreSQL). The word as typed, accents and all, still comes first
(*es* before *és*). Translations are still matched as typed.

When the search finds nothing (or only through the word's first letters),
the page says "Можливо, ви мали на увазі:" with the dictionary words the
query may be a typo of (`service.close_words`): one letter added, dropped,
changed or swapped with the next (two for words longer than four letters),
accents aside, only the nearest ones (*pomma*: poma; *ctoxe*: cotxe). A
letter written for one that sounds the same counts half (`plain.SOUND_ALIKE`:
unstressed a/e, o/u, b/v), as learners spell what they hear: *manjer* gives
menjar first. The candidates share the query's first or second letter and
are about as long. The nearest of the site's own words come first (the
easier level first among equals), with those half a mistake further, then
the nearest imported ones (DACCO, Apertium) unless they are further away
(*manjer*: menjar, manar, mancar, manejar, manter); an imported word nearer
than all the site's own comes first.

Logged-in users keep a personal list at `/my-dictionary`: words saved from the
shared dictionary or typed in themselves, each with a note, a
learning/known status and CSV export.

Cards (`/my-dictionary/review`, and `/<section>/my-dictionary/review` for the
words of a language section; `flaskblog/vocabulary/review.py`, switch
`word_review`, on the test site only for now) bring the "learning" words back
on a Leitner schedule. The card shows the word and a 🔊 button; "Показати
переклад" opens the translation and the note, then the learner answers
"Не пам’ятаю" (box 0, back in 2 minutes), "Важко" (same box) or "Пам’ятаю"
(next box: 1, 3, 7, 14, 30, 60 days); "Пам’ятаю" in the top box marks the word
"known". Words seen before and due come first, then new ones, oldest first;
after 20 answers in a row the page offers a break ("Ще слова" goes on). Each
`user_word` row keeps `box`, `due_at` (empty: never reviewed) and
`last_reviewed`; marking a word "learning" again starts it over. The keys:
Space shows the translation, 1, 2, 3 answer.

Messages are small cards in the bottom right corner of the page
(`#popups` in `layout.html`, `static/popups.js`; along the bottom on a phone).
What `flash()` says is there: a "success" goes by itself after a few seconds
(later when it is long, and never under the pointer), the rest wait to be
closed. What waits for a signed-in person is a bell with its number in the
header, which lies over nothing and opens the links: the words to repeat in
each language (with `word_review` on) and the new messages of those one reads a
book with. The page asks `/my-dictionary/reminder` when it opens and again when
the next word comes back, if it is still open (10 minutes later at the
earliest). When nothing waits there is no bell. A new word counts from the day after it was saved.

The dictionary is filled by the site editor, in the admin panel, through
`/dictionary/new`, by uploading a CSV at `/dictionary/import`, or from the
command line:

```bash
flask vocabulary seed              # load the bundled starter vocabulary
flask vocabulary import words.csv  # import your own CSV
flask vocabulary import words.csv --update   # also refresh existing entries
flask vocabulary export words.csv  # write the dictionary out
flask vocabulary stats             # counts by topic and level
```

CSV columns: `term, translation, part_of_speech, gender, pronunciation, topic,
level, example_ca, example_uk, notes, translation_en, example_en, notes_en`,
and for any other language `translation_<code>`, `example_<code>`,
`notes_<code>` (`translation_fr`, `example_fr`…). Only `term` and a translation
in some language are required. Importing is idempotent: a term already in the
dictionary is skipped unless `--update` is given, and then only the columns in
the file change.

### Many languages

A dictionary word is one Catalan entry (`Word`: term, part of speech, level,
topic, Catalan example, regional marks) plus one `WordTranslation` row per
language (translation, example in that language, notes). Adding a language
therefore needs no database change:

1. Add it to `flaskblog/languages.py` if it is not there (French, Italian,
   Spanish, Portuguese, Polish, Czech, German, Arabic and Chinese already are).
2. Put its translations in `flaskblog/vocabulary/data/translations/<code>.csv`
   with the columns `term, translation, example, notes` and optionally
   `reviewed` (rows matched to `data/words.csv` by `term`), or import a CSV with `translation_<code>`
   columns, or add them one by one in the admin panel (Word Translation).
3. `flask vocabulary seed --update` loads them; Render runs it on every deploy.

Where a word has no translation in the language asked for, English and then
Ukrainian are shown.

Every translation has a `reviewed` flag. A file or CSV column `reviewed`
(`reviewed_<code>` in an import) set to `0` marks drafts such as machine
translations: the word page then says the translation has not been checked
yet, and the API returns `"reviewed": false`. Translators mark it checked on
`/translate` (or the editor in the admin panel, Word Translation). The
interface itself (menus, buttons) is translated separately, see
[Languages](#languages).

A translation changed on the site (the editor's form, the admin panel, a CSV
upload, `/translate`) is marked `edited`: from then on the bundled files no
longer overwrite it when `flask vocabulary seed --update` runs on deploy. To
keep such work in the repository, `flask translations export <code>` writes
it back into `data/translations/<code>.csv`.

The bundled dictionary lives in `flaskblog/vocabulary/data/words.csv` (the
Catalan side) and `data/translations/uk.csv`, `data/translations/en.csv`,
`data/translations/fr.csv`. It holds 3,572 words
across 21 topics (including Catalan cuisine and traditions), mostly A1-B1, including 2,210 verbs and C1 vocabulary such as discourse connectors and idioms. Verbs were chosen by how often their infinitive occurs in a Catalan subtitle corpus (OpenSubtitles 2018 frequency list), so the conjugator has a translation for nearly every verb people actually look up. The conjugator looks a
verb up here to show its translation, so dictionary entries double as the
conjugator's glossary.

### Meanings

Translations are attached to the meanings of a word (`WordSense`, with one
`SenseTranslation` per language) rather than to the word: “tocar” has two
meanings, *touch* and *play (an instrument)*, and each language translates
each of them. English is the pivot: the meanings of a word are the parts of
its English translation separated by `;`. The word page lists them
numbered, the API returns them as `senses`, and `/translate` asks for them
one by one with the English next to each.

Each language also keeps its meanings joined with `;` in
`WordTranslation.translation`: that is what the CSV files, imports and the
editor's form use, and `flaskblog/vocabulary/senses.py` keeps the two in
step. A language with fewer parts than English is spread over the meanings
(French “batterie” is both *battery* and *drums*, shown with the English to
tell them apart); one with more puts the extra parts into the last meaning.

Rolling back:

- `SENSES=False` shows one translation line per language on the word pages
  and leaves `senses` out of the API. Nothing in the database changes, so
  `SENSES=True` brings the meanings back.
- Removing the feature: revert the commit and run `flask db downgrade`
  (migration `c7e2d4a9f1b6`). The joined strings were kept all along, so
  no translation is lost; tested on PostgreSQL 16 and SQLite.
- `flask vocabulary senses` rebuilds every word's meanings from the strings.

### Transcription

`flaskblog/vocabulary/transcription.py` gives each word a transcription in
Central Catalan, in the broad IPA of the pronunciation lessons, and the same
in Ukrainian letters (ə for the neutral vowel, an acute on the stressed vowel).
It comes from, most reliable first:

1. the editor's "Вимова" field (`Word.pronunciation`);
2. the words transcribed in the pronunciation lessons;
3. our own reading rules: stress, vowel reduction (a/e → ə, o → u), voiced s,
   ll/ny/tx/tg/ix, silent final r/t/c in the usual places.

The rules agree with every lesson word except whether a stressed e/o is open
or closed, which the spelling does not show. Such words, and a final -r
outside verbs, are marked `certain: false` and shown with ≈. Nothing is taken
from Wiktionary or other dictionaries, so there is no licence to follow.

- The word page shows it under the term; `/text` shows it for the clicked word.
- The API gives `transcription: {ipa, cyrillic, certain, source}`.
- `TRANSCRIPTION=False` goes back to showing only what an editor typed in;
  nothing is stored, so there is nothing to migrate.

### DACCO

The open Catalan-English dictionary DACCO
([cpina/dacco](https://github.com/cpina/dacco)) is converted into
`vocabulary/data/sources/dacco/ca-en.jsonl` and `en-ca.jsonl`
(`flask vocabulary dacco-convert <clone>`, format in
`flaskblog/vocabulary/dacco.py`) and used in two ways:

* every word page shows the word's DACCO entry: meanings with gender,
  English translations, examples, notes, feminine and plural forms and
  expressions, with the credit line;
* `flask vocabulary dacco-import` (run on every deploy, like the seeds)
  adds the DACCO words the dictionary does not have, with their English
  translation, marked `Word.source = 'dacco'`: about 14,400 words. Words
  already in the dictionary are never changed (a verb listed as
  "abalançar-se" counts as our "abalançar"), and a word that later gets
  into `words.csv` becomes one of ours. Pages of these words say that
  there is no translation in the reader's language yet; they stay out of
  the sitemap, which would otherwise pass 50,000 addresses.

To hide all of it, set `DACCO=False`: the panels go, and the imported
words disappear from the dictionary, search and the API.
`flask vocabulary dacco-import --remove` deletes the imported words
(run it before `flask db downgrade` past the `word.source` migration).
`flask vocabulary dacco-report` shows the numbers.

### Spanish (Apertium)

`flask vocabulary apertium-import` (run on every deploy) gives every
dictionary word that has no Spanish translation yet the Spanish words the
open Apertium Spanish-Catalan dictionary pairs it with
(`vocabulary/data/sources/apertium/ca-es.jsonl`, 57,440 pairs, converted
with `flask vocabulary apertium-convert <clone>`): about 92% of the
site's own words and 82% of the DACCO ones. Words of the same part of
speech are preferred; the translation goes in as one meaning covering all
the English ones. They show on the site in the Spanish interface (`?lang=es`), in the API
and on the translation platform.
`apertium-import --remove` takes away the Spanish translations nobody has
edited.

`flask vocabulary apertium-words` (run on every deploy) adds the Catalan
words of those pairs that the dictionary does not have, marked
`Word.source = 'apertium'`: about 33,700 words with their Spanish
equivalents. Where Wiktionary lists the Catalan word next to one of them in
a translation table, the English word of that table goes in as a draft
(about 6,900 words), and the Ukrainian is then derived as for the other
words. A page shows the Spanish when there is nothing else (Spanish is the
last fallback language) and says so. These words stay out of the sitemap.
`APERTIUM_WORDS=False` hides them; `apertium-words --remove` deletes them.

### Words from a printed dictionary

`vocabulary/data/extra_words.txt` lists 2,005 Catalan words that a printed
Catalan-Spanish dictionary has and the site's dictionary did not (its
headwords were read from photos of the pages and compared). Only the words
are taken, nothing of the book's translations, transcriptions or notes, and
only words that an open source also knows (the Softcatalà Catalan
dictionary, catalan-dict-tools; the Softcatalà thesaurus; the English
Wiktionary's translation tables or the conjugator's verbs). The headwords
no open source confirms (mostly misreadings) wait in
`vocabulary/data/extra_words_to_check.txt` to be checked by hand; they are
not imported.
`flask vocabulary extra-words` (run on every deploy, see
`flaskblog/vocabulary/extra.py`) adds them as `Word.source = 'extra'`:
with English and Spanish drafts from Wiktionary where it has them (the
Ukrainian is derived from those), the others without a
translation, waiting on the translation platform. `--remove` takes them
away.

### Ukrainian through English and Spanish

`vocabulary/data/sources/wiktionary/` holds a Ukrainian-English dictionary
(30,219 headwords) and a Ukrainian-Spanish one (31,941), both made from
Wiktionary (`flask vocabulary wiktionary-convert <folder>`; the downloads
are listed in that folder's README). With them
`flaskblog/vocabulary/pivot.py` derives Ukrainian for Catalan words: a
Ukrainian word is proposed for a meaning when two routes agree on it, the
English one (the meaning's English words) and the Spanish one (the word's
Spanish equivalents from Apertium), or when Wiktionary lists it next to the
Catalan word. Parts of speech must match, and a perfective verb counts as
its imperfective partner.

* `flask vocabulary pivot-import` (run on every deploy) gives the words
  that have no Ukrainian translation (the ones imported from DACCO) the
  proposals, meaning by meaning, as drafts: about 6,850 words. Their pages
  say the translation is automatic and unchecked, and they wait on the
  translation platform. Where the two routes find nothing it takes the draft
  in `vocabulary/data/derived/uk-drafts.jsonl` (about 12,900 words, made with
  a neural translator and checks; see the README there).
  `pivot-import --remove` takes back the ones nobody
  has checked.
* `flask vocabulary pivot-export` writes the derived Ukrainian-Catalan
  dictionary, `vocabulary/data/derived/uk-ca.jsonl` (14,865 Ukrainian
  headwords, each pair with its evidence).
* `flask vocabulary pivot-report` compares the proposals with the
  dictionary's hand-made Ukrainian: the first proposal is the editor's own
  word for 77% of the words that get one, one of the proposals for 89%;
  most of the rest are synonyms.

### Regional words

The course teaches Central Catalan. Words that are Valencian, Balearic,
North-Western… or archaic (*eixir*, *acotxar*, *tindre*) carry a mark with the
Central equivalent (*sortir*); the dictionary can filter them out, and the
conjugator warns about them. The marks live in
`flaskblog/vocabulary/data/varieties.json` and are copied onto the words by
`flask vocabulary seed`.

To verify them against Wiktionary (public MediaWiki API of the English and
Catalan editions, which label senses *Valencia*, *Balearic*, *valencià*…):

```bash
flask vocabulary check-dialects                 # report only → dialect_report.csv
flask vocabulary check-dialects --apply         # write confirmed and new marks
flask vocabulary check-dialects --verbs --apply # also every conjugator verb
```

The check also runs by itself every Monday in GitHub Actions
(`.github/workflows/check-dialects.yml`, or *Actions → Check regional words →
Run workflow*): when the marks change it opens a pull request into `dev`, and
merging it redeploys the site. For that, enable *Settings → Actions → General →
Workflow permissions → Allow GitHub Actions to create and approve pull
requests*.

Run locally, it needs internet access and takes a few minutes (50 words per request, one
request per second). A word without regional labels is *not* treated as
proof that it is Central (normative dictionaries list many Valencian words
without a mark), so existing marks are only ever confirmed or added, never
removed automatically; the report lists the ones Wiktionary did not confirm.

## Open API

The dictionary and the conjugator are open for other sites and apps:
read-only JSON at `/api/v1`, no key, CORS open to every origin. A page for
developers is at `/developers`, the OpenAPI description at
`/api/v1/openapi.json`.

| Endpoint | What it returns |
| --- | --- |
| `GET /api/v1/words?q=&lang=&topic=&level=&part_of_speech=&variety=&page=&per_page=` | Search, 20 words a page (up to 100) |
| `GET /api/v1/words/<slug or term>?lang=fr,uk` | One word with its translations |
| `GET /api/v1/conjugations/<verb>` | Every tense and mood, forms by person (`1s`…`3p`) |
| `GET /api/v1/verbs?q=par` | Infinitives for autocomplete |
| `GET /api/v1/languages` | Translation languages and word counts |
| `GET /api/v1/dictionary.csv` | The whole dictionary, every language |

Each client address may make `API_RATE_LIMIT` requests a minute (120 by
default, `0` for no limit); beyond that the answer is 429 with `Retry-After`.
The limit is counted per server process. Errors are
`{"error": {"code", "message"}}`. The code is in `flaskblog/api/`.

## Translation platform

`/translate` (linked at the bottom of the menu as “Help translate”) is the
site's own translation tool, in the same database. For every language in
`flaskblog/languages.py` it shows how much of the dictionary and of the
interface is translated and checked (Catalan, the language of the dictionary,
has the interface only), and has three pages:

- **Dictionary**: each word as a card, every meaning with its English and
  Ukrainian, plus the example and notes; filters for what needs work, no
  translation, drafts, suggestions; search.
- **Interface**: the strings of `flaskblog/i18n`, with the Ukrainian source
  and the English. A string saved here overrides the catalogue file at once.
- **History**: every change with the text before and after, and an undo
  button.

Who does what:

- Anyone logged in **suggests** a translation. It waits under the field,
  visible to everyone, so nobody translates the same thing twice.
- A **translator** of a language (granted in the admin panel, Translator, or
  `flask translations grant <username> <code>`, `*` for every language)
  saves directly, accepts or rejects suggestions and marks drafts such as
  machine translations as checked. The editors (`ADMIN_USERNAME`) are
  translators of every language. Without any translators, every suggestion
  goes through the editor.
- A save is refused if someone else changed the same field after the page
  was opened; the message shows their text.

Checks: a meaning may not contain `;` (it separates meanings); an interface
string must keep the `{placeholders}` and HTML tags of the original, so a
translation can neither break a page nor add markup to it.

`flask translations export <code>` writes a language back into the project:
the dictionary into `vocabulary/data/translations/<code>.csv`, the interface
into `flaskblog/i18n/<code>.py`. A new interface language also has to be
added to `LANGUAGES` in `flaskblog/i18n/__init__.py` to appear in the
language menu.

## Suggesting material

`/suggest` (“Suggest material” in the menu, `flaskblog/suggestions`) takes a
book, a video, a lesson or anything else from anyone logged in: a title, and
if they like a link, a comment and the language it is for (inside a section,
that section's). At most 20 a day from one person. Under the form they see
their own proposals and whether each is under review, accepted or rejected.

Lessons (at the end) and the lists of lessons and books (at the top) carry a
small folded form, `partials/suggest_box.html`: it is sent without leaving the
page (`static/suggest-box.js`), so the answers typed into the exercises stay,
and the editors see which page it was written on. A visitor who is not logged
in gets a link that logs them in and brings them back to it.

**Reporting a mistake.** Above that form every lesson has another,
`partials/report_box.html` (“Report a mistake in this lesson”): one field, what
is wrong. It is sent the same way and kept in the same table with the kind
`mistake`, which `/suggest` does not offer. Its page carries the language the
lesson was read in (`?lang=`), since a mistake is often in one translation
only; opening the link shows the editor the same text and switches their site
to that language. The editors mark it “Corrected” or “Not a mistake”. At most
100 a day from one person.

The editors find them at `/suggestions`, with the number of those waiting in
the menu. It is a page of the site, not of the admin panel, so it works on the
main site too. Accepting only marks the proposal: the material itself is added
as always (books: public domain only). Proposals (`site_suggestion`) are seen
by their author and the editors only and go with the author's account.

## Text page

`/text` (“Text” in the menu) takes a pasted Catalan text and makes every word
clickable. A click shows:

- what the word is: the infinitive with mood, tense and person for a verb form
  (`convingueren` → *convenir*, simple past, 3rd plural), the singular and
  masculine for a noun or adjective (`boniques` → *bonic*), after taking off
  punctuation, an elided article (`l'home`) and clitics (`fes-ho`, `dona'm`);
- its translation from the dictionary, with links to the word and the
  conjugator and a button to add it to “My dictionary”;
- synonyms from the Softcatalà thesaurus put into the same form: conjugated
  into the same slot for verbs (*acordaren*, *pactaren*), plural and feminine
  for nouns and adjectives. Hovering one previews it in the sentence; a
  click replaces the word. Every replacement goes into a history you can
  go back through. The word before decides whether noun or verb readings
  come first (“les obres” / “ells obren”).

If the word belongs to an expression of the dictionary, the expression comes
first and is marked in the text, also when it is inflected: *mala* in
“sempre tenia mala llet” shows *tenir mala llet*, *d'una* in “arran d'una
baralla” shows *arran de* (`flaskblog/reader/phrases.py`).

Several words selected together (mouse, touch, or Shift and the arrows; up
to 300 characters) are translated as a whole (`/text/phrase?q=`): from the
dictionary when the selection is an expression, from the translator's
memory when people have translated exactly that text, otherwise word by
word with the translator's engine, with the expressions kept whole and
listed below. Word by word is marked as approximate: verbs stay in the
infinitive. The selection, or a word no dictionary has, can be added to “My
dictionary” (a sentence of up to 300 characters too): the button opens a
small form with the text and the translation shown, both of which the reader
can correct. The sentence of the text goes with the word (`UserWord.example`)
and is shown in “My dictionary” and on the card's answer. The panel posts to the addresses of “My dictionary” itself and is
answered in JSON (`flaskblog/vocabulary/saving.py`). None of this is sent to an outside service. The reading section, the
translator and the `/text` and reading pages of the other languages do the
same; those languages use their section's dictionary
(`flaskblog/langsites/phrases.py`), in the interface language when it has at
least 60% of the words, otherwise in the language that has the most.

Under a word-by-word translation there is a button for a better one by an AI
model (`/text/phrase/ai`, `flaskblog/reader/ai.py`), for people who have
added an AI key of their own (`/account/ai-keys`): their keys are tried in
turn, at most 10 requests a minute, and the selection goes out with up to 8
words on each side, only when the button is pressed. The site has no key of
its own for it. Without a login or a key the panel links to where to get one.

The text and its history stay in the visitor's browser. The page asks the
server one word at a time (`/text/word?w=&prev=&before=&after=`; the last
two are the words around it). Verb forms come from
the conjugator's own data (verbecc with this project's corrections): the
forms of the verbs that start with the same three letters are built when
first needed, and forms that start differently from their infinitive
(*vaig*, *sóc*, *puc*) are indexed once per process. That takes a couple of
seconds (much longer on a small server), so the indexes are built in the
background as soon as the process serves its first page, not on the first
click.

A word no dictionary has is looked for as a word built from one they have
(`morphology.derived_readings`): *maldestresa* is shown as “derived: noun
from an adjective” under *maldestre* with its translation; the same for
adverbs in *-ment*, superlatives, diminutives, nouns and adjectives from
verbs (*-ació*, *-dor*, *-able*) and prefixes (*des-*, *re-*, *in-*). A
word that is only in Apertium's Spanish-Catalan dictionary shows its
Spanish equivalent. The approach, the plural rule and the list of
singular candidates come from [ReeeWriter](https://github.com/neuronids/reeewriter)
(MIT); the data is in `flaskblog/reader/data/` (see its `SOURCES.md`).
`READER=False` removes the page and its menu item.

### A PDF of one's own

Anyone logged in can upload a PDF there and on `/<section>/text`
(`flaskblog/reader/pdf.py`; up to 15 MB, 600 pages, a million characters).
Its text is shown page by page with the same word panel. The words the
dictionary lacks are underlined and listed; a press on one of the list goes to
its next place in the text. Neither the file nor the text is kept on the
server; the browser keeps the text (`localStorage`).

- The file is read by a separate process (`pdf_text.py`, PDFium) with limits on
  memory and time and without the site's settings: it comes from a stranger. A
  scan has no text, and the page says so.
- A word counts as missing when neither it nor what it is a form of is in the
  dictionary. Names (a capital inside a sentence), Roman numerals and words
  under three letters are left out; in German, where every noun has a capital,
  names stay in.
- When more than a quarter of the running words are unknown, the text is taken
  for one in another language: nothing is underlined or suggested.
- The missing words (at most 500 of a file, without who sent them) go to the
  editors: `/suggestions/words`, the table `word_suggestion`, which the photos
  of notes fill too. The bell in the header tells an editor of new ones. A
  Catalan word accepted there is added to the dictionary with Wiktionary's
  draft translations (`vocabulary/extra.py`); the dictionaries of the other
  languages are files, so their accepted words wait to be added by hand. A
  refused word is not asked about again.

`TEXT_PDF=False`, or the switch `text_pdf`, takes the button away.

## AI assistant

`/assistant` (Catalan) and `/<section>/assistant` (the section's language),
`flaskblog/assistant/`: a chat with a tutor that explains rules, checks
texts, talks and gives exercises, in the interface language. It works only
on the visitor's own AI key (`/account/ai-keys`) with the model chosen
there; the site has no key for it. Someone with several keys picks one, and
only that one is asked, or leaves them to be tried in turn. Without a login
or a key the page says where to get one.

A button in the corner of every other page (but the account's) opens the same
chat in a panel (`/assistant/panel`, fetched when first opened): the
conversation goes on from page to page, the page's title is sent with the
question, and words selected on the page are put into the question.

The conversation is not kept on the server: it lives in the browser tab
(`sessionStorage`), and every question goes out with its latest messages (at
most 20, 24,000 characters), because each is paid for again. Limits: 4,000
characters a message, 10 questions a minute a person. The model's answer is
cleaned of HTML, code blocks, tables and links (`chat.readable`) and put on
the page as text, never as HTML (`static/assistant.js`). The tutor's
instructions are `SYSTEM` in `assistant/chat.py`. `ASSISTANT=False` removes
the pages and the menu item.

## Reading

`/reading` is a small library of whole works in Catalan, read in the same
way as `/text`: every word of the text can be clicked for its form,
translation, transcription and synonyms (the panel does not replace words
here: the text is the author's).

- The first work is Shakespeare's *Othello*, in full, in a new Catalan
  translation made for this site from the English play text (public
  domain). Only the play itself was translated: no notes or other
  translations were used.
- The second is Jack London's novel *Martin Eden* (1909), also in full and
  in a new translation made for this site, from a scan of the 1916 printing
  (public domain). The scan's OCR text was corrected by hand; a few
  passages it had mixed up beyond reading were rebuilt. The English is kept
  beside the translation, paragraph for paragraph, in
  `martin-eden/original/en/`: the Ukrainian, Spanish and French translations
  were made from it; the site uses it to translate selections (see
  [Translator](#translator)).
- A work is a folder in `flaskblog/reader/data/works/` with `work.json`
  (title, author, level, kind, characters). A play has one file per scene,
  `a{act}s{scene}.json`; a novel (`"kind": "novel"`) one file per chapter,
  `c{NN}.json` (see `flaskblog/reader/works.py` for the formats). Adding a
  work needs no code or migration.
- `/reading/<work>` is the contents page; `/reading/<work>/<act>/<scene>` a
  scene of a play and `/reading/<work>/<chapter>` a chapter of a novel, with
  links to the previous and next one. All are in the sitemap.
- *Primeres històries* (A1–A2): six short stories written for this site
  (a morning, the market, a lost cat; then, in the past tenses, lost in a
  city, a burnt birthday cake, a rainy weekend). The same six stories,
  written afresh in each language rather than translated word for word,
  are in the English, French and German sections (*First Stories*,
  *Premières histoires*, *Erste Geschichten*); the Ukrainian and Spanish
  sections have the English ones in translation.
- Works for school reading in the English section, originals from Project
  Gutenberg: *Alice's Adventures in Wonderland* (#11, twelve chapters),
  O. Henry's *The Gift of the Magi* (#7256) and *The Last Leaf* (from #3707),
  Kipling's *Rikki-Tikki-Tavi* (from #236). A poem is one paragraph, its lines
  joined with " / "; the lines of later editions that #11 gives in brackets
  are left out.
- *The Gift of the Magi*, *The Last Leaf* and *Rikki-Tikki-Tavi* are also
  read whole in Catalan, Ukrainian, Spanish, French and German, paragraph for
  paragraph, under the same slug as the original: that is how a selection
  finds its translation in the book (`flaskblog/reader/parallel.py`). They
  were translated for this site from the English, except *Rikki-Tikki-Tavi*
  in French (Louis Fabulet and Robert d'Humières, 1899). So was *Alice* into
  Catalan, Ukrainian and Spanish; its puns and parodies are remade in each
  language, not explained.
- **Before translating a work, look for a finished translation in the public
  domain** (Project Gutenberg, Wikisource, Projekt Gutenberg-DE) and take
  that. Taken so far: *Alice* in French (Henri Bué, 1869) and German (Antonie
  Zimmermann, 1869); *Othello* in French (François Guizot), Spanish
  (Marcelino Menéndez Pelayo) and German (Wolf Graf Baudissin); *Martin Eden*
  in German (Erwin Magnus, 1927). `source` in `work.json` names the
  translator, the edition and what was changed: old spelling, quotation marks
  and, where the sentences allow it, the division into paragraphs. A chapter
  whose paragraphs do not match the original's keeps the translator's own,
  and a selection there is translated by the browser's model as usual.
  What the translators had left out of *Martin Eden* (jokes about English
  grammar, a poem, the newspapers' gossip) and *Alice* (a few puns) was
  translated for this site and put back, so all the chapters match now.
  Magnus died in 1947: free in most of Europe since 2018 and in the United
  States since 2023, but in Spain (80 years) only from 1 January 2028.
- *Winnie-the-Pooh* is translated for this site into Catalan, Ukrainian,
  Spanish, French and German, all ten chapters, from the English alone: the
  published translations are protected and were not used.
  It waits for its day like the original (below).
- Jane Austen's *Sense and Sensibility* (1811, Project Gutenberg #161), all
  fifty chapters in the English section. The closing lines of a letter are one
  paragraph, joined with " / " like the lines of a poem.
- **Analysis.** `analysis.json` in a work's folder (language sections, novels)
  holds numbered notes for every reader, for now to *Sense and Sensibility*:
  186 of them on its irony, characters and the customs of the time, without
  giving away what comes later. They are in all six interface languages (the
  reader's "I know"), with the English to open beside them, as the exam they
  prepare for is in English. Each note names the passage it belongs to, letter
  for letter (`"at"`), and its themes and devices (`"tags"`); the main ones
  have a sentence for an essay (`"essay"`, English only). The number stands
  after the passage, opens the note in the panel, and the notes are listed
  under the chapter (`flaskblog/reader/analysis.py`).
- **Exam preparation.** `exam.json` beside it makes
  `/<section>/reading/<work>/exam`: themes and devices with the quotations
  tagged with them, characters, context, critics and essay questions.
- **My notes to a book.** Beside the text of every chapter and scene, Catalan
  or of a section, over the panel (on a phone: a strip under the header), a switch (`partials/reading_modes.html`,
  `static/book-notes.js`): "Analysis" where there is one, "Translation", "My
  notes". In "My notes" a word clicked quotes its sentence, words selected
  quote themselves, and the reader's own note is written in the panel; there
  can also be a note to the whole chapter. Passages with a note are marked and
  open it. `/reading/<work>/notes` and `/<section>/reading/<work>/notes` have
  all the reader's notes to the book. They need an account and are private
  (`flaskblog/notes/books.py`, table `book_note`). A note keeps the numbers of
  its words in the chapter and the quotation itself: if the text is corrected
  later, a note whose passage changed loses its mark, not its words.
- A chapter may have a `"title"` (a story of a collection): the contents
  and the page show it instead of "Capítol I" / "Chapter 1".
- `"available_from": "2027-01-01"` in `work.json` shows a work to visitors
  only from that day; before it only the editor sees it, marked in the
  library. *Winnie-the-Pooh* (A. A. Milne, 1926; Project Gutenberg #67098)
  waits for it: public domain in the United States since 2022, in most of
  Europe from 1 January 2027 (Milne died in 1956). The English section has
  the original, all ten chapters; the French and German sections also a retelling
  in easy language (A2) of chapters 1 and 2, written for this site (not a
  translation: the published translations are still protected). Their
  `"record_now": true` lets the audiobook workflow record them already (the
  owner's choice); other works waiting for their day are not recorded,
  since the recordings go to a public release.
- **The library** (`flaskblog/reader/library.py`, `partials/library.html`, the
  same for every language) opens as the list of all books, by level, length or
  title; `?q=` finds a book by its title or author
  in any language of the site (and says when it is there only in another one).
  The button "Порядок читання" (`?view=order`) opens an order to read in, for
  those who want one: steps from the first stories to the classics, what to
  read now, and advice on how; `level=B1` there says where to begin. The step
  of a book follows from its `level` and length, so a new book needs nothing
  more.
  Reading times are counted at 100 words a minute.
- **Reading together** (`flaskblog/reader/pairs.py`,
  `partials/reading_together.html`, table `reading_pair`). On the page of a
  book a reader makes a link for a friend: one person, 14 days. The page of the
  link only asks; the friend logs in and agrees. Then each sees the other's
  name, photo, percentage and chapter in that book and nothing else, until
  either stops. Several partners for a book are separate pairs and do not see
  one another. The pairs are listed on "My page" too.
  Under every chapter the two can write to each other (`reader/messages.py`,
  `static/reading-messages.js`, table `reading_message`). A message opens to
  the other one when they have finished that chapter; before that the page
  only says that there is one. What is new and may be read is in the bell. The
  talk is deleted with the pair or the account of either.
- **Progress.** The site remembers how far each logged-in reader has got in
  every chapter and scene (`flaskblog/reader/progress.py`,
  `static/reading-progress.js`, table `reading_progress`). A place counts once
  it has been on the screen for 5 to 20 seconds, by the number of words there,
  so leafing through is not reading; the furthest word is sent every 15 seconds
  at most and when the page is left. At the end of a chapter it can be marked
  as read, or not read, by hand, or begun again; when the wrong place was
  counted, "Remember this place" under the card of a word sets it, back too.
  The percentage is of words: on the cards of
  the library, on the book's page (with a mark by each chapter, "Continue" and
  "Reset progress") and for all books under "My reading" on `/account`.
  `#continue` after a chapter's address opens the place reached. The audiobook
  keeps its own place, in the browser.
- **Reminders** (`/reading-reminder`, `flaskblog/reminders/`): every day, on
  chosen days of the week, every two weeks or once a month, at the reader's own
  hour and time zone, for a chosen book or the one being read; on a day already
  read on, none comes. The reader chooses between one reminder for all languages
  and one for each (then only reading in that language counts); those of the
  way not chosen are kept, paused. They go out as notifications of the browser (Web Push:
  an empty message signed with a key made from `SECRET_KEY`, so there is
  nothing to set up; after `SECRET_KEY` changes readers save the reminder
  again) and, with `LANGS_BOT_TOKEN` (the token of @langs_app) in the site's
  environment, in Telegram. The same schedule can be added to the reader's
  calendar. There is no cron job: each process of the site looks every two
  minutes for what is due (`send.py`), so on a host that puts the site to sleep
  something must keep it awake (`/healthz`); a reminder more than three hours
  late is left out. Not by email: Render's free plan blocks the mail ports.
  iPhones show notifications only of a site added to the home screen.
- `READING=False` removes the section and its menu item; it does not
  depend on `READER` (the main site has reading without the /text page).
- The dictionary covers the play: its words that were missing (1,313:
  everyday words, function words such as "el", "de", "meu", and the play's
  literary vocabulary) were added with Ukrainian, English and French
  translations. Each entry was written, then checked by a second,
  independent pass; anything either pass was unsure about was left out.
  A new part of speech, "article", is used for "el".

## Translator

`/translator` translates between Catalan and Ukrainian, English or French
with the site's own engine (`flaskblog/translator/engine.py`), built to get
better as it is used:

1. **Translation memory.** A sentence that people have translated comes out
   exactly as they translated it: the dictionary's example sentences, the
   grammar course's examples, and every correction approved on the site
   (table `translation_memory`). A close sentence from the memory is shown
   next to the result. The set phrases of everyday talk ("Bon profit!",
   "Tinc gana") are in `translator/data/phrases.json`, the first wording of
   each language being the one given; a word or expression typed alone comes
   from the dictionary.
2. **A neural model in the visitor's browser.** The other sentences are
   translated by Firefox's translation models (Mozilla) and their engine,
   Bergamot, compiled to WebAssembly (`static/vendor/bergamot-0.4.9/`,
   `static/translator-worker.js`, `static/translator-model.js`): the server
   has neither the memory nor the processor for it. Catalan and Ukrainian or
   French (in a text also Spanish) go through English. The models are listed in
   `translator/models.py`; a pair is 25-52 MB, downloaded once from copies on
   Hugging Face, used only if the SHA-256 is that of Mozilla's file, and kept
   in the browser. A computer downloads them at the first translation; a
   phone or a data-saving connection asks first. On 200 FLORES sentences
   (chrF, before -> now): ca-uk 27 -> 53, uk-ca 20 -> 55, ca-en 47 -> 69,
   en-ca 37 -> 67. Known limit: some idioms are lost through English.

   The model gets two hints from the site (`static/translator-hints.js`,
   data `static/translator-hints.json.gz`). *Whom the sentence speaks to*:
   English has one "you", so the English in the middle gets a call before it
   ("Hey buddy, ", "Mom, ", "Friends, "), taken off the result: "Què vols
   fer?" has "ти", "Què voleu fer?" has "ви", "Estic cansada" a woman
   speaking. *Less common words*: when neither the English nor the result
   has any of the dictionary's meanings of a B2-C2 word, the sentence is
   translated once more with its English in place ("Vaig slept deu hores
   seguides"), and that is kept if the model used the word; common words are
   left to it. The person costs no time, a word one or two passes more. On
   600 example sentences not used to tune this (chrF, % exactly as the
   person translated): ca-uk 60.0 -> 60.9, 16 -> 18 %; ca-fr (260 of them)
   70.3 -> 71.4, 23 -> 26 %; uk-ca and long news sentences (FLORES) the
   same. After a change of the dictionary or the conjugator run `flask
   translator hints` (a test fails until then).

   The same model translates **what is selected in a text** (`/text`, the
   reading pages, and the English, Spanish, French and Ukrainian sections)
   for everyone, without a key: `models.reader_config()`, `neuralBox` in
   `static/reader.js`. Word by word is there at once; the model's sentence
   takes its place, and the model is downloaded only after the reader has
   pressed the button once. German has no model here yet.

   In a novel the book itself comes first (`reader/parallel.py`): the same
   slug in another language is its translation, paragraph for paragraph, and
   the sentences of a paragraph are matched by length. If the chapter exists
   in the page's language, a selected sentence is shown as that translation
   has it, with no model; under a few selected words stands the whole
   sentence. If not, the model translates the English original instead of
   its own English of the text (chapter 1 of *Martin Eden*, chrF: uk 42.6 ->
   45.3, fr 56.0 -> 56.8). So a chapter added to a section makes the
   selections in all the others better, with nothing else to do.
3. **Word by word.** Until the model is there, in a browser that cannot run
   it, or on request under a sentence, it is glossed: the dictionary's fixed
   expressions, contractions (del, al), articles as the target language uses
   them, clitics (l', d', -ho), "va" + infinitive and "ha" + participle, and
   the reader's analysis of forms (decidiren → decidir). It is marked as an
   approximate translation; words the dictionary lacks are highlighted.
4. **Corrections.** Anyone logged in can suggest a better translation of a
   sentence. A translator of that language (the same role as on
   `/translate`) approves it on `/translator/review`, or it goes straight in
   when they wrote it. From then on the sentence is translated from memory.

The Catalan side of every translation can be clicked word by word (the
`/text` panel), listened to, and the last 20 translations stay in the
browser. `TRANSLATOR=False` removes the page and its menu item; migration
`d5a8c3e1f907` adds the table (downgrade drops it). The dictionary is read
into memory for an hour (`CACHE_SECONDS`): an edited word reaches the
translator within that time.

## C1/C2 course

`/c1` gathers what a learner preparing C1 (Suficiència) or C2 (Superior)
needs (`flaskblog/course/`):

- the programme of the Superior course (spelling review, morphology,
  vocabulary), each topic linked to the grammar units and pages that cover
  it (`course/content.py`, units by number);
- `/c1/frases-fetes`: about 200 Catalan idioms by theme with their meaning
  in Catalan, Ukrainian, English and French, a Ukrainian equivalent, a
  word-for-word rendering and an example; learners mark the ones they know
  and practise both ways (meaning ↔ phrase). Each entry was written and
  then checked by a second, independent pass; anything either was unsure
  about was left out (`course/data/frases_fetes.json`);
- `/c1/article`: an editor for an opinion article of about 410 words with a
  live word count, the structure, connectors to insert and a check of
  paragraphs, connectors, repeated words and long sentences;
- `/c1/monologue`: topic cards, preparation time, a 6-minute timer that
  says when to move on, recording in the browser and a self-check list.

Drafts, known phrases and recordings stay in the learner's browser; nothing
is sent to the server. `COURSE_C1=False` removes the pages and the menu item.

## Pronunciation trainer

`/phonetics/trainer` turns every pronunciation lesson into a unit of
self-checking practice; a round is ten random tasks of one lesson or of all
of them:

- write the transcription of a word, with an on-screen IPA keyboard (and
  keyboard shortcuts: `@` ə, `E` ɛ, `O` ɔ, `R` ɾ, `L` ʎ, `N` ɲ, `G` ŋ, `S` ʃ,
  `Z` ʒ, `C` tʃ, `J` dʒ, `'` ˈ). Right sounds with a missing or misplaced
  stress mark count as half right and say so; one-syllable words need no
  stress mark;
- write the word of a transcription;
- how is the highlighted letter pronounced, which syllable is stressed,
  how is [kəˈfɛ] written, which word was said.

The word tasks come from the lessons' practice words; the others from
`flaskblog/phonetics/data/trainer.json`, which holds only Catalan and IPA, so
it needs no translation. The tests check every task against the site's own
transcriptions (`flaskblog/vocabulary/transcription.py`): the marked sound is
in the word, the stressed syllable is the one the transcription stresses,
the spelling is the word that sounds like the given IPA. Answers are checked
in the browser (`flaskblog/static/phonetics-trainer.js`) and the best score
of each unit stays in that browser; nothing is stored on the server.
`PHONETICS_TRAINER=False` removes the page and its links.

The keyboard has every symbol of the answers, plain letters too, in rows of
vowels, consonants and stress marks; the tests check that every answer can
be typed with it. Stress is checked by syllable (which vowel the mark
stands before), so where a syllable is cut does not matter, and a missing
or extra secondary stress ˌ gets its own message.

A language section has the same trainer at `/<section>/phonetics/trainer`
when `flaskblog/langsites/data/<code>/trainer.json` exists (now English):
its `setup` holds the keyboard, the shortcuts, the voice (`en-US`), the
vowels that make a syllable and the notations counted as the same ([eɪ] =
[e], [ɝ] = [ɚ]: the stress marks tell those apart), and its `units` the
tasks of each phonetics lesson with a `slug`, with the transcriptions and
the meanings in every interface language (`flaskblog/langsites/trainer.py`).
The page and its links follow `PHONETICS_TRAINER` too.

## Tongue twisters

`/tongue-twisters` has Catalan tongue twisters (embarbussaments), each for
one sound, with a translation in the interface language (none in Catalan), a
level and two 🔊 buttons: slow and normal speed, the device's own Catalan
voice as everywhere (`data-rate` in `static/speak.js`). Each links to the
pronunciation lesson of its sound, and the lesson lists its twisters at the
bottom.

"Запиши себе й порівняй" (`static/record-compare.js`) records the learner and
shows the recording next to the sample. It is on this page and beside every
example of the phonetics lessons of the language sections (`/english/phonetics/2`
and so on). The recorder (`static/recorder.js`) is the one of the C1 monologue
trainer; recordings stay in the browser. A button is hidden where the browser
cannot record. An iPhone switches its sound between playing and recording: the
recorder says which one is coming (`navigator.audioSession`) and waits until
the microphone is really heard; when a recording is nothing but silence, the
page says so instead of blaming the recogniser.

The twisters live in `flaskblog/phonetics/data/tongue_twisters.json` (fields in
`flaskblog/phonetics/twisters.py`). `"origin"` is `folk` for traditional ones,
shown as such, or `site` for those written for this site; nothing is copied
from books or other sites. `TONGUE_TWISTERS=False`, or the switch
`tongue_twisters`, removes the page, its menu item, the links and the
sitemap entry; by default it is on only on the test site.

**What the program heard.** Under such a recording, the button "Що почула
програма?" recognises it and marks the words of the sample that were heard
differently (`static/speech-check.js`, `static/speech-worker.js`). The
recogniser is [TinyASR](https://github.com/dkaraush/tinyasr), Telegram's
speech recognition for the device itself: the browser downloads the model of
the language once (about 35 MB, `flaskblog/phonetics/speech.py`: fixed commit,
SHA-256 checked, kept in the browser's cache) and runs it with
`static/vendor/tinyasr-10/`; nothing is sent to the server. English,
Ukrainian, Spanish, French and German come from TinyASR. **TinyASR has no
Catalan**, so the Catalan model is the site's own: TinyASR's `en-es-it-pt`
taught Catalan with TinyASR's recipe on Common Voice
(`scripts/tinyasr_ca/README.md`), served by the site itself from
`static/vendor/tinyasr-ca/` (sizes and results in its README.md); it errs more
often, which its note says. Measured on the site's own voice clips, it
gets most sentences right word for word; short words are where it errs, which
the page says. Numbers in digits and words cut elsewhere count as right; the
engine is not told what the learner was meant to say, or it would hear that.
`SPEECH_CHECK=False`, or the switch `speech_check`, takes the button away; by
default it is on only on the test site.

Each language section has its own at `/<section>/tongue-twisters`
(`flaskblog/langsites/data/<code>/tongue_twisters.json`, the same fields),
under the same switch. They link to the section's phonetics lessons by the
lesson's `sound` (or `slug`) in `content.json`; a sound no lesson explains yet has no link.

## Teachers

`/teachers` (`flaskblog/teachers`, switch `teachers`, setting `TEACHERS`;
beta: on by default only on the test site). People who teach sign up,
learners find them and ask for a lesson.

- **Signing up** (`/teachers/join`, then `/teachers/me`): an ordinary account
  plus a teacher's page: professional teacher or tutor, languages taught and
  spoken, kinds of lessons, price for 60 minutes and for a trial lesson (0 is
  free), free hours, a YouTube video. The visitor comes back to the form after
  registering, the confirmation letter and logging in (`?next=`).
- **Review** (`/teachers/review`, editors only; on the site itself, because
  the main site has no admin panel): a page is public only once an editor
  publishes it; one sent back carries the reason. A change of the texts,
  photo or video is reviewed again; the price, languages and "taking new
  students" change at once (`TeacherProfile.REVIEWED`).
- **Catalogue**: filters by language, language of explanation, kind, lessons
  and price. In the menu of a language section it opens on that language.
- **Requests** (`/teachers/requests`): a learner with an account writes a
  message and a contact, which only that teacher sees; the teacher accepts
  or declines with an answer. One open request per teacher, ten a day. Both
  get a letter that something is waiting (`letters.py`), in their own
  language and without the text itself.

The site takes no payments, keeps no calendar and has no ratings: time and
money are agreed between the two, and `/terms` says so.

## Grammar course

`/grammar` is a grammar course laid out like Raymond Murphy's grammar books:
each numbered unit holds a short explanation with examples and exercises whose
answers can be revealed. The course is written in Ukrainian about Catalan
grammar; only the format is borrowed.

Units live in `flaskblog/grammar/data/*.json`, one file per batch, each unit
holding `number`, `title`, `section`, `level`, `summary`, `explanation` (HTML),
`examples` and `exercises`. Loading is idempotent, so editing a file and
re-running the seed updates the units in place:

```bash
flask grammar seed     # load or refresh the units
flask grammar stats    # units, exercises and sections
```

The editor can also change a unit in the admin panel.

**The list of lessons** is the same for every language
(`flaskblog/lesson_list.py`, `templates/partials/lesson_list.html`): the
Catalan grammar and phonetics, and the grammar, vocabulary, phonetics, writing
and course of every section. «Рівень» (`?level=B1`) shows one level,
«Сортувати» puts the lessons by number or by topic (`?sort=topic`); each
keeps the other choice, and a lesson keeps its number. A lesson's topic is its
`section`, the Ukrainian name, translated like any string of the interface. A
new list takes `lesson_list.arrange`, not a copy of the buttons.

**Lessons as PDF** (`flaskblog/lesson_pdf`, switch `lesson_pdf`, `LESSON_PDF`,
on only on the test site by default). A unit of the Catalan grammar
(`/grammar/<slug>/pdf`) or a lesson of a section (`/<section>/<page>/<n>/pdf`)
downloads as a PDF for teachers and learners: the explanation, the exercises
from a new page with room to write, the answers on the last page. The lists
offer books (`/grammar/pdf`, `/<section>/<page>/pdf`, `?level=B2&volume=2`):
a cover, contents with page numbers, every lesson opening on a left page with
its exercises facing it, and the answer key at the end, like a grammar
workbook. A book holds at most `BOOK_SIZE` (100) lessons, so a long level
comes in volumes, and a part longer than that only a level at a time. Made
with ReportLab (pure Python, nothing to install on the server) in the
interface language, with the fonts in `lesson_pdf/fonts` (Inter, the site's font, OFL;
DejaVu Sans for the rare signs Inter lacks), and kept in a cache folder
under the lessons' hash. The terms of use allow printing and handing them out
for learning and in class, not selling them; the footer of every page says so.

**Writing lessons** (the part `writing` of a section, so far the Ukrainian
one: `/ukrainian/writing`). A lesson with a `sheet` shows its letters with an
outline to trace, and its PDF is practice sheets: the letter large, a row of
outlines, a row of dashes, a word with it, an empty row, and a page of empty
lines at the end. Printed letters are drawn from their strokes
(`langsites/strokes.py`), so that each stroke has its number and its way;
handwritten ones come from two fonts, a joined and a plain model, between which
the visitor chooses (`langsites/hands.py`, `?hand=plain`). They are Great Vibes
and Marck Script (OFL) with І, Ґ, ґ, д, т, ш redrawn the way they are written in
Ukraine; `scripts/handwriting_fonts.py` makes them.
The lesson marked `"alphabet": true` opens the section's menu (Абетка).
Another language needs its letters in `strokes.py` and its `writing` lessons
in `content.json`.

## Languages

Interface strings are written in Ukrainian and wrapped in `_()` (templates and
Python); English, Spanish, French, Catalan and German text live in `flaskblog/i18n/en.py`,
`flaskblog/i18n/es.py`, `flaskblog/i18n/fr.py`, `flaskblog/i18n/ca.py` and
`flaskblog/i18n/de.py`, keyed
by the Ukrainian original. A string missing from a catalogue falls back to
English. The language comes from `?lang=en|uk|es|fr|ca|de`
(stored in a cookie), then the cookie, then the browser's `Accept-Language`,
and otherwise `DEFAULT_LANGUAGE` (environment variable, `en` by default).
Catalan is never picked from the browser: on a site that teaches Catalan, a
visitor in Catalonia keeps their own language and its course unless they
choose Català in the menu.

English is the main language of the site: whatever has no version in the
language asked for (a course, an FAQ answer, a dictionary translation) is
shown in English.

Course content has separate English versions:

| Content | Ukrainian | English |
| --- | --- | --- |
| Grammar units | `flaskblog/grammar/data/units_*.json` | `flaskblog/grammar/data/en/units_*.json` (loaded by `flask grammar seed` into `GrammarUnit.translations`) |
| Phonetics | `flaskblog/phonetics/data/lessons.json` | `flaskblog/phonetics/data/lessons_en.json` |
| Dictionary | `flaskblog/vocabulary/data/translations/uk.csv` | `flaskblog/vocabulary/data/translations/en.csv` (one file per language, see [Many languages](#many-languages)) |

French, Spanish, Catalan and German have no versions of the Catalan course yet
(it is shown in English); the German and French sections are explained in Catalan
when the site is in Catalan (see [Sections of the other languages](#sections-of-the-other-languages)).
German has no dictionary file yet: the English translations are shown.
The French dictionary file `data/translations/fr.csv` is a machine translation marked `reviewed=0`; the
Spanish translations come from Apertium (see [Spanish (Apertium)](#spanish-apertium)),
and where a word has no Spanish example or note the English one is shown.

`flaskblog/tests/test_i18n.py` renders the English pages and fails if any of
them still shows Cyrillic, so a missing translation is caught by the tests.

## Language sites

All the language sites live under one domain (`flaskblog/sites.py`). With
`BASE_DOMAIN=langwave.app`:

| Address | What it shows |
| --- | --- |
| `langwave.app` | the language picker; any other path goes to the same path on the Catalan site |
| `www.langwave.app` | goes to `langwave.app` |
| `catalan.langwave.app` | this site |
| `ukrainian.`, `english.`, `spanish.`, `french.`, `german.` | the sections of the other languages: `/` goes to `/ukrainian/` (and so on), other paths go to the Catalan site |
| other subdomains | go to the picker |
| any other host (e.g. `*.onrender.com`) | goes to the same address on `catalan.` (301) |
| `localhost` | the Catalan site, for development |

Subdomains are named after the language in English, so they are not confused
with the interface language (`?lang=en`). One account works everywhere: the
session, "remember me" and interface language cookies are set for the whole
domain. A site is switched on by setting `enabled=True` in `SITES` once it has
its material.

Without `BASE_DOMAIN` every language is on the one host. While more than one
is switched on, `/` belongs to all of them (`templates/start.html`: choose a
language, or go on with the last one) and the Catalan home is `/catalan/`;
logging in leads to the home of the last language. With the sections switched
off (the main site for now) `/` is the Catalan home, as before.

To go live on Render: add `langwave.app`, `www.langwave.app` and
`catalan.langwave.app` as custom domains of the service (Settings → Custom
Domains), create the DNS records the registrar is told to, then set
`BASE_DOMAIN=langwave.app` in the environment. Everyone is logged out once,
since the cookies move to the new domain.

### Map of the languages (admin)

`/admin/map/` is a map of the world with every place where one of the site's
languages is spoken, coloured by what is ready for the variety spoken there: the
one the site teaches, or both local words and lessons about it; only one of the
two; only the general course; nothing. Choosing a language leaves its places
only; pressing a place lists its local words and lessons and the parts of the
language with their sizes. The same is in a table under the map.

Everything is counted when the page opens (`flaskblog/admin/map_view.py`). The
places, their varieties and which lessons are about a variety (by title) are in
`flaskblog/admin/language_regions.json`: when you write a lesson about a variety,
or rename one listed there, change it there too (a test checks the titles).
Dialects follow the borders of provinces, so they are approximate. The outlines,
`static/language-map.json`, are made from Natural Earth (public domain) by
`scripts/make_language_map.py`; run it again after adding a place. Crimea is
drawn as Ukraine, unlike in Natural Earth's own files.

### Sections of the other languages

`flaskblog/langsites` builds the pages of every site but the Catalan one,
from data files in `flaskblog/langsites/data/<code>/`. For now they live at
paths and appear in the side menu (marked Beta). Inside a section the side
menu, the logo and the search box in the header are the section's own
(`langsites.routes.PAGES`), with links back to the Catalan site and to the
other languages. All of them are switched
on; the ones without material yet say so. A site switched off in `SITES`
(`enabled=False`) can be opened only by the editor (the admin account), who
sees it in the menu as hidden; everybody else gets 404:

| Address | What it shows |
| --- | --- |
| `/ukrainian/` (`/english/`, `/spanish/`, `/french/`, `/german/`) | the section's start page: its parts, the same page as the Catalan one (`flaskblog/language_home.py`) |
| `/ukrainian/grammar`, `conjugator`, `phonetics`, `course`, `text`, `reading`, `translator` | the same parts as the Catalan site (see below); the translator still says it is being prepared |
| `/ukrainian/dictionary?q=…` | search: the word itself, a translation (English, Spanish, Catalan), or the beginning of a word |
| `/ukrainian/dictionary/<word>` | the word: part of speech, gender or aspect, meanings in English, Spanish and Catalan equivalents |

The dictionary of a section is a sorted JSON-lines file read on demand
(`flaskblog/langsites/dictionary.py`): only its keys and byte offsets stay in
memory. Searching by translation (a Ukrainian, English, Catalan... word in
another section) reads `data/<code>/translations.tsv`, a sorted table of
every word of the translations with the entries it belongs to, with a
binary search on disk. (It used to be built in memory on the first search:
a Ukrainian word searched in the Spanish section took 26 seconds and the
server ran out of memory.) Its first line holds the size of the dictionary
file it was made from; while it is out of date the search reads the
dictionary line by line instead, and a test fails. `flask langsites
translations [<code>...]` rewrites it; the build writes it too. A search
also finds an inflected word by its dictionary form (`красива`: красивий,
through the section's own `forms.tsv` or the one of the language searched
in), and, when the dictionary has no direct translation, goes through the
dictionary of the language searched in: its equivalents in this language,
else its English meanings (`красива` in the French section: beautiful,
then beau, joli).
`flask langsites build <code>` writes them from data already in the
project; each file's sources are in `data/<code>/meta.json` and shown under
its pages:

| Section | Words | Built from |
| --- | --- | --- |
| Ukrainian (`uk`) | 44,102 | Wiktionary `uk-en`, `uk-es` and the derived Ukrainian-Catalan pairs |
| English (`en`) | 40,208 | Wiktionary translation tables (`senses.jsonl`: meanings with Ukrainian, Spanish, Catalan), DACCO English-Catalan and the site's own phrases (below) |
| Spanish (`es`) | 132,327 | Apertium Spanish-Catalan, Wiktionary `uk-es` (turned round), the Spanish of `senses.jsonl`, and the English meanings of the Wiktionary Spanish extract |
| French (`fr`) | 93,557 | the French translations of this site's Catalan words, turned round (Ukrainian and English through the same Catalan word), and the English meanings of the Wiktionary French extract |
| German (`de`) | 93,458 | the Wiktionary German extract: English meanings and gender |

Spanish, French and German words without a Ukrainian equivalent get one
derived from their English meanings (`build._derive_ukrainian`, with the
English-Ukrainian tables of `vocabulary/pivot.py`): a Ukrainian word is
taken when an English word of a meaning has only it for that part of
speech, when two English words of the meaning agree on it, or else the
usual word, the one Wiktionary lists first. Descriptions of names and places
("a surname", "a village in...") and long definitions are skipped, and so
are Ukrainian proper names. These are marked unchecked (a "?" on the page).
About a third of the words get one (German 35%, Spanish 39%, French 32%,
counting the Ukrainian that came from elsewhere).

Phrasal verbs, collocations and idioms written for the English section are in
`data/en/phrases.tsv` (799: the phrase, its part of speech, a short meaning
and its Ukrainian, Catalan and Spanish equivalents, separated by " / "). To
add one, add a line, then run `flask langsites build en` and `flask langsites
catalog en --wiktionary <folder>` (without the folder the list of words loses
its varieties, see below). The build only fills what the sources lack: a phrase they
translate into the three languages stays as it is.

The extracts are kaikki.org's files made from the English Wiktionary
(`kaikki.org-dictionary-<Language>.jsonl.gz`, CC BY-SA), passed to the build:
`flask langsites build de <extract>` (German needs one; Spanish and French
take one for the English meanings). They are not kept in the project.

**The list of words.** Like the Catalan dictionary, a section's
dictionary page lists every word, 24 a page, the commonest first, with
filters for the topic, the level, the part of speech and the variety of the
language (British or American English, Spain or Latin America...), a search box (the same search as before, the filters
apply to its results too) and a "+" that adds the word to the section's own
"My dictionary" (`/<section>/my-dictionary`: the user's words of that
language, apart from the Catalan ones; the menu's "My dictionary" leads
there inside a section). The list comes from `data/<code>/catalog.tsv`
(`flaskblog/langsites/catalog.py`, written by `flask langsites catalog`):
one line per word with its parts of speech and its rank in FrequencyWords
(Hermit Dave, the subtitles of OpenSubtitles 2018, CC BY-SA 4.0), which
gives an approximate level (A1 the 500 commonest words, then A2 to 1,200,
B1 to 2,500, B2 to 5,000, C1 to 10,000, C2 to 20,000); an inflected form
counts for its dictionary form. Words that do not start with a letter and
proper names are left out of the list. Topics (the Catalan dictionary's)
come from the topic of a word's first Catalan equivalent (German and
French: through the English dictionary) and from the field Wiktionary gives
its first meaning (cooking: food; anatomy: body...); the variety from
Wiktionary's regional labels when all the main meanings carry them
(`scripts/wiktionary_labels.py` reads the kaikki.org extracts, streamed, not
kept; `flask langsites catalog --wiktionary <folder>`). Both are approximate
and the page says so. On the server only arrays of about
12 bytes a word are kept. The saved words are rows of `user_word` with
`lang` (and `part_of_speech`) set; the Catalan pages only show the rows
without it.

**Videos in lessons.** A lesson can list up to three YouTube videos on its
very topic ("Videos on the topic", before the exercises). They are in
`data/<code>/videos.json`: part, the lesson's top-level title, then each
video's YouTube id, title and channel. For now only the English section has
them. Nothing is stored on the site and nothing loads from YouTube until the
reader presses a video (`static/lesson-video.js`, youtube-nocookie.com); the
link stays under the player for a video that does not play inside the site.
A lesson no video fits has none: do not fill it with a video on something
else. If a lesson's title changes, change it in videos.json too (a test
fails otherwise). Videos disappear from YouTube: `scripts/check_videos.py`
lists those that no longer open or may not be embedded.

**My notes.** Every user has a private notebook (`flaskblog/notes/`,
table `user_note`): `/my-notes` for Catalan and `/<section>/my-notes` for
each language, in the user menu under "My dictionary". A note is a title
and formatted text (up to 20,000 characters of text, 500 notes a user),
searchable; nobody else sees it.

A note is written in Jodit 4.22.3 (`static/vendor/jodit-4.22.3/`, MIT; set
up in `static/notes-editor.js` and `notes-editor.css`): bold, italic,
underline, crossed out, a text colour and a highlight, headings, lists,
alignment and tables (rows and columns added or removed, cells merged or
split, a header row). The bar with the tools and "Save" stays under the
site's header; on a phone it is one row to slide along. While the caret is in
a table, a second row has the table's own tools (ours, in `note_edit.html`,
running Jodit's commands: its popup over the cells is off). Every cell has a
line around it, whatever a pasted table says. The buttons speak the
interface's language: the words are in `notes/routes.py` (`EDITOR_STRINGS`,
Jodit's English keys, and `PAGE_STRINGS`) with the other strings of the
catalogues.

A note saves itself a moment after a change, and on "Save" or Ctrl+S,
without leaving the page (`X-Requested-With: fetch`, answered with JSON); a
new one gets its own address then, and one without a title is called by its
first line. A page that saves by itself says which version it had: if the
note was changed on another device since, it is not written over until the
person presses "Save". Without JavaScript the form is sent as any other.
 The editor's dark theme follows the site's.
The note is kept as HTML in `user_note.body_html` and its plain text in
`body` (a line a paragraph or a table row, cells separated by " | ") for the
search and the list. The server never trusts that HTML:
`flaskblog/notes/rich.py` cleans it with nh3 (the Rust sanitiser "ammonia"),
keeping only those tags, `colspan`/`rowspan` and, of the styles, a colour,
a highlight, the alignment and, in tables, the widths of columns and the
vertical alignment of cells; every colour moves to the nearest of six text
colours and five highlights that read well on both themes, and black or
white ink becomes no colour (the theme's own). Notes written before have
only `body`: they open with their "a | b" rows as a table. Text pasted
from Word or a web page is brought to the same rules in the editor at once
(`tidy` in `notes-editor.js`), and cleaned again when the note is saved. The
colour popups offer only the palette (no colour of one's own, no border
colour), and list styles (a, i, circles) are not offered: the server would
drop them.

A note can be made from a photo (`.../my-notes/photo`, the "From a photo"
button; on a phone it opens the camera): handwritten or printed notes or a
word list, in any of the site's languages. `flaskblog/notes/scan.py` makes
the photo smaller (1800 px, JPEG: the laptop server's connection is slow),
turns it upright (a small first request shows the model the page turned four
ways and asks which copy can be read, and another model once more after turning
it: models guess most of the words of a page lying on its side), sends it with
the person's own AI key (below; the site has no key for this), asking for the
text exactly as written, as HTML that keeps its look (a table for anything laid
out in columns, merged cells, headings, lists, coloured ink and highlighter,
crossed-out and underlined words, ✓ and ✗, the numbers of exercises as written;
Claude gets 16,000 tokens for the answer instead of 8,000, and an answer cut at
the length limit asks the person to photograph the page in parts), and the
vocabulary items in it (word, language, every translation the notes give;
"gaitero, -a" is one word,
"gaitero", with "-a" as a note), and keeps neither the
photo nor anything else from the service but that answer. The text becomes the
note. The model copies, it never corrects: the notes keep their mistakes, and
what looks like one to it is listed apart ("Можливі помилки":
`user_note.mistakes_json`, what is written, what it suggests and why), only if
those words are in the text. When the text has the corrected words instead, the
model has changed them itself: the place is shown the other way round, to
compare with the page. The person sees the place, corrects it with a
button or leaves it as it is, and saves; AI is wrong now and then, so nothing
is changed without them. The words are listed under the note, each marked as known to the site's
dictionary of its language or new ("el cuello" is looked up as "cuello", and
an unknown word is suggested without its article), and the ticked ones go into "My
dictionary" of their language (Catalan or a section's). Words no dictionary
of the site has are counted in `word_suggestion` (admin panel, the commonest
first): the candidates for enriching the dictionaries once an editor has
checked them. Without a key the page only says where to add one. At most
`OWN_KEY_PHOTOS_PER_DAY` (200) photos a user a day; the page warns that on a
free tier the service may use what is sent.

**Own AI keys** (`/account/ai-keys`, `flaskblog/ai_keys/`, table
`user_ai_key`). Everything that asks an AI model for a visitor uses a key of
their own, never one of the site: photos of notes, passages selected
while reading (see “Text page”) and the [AI assistant](#ai-assistant). The key is one of Google Gemini,
OpenRouter, Groq, Mistral (all with free tiers), OpenAI or Anthropic, with
the model of one's choice (the default of each reads images). A key is tried with a tiny request before it is kept (a
refused key or an unknown model is not kept; at most 10 tries an hour a
person, so the site cannot be used to test stolen keys), stored encrypted
(Fernet, with `AI_KEYS_SECRET`, or a key made from `SECRET_KEY` when unset:
changing it makes the stored keys unreadable, and their owners are asked to
add them again), and shown only by its last 4 characters. The keys are tried
in the order added, and the page says what went wrong with those that failed.
A Gemini key with the default model reads photos with lighter models too
(`FALLBACK_MODELS` in `notes/scan.py`) when that one is busy, over its limit
or gone, within about 100 seconds in all. Only the listed
providers at their own addresses can be called: no address comes from the
user.

**Word forms.** `flask langsites forms <code> <extract>` writes
`langsites/data/<code>/forms.tsv` (`flaskblog/langsites/kaikki.py`): every
inflected form of the section's words, sorted, with its dictionary forms
(Ukrainian 327k, Spanish 1.08M, French 328k, German 367k forms). A word of
a text is looked up there with a binary search in the file, so the table
costs no memory. With it the word panel finds 93-99% of the words of the
first chapter of *Martin Eden* in every language; the rest are mostly names
and Martin's deliberately broken speech. English uses rules (plurals, past
forms, -ing, a list of irregular forms) instead of a table. French elisions
and hyphenated pronouns (`c'était`, `acheva-t-elle`) are split; a form that
belongs to two words (French `suis`: `être`, `suivre`) shows both.

A translation links to its word in the Catalan dictionary or in the section
of its language.

**The parts of a section** are those of the Catalan site, with the same
look (same templates' markup and CSS classes, the same word panel,
`static/reader.js`):

- **Grammar, Phonetics, Course and exams** (and the Conjugator's page before a search): starter material from
  `langsites/data/<code>/content.json` (`flaskblog/langsites/content.py`):
  a few short, real units for each language (articles and the verb "to be",
  the alphabet and the hardest sounds, the commonest verbs, the official
  C1/C2 exams). The explanations are in Ukrainian, and in English for the
  Ukrainian section, which is for people who do not speak Ukrainian yet.
  A lesson may carry its explanations in another language too, in a block
  named by its code (`"ca": {...}`, `"es": {...}`, the same fields; the
  language columns of a table and the examples stay as they are). German
  and French lessons are written in Catalan and Spanish first, then in the
  other languages: every one has `ca` and `es` blocks (the tests check it),
  and a new one may have nothing else yet (only `level` at its top). Each
  lesson is shown in the visitor's language if it has it, else in Spanish,
  else Catalan, else its top-level text, with a short note when that is not
  the visitor's language (so English and French visitors read Spanish).
  New lessons go in their place by level; lesson numbers are positions. Each
  has a `section` beside its `level`, its topic in the list (Ukrainian, one of
  those in use or a new one with translations; the tests check it).
  A lesson may have `exercises`, in the format of the Catalan grammar units
  (blocks of an instruction and questions with their answers, hidden until
  asked for; `templates/partials/exercises.html` shows both). The Spanish
  grammar has them in every lesson: 492 lessons from A1 to C2, in
  Ukrainian, one topic to a lesson, each with at least three different
  exercises and 15 questions (about 20 as a rule); so has every lesson of the
  Spanish phonetics.
  Their explanations, examples and exercises were written for this site; which
  topics to cover was checked against the contents of published grammars, whose
  texts and exercises are under copyright and must not be copied here.
  A lesson can explain in detail: `more` (parts of the explanation, each with a
  title, paragraphs, a table, examples), `mistakes` (the wrong sentence, the
  right one, why) and a `picture`. A picture is described in content.json, not
  drawn as a file: eight kinds (`PICTURES` in `langsites/content.py`: cards with
  icons, two choices side by side, a sentence piece by piece, a timeline,
  steps, a scale, places of a ball and a box, clocks), which
  `templates/partials/lesson_picture.html` draws in the site's colours, so they
  look alike everywhere and on both themes. The icons are line icons of Tabler
  (and a few of Lucide) kept in `langsites/data/icons.json`; to add some:
  `npm pack @tabler/icons`, unpack it, then
  `flask langsites icons package/icons/outline apple bread`. A translation
  (`ca`, `es`... block) brings its own three; those of another language are not
  shown in it.
  French grammar goes from A1 to B2: 439 lessons, one topic to a lesson, in
  Ukrainian, Catalan and Spanish, each with examples and
  exercises, the same in every language but for their instructions. The same
  rule holds: only the topics and the rules were checked against published
  grammars, the texts and examples are our own.
  All of them (`FRENCH_IN_DETAIL` in the tests) and the 12 phonetics lessons
  are explained in detail in all three languages, with a picture, a short
  dialogue, the usual mistakes and three or four exercises. The 98 lessons of
  A2 also have a short text to read (the last part of `more`) and three more
  exercises, the last of them about the text: 27 questions or more in each.
  Its course part has reviews, a final test of 20 questions for each level and
  situations (a dialogue or a story around one grammar point), all written for
  this site; 39 main verbs have a table of forms on the conjugator page.
  German grammar at A2 is a whole course: 81 lessons, one topic to a lesson,
  in Ukrainian, Catalan and Spanish, 2000 questions in all. Each
  is split into blocks A, B, C, D (`more`, the letter is in the title), the
  last of them a dialogue or a text, and has a picture, the usual mistakes and
  five or six exercises; the instruction of an exercise names the block it
  practises. The texts and exercises are our own.
  German grammar at B1 is built the same way, in the same three languages, but
  each lesson is longer: 91 lessons (past tenses, connectors, zu + infinitive,
  Konjunktiv II, passive, relative clauses, genitive, adjectives, verbs with
  prepositions, particles, word formation) with four or five blocks, three
  usual mistakes, six to eight exercises and at least 30 questions each, 2700
  in all.
  The German course also prepares for the A2 exam (Goethe-Zertifikat A2 Fit
  in Deutsch 2): its structure, an overview of reading and of listening and a
  lesson for each of their four parts (what is asked, a strategy in steps, a
  text or recordings, exercises), the short message, the e-mail, the three
  parts of speaking, and five whole mock exams of four lessons each. The
  format was checked against a published exam trainer; every text, dialogue,
  question and tip was written for this site. The new lessons are in Catalan
  and Spanish.
  A part of `more` can have a `text` in the language learnt, a `picture` of its
  own and recordings to `listen` to: the browser reads them line by line, a
  dialogue in two pitches, and the words stay under a fold. A line break in
  an exercise's question is shown (the options a, b, c).
  English grammar goes from A1 to C2 (519 lessons: 28 A1, 65 A2, 113 B1, 157 B2,
  117 C1 and 39 C2, one topic to a lesson; a lesson on two topics, such as "Past
  Simple or Present Perfect", only compares them), in Ukrainian; 148 of them
  also have `ca` and `es` blocks that point out the mistakes to watch for from
  each language, the other 371 wait for their translations.
  Every lesson has one to three exercises (a C2 one five or six), the same in every language but
  for their instructions. Every lesson is also explained in detail, with a
  picture and the usual mistakes of Ukrainian speakers, in Ukrainian only for
  now. The texts, examples and exercises are written for this site.
  English phonetics is General American, in Ukrainian with `ca` and `es` blocks:
  the vowels with the Merriam-Webster symbols beside the IPA (checked
  against Merriam-Webster's own pronunciation guide), the "a", "e" and "o"
  sounds, the r vowels, the consonants, word stress, suffixes and compounds.
  Another 274 lessons (single sounds and pairs of sounds, endings, spelling and
  sound, stress in long words, weak forms, linking and fast speech, stress in
  the sentence, intonation, speaking to an audience) are in Ukrainian only for
  now; the translations come after all the material. All 286 have exercises,
  detailed explanations, pictures and usual mistakes, the last three in
  Ukrainian only.
  English also has a part "Лексика" (`"vocabulary"` in content.json):
  1796 lessons from A1 to C2 (everyday topics, word formation, collocations,
  phrasal verbs, idioms, business, academic and professional English: management,
  finance, medicine, marketing, law, engineering, computers), one
  topic to a lesson, a table of words with listen buttons, examples and
  exercises, in Ukrainian for now. All of them are explained in
  detail, with a picture and usual mistakes. Spanish has it too: 85 topics from A1 to B2.
  A C2 lesson of English (39 of grammar, 39 of vocabulary) is a whole unit of a
  textbook on its one topic: four blocks A, B, C, D (the titles of its `more`
  parts begin with the letter, and the exercises name the block they practise),
  a text to read, usual mistakes and at least five exercises with 28 questions
  (the tests check it).
  French has 30 topics of A2 (`FrenchA2Tests` in the tests), in Ukrainian,
  Catalan and Spanish: after the main table each lesson goes on in blocks
  A, B, C, D (more words, how to say it, a dialogue, a text), with 30 or
  more questions.
  All the Spanish lessons can be read in English too (`en` blocks with
  everything the Ukrainian lesson has, hints and answers in the exercises
  included; comparisons with Ukrainian are rewritten for English speakers);
  a new lesson needs its `en` block as well. A section
  without this part in its content.json does not show it.
  The transcriptions are phonemic, as American dictionaries write them:
  [e] and [o] (not [eɪ], [oʊ]), no length marks, [t] for the flap.
  Example sentences have a listen button in the language of the section
  (`static/speak.js` takes `data-lang`). Like the Catalan grammar and
  pronunciation, the page lists the lessons (number, title, the first
  sentence or the item's own `summary`, level; `templates/langsite_content.html`)
  and each lesson has its own page, `/<section>/<part>/<number>`, with the
  lessons before and after (`templates/langsite_lesson.html`). The
  Conjugator shows its main verbs as cards.
- **More lessons** are drafted by free models: the workflow "Lesson drafts"
  (`.github/workflows/lesson-drafts.yml`, run by hand) runs
  `scripts/draft_lessons.py` over the topics of `scripts/lesson_plan.json`
  that a section lacks, with Gemini (secret `GEMINI_API_KEY`; lighter Gemini
  models when it is busy, then GitHub Models) and leaves the lessons as an
  artifact, checked (no dashes, whole tables, enough examples). German and
  French lessons are drafted in Catalan, then translated into Spanish with
  their examples and table words kept (a change there is reported), and
  come as `ca` and `es` blocks. Nothing goes on the site by itself: the
  drafts are read and corrected, then added to `content.json`.
- **Conjugator** (`/<section>/conjugator?verb=`), with the look of the
  Catalan one (`flaskblog/langsites/conjugator.py`); the verb can be given
  in any form (`ging`, `hablo`, `написав`), and a form of two verbs shows
  both (French `suis`: être, suivre):
  - Spanish and French: verbecc, the library of the Catalan conjugator,
    every mood and tense under its own name; only one of the two is kept
    in memory at a time (Spanish takes ~35 MB, French ~12 MB);
  - German and Ukrainian: the English Wiktionary's conjugation tables,
    written by `flask langsites conjugation <code> <extract>` to
    `langsites/data/<code>/conjugation.jsonl` (German 10,026 verbs: Präsens,
    Präteritum, Perfekt, Plusquamperfekt, Futur I, Konjunktiv I and II,
    Imperativ, Grundformen; Ukrainian 5,515 verbs with stress: present,
    past by gender, future, imperative, the aspect partner, adverbial and
    passive participles) and read on demand like the dictionary;
  - English: not yet; the page shows the starter tables.
- **Text** (`/<section>/text`): paste a text and click its words, as on the
  Catalan text page, without synonyms; the text is kept per section.
- **Reading** (`/<section>/reading`): the works of the section, every word
  clickable in the same panel as the Catalan reading
  (`/<section>/word?w=` answers in its format). A section reads its own
  works from `langsites/data/<code>/works/<slug>/` and the Catalan site's
  works whose original is in its language
  (`reader/data/works/<slug>/original/<code>/`). English has *Martin Eden*
  (the original, 46 chapters) and *Othello* (15 scenes: the Moby
  Shakespeare text, public domain, in Jon Bosak's XML from the NLTK corpus,
  imported with `flask langsites import-play <xml> en othello ...`).
  Ukrainian, Spanish and French have the whole of *Martin Eden*,
  translated for this site from the English original, paragraph
  for paragraph; dialogue is in quotation marks, as in the Catalan
  translation. German has the whole novel in Erwin Magnus's translation, and
  *Othello* is there in Spanish, French, German and Ukrainian (see [Reading](#reading)).
- **Translator**: not yet.

## Testing

```bash
python -m unittest discover -s flaskblog/tests -t .
```

The suite uses an in-memory SQLite database through `TestConfig`, so it never
touches the real one. It covers the conjugator (reference forms, validation,
corrections, routes), the dictionary (models, import/export, search, pages,
permissions), the grammar course (data consistency, seeding, pages) and the
existing models, forms and routes.

## Usage

### Development

Start the development server:
```bash
python run.py
```

### Database Migrations

Create a new migration after model changes:
```bash
flask db migrate -m "Description of changes"
flask db upgrade
```

### Production Deployment

Use a production WSGI server like Gunicorn:
```bash
gunicorn run:app
```

For Heroku deployment, the `Procfile` is already configured.

## Configuration

Environment variables can be set in a `.env` file or system environment:

```bash
FLASK_APP=run.py
DEBUG_MODE=False
SECRET_KEY=your-secret-key-here
DATABASE_PUBLIC_URL=postgresql://user:password@localhost/learn_catalan
EMAIL_USER=your-smtp-user
EMAIL_PASS=your-smtp-password
MAIL_SERVER=smtp.gmail.com     # the mailbox's SMTP server (default smtp-mail.outlook.com), MAIL_PORT=587
                               # (Render's free plan lets no mail out: see "Email confirmation")
MAIL_SENDER=                   # the From address, if not the mailbox itself
EMAIL_CONFIRMATION=True        # new accounts open after the link in a letter (default: on when EMAIL_USER is set)
LEGAL_NAME=                    # who runs the site, for the privacy policy (empty: "the Learn Catalan team")
CONTACT_EMAIL=support@...      # where people write about their data (privacy policy)
ADMIN_USERNAME=Andriy        # the editors' usernames, comma-separated ("Andriy,Marta"; the first is the owner)
SHOW_FAQ=True                # set to False to hide the FAQ page
DESIGN=modern                # set to classic to bring back the earlier look for everyone
SEO=True                     # set to False to switch off the search engine tags, robots.txt and sitemap.xml
SITE_URL=https://example.com # public address for canonical links and the sitemap (optional)
BASE_DOMAIN=langwave.app     # one domain for all language sites, see Language sites (optional)
API_RATE_LIMIT=120           # open API requests a minute per client address; 0 = no limit
SENSES=True                  # set to False to show one translation line per language instead of meanings
READER=True                  # set to False to take away the /text page (default: on only on the test site)
TEXT_PDF=True                # set to False to take away uploading a PDF on the text pages (default: on only on the test site)
LESSON_PDF=True              # lessons and books as PDF (default: on only on the test site)
READING=True                 # set to False to take away the /reading section (it does not need READER)
TRANSLATOR=True              # set to False to take away the /translator page (default: on only on the test site)
PHONETICS_TRAINER=True       # set to False to take away /phonetics/trainer
TONGUE_TWISTERS=True         # set to False to take away /tongue-twisters (default: on only on the test site)
SPEECH_CHECK=True            # set to False to take away "What did the program hear" (default: on only on the test site)
TEACHERS=True                # set to False to take away /teachers (default: on only on the test site)
COURSE_C1=True               # set to False to take away the /c1 course pages (default: on only on the test site)
ASSISTANT=True               # set to False to take away the AI assistant, /assistant (default: on only on the test site)
LANGUAGE_SECTIONS=True       # set to False to leave only the Catalan site (default: on only on the test site)
DACCO=True                   # set to False to hide the DACCO entries and the words imported from it
APERTIUM_WORDS=True          # set to False to hide the words added from Apertium
TRANSCRIPTION=True           # set to False to show only pronunciations typed in by an editor
ADMIN_PANEL=True             # the admin panel at /admin/ (default: on only on the test site)
PRIVATE_FILES_DIR=           # the editors' private shelf (default: private-files next to the code's folder)
TEST_DATABASE_URI=           # optional, tests default to in-memory SQLite
```

**Editors.** `ADMIN_USERNAME` names the accounts that may edit the site
(lessons, the admin panel, switches), separated by commas; the first is the
owner. An editor's name is reserved in every letter case, so nobody else can
register or take it: a new editor registers first, then their name is added
(on Render: Environment; on the laptop: `/etc/langsite/env`).

**No admin panel on the main site.** `/admin/` (users with their email
addresses, words, grammar, the switches) is on only where `TEST_SITE=True`
or `ADMIN_PANEL=True`; on the main site it answers 404, like any address that
does not exist, because everything behind it rested on one password. The
editors' other pages there (new lessons, word editing, suggestions) stay. A
developer's machine sets `ADMIN_PANEL=True` (or `TEST_SITE=True`) to use it.

**How the panel looks.** The menu is at the side (on a phone, behind the button
at the top), in the groups named by `GROUPS` in `flaskblog/admin/routes.py`; a
new page gets its group and icon (Font Awesome 4) there. `/admin/`
(`flaskblog/admin/home_view.py`) shows what waits for an editor (suggested
material and translations, teachers' pages) and the number of records in every
table. Lists and forms are Flask-Admin's own templates with a few blocks
replaced (`templates/admin/panel_*.html`): on a phone a row becomes a card. The
look is `static/admin.css`, the little behaviour there is `static/admin.js`.
In a `PanelView` the first column names the record, or the one in
`name_column`. Accounts are not created in the panel, and their passwords and
keys are not shown there.

**The panel's languages.** The panel follows the language of the site; the
links at the foot of its menu (EN, UA, CA…) change it. Its strings are in the interface
catalogues like all others. Flask-Admin's own words ("List", "Save and Add
Another") and the names of the columns are matched to ours in
`flaskblog/admin/panel.py`: a new table's view extends `PanelView`, and its new
columns get a name in `LABELS`. The names in the panel's data files (places on
the map, books, topics of the shelf's textbooks) are written in Ukrainian and
translated into English and Catalan in `flaskblog/admin/names.tsv`; the other
languages show the English. A test reports a name without a line there. What
is in the database (words, posts, codes such as `noun`) is shown as it is.

**The private shelf** (`/admin/shelf/`, `flaskblog/admin/shelf_view.py`).
Textbooks and recordings under copyright never go into this public repository
or onto the main site. The editors upload their own copies (PDF, audio,
images, or a zip that is unpacked) to the shelf: it exists only where
`TEST_SITE=True`, only editors can open it or its files, and the files lie
outside the code in `PRIVATE_FILES_DIR` (on the laptop
`/srv/app/private-files`), so a deploy does not touch them. They are not
backed up. Uploads go in pieces and continue after a break; one that would
leave less than 20% of the disk free is refused.

A PDF on the shelf opens in a reader (`/admin/shelf/read/<book>`,
`flaskblog/admin/shelf_books.py`, `static/shelf-book.js`): the server draws
the pages as pictures (pypdfium2), one when it is asked for, and keeps them in
the hidden folder `.pages` of the shelf until the book is deleted. The reader
remembers the page, shows one page or two, turns them by keys and swipes,
keeps notes in the browser and opens "<Book> Corrigés.pdf" beside "<Book>.pdf".
For the books named in `shelf_books.json` it also has the topics,
our own lessons for each, the recordings of the page and the page of the
answers. That file holds page numbers and titles in our own words only; never
put anything copied from a book into it. Its lesson numbers are the places of
the lessons in the French grammar: a lesson added in the middle moves them
(`test_shelf_books.py` notices).

**The list of books** (`/admin/books/`, `flaskblog/admin/books_view.py`): the
books planned for /reading, from the owner's school reading lists, with the
language of the original and links to the texts found (originals are taken
before translations); only on the test site and only for editors. A book still under
copyright has a warning, worked out from the author's death and the year of
publication in `book_list.json` (70 years in most of Europe, 80 in Spain for
authors who died before 7 December 1987, 95 after publication in the United
States), so it goes by itself when the book becomes free. Russian literature
is not added.

**Beta parts.** The translator, the /text page, the C1/C2 course, the
tongue twisters, the AI assistant, the teachers and the sections of the other languages are still being tried out: without their
variable they are on only where `TEST_SITE=True` (the test site), so the
main site shows the Catalan site alone, with its reading section, in every
interface language. Setting the variable, or a switch below, opens them
there too.

**Switches without a deploy** (`/admin/features/`, `flaskblog/features.py`,
table `feature_flag`). The editor can switch each part named by the settings
above (`SHOW_FAQ`, `SEO`, `SENSES`, `READER`, `READING`, `TRANSLATOR`,
`PHONETICS_TRAINER`, `TONGUE_TWISTERS`, `SPEECH_CHECK`, `TEACHERS`, `COURSE_C1`, `ASSISTANT`, `DACCO`, `APERTIUM_WORDS`, `TRANSCRIPTION`,
`LANGUAGE_SECTIONS`)
on or off for everyone, or back to its setting. A switch is a row of the
table; without one the environment variable applies. Every place that shows a
part asks `features.enabled(key)` (`feature(key)` in templates), so a part
switched off leaves its pages (404), the menu and the sitemap together. Each
process reads the switches once every 30 seconds; when the table cannot be
read the settings apply, so a switch never takes the site down. The test
site and the main site have their own databases: a switch acts on the site
whose admin panel set it (the main site has none: its variables decide). The admin pages extend Flask-Admin's own base
(`templates/admin/master.html`) with the site's colours and its light or dark
theme (`static/admin.css`); forms keep their own CSRF tokens (no global
CSRFProtect: the conjugator, the translator and other pages post without one).

The application reads the database URL from `DATABASE_PUBLIC_URL`, falling
back to `DATABASE_URL` (the name Render, Heroku and Fly use). An old-style
`postgres://` URL is converted to `postgresql://` automatically
(see `flaskblog/config.py`).

**Local development needs no variables at all.** Without a database URL the
app uses `instance/learn_catalan.db` (SQLite) and a random secret key made
fresh on every start (so you are logged out after a restart),
and `wsgi.py` lets `flask` find the app without `FLASK_APP`:

```bash
flask db upgrade
flask vocabulary seed --update
flask grammar seed
python run.py
```

On a hosting platform (Render, Railway, Heroku, Fly) these fallbacks are
switched off, so a missing `DATABASE_URL` or `SECRET_KEY` stops the app
instead of silently using a throwaway database.

## Database

The application uses SQLAlchemy as the ORM with Alembic for migrations. Database schema is version-controlled in the `migrations/` directory.

To reset the database:
```bash
flask db downgrade base
flask db upgrade
```

## News

`/updates` («Новини» in the menu) is a feed of what changed on the site,
newest first. It starts on 28 December 2026, when the page appeared: the
history before that, back to the first commit of July 2024, stays in the files
but is shown to nobody (`FIRST_DAY`). Visitors see the important news; the
editors see every change, and «Те, що бачать відвідувачі»
(`?view=news`) shows them the visitors' feed. The code is in
`flaskblog/updates/`:

- `data/news.json`: the important news, a title and a sentence in all six
  interface languages. `path` is the page it opens; `feature` (a key of
  `flaskblog/features.py`) hides the news while that part is switched off,
  so the main site does not announce what only the test site has.
- `data/log.tsv`: every change, one line in Ukrainian: date, commit, text,
  separated by tabs. New lines go at the end with the commit left empty (a
  commit cannot name itself). Only the editors see it.
- A commit without a line of its own still reaches the editors: the site
  reads its git history and shows the commit's subject. A server without git
  or without the history shows only the two files.
- News posted in the admin panel (`Update`) is shown to everyone.

## Audiobooks

The reading works can be listened to like a podcast, also with the screen
locked (in the car, with headphones): `/reading/<work>/listen` for the
Catalan works and `/<section>/reading/<work>/listen` for the other
languages, linked from the work's page ("Listen to the audiobook") and from
every chapter or scene ("Listen"). The page (`templates/audiobook.html`,
`static/audiobook.js`) plays the parts one after another in one `<audio>`
element; real audio files keep playing with the screen locked, which the
browser's speech synthesis does not. The Media Session API gives the lock
screen, headphones and the car (Bluetooth, CarPlay, Android Auto) play and
pause, previous and next part, and seeking, with the title shown. Speed
(0.75-1.5×) and the place where the listener stopped are kept in the
browser and offered on the next visit; `?part=N` starts at a part.

The audio is made with [Piper](https://github.com/OHF-Voice/piper1-gpl), an
open speech synthesiser, by `scripts/make_audiobooks.py`: one MP3 per
chapter or scene (mono, 40 kbit/s, about 18 MB an hour), the title read
first, a pause after each paragraph, speakers' names before their lines in
the plays. Voices: Catalan `upc_ona` (CC BY-SA 3.0 ES), Ukrainian `tetiana`
(Apache 2.0), English `kristin` (public domain), Spanish `davefx` (CC0),
French `siwis` (CC BY 4.0), German `thorsten` (CC0).

`.github/workflows/audiobooks.yml` runs it on GitHub (one job per
language; the slow Ukrainian voice has two) when the texts or the script change
on `dev`, or on demand. Each part is published as soon as it is read
(`scripts/audiobook_publish.sh`) and the reading stops before GitHub's limit of
six hours, so what is made is kept and the next run goes on. GitHub takes 1,000
files in a release and a part has three: every language has its own,
`audiobooks-<lang>`, and one for each Azure voice, `audiobooks-azure-<lang>`;
the first two, `audiobooks` (full) and `audiobooks-azure`, keep what they have.
`scripts/audiobook_files.sh` downloads from all of them, the newer recording
winning. The workflows of a repository have 1,000 API requests an hour: the
downloads take none, and publishing waits for the next hour when few are left.
The job `r2` (`scripts/audiobook_r2.py`) copies the MP3s to Cloudflare R2, where
the site plays them from. 10 GB are free there, recorded words included, and
the account has no card: what would pass `--limit` (9,800 MB) is not copied, the
run says so in a warning, and the list leaves it out. The last job commits
`flaskblog/audiobooks.json`, the list of parts with their length
(`flaskblog/audiobooks.py`). Without that file the pages and links are not
shown. Parts already in a release are made again only when their text
has changed: each recording keeps a fingerprint of the text it read
(`"text"` in its `.mp3.json`); an older one without it is judged by the
places of its sentences in `audiobook_timings/`. LibriVox recordings are
never remade for a changed text.

**Text while listening.** Below the player the part's text is shown and
the word being read lights up; tapping a word plays from there, and the
text scrolls along ("Follow the text"). The script reads the text
sentence by sentence (as `flaskblog/audiobook_text.py` lays it out, the
same text the page shows; quotation marks are not read out) and keeps when
each sentence starts and ends; the workflow commits these timings to
`flaskblog/audiobook_timings/`, `/…/listen/<n>.json` gives them with the
text, and the words of a sentence share its time by their length. The
script's `VERSION` marks how a part was made: parts made by an older
version are made again on the next run.

**Read by people (LibriVox).** Works listed in `scripts/librivox.json`
use LibriVox recordings instead of Piper: volunteers' readings of public
domain books, themselves in the public domain (Public Domain Mark), so they
may be used freely, advertising included. Today: English *Martin Eden*
(read by Greg W.) and *Othello* (a dramatic reading by LibriVox
volunteers). `scripts/librivox_audiobooks.py` downloads each recording from
archive.org, writes down what is heard with faster-whisper (MIT, Whisper
models MIT) and matches it to the site's text with difflib: every word gets
its own start (in chapter 1 of *Martin Eden* 96% of the words were heard
exactly as written; the rest get times in between). LibriVox's spoken
notices before and after the text ("This is a LibriVox recording…",
"End of chapter…") are cut off, at the quietest moment next to the first
and last words. A play recorded act by act is cut into scenes where each
scene's text starts. The page credits the reader
and LibriVox. The workflow runs it in the job `librivox` (chapters in
shards, about 8 times faster than real time on a runner);
`make_audiobooks.py` leaves these works alone.

**Several voices (Azure).** `scripts/azure_audiobooks.py` reads the works
again with Azure neural voices (`scripts/azure_voices.json`: Polina,
Elvira, Denise, Katja, Joana, Jenny) as a second voice of each work:
files `<lang>-<slug>-azure-<NN>.mp3` with `"voice": "azure"`, listed under
`editions` in `flaskblog/audiobooks.json`; the recordings already there
stay. Azure gives the time of every word it says, so the highlighting is
exact (the words are matched as for LibriVox). The player shows a "Voice"
picker when a work has more than one: switching goes on with the sentence
being read and the choice is kept in the browser. **A book is heard in one
voice from beginning to end**: a voice is offered only when it has read
every part of the work; until then (a new chapter was added, or the monthly
characters ran out) the whole work plays in its own voice. Which voice a
new listener hears first is decided by the listeners: a part heard for a
minute counts as a listen of its voice (`POST /audio/listened`, table
`voice_listen`, counts only, once a session per part), and after
`MIN_LISTENS` (20) listens in a language its most listened voice becomes the
default there; until then it is Azure where a work has it. For now
`ALWAYS_FIRST = 'azure'` (flaskblog/audiobooks.py) overrides this: Azure
comes first in the picker and plays first wherever a work has it (a
listener's own choice in the picker is still kept); set it to None to let
the listens decide. Within each language the shortest works are read first
by Azure (a story collection before a novel), each to its end before the
next. A part whose text has changed is read again by the next monthly run;
until then its old Azure recording stays. The names shown
come from `scripts/azure_voices.json` ("Azure-Polina"). The
workflow's job `azure` runs with the secrets `AZURE_SPEECH_KEY` and
`AZURE_SPEECH_REGION` (none: it does nothing), shortest works first; the
free tier's 500,000 characters a month cover only part of the ~2 million,
so it stops when they are used up (nothing is charged on F0) and the
monthly run (2nd of each month) goes on. GitHub Pages, with its
1 GB, is used only without R2. A second Azure
voice, a man's (`second` in `azure_voices.json`, files `-azure2-`), is read by a
manual run with *voice* `azure2`.

**Voice clips.** `scripts/voice_clips.py` recorded what the 🔊 buttons say (the
words and examples of the dictionary and the lessons, then the sections'
dictionaries) with the same Azure voices, one MP3 a text, named after the text
(`name_of`). The workflow "Voice clips", run by hand, keeps them in packs in
the release `voice-clips`; what is there is not made again. Its job `r2`
(`scripts/voice_clips_upload.py`) copies each clip to Cloudflare R2, to
`clips/<lang>/<name>.mp3` next to `audio/`; to only copy, run it with "say"
off. `static/speak.js` makes the same name from the button's text and plays
that file; pressed again, a Catalan button answers in the other voice (`ca2`).
A text without a clip, one that does not load within 5 seconds, a dialogue and
what a visitor typed in the translator are read by the device's own voice. So a
new word works at once, and gets a clip when the workflow is run again (it
needs a working Azure key). The address comes from the audiobooks' manifest
(`audiobooks.clips_base`); when they play from GitHub there are no clips.

**Old devices.** If a browser cannot load the sound from where it is
published (an old Android tablet), the player switches to `/audio/<file>`,
which passes the part on through the site 1 MB per request (so the single
worker is never held for long), and remembers that in the browser.

**Cloudflare R2.** When the repository has the secrets `R2_ACCOUNT_ID`,
`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` and `R2_PUBLIC_URL`,
the workflow's job `r2` also copies the MP3s to that bucket (only new or
changed ones, as `audio/mpeg`) and the list of parts points there instead of
GitHub Pages: 10 GB free, downloads not charged, no 1 GB limit. Without the
secrets the job does nothing. The bucket's `r2.dev` address is rate-limited
by Cloudflare and meant for small traffic; with the site's own domain on
Cloudflare the bucket gets an address on it.

The release serves its files as downloads (`application/octet-stream`),
which Safari on iPhone and older Android browsers refuse to play. So the
workflow also publishes the MP3s on GitHub Pages
(`https://andriy-rudyi.github.io/learn-catalan/audio/`), which serves
`audio/mpeg`, and the list points there. This needs **Settings → Pages →
Source: GitHub Actions** once; without it that job fails and the list keeps
the release's address. A Pages site holds up to 1 GB: about 55 hours of
audio at 40 kbit/s.

## Header and older browsers

The header has two pickers: **Learning** (the language being learnt: every
site, sorted by the language's own name, so no language comes first) and
**I know** (the interface language). On phones they sit at the top of the
side menu. The side menu starts with the language being learnt and shows
that language's parts only; on the first page it lists the languages. While
the menu or a dialog is open, `html.page-locked` keeps the page under it still
(Bootstrap locks `<body>`, but here `<html>` scrolls).

Bootstrap 5.3.3 is served by the site itself (`flaskblog/static/vendor/`,
MIT licence), not from a CDN: an old Android tablet (Chrome 71) showed the
pages without it, most likely because it could not open the CDN. Browsers before Chrome 84
ignore `gap` in flex boxes; `layout.html` detects that and marks `<html>`
with `no-flex-gap`, and `static/flex-gap.css` (generated by
`python scripts/flex_gap_fallback.py` from main.css and modern.css; a test
fails while it is out of date) puts margins in place of the gaps.
Old Chromium builds for checking such a browser are at
`commondatastorage.googleapis.com/chromium-browser-snapshots` (Linux_x64/638601
is Chrome 74); they run with `--headless`. Give the parts of a flex `<button>`
their own width (before Chrome 83 the lines of the menu button were 0 wide),
and write a plain value before `min()` or `env()`.

## Backups

`.github/workflows/backup.yml` dumps the database every night (pg_dump,
PostgreSQL 18 client; only the `public` schema and the pg_trgm extension, not
Supabase's own schemas) and keeps the dump for 90 days as an artifact of the
run, encrypted with a passphrase (GPG, AES-256): it holds email addresses and
password hashes. It needs two repository secrets (Settings → Secrets and
variables → Actions): `BACKUP_DATABASE_URL` (the same address as Render's
`DATABASE_URL`) and `BACKUP_PASSPHRASE` (keep it safe: without it the
backups cannot be opened). Without them the run only warns. "Run workflow"
makes a backup at once. Each run decrypts the backup again and lists its
tables, and prints the first 8 characters of the passphrase's SHA-256: to
check the copy kept by hand, compute the same in PowerShell and compare:

```powershell
$p = Read-Host "Passphrase"; -join ([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($p)) | % { $_.ToString('x2') })[0..3]
```

To restore:

```bash
gpg --decrypt backup.dump.gpg > backup.dump
pg_restore --no-owner --dbname "$NEW_DATABASE_URL" backup.dump
```

pg_restore then reports `schema "public" already exists`: harmless, the
rest is restored.

### Moving the main site to another database

In December 2026 Neon's free plan ran out of compute hours (the pings kept
it awake; see `/healthz` in Deployment) and the main site stopped: Render's
log says `Your account or project has exceeded the quota`. To move it, for
example to Supabase (free: no limit on hours, 500 MB of data; the backup is
a few MB):

1. The owner creates the new database, in the same region as Render
   (Frankfurt). On Supabase take the **pooler** address (Connect → Session
   pooler, port 5432): the direct one is IPv6 only and Render cannot reach
   it. Add `?sslmode=require`.
2. Restore the newest backup into it. The simplest way is on GitHub:
   Settings → Secrets → Actions, add `RESTORE_DATABASE_URL` (the new
   address), then Actions → "Restore a backup" → Run workflow
   (`.github/workflows/restore.yml`). It takes the newest backup (or the
   run given), decrypts it with `BACKUP_PASSPHRASE`, refuses a database that
   already has tables, restores it with pg_restore 18 and lists every table
   with its rows and the migration the database is on; the data never
   leaves GitHub's runner. By hand instead: pg_restore must be version 18
   (`docker run --rm -v "$PWD:/b" postgres:18 pg_restore ...`); add
   `--no-privileges`. Supabase runs PostgreSQL 17: settings it does not know
   only print warnings. Then check: `flask db current` against the new
   address shows the newest migration, and the tables have rows.
3. Render → Environment: `DATABASE_URL` = the new address; GitHub →
   Settings → Secrets → Actions: `BACKUP_DATABASE_URL` = the same. The
   addresses hold the password: they go only there, never into chat or code.
4. Render → Manual Deploy (or the Release workflow, run by the owner, which
   also brings what waits on `dev`). The build runs the migrations.
5. cron-job.org pings `https://learn-catalan.onrender.com/healthz` (not a
   page); the next night's backup run must be green.

Neon keeps the old data until the project is deleted: once the quota
resets (at the start of the month) a fresh `pg_dump` from it is possible too.

## Telegram Mini App

The bot @langs_app opens the site inside Telegram: in @BotFather, the bot's
Mini App (or menu button) points at the site's address. Telegram's phone and
desktop apps open it in their own window; its web version shows it in a
frame, which the site allows only to `https://web.telegram.org` (CSP
`frame-ancestors`, `flaskblog/security.py`). Telegram adds `#tgWebAppData...`
to the first address; only then does the page load Telegram's script
(`telegram-web-app.js`, in `layout.html`), for Telegram's light or dark
colours (unless the visitor chose one), the full height and Telegram's Back
button; a flag in the tab's sessionStorage keeps it for the next pages. Other
visitors never load it. The first time, the page also switches to the
language of the visitor's Telegram (`user.language_code` in `#tgWebAppData`,
through `?lang=`, which the cookie then keeps), unless they chose a language
on the site (`data-lang-chosen` on `<html>`): Russian goes to Ukrainian, as
from the browser; Catalan, never picked automatically, to Spanish; any other
language the site lacks to English.

**The bot's profile.** Its name, descriptions ("What can this bot do?" and
the short "About") and the menu button (Langs, the site's address) are in
`deploy/telegram/langs_app.json`, one block per Telegram language code (""
is everyone else; Russian takes the Ukrainian texts, as the site does).
Actions → "Telegram bot profile" → Run workflow sends them
(`scripts/telegram_bot_profile.py`, `--dry-run` prints the calls); it needs the
repository secret `LANGS_BOT_TOKEN` (the token from @BotFather) and refuses a
token of any other bot. It also points the bot's webhook at
`/telegram/webhook` (`flaskblog/telegram.py`): a private message (/start or
anything else) gets a welcome in the sender's Telegram language, mapped as for
the Mini App, with a button that opens the site; the answer goes back in the
webhook's response, so the site holds no token. Release the site first, then
run the workflow. The avatar, `deploy/telegram/langs-avatar.png`, is
and the welcome picture, `deploy/telegram/langs-welcome.png` (640×360, no words to
translate), are set by hand in @BotFather: the Bot API cannot set them.

**Log in with Telegram** (`flaskblog/users/telegram_login.py`, `POST
/login/telegram`). On the login, register and account pages a button opens
Telegram's confirmation through the Telegram Login library
(`oauth.telegram.org/js/telegram-login.js`, OpenID Connect) and sends back
its ID token, a JWT checked against Telegram's published keys (JWKS), the
bot as its audience and a one-time nonce from the session. Inside the Mini
App the button sends Telegram's `initData` instead, checked with Telegram's
Ed25519 key for third parties and the bot's id; the layout also sends it once
on its own, logging in someone whose Telegram is already connected, without
making an account. The site holds no bot token or client secret: the bot's
id (`TELEGRAM_BOT_ID`, 9262856540 for @langs_app, empty to take the buttons
away) is all it needs. In @BotFather → the bot → Login Widget (OpenID
Connect), the site's addresses are Trusted Origins. An account made with
Telegram has no email (`tg<id>@telegram.invalid`, a reserved domain, until
its owner gives one) and an unknown random password; its name comes from the
Telegram username or name, never an editor's or a taken one; one Telegram
goes to one account (`user.telegram_id`). Telegram can be disconnected on the
account page once the account has an email. Requests come only from the
site's pages (`X-Requested-With: fetch`, which a cross-site form cannot set).

**Who logs in how.** Editors (`ADMIN_USERNAME`) log in only with their
password: Telegram and Google can neither log into nor be connected to an
editor's account, so a stolen Telegram or Google account never carries an
editor's rights. When someone connects, on the account page, a Telegram that
already belongs to another account, that account gives it up and is deleted
if it was made with Telegram and holds nothing (no email, no row of any table
pointing at it): the visitor has just proved both accounts theirs. Otherwise
the answer is that it belongs to another account. Usernames cannot contain
"@" (they are public).

**Terms of use** (`/terms`, `flaskblog/main/terms.py`, the same five
languages; linked from the footer, and agreed to by signing up or by a first
login with Google or Telegram, as the notes there say). The account from 14,
what is not allowed (bulk copying around the API or past its limit, automatic
accounts, abuse), that the site's own material is all rights reserved while
data from open sources keeps its licence, the licence people give for their
suggestions, translations and comments, the API, AI features on one's own key,
no guarantees, Spanish law. Keep them true to the code, and change `UPDATED`
with them.

**Privacy policy and deleting an account** (`/privacy`,
`flaskblog/main/privacy.py`, in Ukrainian, English, Spanish, French and
Catalan; linked from the footer, the sign-up form and the account page). It
says what the site keeps and why, who receives it (Render and Supabase in
Frankfurt, Cloudflare and GitHub for audio and the encrypted backups,
Google and Telegram for their logins, the AI provider of the person's own
key, the mailbox), the cookies, how long data is kept and the person's rights,
with the AEPD for complaints. Keep it true to the code, and change `UPDATED`
with it. The account page deletes the account once its username is typed
again (`flaskblog/users/accounts.py`): its words, notes, AI keys, posts and
comments go with it; rows that only name it (a suggested word, a
translation) stay without the name. An editor's account is not deleted this
way. The contact address is `CONTACT_EMAIL`; without `LEGAL_NAME` the policy
names the project's team, not a person.

**Email confirmation** (`flaskblog/users/email_confirm.py`,
`EMAIL_CONFIRMATION`, on by default once the site has a mailbox: `EMAIL_USER`,
`EMAIL_PASS`, `MAIL_SERVER`). A new account opens only after the link in a
letter to its address is opened (it works three days; the login page offers
the letter again, once a minute at most, with the same answer for any
address). The link confirms but logs nobody in. An address typed on the
account page waits in `user.email_pending` and replaces the old one only
when its link is opened. An address someone registered and never confirmed
(an account with nothing in it) is given up to whoever confirms it, so a
stranger cannot hold someone's address. Accounts made before this keep
logging in (`email_confirmed_at` 1970-01-01, `models.EMAIL_ACCEPTED`); a
password reset link and Google confirm the address too. Without a mailbox
the site cannot send any letter, the password reset included: a failed
letter is said on the page, not an error.

Render's free plan blocks the mail ports (25, 465, 587): there leave
`EMAIL_USER` unset or set `EMAIL_CONFIRMATION=False`, or nobody can open a new
account. A mail server that does not answer is given up after `MAIL_TIMEOUT`
seconds (`flaskblog/mailer.py`).

**Log in with Google** (`flaskblog/users/google_login.py`, `POST
/login/google`). Google's own Sign-In button (Google Identity Services,
`accounts.google.com/gsi/client`) gives the page an ID token; the site checks
it against Google's published keys, the OAuth client (`GOOGLE_CLIENT_ID`, of
the Google Cloud project "langsite"; empty takes the buttons away) as its
audience, the issuer, a one-time nonce and a verified email. It logs in the
account connected to that Google account (`user.google_id`), else makes a new
one with that email (its username from the first name only: usernames are
public). An account that already has the same email is not connected on its
own: registration does not prove an address, so someone could have
registered it first with a password of their own; its owner logs in with the
password (or "Forgot password") and connects Google on the account page. The
account page connects or disconnects Google; a Telegram account that connects
Google takes its address. In Google Cloud the site's two addresses are
"Authorized JavaScript origins"; no redirect URI and no client secret are
used. Inside Telegram's Mini App the Google button is not shown: Google does
not sign in from an app's built-in browser. Both logins share
`flaskblog/users/oidc.py` (the providers' keys, a free username).

## Languages Game

A second bot, @languages_game, is a Mini App of short language games
(`languages_game/`): the languages of the site to learn (Catalan, Spanish,
French, German, English and Ukrainian), the page in Ukrainian, English,
Spanish, French, Catalan or German (by the player's Telegram, as in the Mini App
above). It does not run on this site: its pages, its small server part and the
players' progress live on [Telegram
Serverless](https://core.telegram.org/bots/serverless), so it works whatever
happens to the site or the laptop.

The menu puts the **word of the day** first (five letters, six tries, the same
word for everyone, accents aside, a result to share as coloured squares). A
hint shows one letter at random, as often as one asks; a word that does not
exist is not counted as a try; and after the word of the day one may go on with
others, as many as one likes. Under it are the **articles** (el or la, le or
la, der, die or das, in Ukrainian мій, моя or моє; 60 seconds), in English the
**irregular verbs** instead (the past simple or the participle, 60 seconds),
and **Build the sentence** (five sentences, the first word given), all at the
level the player chooses. Any game counts for the days in a row. One may also
play in the language of the page itself: there are no translations then. After
any other game one can **challenge a friend**: the link
`t.me/languages_game?start=de-gender1-k3x9qa-17` holds the language, game,
level, the seed that puts the questions in the same order and the score to
beat, so nothing about a duel is stored (`tgcloud/lib/duel.js`). The look is
plain on purpose: neutral backgrounds, the system font, one accent colour, all
from the player's Telegram theme.

In a **group** (or any chat) one types `@languages_game`, or presses "Play in a
group" in the menu, and picks a game: the bot puts it into the chat with a
button, the same questions for everyone, and keeps the table of results in that
message for 30 days (`tgcloud/lib/round.js`, `handlers/inline_query.js`,
`endpoints/score.js`). The button opens the game in one tap once the bot has a
main Mini App (@BotFather); without it, it leads through the chat with the bot.
This is not the older Games platform of Telegram: a page opened from there
cannot tell our server who plays.

- `app/` is the page, plain JavaScript modules without a framework: `logic.js`
  has the rules, `languages.js` what differs between the languages to learn
  (keyboard, articles), `strings.js` every text (the names of games and
  languages are in `tgcloud/lib/names.js`, as the bot says them too), one file for each game;
  `quick.js` runs both games of 60 seconds.
- `tgcloud/` runs on Telegram: `handlers/message.js` answers /start,
  `endpoints/sync.js` keeps each player's progress, `tasks/profile.js` sets the
  bot's profile (texts in `lib/texts.js`). `lib/progress.js` says what progress
  is and how two copies of it (two phones) go together; the build copies it
  next to the page, which uses it too.
- `scripts/build_languages_game.py` makes `dist/`: the page and one file of
  words for each pair of languages. Everything goes through the site's Catalan
  dictionary: a Spanish or German word is kept with its Catalan entry, whose
  Ukrainian, English and French translations and examples it takes.
- `data/<language>/daily.tsv` is the order of the daily words: **add new ones
  at the end only**, or everyone's words change (German, the shortest, starts
  again after 251 days). `data/<language>/nouns.tsv` are the Spanish, French,
  German and Ukrainian nouns with their genders (Ukrainian ones with the
  stress), chosen once from the dictionaries of the language sections
  (Wiktionary) and looked through by hand; `data/ca/nouns_left_out.txt` lists
  the Catalan nouns not asked (both genders right, plurals).
- `data/guesses/<language>.txt` is what counts as a guess: every form of five
  letters without accents, from the site's own dictionaries and open spelling
  dictionaries (named with their licences in its first line, which the build
  hands on). A real word is missing: add a line.
- Catalan, French and English sentences are the dictionary's examples, chosen
  by rules that leave out words that could stand elsewhere. The dictionary has
  no Spanish or German examples: `data/sentences.tsv` has 130, written for the
  game, so a player whose page is in Spanish or German gets only these sentences. Now and
  then another order may still be right, so the game says that its example
  differs, not that the player is wrong.
- `data/en/verbs.tsv` has the irregular verbs with their translations and a
  plausible wrong form; the build adds the regular one (goed). Verbs with two
  right forms (learnt, learned) are left out, or a right answer would be wrong.
- `data/es/examples.tsv` has examples for the Spanish words of the day: the
  dictionary's Catalan ones in Spanish, so that their translations fit.
- `data/de/translations.tsv` has the German of the Catalan entries the games
  ask, for a page in German; an entry that is not there is told by its own
  words in the German `nouns.tsv` and `daily.tsv`.
- Ukrainian sentences are the dictionary's translations, chosen by hand
  (`data/uk/sentences.txt`), as Ukrainian words move about freely.
- Spanish words come from Apertium (GPL-2.0) and `data/spanish_extra.csv`; the
  menu credits the sources of the words it uses.

Try it on a computer: `cd languages_game && npm ci && npm run build`, then
`python3 -m http.server -d dist`; outside Telegram the progress stays in the
browser. `npm test` builds it and runs the tests of the rules and of the
server part.

**Publishing.** Once: in @BotFather → the bot → Serverless, turn it on, and put
CLI Access → Access token into the repository secret `LANGUAGES_GAME_TOKEN`.
Then Actions → "Languages Game" → Run workflow, after every change. It also
sets the avatar (`deploy/telegram/games-avatar.jpg`), the descriptions and the
menu button. Only the picture above the description
(`deploy/telegram/games-welcome.png`) and the Main Mini App (the "Open" button
of the profile, the address in `tgcloud/lib/address.js`) are set by hand in
@BotFather: the Bot API cannot. What is in the repository replaces changes made
in @BotFather's own editor.

## Security

`flaskblog/security.py`: HttpOnly, SameSite=Lax cookies (Secure on the
host or with `SECURE_COOKIES=True`); headers on every response
(X-Content-Type-Options, X-Frame-Options, Referrer-Policy,
Permissions-Policy with the microphone for the site only, a CSP limited to
framing, plugins and the base address, and HSTS over HTTPS); after
`LOGIN_MAX_FAILURES` (5) failed logins in `LOGIN_WINDOW` (900) seconds from
one address or for one email, logging in waits; the address to go to after
logging in must be on the site. `.github/dependabot.yml` proposes package
updates weekly.

## Deployment

The app needs Python 3.11 (pinned in `.python-version`), a PostgreSQL
database and these environment variables: `SECRET_KEY`,
`DATABASE_PUBLIC_URL` or `DATABASE_URL`, `DEBUG_MODE=False`, and optionally
`EMAIL_USER` / `EMAIL_PASS` for password reset mails.

After every deploy run the migrations and the idempotent seeds:

```bash
flask db upgrade
flask vocabulary seed --update
flask grammar seed
```

The `Procfile` starts the site with `gunicorn run:app` and declares the same
steps as a `release` command (Heroku runs it automatically).

Keep-alive pings (cron-job.org keeps Render's free server from sleeping)
go to `/healthz`: it answers `ok` before anything else and never opens the
database. Pinging a page every few minutes kept Neon's free database awake
day and night, and in December 2026 its free hours ran out and the main
site stopped.
The reading reminders do ask the database every two minutes while the site
is awake (`flaskblog/reminders/send.py`): fine on Supabase, which does not
count hours, but not on a plan like Neon's.

### Oracle Cloud (Always Free)

The site moves to a free Oracle Cloud server (Ampere A1: up to 4 cores and
24 GB of memory); the database stays on Neon for now, and Render keeps
running until the new server is checked.

1. Create the instance: Ubuntu 24.04 (aarch64), shape `VM.Standard.A1.Flex`
   (when Oracle has no Ampere capacity, the small Always Free AMD
   `VM.Standard.E2.1.Micro` with the x86 Ubuntu 24.04 image works too: the
   scripts add a 2 GB swap file and run one worker when memory is under
   3 GB),
   a public IP, an SSH key pair (keep the private key), and as
   "Initialization script":

   ```bash
   #!/bin/bash
   curl -fsSL https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev/deploy/oracle/setup.sh | bash
   ```

   `deploy/oracle/setup.sh` installs Caddy (HTTPS), uv with Python 3.11 and
   the repository under `/srv/app`, and opens ports 80 and 443 in the
   server's firewall.
2. In the instance's subnet security list, allow TCP 80 and 443 from
   anywhere (SSH is open by default).
3. Repository secrets: `ORACLE_HOST` (the public IP), `ORACLE_SSH_KEY`
   (the private key) and `ORACLE_APP_ENV` (the site's settings, one
   `KEY=value` per line, as on Render: `SECRET_KEY`, `DATABASE_URL`, ...).
   When Oracle has no room ("Out of capacity", common in Madrid), the
   workflow `.github/workflows/oracle-capacity.yml` catches it: each run
   keeps running `deploy/oracle/cloudshell-launch.sh for 50` (50 minutes)
   and then starts the next run itself (the hourly schedule is a backup);
   the script tries
   Ampere 2/12, Ampere 1/6 and the small AMD server in the network
   `langsite-vcn` (made with the VCN wizard), opens ports 80 and 443, and
   when a server is created starts the deploy. It needs an Oracle API key
   as secrets (`OCI_USER_OCID`, `OCI_TENANCY_OCID`, `OCI_FINGERPRINT`,
   `OCI_REGION`, `OCI_API_KEY`) and `ORACLE_SSH_KEY`, whose public half is
   put on the server; `ORACLE_HOST` is then looked up by itself. The same
   script runs by hand in Oracle's Cloud Shell (`bash launch.sh check`).
4. `.github/workflows/deploy-oracle.yml` then deploys after every push to
   `dev` (and after the Audiobooks workflow): it updates the repository on
   the server and runs `deploy/oracle/deploy.sh`, which installs the
   packages, runs the migrations and seeds as Render did, and restarts
   gunicorn (systemd service `langsite`, one worker per processor as memory allows, × 4 threads) behind
   Caddy. Until there is a domain the site answers at
   `https://<ip-with-dashes>.sslip.io`, a free name that points at the IP.

### Test copy and main site

Two branches: `dev` gets every change and is deployed to the test copy (the
laptop server, with its own database and a "test version" banner); `prod`
is what the main site (Render) deploys. Once a change has been checked on
the test copy, Actions → "Release to the main site" → Run workflow moves
`prod` forward to `dev` (fast-forward only) and lists what it brings;
Render deploys it within a few minutes. (`main` and `master` hold only the
repository's first commits and are not used.)

### An old laptop (VirtualBox)

While Oracle has no room, the site runs on an old laptop at home that
stays on: the laptop is the main server until the Oracle server is caught,
then the domain moves to Oracle and the laptop is switched off (Render stays
as the fallback all along). Tried for: Windows 7 64-bit, Pentium N3710, 4 GB of memory. The
database stays on Neon; the laptop only runs the site, in a virtual machine,
and a Cloudflare Tunnel brings the visitors to it, so no router port is
opened and the laptop's own files stay untouched.

1. In the BIOS, switch on Intel Virtualization Technology (VT-x) if it is off.
2. On Windows: VirtualBox 6.1 (the last version for Windows 7). A new
   machine named `langsite`: Linux, Ubuntu (64-bit), 2048 MB of memory, 2 processors, a
   25 GB disk on the drive with the most room, network NAT. Install
   Ubuntu Server 24.04 (64-bit) from its ISO, with OpenSSH.
3. In the virtual machine:

       curl -fsSL https://raw.githubusercontent.com/Andriy-Rudyi/learn-catalan/dev/deploy/laptop/setup.sh -o setup.sh
       sudo bash setup.sh

   `deploy/laptop/setup.sh` asks once for the settings (Render's
   Environment: `DATABASE_URL`, `SECRET_KEY`...; without `BASE_DOMAIN` while
   trying it, or every other address is sent to `catalan.langwave.app`),
   installs the site as on the Oracle server (`/srv/app`, systemd
   `langsite`, `deploy/oracle/deploy.sh` with host `-`: no Caddy) and prints
   a temporary address `https://….trycloudflare.com` (`langsite-url` prints
   it again; it changes at every restart). `sudo bash setup.sh <token>`
   uses a tunnel made in Cloudflare (Zero Trust → Networks → Tunnels, public
   hostname → `http://localhost:8000`) for a lasting address on a domain
   whose DNS is on Cloudflare.
4. `langsite-update.timer` looks at `dev` every 5 minutes and deploys a new
   commit (`deploy/laptop/update.sh`); nothing has to reach the laptop.
   The new version is prepared in `/srv/app/next` while the old one goes on
   working; the files in `/srv/app/site` change right before the restart,
   and stay as they are when the preparation fails. With less than 1.5 GB
   free it is prepared in `/srv/app/site` itself.
5. So that it comes back by itself: `deploy/laptop/windows-setup.bat`, run
   once as administrator, sets Windows never to sleep on mains power (and
   nothing on closing the lid) and starts the virtual machine without a
   window 30 seconds after logging in (a scheduled task, "langsite VM");
   in `netplwiz`, untick "Users must enter a user name and password" so
   that Windows logs in by itself after a restart.
6. To manage it from another computer without going to it: Tailscale (a
   free private network between your own devices) in the virtual machine,
   `curl -fsSL https://tailscale.com/install.sh | sh` and
   `sudo tailscale up --ssh`, and on the other computer; then
   `ssh andriy@langsite` from anywhere, with no password and no router
   port opened.

7. A lasting public address without a domain: `sudo tailscale funnel --bg
   8000` publishes the site at `https://langsite.<tailnet>.ts.net/` (the
   temporary trycloudflare one keeps working beside it).
8. Looking after it: `langsite-health` on the virtual machine shows its
   state on one screen (installed and updated by each deploy). A Claude Code
   session on the main computer can be its operator: copy
   `deploy/laptop/OPERATOR.md` into its folder as `CLAUDE.md` (rules: look
   freely, change nothing without the owner's yes). The laptop's Windows 7
   is reached the same way after `deploy/laptop/windows-ssh.bat`: an
   OpenSSH server on 127.0.0.1 only, key only, through the virtual machine
   (`ssh -J andriy@langsite langops@10.0.2.2`).

9. Its own database (the laptop is the test copy; Render is the main site):
   `deploy/laptop/local-db.sh`, run once with sudo, installs PostgreSQL 18
   (the version Neon runs) in the virtual machine, listening on localhost
   only, with small memory settings; keeps Neon's address as
   `PROD_DATABASE_URL` and points `DATABASE_URL` at the local database; sets
   `TEST_SITE=True` (a banner on every page, `X-Robots-Tag: noindex`) and
   copies the main database into it. `sudo langsite-db-refresh` copies it
   again whenever wanted (pg_dump through Neon's direct address, never the
   pooler; it refuses to write anywhere but a local database). With the
   database on the machine, a page takes about as long as on Render instead
   of a round trip to Neon for every query; deploy.sh then starts one worker
   fewer (the database takes ~350 MB of the 2 GB).

10. Alerts on Telegram: `deploy/laptop/watch.sh` (`langsite-watch`, every 5
    minutes) checks the site on the laptop, the main site on Render
    (`/healthz` every time, the home page, which needs the database, once
    an hour), the disk, the memory and failed services, and sends a message only when
    something goes wrong or right again. Once the other languages are on
    there, point the hourly check at `/grammar`: the first page then reads
    nothing from the database. It needs `TELEGRAM_BOT_TOKEN` (a bot
    made with @BotFather) and `TELEGRAM_CHAT_ID` in `/etc/langsite/env`;
    `sudo langsite-watch --test` sends a test message. The laptop cannot
    report its own death: each run also pings `HEARTBEAT_URL` (a check of
    healthchecks.io, free, whose Telegram integration alerts when the pings
    stop for more than 15 minutes).

The laptop's battery cannot be limited to 80% by software: these HP
models have no charge limit in their firmware, so nothing can switch it
on. Where the battery comes out, the server runs better without it (the
router goes down with the power anyway).

### Free: Render + Neon

Both have free plans with no time limit. The site sleeps after 15 minutes
without visitors and takes about a minute to wake up.

1. **Database**: sign up at [neon.tech](https://neon.tech), create a project
   (region: Frankfurt) and copy the connection string
   (`postgresql://…neon.tech/neondb?sslmode=require…`).
2. **Site**: sign up at [render.com](https://render.com) with GitHub, then
   *New → Blueprint* → choose this repository. Render reads `render.yaml`
   and asks only for `DATABASE_URL`: paste the Neon string.
3. Wait for the first build: it installs the packages, runs the migrations and
   loads the dictionary and the course. The site appears at
   `https://learn-catalan.onrender.com` (or similar).

Every merge into `dev` redeploys automatically.

### Railway

1. New Project → Deploy from GitHub repo → choose this repository, branch `dev`.
2. Add a PostgreSQL service; Railway exposes `DATABASE_PUBLIC_URL`
   (reference it from the web service's variables).
3. Set `SECRET_KEY`, `FLASK_APP=run.py`, `DEBUG_MODE=False`.
4. Settings → Deploy → *Pre-deploy command*:
   `flask db upgrade && flask vocabulary seed --update && flask vocabulary dacco-import && flask vocabulary apertium-words && flask vocabulary extra-words && flask vocabulary apertium-import && flask vocabulary pivot-import && flask grammar seed`.
5. Settings → Networking → *Generate domain* (or attach your own domain).

### Render

1. New → PostgreSQL (copy the *Internal Database URL*).
2. New → Web Service from the repository; build command
   `pip install -r requirements.txt`, start command `gunicorn run:app`.
3. Environment: `DATABASE_URL`, `SECRET_KEY`, `FLASK_APP=run.py`,
   `DEBUG_MODE=False`, `PYTHON_VERSION=3.11.9`.
4. Pre-deploy command (paid plans) or a one-off shell:
   `flask db upgrade && flask vocabulary seed --update && flask vocabulary dacco-import && flask vocabulary apertium-words && flask vocabulary extra-words && flask vocabulary apertium-import && flask vocabulary pivot-import && flask grammar seed`.

### Heroku / Fly.io

```bash
heroku create your-app-name
heroku addons:create heroku-postgresql
heroku config:set SECRET_KEY=... FLASK_APP=run.py DEBUG_MODE=False
git push heroku dev:main          # the release step runs migrations and seeds
```

Fly.io works the same way with `fly launch` (it detects the Procfile) and
`fly postgres create`.

## Development Workflow

### VS Code

Workspace configuration is included in `.vscode/`. Recommended extensions:
- Python
- Flask Snippets
- SQLAlchemy

### Code Style

Follow PEP 8 standards. Consider using:
- `black` for code formatting
- `flake8` for linting
- `mypy` for type checking

## Contributing

1. Create a feature branch: `git checkout -b feature/description`
2. Make your changes and commit: `git commit -m 'Add feature'`
3. Push to the branch: `git push origin feature/description`
4. Open a pull request

Ideas for what to build next, with what similar services do, are in
`docs/ideas/` (in Ukrainian): `reverso-preply.md` compares Reverso Context
and Preply with this site and suggests an order.

## Troubleshooting

**ImportError when running the app:**
```bash
# Ensure virtual environment is activated
source venv/bin/activate
pip install -r requirements.txt
```

**Database migration errors:**
```bash
# Check migration history
flask db current
flask db history

# Rollback if needed
flask db downgrade -1
```

**Port already in use:**
```bash
# Change the port in run.py or use
python run.py --port 5001
```

## License

All rights reserved: the code and the content made for the project may not be
copied or reused without permission (see [LICENSE](LICENSE)). Material from
other sources keeps its own licence, listed below; versions published before
11 December 2026 were under the MIT licence.

### Data sources and licences

Most of the content was written for this project: the dictionary
(`words.csv`, the translations), the grammar units, the pronunciation lessons
and the FAQ. The French dictionary translations are a machine translation
made with an AI model and are marked `reviewed=0` until a translator checks
them. Third-party material:

| Data | Source | Licence | What it asks for |
| --- | --- | --- | --- |
| Regional labels (`vocabulary/data/varieties.json`, entries with source `wiktionary-en` / `wiktionary-ca`) | Wiktionary, English and Catalan editions, via `flask vocabulary check-dialects` | CC BY-SA 4.0 | Credit Wiktionary; the labels stay under CC BY-SA |
| Which words and verbs are included | Chosen by frequency with FrequencyWords (Hermit Dave), from OpenSubtitles 2018 (OPUS); the list itself is not in the project | CC BY-SA 4.0 | Nothing is copied; credited as a courtesy |
| Synonyms on `/text` (`reader/data/thesaurus.txt`) | sinonims-cat thesaurus by Jaume Ortolà Font and contributors, Softcatalà, in the compact form made by ReeeWriter | CC BY 4.0 | Credit Softcatalà (done on the page, `/developers` and the API index); commercial use allowed |
| Plural exceptions (`reader/data/plural_exceptions.json`) | 154 pairs found against Softcatalà's catalan-dict-tools, via ReeeWriter | LGPL-2.1 | Keep the file under LGPL; not for a book sold under other terms |
| Plural rule and singular candidates (`reader/morphology.py`) | Ported from ReeeWriter (neuronids) | MIT | Copyright notice kept in the file |
| Catalan-English and English-Catalan dictionary data (`vocabulary/data/sources/dacco/`) | DACCO, Diccionari Obert Català de Codi Obert ([cpina/dacco](https://github.com/cpina/dacco), catalandictionary.org), converted with `flask vocabulary dacco-convert` | LGPL-2.1 (repository); CC BY-SA 2.5 (PDF edition) | Credit DACCO and its editors; what is made from it stays under the same terms. Not in the dictionary yet |
| Spanish translations of dictionary words (`vocabulary/data/sources/apertium/ca-es.jsonl`) | Apertium spa-cat bilingual dictionary ([apertium/apertium-spa-cat](https://github.com/apertium/apertium-spa-cat)), converted with `flask vocabulary apertium-convert` | GPL-2.0 | Credit Apertium; the pairs and the Spanish translations made from them stay under the GPL |
| Ukrainian-English and Ukrainian-Spanish dictionaries (`vocabulary/data/sources/wiktionary/`), and the Ukrainian drafts and `data/derived/uk-ca.jsonl` derived with them | Wiktionary, English and Spanish editions, as extracted by wiktextract ([kaikki.org](https://kaikki.org)), converted with `flask vocabulary wiktionary-convert` | CC BY-SA 4.0 | Credit Wiktionary; the files and what is derived from them stay under CC BY-SA |
| Verb conjugations | The verbecc library (LGPL-3.0); its Catalan data comes from Verbiste (Pierre Sarrazin) and catverbs (Neil Roberts) | GPL-2.0-or-later | `conjugation/data/ca-corrections.xml` changes that data, so it is under GPL-2.0-or-later too (see its header). A bulk export of conjugations would have to be GPL as well |
| The editor of "My notes" (`static/vendor/jodit-4.22.3/`) | [Jodit](https://github.com/xdan/jodit) 4.22.3 | MIT | Unchanged, with its licence next to it |
| Neural models of `/translator` (`translator/models.py`; not in the project, the browser downloads them) and their engine (`static/vendor/bergamot-0.4.9/`) | Firefox translation models by Mozilla ([mozilla/translations](https://github.com/mozilla/translations)); [Bergamot translator](https://github.com/browsermt/bergamot-translator) 0.4.9 | MPL-2.0 | The engine's files stay under the MPL, with its licence and a link to the source next to them |
| Speech recognition of the learner's recording (`phonetics/speech.py`; the models are not in the project, the browser downloads them) and its engine (`static/vendor/tinyasr-10/`) | [TinyASR](https://github.com/dkaraush/tinyasr) by Telegram, trained mainly on YODAS (ESPnet, CC BY 3.0); [Silero VAD](https://github.com/snakers4/silero-vad) | Apache-2.0; MIT (Silero VAD) | Keep the licence next to the engine |
| Outlines of the admin panel's language map (`static/language-map.json`) | [Natural Earth](https://www.naturalearthdata.com), simplified by `scripts/make_language_map.py`; Crimea drawn as Ukraine | Public domain | Nothing; credited as a courtesy |
| Icons in the pictures of lessons (`langsites/data/icons.json`) | [Tabler Icons](https://tabler.io/icons) (Paweł Kuna); a few from [Lucide](https://lucide.dev) | MIT; ISC | Keep the copyright notices |
| Bootstrap, Bootstrap Icons (the search icon in the CSS) | CDN / inlined | MIT | — |

The same list is on `/developers` and in the API index (`/api/v1/`,
`sources`). No licence has been declared for the dictionary itself yet;
nothing in it stands in the way of an open one such as CC BY-SA 4.0.

## Author

[Andriy Rudyi](https://github.com/Andriy-Rudyi)

## Support

For issues, questions, or suggestions, open an issue on GitHub.

---

Last updated: October 2026
