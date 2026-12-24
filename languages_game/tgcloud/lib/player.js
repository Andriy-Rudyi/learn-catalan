// What the bot knows of the settings of a player who writes to it.
import { kv } from 'sdk';
import { pageLanguage } from './names.js';
import { LEARNED, clean } from './progress.js';

export async function settingsOf(user) {
  const { settings } = clean(await kv.get(`player:${user.id}`));
  const language = settings.lang || pageLanguage(user.language_code);
  return {
    language,
    learned: settings.learn || LEARNED.find((code) => code !== language),
    level: settings.level || 1,
  };
}
