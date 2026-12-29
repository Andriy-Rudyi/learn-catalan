// The rules of the games and the player's progress. Run: npm test (builds first).
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import {
  FIRST_DAY, dailyIndex, isOver, judge, mixed, plain, splitSentence, squares, verbQuestions, isKnown, nextHint, seeded,
} from '../dist/logic.js';
import { LEARNED } from '../dist/languages.js';
import { LEARNED_NAMES, gameTitle, pageLanguage } from '../dist/names.js';
import { STRINGS } from '../dist/strings.js';
import { newSeed, readDuel, writeDuel } from '../dist/duel_link.js';
import { LEARNED as KEPT, clean, dayNumber, merge, streak } from '../tgcloud/lib/progress.js';
import { CODES, TEXTS, textsFor } from '../tgcloud/lib/texts.js';

const folder = new URL('../dist/data/', import.meta.url);
// { 'de-uk': { daily, nouns, sentences, credit } }
const data = Object.fromEntries(readdirSync(folder).map((name) =>
  [name.replace('.json', ''), JSON.parse(readFileSync(new URL(name, folder)))]));
const known = (code) => JSON.parse(readFileSync(new URL(`../words/${code}.json`, folder))).words;
const rows = (code) => LEARNED[code].rows;

test('accents do not count, but a letter with a key of its own does', () => {
  assert.equal(plain('Àngel', rows('ca')), 'angel');
  assert.equal(plain('LLIÇÓ', rows('ca')), 'lliço');
  assert.equal(plain('Sueño', rows('es')), 'sueño');
  assert.equal(plain('leçon', rows('fr')), 'lecon');
  assert.equal(plain('Küche', rows('de')), 'küche');
  assert.equal(plain('Ku\u0308che', rows('de')), 'küche');
  assert.equal(plain('Їжак', rows('uk')), 'їжак');
  assert.equal(plain('чай', rows('uk')), 'чай');
});

test('the page and the server know the same languages', () => {
  assert.deepEqual(Object.keys(LEARNED), KEPT);
  assert.deepEqual(Object.keys(LEARNED_NAMES), Object.keys(STRINGS));
  for (const names of Object.values(LEARNED_NAMES)) assert.deepEqual(Object.keys(names), KEPT);
  for (const code of KEPT) {
    for (const lang of Object.keys(STRINGS)) assert.ok(`${code}-${lang}` in data);
  }
});

test('letters are marked, and repeated ones only as often as the word has them', () => {
  assert.deepEqual(judge('angel', 'angel'), Array(5).fill('right'));
  assert.deepEqual(judge('llull', 'pelar'), ['none', 'none', 'none', 'none', 'none'].with(0, 'near'));
  assert.deepEqual(judge('casar', 'cosir'), ['right', 'none', 'right', 'none', 'right']);
  assert.deepEqual(judge('arrel', 'marro'), ['near', 'near', 'right', 'none', 'none']);
});

test('the game ends with the word or after six tries', () => {
  assert.equal(isOver(['angel'], 'angel'), true);
  assert.equal(isOver(Array(5).fill('casar'), 'angel'), false);
  assert.equal(isOver(Array(6).fill('casar'), 'angel'), true);
  assert.equal(squares(['casar', 'cosir'], 'cosir'), '🟩⬜🟩⬜🟩\n🟩🟩🟩🟩🟩');
});

test('every daily word can be typed, and each day has the next one', () => {
  for (const [pair, { daily }] of Object.entries(data)) {
    const code = pair.slice(0, 2);
    const answers = daily.map(([word]) => plain(word, rows(code)));
    for (const answer of answers) {
      assert.equal(answer.length, 5, answer);
      assert.ok([...answer].every((letter) => rows(code).join('').includes(letter)), answer);
      // The server keeps it as it was typed.
      const saved = { [code]: { day: 1, guesses: [answer], hints: [] } };
      assert.deepEqual(clean({ daily: saved }).daily, saved);
    }
    assert.equal(new Set(answers).size, daily.length, pair);
  }
  assert.equal(dayNumber(new Date(2026, 11, 23, 0, 5)), FIRST_DAY);
  assert.equal(dayNumber(new Date(2026, 11, 23, 23, 55)), FIRST_DAY);
  assert.equal(dailyIndex(FIRST_DAY, 324), 0);
  assert.equal(dailyIndex(FIRST_DAY + 325, 324), 1);
  assert.equal(dailyIndex(FIRST_DAY - 1, 324), 323);
});

test('every noun has one of the articles of its language', () => {
  for (const [pair, { nouns }] of Object.entries(data)) {
    const kinds = Object.keys(LEARNED[pair.slice(0, 2)].articles || {});
    assert.deepEqual(new Set(nouns.map(([_word, kind]) => kind)), new Set(kinds), pair);
  }
});

test('games are called by their name in every language', () => {
  assert.equal(gameTitle('uk', 'de', 'gender'), 'Der, die чи das?');
  assert.equal(gameTitle('es', 'ca', 'gender'), '¿El o la?');
  for (const language of Object.keys(STRINGS)) assert.ok(gameTitle(language, 'en', 'verbs') && gameTitle(language, 'uk', 'order'));
  assert.deepEqual(['ru', 'ca-ES', 'de-AT', 'pl', undefined].map(pageLanguage), ['uk', 'ca', 'de', 'en', 'en']);
});

test('a duel goes to a friend in a link', () => {
  const duel = { code: 'de', game: 'gender', level: 2, seed: newSeed(), score: 17 };
  const link = writeDuel(duel);
  assert.match(link, /^[\w-]{1,64}$/); // what Telegram takes after ?start=
  assert.deepEqual(readDuel(link), { code: 'de', game: 'gender', level: 2, seed: duel.seed, rival: 17, group: null });
  const group = writeDuel({ ...duel, score: undefined });
  assert.deepEqual(readDuel(group), { code: 'de', game: 'gender', level: 2, seed: duel.seed, rival: null, group });
  for (const wrong of [null, '', 'hello', 'en-gender1-abcdef-1', 'es-verbs1-abcdef-1', 'de-gender4-abcdef-1',
    'de-gender1-abcdef-1<b>', 'xx-order1-abcdef-1', 'de-gender1-abc-1']) assert.equal(readDuel(wrong), null, wrong);
});

test('the same seed asks the same questions, on pages with fewer words too', () => {
  const words = (pair, seed) => seeded(data[pair].nouns, seed, ([word]) => word).map(([word]) => word);
  const mine = words('ca-uk', 'abc123');
  assert.deepEqual(words('ca-uk', 'abc123'), mine);
  assert.notDeepEqual(words('ca-uk', 'abc124').slice(0, 10), mine.slice(0, 10));
  const fewer = words('ca-es', 'abc123');
  assert.deepEqual(fewer, mine.filter((word) => fewer.includes(word)));
});

test('only a word that exists counts as a guess', () => {
  const small = { ab: 'acsans' };
  assert.deepEqual(['abacs', 'abans', 'abcsa', 'abxxx', 'zzzzz'].map((word) => isKnown(small, word)), [true, true, false, false, false]);
  const real = { ca: ['clons', 'taula', 'canço'], es: ['mesas', 'niños'], fr: ['aimer', 'ecole'], de: ['küche', 'login'],
    en: ['books', 'asked'], uk: ['сорти', 'гриби', 'земля'] };
  for (const [code, list] of Object.entries(real)) {
    const words = known(code);
    for (const word of list) assert.ok(isKnown(words, word), `${code}: ${word}`);
    for (const word of ['aaaaa', 'qwert', 'ааааа', 'йцуке']) assert.ok(!isKnown(words, word), `${code}: ${word}`);
    for (const [answer] of data[`${code}-uk`].daily) assert.ok(isKnown(words, plain(answer, rows(code))), `${code}: ${answer}`);
  }
});

test('a hint shows one more letter, never one that is already known', () => {
  const hints = [];
  for (let i = 0; i < 4; i += 1) hints.push(nextHint('casar', ['cosir'], hints));
  assert.deepEqual(hints.slice(0, 2).sort(), [1, 3]);
  assert.deepEqual(hints.slice(2), [undefined, undefined]);
  const places = new Set(Array.from({ length: 200 }, () => nextHint('casar', [], [])));
  assert.equal(places.size, 5);
});

test('every question about a verb has three forms, one of them right', () => {
  const [past, participle] = verbQuestions(['go', 'went', 'gone', ['goed'], 1, 'іти']);
  assert.deepEqual([past.right, past.choices, past.answer], ['went', ['went', 'gone', 'goed'], 'go – went – gone']);
  assert.deepEqual([participle.right, participle.choices], ['gone', ['gone', 'went', 'goed']]);
  for (const { verbs } of Object.values(data)) {
    for (const verb of verbs || []) {
      for (const { choices, right } of verbQuestions(verb)) {
        assert.equal(choices.length, 3, verb[0]);
        assert.ok(choices.includes(right));
      }
    }
  }
});

test('every sentence comes apart and together again, and is never given in order', () => {
  for (const [text] of Object.values(data).flatMap(({ sentences }) => sentences)) {
    const { first, rest, end } = splitSentence(text);
    assert.equal(`${[first, ...rest].join(' ')}${end}`, text);
    const tiles = mixed(rest);
    assert.deepEqual([...tiles].sort(), [...rest].sort());
    assert.ok(rest.every(Boolean), text);
    if (new Set(rest).size > 1) assert.notDeepEqual(tiles, rest, text);
  }
  assert.equal(splitSentence('Où est le chat\u00a0?').end, '\u00a0?');
});

test('days in a row', () => {
  assert.equal(streak([], 10), 0);
  assert.equal(streak([8, 9, 10], 10), 3);
  assert.equal(streak([8, 9], 10), 2, 'today is not over yet');
  assert.equal(streak([7, 8], 10), 0);
  assert.equal(streak([1, 2, 4, 5], 5), 2);
});

test('two copies of the progress go together without losing anything', () => {
  const phone = {
    settings: { lang: 'uk', learn: 'ca', level: 1, at: 100 }, days: [1, 2], best: { 'ca-gender1': 20 },
    daily: { ca: { day: 2, guesses: ['casar', 'cosir'], hints: [3] } }, more: { ca: { n: 4, guesses: ['casar'], hints: [] } },
  };
  const tablet = {
    settings: { lang: 'fr', learn: 'de', level: 2, at: 200 }, days: [2, 3], best: { 'ca-gender1': 12, 'de-order2': 4 },
    daily: { ca: { day: 2, guesses: ['casar'], hints: [0, 3] }, de: { day: 1, guesses: ['küche'], hints: [] } },
    more: { ca: { n: 3, guesses: ['casar', 'cosir'], hints: [1] }, de: { n: 0, guesses: [], hints: [2] } },
  };
  const both = merge(phone, tablet);
  assert.deepEqual(both, {
    settings: { lang: 'fr', learn: 'de', level: 2, at: 200 }, days: [1, 2, 3], best: { 'ca-gender1': 20, 'de-order2': 4 },
    daily: { ca: { day: 2, guesses: ['casar', 'cosir'], hints: [0, 3] }, de: { day: 1, guesses: ['küche'], hints: [] } },
    more: { ca: { n: 4, guesses: ['casar'], hints: [] }, de: { n: 0, guesses: [], hints: [2] } },
  });
  assert.deepEqual(merge(tablet, phone), both);
  assert.deepEqual(merge(both, null), both);
  assert.equal(merge({ daily: { ca: { day: 3, guesses: [] } } }, phone).daily.ca.day, 3);
});

test('what is not progress is thrown away', () => {
  const empty = { settings: { lang: null, learn: null, level: null, at: 0 }, days: [], best: {}, daily: {}, more: {} };
  for (const raw of [null, undefined, 'x', 7, [], { days: 'x', best: 7, daily: 1, more: 'x', settings: 1 }]) {
    assert.deepEqual(clean(raw), empty);
  }
  const odd = clean({
    settings: { lang: 'xx', learn: 'xx', level: 9, at: -1 }, days: [5, -1, 2.5, '3', 99, 5],
    best: { 'ca-gender1': 1e9, 'es-order1': 3, x: 1 },
    daily: { ca: { day: 5, guesses: ['<b>', 'casar', 7], hints: [4, 9, 'x', 4, 1] }, es: { day: 51 }, xx: { day: 5 } },
    more: { ca: { n: -1 }, es: { n: 2, hint: true } },
  }, 50);
  assert.deepEqual(odd, {
    ...empty, days: [5], best: { 'es-order1': 3 }, daily: { ca: { day: 5, guesses: ['casar'], hints: [1, 4] } },
    more: { es: { n: 2, guesses: [], hints: [] } },
  });
});

test('every language has every text', () => {
  const shape = (texts) => Object.entries(texts).map(([key, text]) =>
    key + (typeof text === 'string' ? [...text.matchAll(/\{\w+\}/g)].sort() : ''));
  for (const [code, texts] of Object.entries(STRINGS)) {
    assert.deepEqual(shape(texts), shape(STRINGS.uk), code);
    if (code !== 'uk') assert.doesNotMatch(JSON.stringify(texts), /[а-яіїєґ]/i, code);
    for (const n of [0, 1, 2, 5, 21, 1.5]) {
      const rule = new Intl.PluralRules(code).select(n);
      assert.ok(texts.streak[rule] || texts.streak.other, `${code} ${n}`);
    }
  }
});

test('the bot has its texts within Telegram’s limits', () => {
  for (const [code, texts] of Object.entries(TEXTS)) {
    assert.ok(texts.about.length <= 120, `${code}: ${texts.about.length}`);
    assert.ok(texts.description.length <= 512, code);
  }
  assert.equal(textsFor('ru'), TEXTS.uk);
  assert.match(textsFor('ca').about, /castellà/);
  assert.equal(textsFor('pt-br'), TEXTS['']);
  assert.equal(textsFor(undefined), TEXTS['']);
  assert.deepEqual(CODES, ['', 'uk', 'es', 'fr', 'ca', 'de', 'ru']);
});
