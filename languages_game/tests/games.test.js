// The rules of the games and the player's progress. Run: npm test (builds first).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import {
  FIRST_DAY, dailyIndex, isOver, judge, mixed, plain, splitSentence, squares,
} from '../dist/logic.js';
import { STRINGS } from '../dist/strings.js';
import { clean, dayNumber, merge, streak } from '../tgcloud/lib/progress.js';
import { CODES, TEXTS, textsFor } from '../tgcloud/lib/texts.js';

const read = (name) => JSON.parse(readFileSync(new URL(`../dist/data/${name}.json`, import.meta.url)));
const words = read('words');

test('accents do not count and ç is a letter of its own', () => {
  assert.equal(plain('Àngel'), 'angel');
  assert.equal(plain('LLIÇÓ'), 'lliço');
  assert.equal(plain('mòbil'), 'mobil');
});

test('letters are marked, and repeated ones only as often as the word has them', () => {
  assert.deepEqual(judge('angel', 'àngel'), Array(5).fill('right'));
  assert.deepEqual(judge('llull', 'pelar'), ['none', 'none', 'none', 'none', 'none'].with(0, 'near'));
  assert.deepEqual(judge('casar', 'cosir'), ['right', 'none', 'right', 'none', 'right']);
  assert.deepEqual(judge('arrel', 'marro'), ['near', 'near', 'right', 'none', 'none']);
});

test('the game ends with the word or after six tries', () => {
  assert.equal(isOver(['angel'], 'àngel'), true);
  assert.equal(isOver(Array(5).fill('casar'), 'àngel'), false);
  assert.equal(isOver(Array(6).fill('casar'), 'àngel'), true);
  assert.equal(squares(['casar', 'cosir'], 'cosir'), '🟩⬜🟩⬜🟩\n🟩🟩🟩🟩🟩');
});

test('every daily word can be typed, and each day has the next one', () => {
  for (const [word] of words.daily) assert.match(plain(word), /^[a-zç]{5}$/, word);
  assert.equal(new Set(words.daily.map(([word]) => plain(word))).size, words.daily.length);
  assert.equal(dayNumber(new Date(2026, 11, 23, 0, 5)), FIRST_DAY);
  assert.equal(dayNumber(new Date(2026, 11, 23, 23, 55)), FIRST_DAY);
  assert.equal(dailyIndex(FIRST_DAY, 324), 0);
  assert.equal(dailyIndex(FIRST_DAY + 325, 324), 1);
  assert.equal(dailyIndex(FIRST_DAY - 1, 324), 323);
});

test('every sentence comes apart and together again, and is never given in order', () => {
  for (const [text] of words.sentences) {
    const { first, rest, end } = splitSentence(text);
    assert.equal(`${[first, ...rest].join(' ')}${end}`, text);
    const tiles = mixed(rest);
    assert.deepEqual([...tiles].sort(), [...rest].sort());
    if (new Set(rest).size > 1) assert.notDeepEqual(tiles, rest, text);
  }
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
    settings: { lang: 'uk', level: 1, at: 100 }, days: [1, 2], best: { gender1: 20 },
    daily: { day: 2, guesses: ['casar', 'cosir'], hint: false },
  };
  const tablet = {
    settings: { lang: 'fr', level: 2, at: 200 }, days: [2, 3], best: { gender1: 12, order2: 4 },
    daily: { day: 2, guesses: ['casar'], hint: true },
  };
  const both = merge(phone, tablet);
  assert.deepEqual(both, {
    settings: { lang: 'fr', level: 2, at: 200 }, days: [1, 2, 3], best: { gender1: 20, order2: 4 },
    daily: { day: 2, guesses: ['casar', 'cosir'], hint: true },
  });
  assert.deepEqual(merge(tablet, phone), both);
  assert.deepEqual(merge(both, null), both);
  assert.equal(merge({ daily: { day: 3, guesses: [] } }, phone).daily.day, 3);
});

test('what is not progress is thrown away', () => {
  const empty = { settings: { lang: null, level: null, at: 0 }, days: [], best: {}, daily: null };
  for (const raw of [null, undefined, 'x', 7, [], { days: 'x', best: 7, daily: 1, settings: 1 }]) {
    assert.deepEqual(clean(raw), empty);
  }
  const odd = clean({
    settings: { lang: 'xx', level: 9, at: -1 }, days: [5, -1, 2.5, '3', 99, 5],
    best: { gender1: 1e9, order1: 3, x: 1 }, daily: { day: 5, guesses: ['<b>', 'casar', 7] },
  }, 50);
  assert.deepEqual(odd, {
    ...empty, days: [5], best: { order1: 3 }, daily: { day: 5, guesses: ['casar'], hint: false },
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
  assert.equal(textsFor('ca'), TEXTS.es);
  assert.equal(textsFor('pt-br'), TEXTS['']);
  assert.equal(textsFor(undefined), TEXTS['']);
  assert.deepEqual(CODES, ['', 'uk', 'es', 'fr', 'ru', 'ca']);
});
