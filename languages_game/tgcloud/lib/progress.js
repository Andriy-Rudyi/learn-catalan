// A player's progress: one JSON object, kept in the page (localStorage) and on
// the server (kv), so that it follows the player to another phone.
//
//   settings: { lang, level, at }     what the player chose, and when (ms)
//   days:     [20810, 20811]          the days played, as day numbers
//   best:     { "gender1": 24 }       best result of a game at a level
//   daily:    { day, guesses, hint }  the word of the day, as far as it got
//
// Both sides change it on their own, so merge() never loses anything: days add
// up, the better result stays, and so does the longer game of the later day.
// The build copies this file next to the page (scripts/build_languages_game.py).

const LANGS = ['uk', 'en', 'es', 'fr'];
const LEVELS = [1, 2, 3];
const BEST = /^(gender|order)[123]$/;
const MAX_DAYS = 1000;
const MAX_GUESSES = 6;

// The number of a calendar day, the same all over the world for the same date.
export function dayNumber(date) {
  return Math.round(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400000);
}

const isCount = (value, max) => Number.isInteger(value) && value >= 0 && value <= max;

// Only what the games themselves write: this comes from the network. `lastDay`
// is the latest day that can have begun anywhere (none are played ahead).
export function clean(raw, lastDay = Infinity) {
  const from = raw && typeof raw === 'object' ? raw : {};
  const settings = from.settings || {};
  const daily = from.daily || {};
  const isDay = (day) => isCount(day, 1e6) && day <= lastDay;

  const best = {};
  for (const [key, value] of Object.entries(from.best || {})) {
    if (BEST.test(key) && isCount(value, 1000)) best[key] = value;
  }
  const guesses = (Array.isArray(daily.guesses) ? daily.guesses : [])
    .filter((guess) => typeof guess === 'string' && /^[a-zç]{5}$/.test(guess))
    .slice(0, MAX_GUESSES);

  return {
    settings: {
      lang: LANGS.includes(settings.lang) ? settings.lang : null,
      level: LEVELS.includes(settings.level) ? settings.level : null,
      at: isCount(settings.at, Number.MAX_SAFE_INTEGER) ? settings.at : 0,
    },
    days: [...new Set(Array.isArray(from.days) ? from.days.filter(isDay) : [])]
      .sort((a, b) => a - b).slice(-MAX_DAYS),
    best,
    daily: isDay(daily.day) ? { day: daily.day, guesses, hint: daily.hint === true } : null,
  };
}

function mergeDaily(a, b) {
  if (!a || !b) return a || b;
  if (a.day !== b.day) return a.day > b.day ? a : b;
  const longer = b.guesses.length > a.guesses.length ? b : a;
  return { ...longer, hint: a.hint || b.hint };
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
    daily: mergeDaily(a.daily, b.daily),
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
