// A player's progress: one JSON object, kept in the page (localStorage) and on
// the server (kv), so that it follows the player to another phone.
//
//   settings: { lang, learn, level, at }      what the player chose, and when (ms)
//   days:     [20810, 20811]                  the days played, as day numbers
//   best:     { "de-gender1": 24 }            best result of a game at a level
//   daily:    { de: { day, guesses, hints } } the word of the day, as far as it got:
//                                             `hints` are the places of the letters shown
//   more:     { de: { n, guesses, hints } }   the same for the n-th word after it
//
// `lang` is the language of the page, `learn` the one the player learns. Both
// sides change it on their own, so merge() never loses anything: days add up,
// the better result stays, and so does the longer game of the later word.
// The build copies this file next to the page (scripts/build_languages_game.py).

const LANGS = ['uk', 'en', 'es', 'fr', 'ca', 'de'];
export const LEARNED = ['ca', 'es', 'fr', 'de', 'en', 'uk'];
const LEVELS = [1, 2, 3];
const BEST = /^(ca|es|fr|de|en|uk)-(gender|verbs|order)[123]$/;
const MAX_DAYS = 1000;
const MAX_GUESSES = 6;

// The number of a calendar day, the same all over the world for the same date.
export function dayNumber(date) {
  return Math.round(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400000);
}

const isCount = (value, max) => Number.isInteger(value) && value >= 0 && value <= max;

function cleanGame({ guesses, hints }) {
  return {
    guesses: (Array.isArray(guesses) ? guesses : [])
      .filter((guess) => typeof guess === 'string' && /^[a-zçñäöüа-яєії]{5}$/.test(guess))
      .slice(0, MAX_GUESSES),
    hints: [0, 1, 2, 3, 4].filter((place) => Array.isArray(hints) && hints.includes(place)),
  };
}

// Only what the games themselves write: this comes from the network. `lastDay`
// is the latest day that can have begun anywhere (none are played ahead).
export function clean(raw, lastDay = Infinity) {
  const from = raw && typeof raw === 'object' ? raw : {};
  const settings = from.settings || {};
  const isDay = (day) => isCount(day, 1e6) && day <= lastDay;

  const best = {};
  for (const [key, value] of Object.entries(from.best || {})) {
    if (BEST.test(key) && isCount(value, 1000)) best[key] = value;
  }
  const daily = {};
  const more = {};
  for (const code of LEARNED) {
    const today = from.daily?.[code];
    if (isDay(today?.day)) daily[code] = { day: today.day, ...cleanGame(today) };
    const later = from.more?.[code];
    if (isCount(later?.n, 1e6)) more[code] = { n: later.n, ...cleanGame(later) };
  }

  return {
    settings: {
      lang: LANGS.includes(settings.lang) ? settings.lang : null,
      learn: LEARNED.includes(settings.learn) ? settings.learn : null,
      level: LEVELS.includes(settings.level) ? settings.level : null,
      at: isCount(settings.at, Number.MAX_SAFE_INTEGER) ? settings.at : 0,
    },
    days: [...new Set(Array.isArray(from.days) ? from.days.filter(isDay) : [])]
      .sort((a, b) => a - b).slice(-MAX_DAYS),
    best,
    daily,
    more,
  };
}

// `count` tells the words apart: "day" or "n".
function mergeGames(first, second, count) {
  return Object.fromEntries(LEARNED.map((code) => {
    const a = first[code];
    const b = second[code];
    if (!a || !b) return [code, a || b];
    if (a[count] !== b[count]) return [code, a[count] > b[count] ? a : b];
    const longer = b.guesses.length > a.guesses.length ? b : a;
    return [code, { ...longer, hints: [...a.hints, ...b.hints] }];
  }));
}

export function merge(first, second, lastDay = Infinity) {
  const a = clean(first, lastDay);
  const b = clean(second, lastDay);
  const best = { ...a.best };
  for (const [key, value] of Object.entries(b.best)) best[key] = Math.max(value, best[key] || 0);
  return clean({
    settings: b.settings.at > a.settings.at ? b.settings : a.settings,
    days: [...a.days, ...b.days],
    best,
    daily: mergeGames(a.daily, b.daily, 'day'),
    more: mergeGames(a.more, b.more, 'n'),
  }, lastDay);
}

// Days played in a row up to today; a day not played yet does not break it.
export function streak(days, today) {
  const played = new Set(days);
  let day = played.has(today) ? today : today - 1;
  let length = 0;
  while (played.has(day)) {
    length += 1;
    day -= 1;
  }
  return length;
}
