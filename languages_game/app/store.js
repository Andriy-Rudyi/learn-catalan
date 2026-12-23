// The player's progress: at once in localStorage, and through the endpoint
// "sync" on the server when the page is open inside Telegram.
import { clean, dayNumber, merge } from './progress.js';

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

export function saveDaily(daily, over) {
  change({ daily, days: over ? [...progress.days, daily.day] : progress.days });
}

// The end of a round: true when it is a new record.
export function finish(game, score) {
  const key = game + (progress.settings.level || 1);
  const record = score > (progress.best[key] || 0);
  change({
    days: [...progress.days, today()],
    best: record ? { ...progress.best, [key]: score } : progress.best,
  });
  return record;
}
