// The player's progress: at once in localStorage, and through the endpoint
// "sync" on the server when the page is open inside Telegram.
import { LEARNED, clean, dayNumber, merge } from './progress.js';

const app = window.Telegram?.WebApp;
export const telegram = app?.initData ? app : null;

// Two accounts of one phone share localStorage, so each has its own key.
const KEY = `languages-game:${telegram?.initDataUnsafe?.user?.id || 'guest'}`;

function load() {
  try {
    return clean(JSON.parse(localStorage.getItem(KEY)));
  } catch {
    return clean(null);
  }
}

export let progress = load();
export const today = () => dayNumber(new Date());

function keep() {
  try {
    localStorage.setItem(KEY, JSON.stringify(progress));
  } catch { /* private mode: the page still works */ }
}

// Calls back only when the server knew something this page did not.
export function sync(changed = () => {}) {
  if (!telegram?.Serverless) return;
  telegram.Serverless.call('sync', { progress }, (error, saved) => {
    if (error || !saved) return; // offline: the next change sends it all again
    const before = JSON.stringify(progress);
    progress = merge(progress, saved);
    keep();
    if (JSON.stringify(progress) !== before) changed();
  });
}

function change(part) {
  progress = clean({ ...progress, ...part });
  keep();
  sync();
}

export function choose(settings) {
  change({ settings: { ...progress.settings, ...settings, at: Date.now() } });
}

// The language the player learns: until one is chosen, the first that is not
// the one the page is in.
export function learned(language) {
  const chosen = progress.settings.learn;
  return chosen && chosen !== language ? chosen : LEARNED.find((code) => code !== language);
}

export function saveDaily(code, daily, over) {
  change({
    daily: { ...progress.daily, [code]: daily },
    days: over ? [...progress.days, daily.day] : progress.days,
  });
}

export const level = () => progress.settings.level || 1;
export const best = (code, game) => progress.best[`${code}-${game}${level()}`] || 0;

// The end of a round: true when it is a new record.
export function finish(code, game, score) {
  const record = score > best(code, game);
  change({
    days: [...progress.days, today()],
    best: record ? { ...progress.best, [`${code}-${game}${level()}`]: score } : progress.best,
  });
  return record;
}
